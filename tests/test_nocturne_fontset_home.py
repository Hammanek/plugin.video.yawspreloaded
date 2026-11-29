import math
from pathlib import Path
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

from tests.test_netflix_window import Addon, ListItem, Providers, WindowXML
from yawsp_app.netflix_window import create_window
from yawsp_app.netflix_data import Rail


ROOT = Path(__file__).resolve().parents[1]


class PairedFontsetLayoutTests(unittest.TestCase):
    def test_active_scope_selects_only_the_paired_xml(self):
        arguments = []

        class RecordingWindow(WindowXML):
            def __init__(self, *args):
                arguments.extend(args)
                super().__init__(*args)

        gui = mock.Mock(WindowXML=RecordingWindow, ListItem=ListItem)
        create_window(Addon(), providers=Providers(), gui=gui,
                      layout_filename="NetflixFontsetHome.xml")
        self.assertEqual(arguments, ["NetflixFontsetHome.xml", "C:\\addon", "default", "720p"])

    def test_missing_scope_keeps_original_layout(self):
        arguments = []

        class RecordingWindow(WindowXML):
            def __init__(self, *args):
                arguments.extend(args)
                super().__init__(*args)

        gui = mock.Mock(WindowXML=RecordingWindow, ListItem=ListItem)
        create_window(Addon(), providers=Providers(), gui=gui)
        self.assertEqual(arguments, ["NetflixHome.xml", "C:\\addon", "default", "720p"])

    def test_nocturne_plot_auto_grows_only_within_three_rows(self):
        layouts = ROOT / "resources/skins/default/720p"
        paired = ET.parse(str(layouts / "NetflixFontsetHome.xml")).getroot()
        plot = paired.find(".//control[@id='1004']")
        minimum = math.ceil(18 * 1.136 * 2)
        maximum = math.ceil(18 * 1.136 * 3)
        self.assertEqual((minimum, maximum), (41, 62))
        self.assertEqual(plot.findtext("posy"), "278")
        self.assertEqual(plot.findtext("height"), "auto")
        self.assertEqual(plot.find("height").get("min"), str(minimum))
        self.assertEqual(plot.find("height").get("max"), str(maximum))
        self.assertIsNotNone(plot.find("autoscroll"))
        self.assertEqual(paired.find(".//control[@id='1005']").findtext("posy"), "350")

        classic = ET.parse(str(layouts / "NetflixHome.xml")).getroot()
        classic_plot = classic.find(".//control[@id='1004']")
        self.assertEqual(classic_plot.findtext("posy"), "282")
        self.assertEqual(classic_plot.findtext("height"), "auto")
        self.assertEqual(classic_plot.find("height").get("min"), "45")
        self.assertEqual(classic_plot.find("height").get("max"), "68")
        self.assertIsNotNone(classic_plot.find("autoscroll"))
        self.assertEqual(classic.find(".//control[@id='1005']").findtext("posy"), "352")
        for textbox in (plot, classic_plot):
            autoscroll = textbox.find("autoscroll")
            self.assertEqual(autoscroll.text, "true")
            self.assertEqual(autoscroll.get("delay"), "3000")
            self.assertEqual(autoscroll.get("time"), "6000")
            self.assertEqual(autoscroll.get("repeat"), "10000")

    def test_bounded_layout_does_not_add_a_notification_control(self):
        for filename in ("NetflixHome.xml", "NetflixFontsetHome.xml"):
            with self.subTest(layout=filename):
                root = ET.parse(str(ROOT / "resources/skins/default/720p" / filename)).getroot()
                self.assertIsNone(root.find(".//control[@id='59998']"))

    def test_actions_have_complete_native_baselines_without_fixed_text_region(self):
        # Max of Default/Nocturne cs native extents, with primary 30+14 and
        # centered-action 14+14 padding. setWidth now governs the text region.
        expected = {
            1005: (175, 32), 1006: (176, 213), 1007: (170, 395),
            1008: (77, 571), 1009: (69, 654), 1010: (146, 729), 1011: (139, 881),
        }
        for filename in ("NetflixHome.xml", "NetflixFontsetHome.xml"):
            with self.subTest(layout=filename):
                root = ET.parse(str(ROOT / "resources/skins/default/720p" / filename)).getroot()
                expected_nav_x = [110, 164, 214, 269, 351]
                for identifier, position in zip(range(2001, 2006), expected_nav_x):
                    control = root.find(".//control[@id='{0}']".format(identifier))
                    self.assertEqual(control.findtext("textoffsetx"), "8")
                    self.assertEqual(control.findtext("posx"), str(position))
                    self.assertEqual(control.findtext("width"), "auto")
                for identifier, (width, position) in expected.items():
                    control = root.find(".//control[@id='{0}']".format(identifier))
                    self.assertEqual(control.findtext("width"), str(width))
                    self.assertEqual(control.findtext("posx"), str(position))
                    self.assertIsNone(control.find("textwidth"))
                    self.assertEqual(control.findtext("height"), "36")
                primary = root.find(".//control[@id='1005']")
                self.assertEqual(primary.findtext("textoffsetx"), "30")
                self.assertEqual(expected[1005][0] - 2 * 30 - 2, 113)
                self.assertTrue(root.find(".//control[@id='5001']") is not None)
                self.assertTrue(root.find(".//control[@id='59999']") is not None)

    def test_all_nocturne_focus_styles_use_existing_palette(self):
        for filename in ("NetflixHome.xml", "NetflixFontsetHome.xml"):
            with self.subTest(layout=filename):
                root = ET.parse(str(ROOT / "resources/skins/default/720p" / filename)).getroot()
                for identifier in list(range(2001, 2009)) + list(range(1005, 1012)):
                    control = root.find(".//control[@id='{0}']".format(identifier))
                    self.assertFalse(control.findtext("texturefocus").endswith("/focus.png"))
                for identifier in range(1005, 1012):
                    control = root.find(".//control[@id='{0}']".format(identifier))
                    self.assertTrue(control.findtext("texturefocus").endswith("/primary-action.png"))
                    self.assertEqual(control.findtext("focusedcolor"), "FF101014")

    def test_primary_focus_uses_nocturne_texture_not_a_foreign_red_outline(self):
        for filename in ("NetflixHome.xml", "NetflixFontsetHome.xml"):
            with self.subTest(layout=filename):
                root = ET.parse(str(ROOT / "resources/skins/default/720p" / filename)).getroot()
                primary = root.find(".//control[@id='1005']")
                self.assertEqual(primary.findtext("focusedcolor"), "FF101014")
                self.assertTrue(primary.findtext("texturefocus").endswith("/primary-action.png"))
                icon = root.find(".//control[@id='1013']")
                self.assertIsNotNone(icon)
                self.assertEqual(icon.findtext("visible"), "Control.IsVisible(1005)")
                expected_y = "363" if filename == "NetflixFontsetHome.xml" else "365"
                self.assertEqual((icon.findtext("posx"), icon.findtext("posy"), icon.findtext("width"), icon.findtext("height")), ("46", expected_y, "8", "10"))

    def test_navigation_focus_uses_existing_nocturne_geometry_not_red_outline(self):
        for filename in ("NetflixHome.xml", "NetflixFontsetHome.xml"):
            with self.subTest(layout=filename):
                root = ET.parse(str(ROOT / "resources/skins/default/720p" / filename)).getroot()
                for identifier in range(2001, 2009):
                    control = root.find(".//control[@id='{0}']".format(identifier))
                    self.assertTrue(control.findtext("texturefocus").endswith("/nav-idle.png"))
                    self.assertTrue(control.findtext("texturefocus").endswith(control.findtext("texturenofocus").rsplit("/", 1)[-1]))
                    self.assertEqual(control.findtext("focusedcolor"), "FFF6F6F7")

    def test_hero_block_has_requested_gap_above_watchlist(self):
        for filename in ("NetflixHome.xml", "NetflixFontsetHome.xml"):
            offset = 21 if filename == "NetflixFontsetHome.xml" else 23
            expected = {
                1012: "169", 5101: str(385 + offset), 5102: str(544 + offset),
                1003: "253" if filename == "NetflixFontsetHome.xml" else "254",
                1004: "278" if filename == "NetflixFontsetHome.xml" else "282",
                1002: "187" if filename == "NetflixFontsetHome.xml" else "190",
            }
            with self.subTest(layout=filename):
                root = ET.parse(str(ROOT / "resources/skins/default/720p" / filename)).getroot()
                for identifier, position in expected.items():
                    control = root.find(".//control[@id='{0}']".format(identifier))
                    self.assertEqual(control.findtext("posy"), position)
                kicker = root.find(".//control[@id='1012']")
                self.assertEqual(kicker.findtext("visible"), "false")
                self.assertIsNone(kicker.findtext("label"))
                for identifier in range(1005, 1012):
                    self.assertEqual(root.find(".//control[@id='{0}']".format(identifier)).findtext("posy"), str(329 + offset))
                self.assertEqual(root.find(".//control[visible='Control.IsVisible(1005)']").findtext("posy"), str(342 + offset))

    def test_live_rail_title_and_more_positions_follow_reference(self):
        window = create_window(Addon(), providers=Providers(), gui=mock.Mock(WindowXML=WindowXML, ListItem=ListItem))
        window.controller.rails = (Rail("test_movies", "Filmy"), Rail("test_shows", "Seriály"))
        window._rail_slots = {5001: 0, 5002: 1}
        window._render_rail_controls()
        for control_id in (5101, 5301):
            self.assertEqual(window.getControl(control_id).position, (32 if control_id < 5300 else 1120, 408))
        for control_id in (5102, 5302):
            self.assertEqual(window.getControl(control_id).position, (32 if control_id < 5300 else 1120, 567))

    def test_more_links_use_readable_active_text_color(self):
        for filename in ("NetflixHome.xml", "NetflixFontsetHome.xml"):
            with self.subTest(layout=filename):
                root = ET.parse(str(ROOT / "resources/skins/default/720p" / filename)).getroot()
                for identifier in range(5301, 5307):
                    link = root.find(".//control[@id='{0}']".format(identifier))
                    self.assertEqual(link.findtext("textcolor"), "FFF6F6F7")
                    self.assertEqual(link.findtext("shadowcolor"), "FF101014")

    def test_second_watchlist_more_link_can_be_enabled_by_runtime(self):
        for filename in ("NetflixHome.xml", "NetflixFontsetHome.xml"):
            with self.subTest(layout=filename):
                root = ET.parse(str(ROOT / "resources/skins/default/720p" / filename)).getroot()
                link = root.find(".//control[@id='5302']")
                self.assertIsNone(link.find("visible"), "static false prevents Kodi from enabling the populated second rail link")

    def test_fontset_layout_has_no_custom_glyph_slots(self):
        paired = ET.parse(str(ROOT / "resources/skins/default/720p/NetflixFontsetHome.xml")).getroot()
        for offset in range(64):
            self.assertIsNone(paired.find(".//control[@id='{0}']".format(6101 + offset)))
        self.assertIsNotNone(paired.find(".//control[@id='1002']"))

    def test_paired_layout_preserves_ids_and_approved_typography(self):
        original = ET.parse(str(ROOT / "resources/skins/default/720p/NetflixHome.xml")).getroot()
        paired = ET.parse(str(ROOT / "resources/skins/default/720p/NetflixFontsetHome.xml")).getroot()
        original_ids = [control.get("id") for control in original.findall(".//control")]
        paired_ids = [control.get("id") for control in paired.findall(".//control")]
        self.assertEqual(original_ids, [identifier for identifier in paired_ids if identifier in original_ids])
        body = paired.find(".//control[@id='1003']")
        self.assertEqual((body.findtext("font"), body.findtext("posy")), ("nocturne_body", "253"))
        plot = paired.find(".//control[@id='1004']")
        self.assertEqual((plot.findtext("font"), plot.findtext("posy"), plot.findtext("width")), ("nocturne_plot", "278", "420"))
        self.assertEqual(paired.find(".//control[@id='1012']/font").text, "nocturne_caption")
        self.assertEqual(paired.find(".//control[@id='1002']/font").text, "font52_title")
        for identifier in range(1005, 1012):
            self.assertEqual(paired.find(".//control[@id='{0}']/font".format(identifier)).text, "nocturne_action")
        for identifier in range(2001, 2009):
            self.assertEqual(paired.find(".//control[@id='{0}']/posy".format(identifier)).text, "21")
        brand = next((control for control in paired.findall(".//control") if control.findtext("label") == "YAWSP"), None)
        self.assertIsNotNone(brand)
        self.assertEqual(brand.findtext("posy"), "19")


if __name__ == "__main__":
    unittest.main()
