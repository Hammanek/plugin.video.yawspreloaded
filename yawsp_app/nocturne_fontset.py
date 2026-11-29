"""Scoped Nocturne font registration with a clean fallback for unavailable hosts."""
import json
import logging
import os
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

LOGGER = logging.getLogger(__name__)
_BEGIN = "<!-- YAWSP_NOCTURNE_BEGIN -->"
_END = "<!-- YAWSP_NOCTURNE_END -->"
_REQUIRED_FONTS = ("segoeui.ttf", "segoeuib.ttf", "seguisb.ttf")
_FONT_ALIASES = (
    ("font13", "segoeui.ttf", 30, None),
    ("font52_title", "segoeuib.ttf", 55, None),
    ("font30_title", "segoeuib.ttf", 28, None),
    ("font20_title", "seguisb.ttf", 22, None),
    ("font_flag", "seguisb.ttf", 17, None),
    ("font10", "segoeui.ttf", 17, None),
    ("font12", "segoeui.ttf", 12, None),
    ("nocturne_body", "segoeui.ttf", 18, None),
    ("nocturne_plot", "segoeui.ttf", 18, "1.136"),
    ("nocturne_caption", "segoeui.ttf", 14, None),
    ("nocturne_action", "seguisb.ttf", 18, None),
)
_PREVIOUS_FONT_ALIASES = (
    ("font13", "segoeui.ttf", 30, None),
    ("font52_title", "seguisb.ttf", 52, None),
    ("font30_title", "segoeuib.ttf", 28, None),
    ("font20_title", "seguisb.ttf", 22, None),
    ("font_flag", "seguisb.ttf", 17, None),
    ("font10", "segoeui.ttf", 17, None),
    ("font12", "segoeui.ttf", 12, None),
    ("nocturne_body", "segoeui.ttf", 18, None),
    ("nocturne_plot", "segoeui.ttf", 18, "1.136"),
    ("nocturne_caption", "segoeui.ttf", 14, None),
    ("nocturne_action", "seguisb.ttf", 18, None),
)
_OLD_PLOT_FONT_ALIASES = tuple(
    (name, filename, size, "1.22" if name == "nocturne_plot" else line_spacing)
    for name, filename, size, line_spacing in _PREVIOUS_FONT_ALIASES
)


