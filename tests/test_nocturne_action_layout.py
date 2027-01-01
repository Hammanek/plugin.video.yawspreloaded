import unittest

from yawsp_app import nocturne_action_layout as action_layout
from yawsp_app.nocturne_action_layout import layout_actions, measure_action


class NativeCalibratedActionLayoutTests(unittest.TestCase):
    """Breaks caught: fixed CTA widths, clipped text, overlapping visible actions."""

    def test_nocturne_file_play_and_longer_search_use_native_text_extents(self):
        # Accepted clone calibration-20261128-005: 59 px / 1.5 -> 40 units;
        # Webshare: 150 px / 1.5 -> 100 units. Native XML primary offset is 22.
        self.assertEqual(
            measure_action("nocturne", "Přehrát", 149, primary=True, play_icon=True),
            (85, 40, 22),
        )
        self.assertEqual(
            measure_action("nocturne", "Najít na Webshare", 149, primary=True),
            (145, 100, 22),
        )
        self.assertEqual(action_layout.PLAY_ICON_X, 38)
        self.assertGreaterEqual(action_layout.PLAY_ICON_X, action_layout.ACTION_X + 2)

    def test_centered_secondary_uses_full_measured_region_and_padding(self):
        # Nocturne native ink ceiling 114, plus two 14-unit padding regions.
        self.assertEqual(
            measure_action("nocturne", "Informace o souboru", 174),
            (142, 114, 0),
        )

    def test_default_layout_uses_its_own_native_measurement(self):
        # Default cs Play: 67 px / 1.5 -> 45, not the Nocturne value 40.
        self.assertEqual(
            measure_action("default", "Přehrát", 149, primary=True, play_icon=True),
            (91, 45, 22),
        )

    def test_compact_primary_padding_does_not_change_secondary_actions(self):
        self.assertEqual(measure_action("default", "Informace o souboru", 174), (157, 129, 0))
        self.assertEqual(measure_action("nocturne", "Informace o souboru", 174), (142, 114, 0))
        unknown = "A future unmeasured translation"
        self.assertEqual(measure_action("nocturne", unknown, 174), (174, 146, 0))

    def test_unknown_label_uses_complete_legacy_role_width_not_character_estimate(self):
        unknown = "A future translation with an unmeasured width"
        self.assertEqual(measure_action("nocturne", unknown, 149, primary=True), (149, 105, 22))
        self.assertEqual(measure_action("nocturne", unknown, 174), (174, 146, 0))

    def test_positions_accumulate_only_visible_actions_in_native_order(self):
        actions = (
            (1005, "Přehrát", True, 149, True, True),
            (1006, "Informace o souboru", True, 174, False, False),
            (1007, "Stáhnout soubor", False, 174, False, False),
            (1008, "Obnovit", True, 174, False, False),
        )
        # No fixed textwidth means a left-aligned primary reserves its native
        # 22-unit origin on both sides. Obnovit extent is 44; hidden 1007 is 0.
        widths, text_widths, offsets, positions = layout_actions("nocturne", actions)
        self.assertEqual(widths, {1005: 85, 1006: 142, 1008: 72})
        self.assertEqual(text_widths, {1005: 40, 1006: 114, 1008: 44})
        self.assertEqual(offsets, {1005: 22, 1006: 0, 1008: 0})
        self.assertEqual(positions, {1005: (32, 329), 1006: (123, 329), 1008: (271, 329)})
        for left, right in ((1005, 1006), (1006, 1008)):
            self.assertEqual(positions[right][0], positions[left][0] + widths[left] + 6)


