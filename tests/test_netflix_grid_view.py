from dataclasses import replace
import unittest

from tests.test_nocturne_grid import card
from tests.test_netflix_window import Control
from yawsp_app.netflix_data import Rail
from yawsp_app.netflix_grid_view import NativeGridRenderer, monogram_for_card
from yawsp_app.nocturne_grid import build_grid_document


class NativeGridRendererTests(unittest.TestCase):
    def setUp(self):
        self.controls = {}

        def get_control(control_id):
            return self.controls.setdefault(control_id, Control(control_id))

        self.renderer = NativeGridRenderer(
            get_control,
            "default",
            status_label=lambda rail: rail.error or "Loading",
            show_more=lambda key: key.startswith("watchlist_"),
        )

    def test_monogram_uses_title_initials_or_episode_identity(self):
        self.assertEqual("K7", monogram_for_card(replace(card(0), title="Křik 7")))
        self.assertEqual("YE", monogram_for_card(replace(card(0), title="Yellowjackets")))
        self.assertEqual("S03E05", monogram_for_card(replace(
            card(0), media="episode", title="Udělala to Tai?", season=3, episode=5,
        )))

    def test_artless_monogram_is_cleared_for_artwork_and_empty_slots(self):
        missing = replace(card(0), title="Křik 7", art={})
        rails = (Rail("movies", "Movies", (missing,)),)
        self.renderer.render(build_grid_document(rails, 391), rails, 0, (0, 0), 5600)
        self.assertTrue(self.controls[5900].visible)
        self.assertEqual("K7", self.controls[5900].label)
        self.assertEqual("Křik 7", self.controls[5600].label)

        artwork = replace(missing, art={"thumb": "https://image.invalid/movie.jpg"})
        rails = (Rail("movies", "Movies", (artwork,)),)
        self.renderer.render(build_grid_document(rails, 391), rails, 0, (0, 0), 5600)
        self.assertFalse(self.controls[5900].visible)
        self.assertEqual("", self.controls[5900].label)

        rails = (Rail("movies", "Movies"),)
        self.renderer.render(build_grid_document(rails, 391), rails, 0, (0, 0), 5600)
        self.assertFalse(self.controls[5900].visible)
        self.assertEqual("", self.controls[5900].label)

    def test_renderer_rebinds_visible_card_identity_and_focus(self):
        rails = (Rail("movies", "Movies", tuple(card(index) for index in range(8))),)
        document = build_grid_document(rails, hero_bottom=391)

        self.renderer.render(document, rails, 0, (0, 2), 5602)

        self.assertEqual(self.renderer.slot_target(5602), (0, 2))
        self.assertEqual(self.controls[5502].position, (441, 423))
        self.assertTrue(self.controls[5502].image.endswith("/poster-empty.png"))
        self.assertEqual(self.controls[5602].position, (441, 423))
        self.assertEqual(self.controls[5602].label, "Movie 2")
        self.assertEqual(self.controls[5660].label, "Movies")
        self.assertEqual(self.controls[5401].position, (443, 423))
        self.assertEqual(self.controls[5402].position, (443, 541))
        self.assertEqual(self.controls[5403].position, (441, 423))
        self.assertEqual(self.controls[5404].position, (633, 423))
        for identifier in range(5401, 5405):
            self.assertTrue(self.controls[identifier].visible)

    def test_renderer_hides_card_focus_frame_when_focus_is_on_nav_or_cta(self):
        rails = (Rail("movies", "Movies", tuple(card(index) for index in range(8))),)
        document = build_grid_document(rails, hero_bottom=391)

        for non_card_focus in (2001, 1005, 1009):
            with self.subTest(focus_id=non_card_focus):
                self.renderer.render(document, rails, 0, (0, 2), non_card_focus)
                for identifier in range(5401, 5405):
                    self.assertFalse(self.controls[identifier].visible)

        self.renderer.render(document, rails, 0, (0, 2), 5602)
        for identifier in range(5401, 5405):
            self.assertTrue(self.controls[identifier].visible)

    def test_renderer_hides_file_focus_frame_when_focus_is_on_nav_or_cta(self):
        file = replace(
            card(1), media="file", title="File (1.00GB)",
            original_title="File", size_label="1.00GB",
        )
        rails = (Rail("files", "Files", (file,)),)
        document = build_grid_document(rails, hero_bottom=391, file_rows=True)

        for non_card_focus in (2001, 1005, 1009):
            with self.subTest(focus_id=non_card_focus):
                self.renderer.render(document, rails, 0, (0, 0), non_card_focus)
                for identifier in range(5401, 5405):
                    self.assertFalse(self.controls[identifier].visible)

        self.renderer.render(document, rails, 0, (0, 0), 5800)
        for identifier in range(5401, 5405):
            self.assertTrue(self.controls[identifier].visible)

    def test_sparse_grid_hides_and_clears_every_unused_slot(self):
        rails = (Rail("movies", "Movies", tuple(card(index) for index in range(8))),)
        self.renderer.render(build_grid_document(rails, 391), rails, 0, (0, 0), 5600)
        self.assertEqual(len(self.renderer.visible_card_slots()), 8)

        rails = (Rail("movies", "Movies", (card(0),)),)
        self.renderer.render(build_grid_document(rails, 391), rails, 0, (0, 0), 5600)

        self.assertEqual(len(self.renderer.visible_card_slots()), 1)
        for slot in range(1, 36):
            self.assertFalse(self.controls[5500 + slot].visible)
            self.assertEqual(self.controls[5500 + slot].image, "")
            self.assertFalse(self.controls[5550 + slot].visible)
            self.assertFalse(self.controls[5600 + slot].visible)
            self.assertEqual(self.controls[5600 + slot].label, "")
            self.assertIsNone(self.renderer.slot_target(5600 + slot))

    def test_status_and_more_slots_bind_to_categories(self):
        rails = (
            Rail("watchlist_movies", "Movies", tuple(card(index) for index in range(8))),
            Rail("broken", "Unavailable shows", status="error", error="Try again"),
        )
        document = build_grid_document(rails, 391)

        self.renderer.render(document, rails, 160, (1, 0), 5650)

        self.assertEqual(self.renderer.slot_target(5650), (1, 0))
        self.assertEqual(self.controls[5650].label, "Try again")
        self.assertEqual(self.controls[5650].position, (32, 564))
        self.assertEqual(self.controls[5661].label, "Unavailable shows")
        self.assertEqual(self.controls[5301].position, (1120, 236))
        self.assertEqual(self.renderer.more_target(5301), 0)
        self.assertTrue(self.controls[5301].visible)

    def test_file_rows_use_full_name_and_right_aligned_size(self):
        filename = "Příliš žluťoučký kůň 😀 … " * 18 + "1080p.CZ.mkv"
        file = replace(
            card(1), media="file", title=filename + " (1.00GB)",
            original_title=filename, size_label="1.00GB",
        )
        rails = (Rail("files", "Files", (file,)),)

        self.renderer.render(
            build_grid_document(rails, 391, file_rows=True), rails, 0, (0, 0), 5800,
        )

        button = self.controls[5800]
        self.assertEqual(button.label, filename)
        self.assertFalse(hasattr(button, "setLabel2"), "Kodi 21.2 ControlButton has no setLabel2")
        size = self.controls[5850]
        self.assertEqual(size.label, "1.00GB")
        self.assertEqual(size.position, (1092, 423))
        self.assertEqual(size.getHeight(), 56)
        self.assertEqual(button.position, (32, 423))
        self.assertEqual((button.getWidth(), button.getHeight()), (1216, 56))
        self.assertEqual(self.renderer.slot_target(5800), (0, 0))
        self.assertEqual(self.renderer.slot_height(5800), 56)
        self.assertFalse(self.controls[5500].visible)
        self.assertFalse(self.controls[5550].visible)
        self.assertFalse(self.controls[5600].visible)

    def test_file_row_pool_is_bounded_and_identity_follows_current_block(self):
        rails = (Rail("files", "Files", tuple(
            replace(
                card(index), media="file", title="File {0}".format(index),
                original_title="File {0}".format(index), size_label="1B",
            ) for index in range(40)
        )),)
        document = build_grid_document(rails, 391, file_rows=True)
        self.renderer.render(document, rails, 0, (0, 0), 5800)
        self.assertEqual(self.renderer.slot_target(5800), (0, 0))

        self.renderer.render(document, rails, 1137, (0, 20), 5800)

        visible = [identifier for identifier in range(5800, 5812) if self.controls[identifier].visible]
        self.assertEqual(len(visible), 10)
        self.assertEqual(len({self.renderer.slot_target(identifier) for identifier in visible}), len(visible))
        self.assertEqual(self.renderer.slot_target(5800), (0, 11))
        for identifier in visible:
            section, index = self.renderer.slot_target(identifier)
            self.assertEqual(section, 0)
            self.assertGreaterEqual(index, 11)
            self.assertLessEqual(index, 20)
            slot = identifier - 5800
            self.assertEqual(self.controls[identifier].label, "File {0}".format(index))
            self.assertEqual(self.controls[5850 + slot].label, "1B")
            self.assertTrue(self.controls[5850 + slot].visible)
        for identifier in range(5800 + len(visible), 5812):
            self.assertIsNone(self.renderer.slot_target(identifier))

    def test_scrollbar_stays_inside_family_viewports(self):
        for family, bottom in (("default", 702), ("nocturne", 700)):
            with self.subTest(family=family):
                renderer = NativeGridRenderer(lambda control_id: self.controls.setdefault(control_id, Control(control_id)), family)
                renderer.set_scroll(999, 155)
                track = self.controls[5701]
                thumb = self.controls[5702]
                surface = self.controls[5703]
                self.assertEqual(track.position[1], 60)
                self.assertEqual(thumb.position[1] + thumb.height, bottom)
                self.assertEqual(surface.position[1] + surface.height, bottom)
                renderer.set_scroll(0, 155)
                self.assertEqual(thumb.position[1], 60)
                self.assertTrue(thumb.visible)
                renderer.set_scroll(0, 0)
                for identifier in (5701, 5702, 5703):
                    self.assertFalse(self.controls[identifier].visible)


if __name__ == "__main__":
    unittest.main()