class NocturneFontScope:
    """Register one Nocturne set and restore the user's exact font on exit."""

    def __init__(self, addon, kodi=None, skin_path=None, windir=None, platform_name=None):
        self.addon = addon
        if kodi is None:
            try:
                import xbmc
                kodi = xbmc
            except ImportError:
                kodi = None
        self.kodi = kodi
        self.skin_path = Path(skin_path) if skin_path is not None else None
        self.windir = Path(windir or os.environ.get("WINDIR", r"C:\Windows"))
        self.platform_name = platform_name or os.name
        self.layout_filename = "NetflixHome.xml"
        self.previous_font = None

    def _skin_xml(self):
        skin = self.skin_path
        if skin is None:
            skin = self.kodi.getSkinDir()
        path = Path(skin)
        if path.name != "skin.estuary":
            return None
        if self.skin_path is None:
            translate = getattr(self.kodi, "translatePath", None)
            if translate is not None:
                skin = translate(skin)
            else:
                try:
                    import xbmcvfs
                except ImportError:
                    return None
                skin = xbmcvfs.translatePath("special://skin")
            path = Path(skin)
        if path.name == "Font.xml":
            return path
        candidate = path / "xml" / "Font.xml"
        return candidate if candidate.is_file() else None

    def _block(self, newline="\n", aliases=None):
        parts = [_BEGIN, '<fontset id="Nocturne" unicode="true">']
        font_dir = escape((self.windir / "Fonts").as_posix())
        for name, filename, size, line_spacing in aliases if aliases is not None else _FONT_ALIASES:
            parts.extend((
                "<font>",
                "<name>{0}</name>".format(name),
                "<filename>{0}/{1}</filename>".format(font_dir, filename),
                "<size>{0}</size>".format(size),
                "<style>normal</style>",
            ))
            if line_spacing is not None:
                parts.append("<linespacing>{0}</linespacing>".format(line_spacing))
            parts.append("</font>")
        parts.extend(("</fontset>", _END))
        return newline.join(parts)

    def _managed_bounds(self, source, root):
        if _BEGIN not in source and _END not in source:
            return None if root.find("fontset[@id='Nocturne']") is None else False
        if source.count(_BEGIN) != 1 or source.count(_END) != 1:
            return False
        start = source.index(_BEGIN)
        end = source.index(_END)
        if end < start or len(root.findall("fontset[@id='Nocturne']")) != 1:
            return False
        inner = source[start + len(_BEGIN):end]
        newline = "\r\n" if "\r\n" in source else "\n"
        owned = {
            self._block(newline, aliases)[len(_BEGIN):-len(_END)].strip()
            for aliases in (None, _PREVIOUS_FONT_ALIASES, _OLD_PLOT_FONT_ALIASES)
        }
        if inner.strip() not in owned or source.count("</fonts>") != 1:
            return False
        return start, end + len(_END)

    @staticmethod
    def _atomic_write(path, value):
        descriptor, temporary = tempfile.mkstemp(prefix=".nocturne-font-", dir=str(path.parent))
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as stream:
                stream.write(value)
                stream.flush()
                os.fsync(stream.fileno())

            os.replace(temporary, str(path))
        except Exception:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise

    def _font_request(self, method, value=None):
        params = {"setting": "lookandfeel.font"}
        if value is not None:
            params["value"] = value
        command = json.dumps({
            "jsonrpc": "2.0", "method": method, "params": params, "id": 1,
        })
        response = json.loads(self.kodi.executeJSONRPC(command))
        if not isinstance(response, dict) or "result" not in response:
            raise ValueError("Kodi font setting request failed")
        return response["result"]

    def _read_font(self):
        result = self._font_request("Settings.GetSettingValue")
        if not isinstance(result, dict):
            raise ValueError("Kodi returned an invalid current font response")
        value = result.get("value")
        if not isinstance(value, str) or not value:
            raise ValueError("Kodi returned no current font")
        return value

    def _set_font(self, value):
        if self._font_request("Settings.SetSettingValue", value) is not True:
            raise ValueError("Kodi did not apply the requested font")

    def __enter__(self):
        if self.kodi is None:
            return self
        try:
            if self.platform_name != "nt" or not all((self.windir / "Fonts" / name).is_file() for name in _REQUIRED_FONTS):
                return self
            path = self._skin_xml()
            if path is None:
                return self
            if any(part.lower() == "windowsapps" for part in path.parts):
                return self
            with path.open("r", encoding="utf-8", newline="") as stream:
                source = stream.read()
            root = ET.fromstring(source)
            bounds = self._managed_bounds(source, root)
            if bounds is False:
                return self
            if source.count("</fonts>") != 1:
                return self
            profile = self.addon.getAddonInfo("profile")
            if profile.startswith("special://"):
                try:
                    import xbmcvfs
                except ImportError:
                    return self
                profile = xbmcvfs.translatePath(profile)
            profile = Path(profile)
            backup = profile / "netflix_font_backup.xml"
            newline = "\r\n" if "\r\n" in source else "\n"
            block = self._block(newline)
            if bounds is None:
                new_source = source.replace("</fonts>", block + newline + "</fonts>")
            else:
                start, end = bounds
                new_source = source[:start] + block + source[end:]
            if new_source != source:
                ET.fromstring(new_source)
                backup.parent.mkdir(parents=True, exist_ok=True)
                if not backup.exists():
                    backup.write_bytes(path.read_bytes())
                self._atomic_write(path, new_source)
            self.previous_font = self._read_font()
        except Exception as error:
            LOGGER.warning("Unable to register Nocturne fontset; retaining existing font (%s)", error.__class__.__name__)
            return self
        try:
            self._set_font("Nocturne")
        except Exception as error:
            try:
                self._set_font(self.previous_font)
            except Exception as restore_error:
                raise RuntimeError("Nocturne font activation and rollback failed") from restore_error
            self.previous_font = None
            LOGGER.warning("Nocturne font activation failed; previous font restored (%s)", error.__class__.__name__)
            return self
        self.layout_filename = "NetflixFontsetHome.xml"
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        if self.previous_font is not None:
            self._set_font(self.previous_font)
            self.previous_font = None
        self.layout_filename = "NetflixHome.xml"
        return False
