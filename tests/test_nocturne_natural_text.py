from unittest import mock
import unittest

from tests.test_netflix_window import Addon, ListItem, Providers, WindowXML, media_card
from yawsp_app.netflix_window import create_window


class NaturalNocturneTextTests(unittest.TestCase):
    def window(self, title="Tiché místo"):
        gui = mock.Mock(WindowXML=WindowXML, ListItem=ListItem)
        providers = Providers()
        providers.watchlist_values = [media_card(1, title), media_card(2, "Beta")]
        return create_window(
            Addon(), providers=providers, gui=gui,
            layout_filename="NetflixFontsetHome.xml",
        )

    def test_title_uses_one_natural_label_without_glyph_renderer(self):
        window = self.window()
        window.doModal()
        title = window.getControl(1002)
        self.assertTrue(title.visible)
        self.assertEqual(title.label, "Tiché místo")
        self.assertEqual(window.getControl(1009).position, (199, 329))
        self.assertFalse(hasattr(window, "_tracked_title_metrics"))

    def test_watch_progress_kicker_is_absent(self):
        window = self.window()
        window.doModal()
        self.assertEqual(window.getControl(1012).label, "")
        self.assertFalse(window.getControl(1012).visible)

    def test_focus_change_keeps_natural_label_and_updates_text(self):
        window = self.window()
        window.doModal()
        window.getControl(5001).selectItem(1)
        window.onFocus(5001)
        self.assertTrue(window.getControl(1002).visible)
        self.assertEqual(window.getControl(1002).label, "Beta")

    def test_unicode_titles_use_native_shaping_without_custom_metric_gate(self):
        for text in ("שלום עולם", "বাংলা", "Tiché místo"):
            with self.subTest(text=text):
                window = self.window(text)
                window.doModal()
                self.assertTrue(window.getControl(1002).visible)
                self.assertEqual(window.getControl(1002).label, text)


if __name__ == "__main__":
    unittest.main()
