# Live Kodi Automated Testing Methodology

This guide explains how any agent or developer can automatically launch, drive, screenshot, and log-check **YAWsP Reloaded (Nocturne)** in a live Windows **Microsoft Store Kodi 21.2** instance using [kodi_live_harness.py](../../scripts/kodi_live_harness.py).

## Prerequisites

- Windows with **Microsoft Store Kodi 21.2** installed (`XBMCFoundation.Kodi_4n2hpmxwrvr6p!Kodi`).
- EventServer enabled in Kodi (default: `127.0.0.1:9777` UDP, `services.esenabled=true`).
- Python 3.8+ with `Pillow` and `pywin32` installed (`python -c "import PIL, win32gui, win32ui"`).
- Addon installed under:
  `%LOCALAPPDATA%\Packages\XBMCFoundation.Kodi_4n2hpmxwrvr6p\LocalCache\Roaming\Kodi\addons\plugin.video.yawspreloaded`

## Harness API (`scripts/kodi_live_harness.py`)

| Symbol | Purpose |
| --- | --- |
| `launch_kodi(timeout_s=30)` | Launches Store Kodi via `explorer.exe shell:AppsFolder\XBMCFoundation.Kodi_4n2hpmxwrvr6p!Kodi` and returns the top-level window `HWND`. |
| `find_kodi_hwnd()` | Finds the visible Kodi `HWND`. |
| `EventClient(host="127.0.0.1", port=9777)` | Sends Kodi EventServer UDP packets: `ping()`, `exec_builtin("RunAddon(plugin.video.yawspreloaded)")`, `send_action("Up"|"Down"|"Left"|"Right"|"Select"|"Back"|"PageDown"|"PageUp"|"Stop")`, `send_button(...)`. |
| `capture_window(hwnd, out_path)` | Captures a PNG using Win32 `PrintWindow` (`PW_RENDERFULLCONTENT=2`, works even if occluded), falling back to `ImageGrab`. |
| `LogTailer(path=KODI_LOG)` | Tails `kodi.log` incrementally and splits `NOCTURNE_LIVE_V1` JSON events and errors/tracebacks (`parse_events(lines)`). |

## Quick Usage Example

```python
import sys, time
from pathlib import Path

sys.path.insert(0, "scripts")
import kodi_live_harness as kh

hwnd = kh.launch_kodi(timeout_s=30)
time.sleep(6)

tail = kh.LogTailer()
tail.reset_to_end()

es = kh.EventClient()
es.ping()
time.sleep(0.4)
es.exec_builtin("RunAddon(plugin.video.yawspreloaded)")
time.sleep(6)

out = Path("tmp_kodi_shots")
kh.capture_window(hwnd, out / "01_launch.png")

for name, action in [("02_up", "Up"), ("03_right", "Right")]:
    es.send_action(action)
    time.sleep(0.9)
    kh.capture_window(hwnd, out / f"{name}.png")

_, errs = tail.parse_events(tail.read_new())
print("ERRORS:", len(errs))
for line in errs:
    print(" ", line)
```

*(Store temporary screenshots outside tracked files and remove them after inspection.)*

## End-to-End Verification Checklist

1. **Launch (`01_launch.png`):**
   - Full hero section is visible immediately (`_grid_offset == 0`: title, metadata, CTA buttons, *Moje filmy* heading, 2 card rows).
   - No `Control 5600 in window 13000 has been asked to focus, but it can't` in `kodi.log`.
2. **Focus & Cursor Clarity:**
   - Moving to top navigation (`2001–2008`) shows a clear white pill cursor (`primary-action.png`) with dark text (`FF101014`).
   - When focus is on top navigation or hero CTA buttons (`1005–1011`), **no** white focus frame (`5401–5404`) remains on any movie card.
3. **Typography & Layout:**
   - Primary CTAs (`1005`) are never truncated (`Najít na Webshare`, `Zobrazit sezóny`, `Nové hledání`, `▶ Přehrát`, `Následující stránka`, `Předchozí stránka`).
   - Right-side top nav (`Chci si stáhnout`, `Historie stahování`, `Nastavení`) fits cleanly without ellipsis.
   - Card titles sit over the top dark scrim (`card-shade-top.png`) for contrast on bright artwork.
4. **Navigation Flows:**
   - `Domů` → `Filmy` → `Seriály` → `Můj seznam` → `Hledat` → `Chci si stáhnout` → `Historie stahování`.
   - `Hledat` has a clean dark background (no stale `fanart` from the previous screen).
   - Movie activation opens Webshare results directly (single-line rows, size aligned right).
   - `Back` returns to the previous screen with focus preserved.
   - `PageDown` / `PageUp` scroll the vertical grid and return cleanly.
5. **Playback & Account Mutations (requires valid Webshare credentials in Kodi settings):**
   - `Select` on a file starts real video playback.
   - `Stop` and natural video end restore the original file list, focused row, and scroll offset without replay.
   - `Informace o souboru`, queue add/remove, and history removal work without uncaught `WebshareError` tracebacks.

## Local SMB Movie and TV Library Checklist

The separate **Local library** settings category accepts an SMB/UNC path, username and hidden password. Enter credentials only in Kodi settings; never copy them into this document, harness scripts, screenshots, or captured log excerpts. The mixed acceptance source is `\\MINIPC\Elements\Filmy`.

1. **Navigation and settings:** control 2009 fits both layouts and all previous top items remain reachable. Path editing and hidden password entry work in the new category.
2. **Mixed scan:** `Local movies` and `Local TV shows` appear when their file types are detected. A TV show opens local seasons, then local episodes; TMDB augments matches but never inserts a remote-only episode. Unrecognized files remain browsable and playable with fallback cards.
3. **Failure and retry:** missing path, unreachable/authentication-failed root, and incomplete nested scans are distinct from a genuinely empty source. A failed root can be retried. If some branches are readable, their cards remain and the incomplete warning is visible without an authenticated URL.
4. **Direct playback and return:** play one movie and one episode directly from SMB. There is no Webshare search, download or watchlist action on a local detail. Stop and natural video end restore the original screen, item, focus and grid offset without replay.
5. **Logs and regression:** no addon-generated log/cache/snapshot contains a username, password or authenticated SMB URL. Kodi/player may log technical SMB session details itself, so report only sanitized observations, never copied credential lines. Existing movie, TMDB TV and Webshare flows still work with no new addon traceback.

If authentication or SMB access is unavailable, mark only the affected steps **NOT VERIFIED** with the actual blocker; mock/unit tests do not prove a real server connection or real video playback.

## Syncing Local Changes to Live Kodi

Before restarting Kodi to test code edits, copy modified runtime files into the Store addon folder:

```powershell
$kodiAddon = "$env:LOCALAPPDATA\Packages\XBMCFoundation.Kodi_4n2hpmxwrvr6p\LocalCache\Roaming\Kodi\addons\plugin.video.yawspreloaded"
Copy-Item "yawsp_app\netflix_window.py" "$kodiAddon\yawsp_app\netflix_window.py" -Force
Get-Process kodi -ErrorAction SilentlyContinue | Stop-Process -Force
```

## Notes & Gotchas

- Always use the `!Kodi` AUMID (not `!App`) for the Microsoft Store package.
- Run `python -B -m unittest discover -s tests` and `python -B scripts/verify_release.py` before pushing; `verify_release.py` only packages explicit runtime files (`addon.xml`, root `.py` files, `yawsp_app/`, `resources/`), so `scripts/kodi_live_harness.py` is excluded from the release ZIP automatically.
- Do **not** leave temporary screenshots or `__pycache__` folders in the repository.
