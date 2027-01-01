from pathlib import Path
import importlib.util
import os
import tempfile
import unittest
from unittest import mock


NATIVE_CAPTURE_AVAILABLE = os.name == "nt" and all(
    importlib.util.find_spec(name) is not None
    for name in ("PIL", "win32gui", "win32ui")
)
if NATIVE_CAPTURE_AVAILABLE:
    from scripts import kodi_live_harness as harness
else:
    harness = None


@unittest.skipUnless(NATIVE_CAPTURE_AVAILABLE, "requires native Windows capture dependencies")
class CaptureCleanupTests(unittest.TestCase):
    def test_print_window_exception_releases_every_acquired_handle(self):
        window_dc = 12345
        mfc = mock.Mock()
        save = mock.Mock()
        bitmap = mock.Mock()
        mfc.CreateCompatibleDC.return_value = save
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.object(harness.win32gui, "GetWindowRect", return_value=(0, 0, 1280, 720)), \
                mock.patch.object(harness.win32gui, "GetWindowDC", return_value=window_dc) as get_dc, \
                mock.patch.object(harness.win32gui, "ReleaseDC") as release, \
                mock.patch.object(harness.win32gui, "DeleteObject") as delete, \
                mock.patch.object(harness.win32ui, "CreateDCFromHandle", return_value=mfc), \
                mock.patch.object(harness.win32ui, "CreateBitmap", return_value=bitmap), \
                mock.patch.object(harness.ctypes.windll.user32, "PrintWindow", side_effect=RuntimeError("injected")), \
                mock.patch.object(harness.ImageGrab, "grab") as grab:
            harness.capture_window(77, Path(directory) / "capture.png")

        get_dc.assert_called_once_with(77)
        delete.assert_called_once_with(bitmap.GetHandle.return_value)
        save.DeleteDC.assert_called_once_with()
        mfc.DeleteDC.assert_called_once_with()
        release.assert_called_once_with(77, window_dc)
        grab.assert_called_once()


if __name__ == "__main__":
    unittest.main()
