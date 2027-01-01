"""Lightweight Kodi live-testing harness using EventServer (UDP 9777) + Win32 screenshots."""
from __future__ import annotations

import ctypes
import json
import os
import socket
import struct
import subprocess
import time
from pathlib import Path
from typing import Any

from PIL import Image, ImageGrab
import win32con
import win32gui
import win32ui

KODI_APPDATA = Path(
    os.environ["LOCALAPPDATA"]
) / "Packages/XBMCFoundation.Kodi_4n2hpmxwrvr6p/LocalCache/Roaming/Kodi"
KODI_LOG = KODI_APPDATA / "kodi.log"
KODI_AUMID = r"shell:AppsFolder\XBMCFoundation.Kodi_4n2hpmxwrvr6p!Kodi"

PT_BUTTON = 0x03
PT_PING = 0x04
PT_ACTION = 0x0A
ACTION_EXECBUILTIN = 0x01
ACTION_BUTTON = 0x02

BTN_USE_NAME = 0x01
BTN_DOWN = 0x02
BTN_UP = 0x04
BTN_QUEUE = 0x10
BTN_NO_REPEAT = 0x20


class EventClient:
    def __init__(self, host: str = "127.0.0.1", port: int = 9777, uid: int = 0x41475931):
        self.host = host
        self.port = port
        self.uid = uid
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def _send_packet(self, ptype: int, payload: bytes) -> None:
        header = struct.pack(
            ">4sBBHIIHI10s",
            b"XBMC",
            2,
            0,
            ptype,
            1,
            1,
            len(payload),
            self.uid,
            b"\x00" * 10,
        )
        self.sock.sendto(header + payload, (self.host, self.port))

    def ping(self) -> None:
        self._send_packet(PT_PING, b"")

    def exec_builtin(self, cmd: str) -> None:
        payload = struct.pack(">B", ACTION_EXECBUILTIN) + cmd.encode("utf-8") + b"\x00"
        self._send_packet(PT_ACTION, payload)

    def send_action(self, action_name: str) -> None:
        payload = struct.pack(">B", ACTION_BUTTON) + action_name.encode("utf-8") + b"\x00"
        self._send_packet(PT_ACTION, payload)

    def send_button(self, button: str, map_name: str = "KB", hold_ms: int = 40) -> None:
        flags = BTN_USE_NAME | BTN_NO_REPEAT
        # Press
        payload = (
            struct.pack(">HH", 0, flags | BTN_DOWN)
            + map_name.encode("utf-8")
            + b"\x00"
            + button.encode("utf-8")
            + b"\x00"
        )
        self._send_packet(PT_BUTTON, payload)
        time.sleep(hold_ms / 1000.0)
        # Release
        payload = (
            struct.pack(">HH", 0, flags | BTN_UP)
            + map_name.encode("utf-8")
            + b"\x00"
            + button.encode("utf-8")
            + b"\x00"
        )
        self._send_packet(PT_BUTTON, payload)


def find_kodi_hwnd() -> int | None:
    found: list[int] = []

    def enum_cb(hwnd: int, _: Any) -> None:
        if not win32gui.IsWindowVisible(hwnd):
            return
        title = win32gui.GetWindowText(hwnd)
        cls = win32gui.GetClassName(hwnd)
        if cls == "Kodi" or title == "Kodi":
            found.append(hwnd)

    win32gui.EnumWindows(enum_cb, None)
    return found[0] if found else None


def is_kodi_running() -> bool:
    out = subprocess.run(
        ["powershell", "-NoProfile", "-Command", "(Get-Process kodi -ErrorAction SilentlyContinue).Id"],
        capture_output=True,
        text=True,
    )
    return bool(out.stdout.strip())