class NativeCalibratedNavigationLayoutTests(unittest.TestCase):
    """Breaks caught: fixed-origin collisions and guessed/clipped unknown labels."""

    ORIGINS = (110, 164, 214, 269, 351)
    CASES = (
        ("default", "cs", ("Domů", "Filmy", "Seriály", "Můj seznam", "Hledat"),
         (60, 54, 64, 103, 63), (110, 174, 232, 300, 407), 22),
        ("default", "en", ("Home", "Movies", "TV shows", "My list", "Search"),
         (60, 66, 82, 62, 64), (110, 174, 244, 330, 396), 22),
        ("default", "sk", ("Domov", "Filmy", "Seriály", "Môj zoznam", "Hľadať"),
         (68, 54, 64, 104, 65), (110, 182, 240, 308, 416), 22),
        ("nocturne", "cs", ("Domů", "Filmy", "Seriály", "Můj seznam", "Hledat"),
         (47, 42, 49, 77, 49), (110, 161, 207, 260, 341), 21),
        ("nocturne", "en", ("Home", "Movies", "TV shows", "My list", "Search"),
         (46, 51, 63, 48, 50), (110, 160, 215, 282, 334), 21),
        ("nocturne", "sk", ("Domov", "Filmy", "Seriály", "Môj zoznam", "Hľadať"),
         (53, 42, 49, 78, 52), (110, 167, 213, 266, 348), 21),
    )

    def entries(self, labels, y=22, widths=(1, 1, 1, 1, 1)):
        return tuple(
            (control_id, label, origin, y, width)
            for control_id, label, origin, width in zip(range(2001, 2006), labels, self.ORIGINS, widths)
        )

    def test_all_finite_font10_labels_use_measured_widths_and_minimal_forward_flow(self):
        # Clone navigation-calibration-20261128-001; a 4-unit boundary gap
        # preserves every already-correct Nocturne cs/sk preferred origin.
        for family, locale, labels, native_widths, expected_x, y in self.CASES:
            with self.subTest(family=family, locale=locale):
                widths, positions = action_layout.layout_navigation(
                    family, self.entries(labels, y),
                )
                self.assertEqual(widths, dict(zip(range(2001, 2006), native_widths)))
                self.assertEqual(positions, dict(zip(range(2001, 2006), zip(expected_x, (y,) * 5))))
                for left, right in zip(range(2001, 2005), range(2002, 2006)):
                    self.assertEqual(
                        positions[right][0] - positions[left][0] - widths[left], 4,
                    )

    def test_right_navigation_compacts_to_native_widths_at_right_edge(self):
        entries = (
            (2006, "Chci si stáhnout", 820, 22, 155),
            (2007, "Historie stahování", 979, 22, 165),
            (2008, "Unmeasured settings", 1148, 22, 60),
        )
        metrics = {"nocturne": {"Chci si stáhnout": 100, "Historie stahování": 150}}
        widths, positions = action_layout.layout_navigation(
            "nocturne", entries, metrics=metrics, right_edge=1248,
        )
        self.assertEqual(widths, {2006: 100, 2007: 150, 2008: 60})
        self.assertEqual(positions, {2006: (930, 22), 2007: (1034, 22), 2008: (1188, 22)})
        self.assertEqual(1248, positions[2008][0] + widths[2008])
        self.assertEqual(positions[2008][0], positions[2007][0] + widths[2007] + 4)
        self.assertEqual(positions[2007][0], positions[2006][0] + widths[2006] + 4)

    def test_shipped_right_labels_use_live_native_calibrations(self):
        cases = (
            (("Chci si stáhnout", "Historie stahování", "Nastavení"), (128, 145, 86), (881, 1013, 1162)),
            (("Queue", "Download history", "Download settings"), (64, 142, 132), (902, 970, 1116)),
            (("Chcem si stiahnuť", "História sťahovania", "Nastavenia"), (144, 154, 95), (847, 995, 1153)),
        )
        for family in ("default", "nocturne"):
            for labels, native_widths, expected_x in cases:
                with self.subTest(family=family, labels=labels):
                    entries = tuple(
                        (control_id, label, 0, 22, 999)
                        for control_id, label in zip((2006, 2007, 2008), labels)
                    )
                    widths, positions = action_layout.layout_navigation(family, entries, right_edge=1248)
                    self.assertEqual(dict(zip((2006, 2007, 2008), native_widths)), widths)
                    self.assertEqual(dict(zip((2006, 2007, 2008), zip(expected_x, (22,) * 3))), positions)

    def test_unknown_labels_keep_complete_native_width_and_push_only_later_origins(self):
        labels = ("Unhandled home", "Unhandled movies", "Shows", "Unhandled watchlist", "Search")
        entries = self.entries(labels, widths=(60, 70, 49, 131, 50))
        metrics = {"nocturne": {"Shows": 49, "Search": 50}}
        widths, positions = action_layout.layout_navigation("nocturne", entries, metrics=metrics)
        self.assertEqual(widths, {2001: 60, 2002: 70, 2003: 49, 2004: 131, 2005: 50})
        self.assertEqual(positions, {
            2001: (110, 22), 2002: (174, 22), 2003: (248, 22),
            2004: (301, 22), 2005: (436, 22),
        })
        self.assertEqual(positions[2001][0], 110)  # Never grow left into YAWSP.


if __name__ == "__main__":
    unittest.main()
