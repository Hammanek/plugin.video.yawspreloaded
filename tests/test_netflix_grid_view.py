import unittest

from tests.test_nocturne_grid import card
from tests.test_netflix_window import Control
from yawsp_app.netflix_data import Rail
from yawsp_app.netflix_grid_view import NativeGridRenderer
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