def launch_kodi(timeout_s: float = 30.0) -> int:
    if not is_kodi_running():
        subprocess.Popen(["explorer.exe", KODI_AUMID])
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        hwnd = find_kodi_hwnd()
        if hwnd and KODI_LOG.exists():
            return hwnd
        time.sleep(0.5)
    raise TimeoutError("Kodi window did not appear within timeout")


def focus_kodi(hwnd: int) -> None:
    try:
        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        win32gui.SetForegroundWindow(hwnd)
    except Exception:
        pass


def capture_window(hwnd: int, out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    width = max(1, right - left)
    height = max(1, bottom - top)

    hwnd_dc = None
    mfc_dc = None
    save_dc = None
    bitmap = None
    # Prefer PrintWindow (works even if partially occluded on Windows)
    try:
        hwnd_dc = win32gui.GetWindowDC(hwnd)
        mfc_dc = win32ui.CreateDCFromHandle(hwnd_dc)
        save_dc = mfc_dc.CreateCompatibleDC()
        bitmap = win32ui.CreateBitmap()
        bitmap.CreateCompatibleBitmap(mfc_dc, width, height)
        save_dc.SelectObject(bitmap)
        # PW_RENDERFULLCONTENT = 2
        res = ctypes.windll.user32.PrintWindow(hwnd, save_dc.GetSafeHdc(), 2)
        if res == 1:
            bmpinfo = bitmap.GetInfo()
            bmpstr = bitmap.GetBitmapBits(True)
            img = Image.frombuffer(
                "RGB",
                (bmpinfo["bmWidth"], bmpinfo["bmHeight"]),
                bmpstr,
                "raw",
                "BGRX",
                0,
                1,
            )
            # Check if frame is not purely black
            extrema = img.getextrema()
            if any(hi > 0 for _, hi in extrema):
                img.save(out_path)
                return out_path
    except Exception:
        pass
    finally:
        for cleanup in (
            (bitmap is not None, lambda: win32gui.DeleteObject(bitmap.GetHandle())),
            (save_dc is not None, save_dc.DeleteDC if save_dc is not None else None),
            (mfc_dc is not None, mfc_dc.DeleteDC if mfc_dc is not None else None),
            (hwnd_dc is not None, lambda: win32gui.ReleaseDC(hwnd, hwnd_dc)),
        ):
            acquired, function = cleanup
            if acquired:
                try:
                    function()
                except Exception:
                    pass

    # Fallback: ImageGrab of screen bbox
    focus_kodi(hwnd)
    time.sleep(0.15)
    img = ImageGrab.grab(bbox=(left, top, right, bottom))
    img.save(out_path)
    return out_path


class LogTailer:
    def __init__(self, path: Path = KODI_LOG):
        self.path = path
        self.offset = 0

    def reset_to_end(self) -> None:
        self.offset = self.path.stat().st_size if self.path.exists() else 0

    def read_new(self) -> list[str]:
        if not self.path.exists():
            return []
        size = self.path.stat().st_size
        if size < self.offset:
            self.offset = 0
        with self.path.open("r", encoding="utf-8", errors="replace") as fh:
            fh.seek(self.offset)
            data = fh.read()
            self.offset = fh.tell()
        return data.splitlines()

    def parse_events(self, lines: list[str]) -> tuple[list[dict[str, Any]], list[str]]:
        events: list[dict[str, Any]] = []
        errors: list[str] = []
        for line in lines:
            if "NOCTURNE_LIVE_V1 " in line:
                raw = line.split("NOCTURNE_LIVE_V1 ", 1)[1].strip()
                try:
                    events.append(json.loads(raw))
                except json.JSONDecodeError:
                    pass
            elif (
                " error <general>:" in line
                or "EXCEPTION Thrown" in line
                or "Traceback (most recent call last):" in line
                or "Error Type:" in line
                or "Error Contents:" in line
            ):
                errors.append(line.strip())
        return events, errors


if __name__ == "__main__":
    print("Kodi running:", is_kodi_running())
    print("Kodi hwnd:", find_kodi_hwnd())
