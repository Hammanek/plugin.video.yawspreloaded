import unittest

from yawsp_app.netflix_data import Card, Rail
from yawsp_app.netflix_grid_view import NativeGridRenderer
from yawsp_app.nocturne_grid import build_grid_document


class RecordingControl:
    def __init__(self):
        self.calls = []
        self.values = {}
        self.fail_next = None

    def __getattr__(self, name):
        if not name.startswith("set"):
            raise AttributeError(name)

        def setter(*args):
            if self.fail_next == name:
                self.fail_next = None
                raise RuntimeError("native setter failed")
            self.calls.append((name, args))
            self.values[name] = args

        return setter


def card(ident, title):
    return Card(
        media="file", media_id=ident, title=title, original_title=title,
        year=0, genres=(), rating=0.0, plot="", art={"poster": ident + ".png"},
        action="owned", original_action="owned",
    )


def show_all_card(category="movies"):
    return Card(
        media="show_all", media_id=category, title="zobrazit vše ›",
        original_title="zobrazit vše ›", year=0, genres=(), rating=0.0,
        plot="", art={}, action="",
    )


class NativeGridRendererTests(unittest.TestCase):
    def setUp(self):
        self.controls = {}
        self.renderer = NativeGridRenderer(self.get_control, "nocturne")

    def get_control(self, ident):
        return self.controls.setdefault(ident, RecordingControl())

    def rail(self, count=1):
        return Rail("files", "Files", tuple(card(str(index), "File " + str(index)) for index in range(count)), status="content")

    def render(self, rail=None, offset=0, selected=(0, 0), focus_id=5800):
        rail = self.rail() if rail is None else rail
        document = build_grid_document((rail,), 385, file_rows=True)
        self.renderer.render(document, (rail,), offset, selected, focus_id)
        return document

    def test_watchlist_show_all_is_the_final_native_card_of_the_fourth_row(self):
        self.renderer.show_more = lambda key: key == "watchlist_movies"
        cards = tuple(card(str(index), "Movie " + str(index)) for index in range(23)) + (show_all_card(),)
        rail = Rail("watchlist_movies", "Movies", cards, status="cache")
        document = build_grid_document((rail,), 385)
        rows = document.section_rows[0]

        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[-1].card_indices, tuple(range(18, 24)))
        self.assertEqual((rows[-1].top, rows[-1].height), (813, 120))

        self.renderer.render(document, (rail,), 253, (0, 23), 5623)

        self.assertEqual(self.renderer.slot_target(5623), (0, 23))
        self.assertEqual(self.controls[5623].values["setPosition"], (1054, 560))
        self.assertEqual(self.controls[5623].values["setHeight"], (120,))
        self.assertEqual(self.controls[5623].values["setLabel"], ("zobrazit vše ›",))
        self.assertTrue(self.controls[5623].values["setVisible"][0])
        self.assertEqual(self.controls[5523].values["setPosition"], (1054, 560))
        self.assertFalse(self.controls[5301].values["setVisible"][0])
        self.assertIsNone(self.renderer.more_target(5301))
        self.assertEqual(self.controls[5401].values["setPosition"], (1056, 560))

    def test_show_all_immediately_follows_media_on_a_short_preview(self):
        self.renderer.show_more = lambda key: key == "watchlist_shows"
        rail = Rail(
            "watchlist_shows", "Shows",
            (card("1", "One"), card("2", "Two"), show_all_card("shows")),
            status="cache",
        )
        document = build_grid_document((rail,), 385)

        self.assertEqual(len(document.section_rows[0]), 1)
        self.renderer.render(document, (rail,), 0, (0, 2), 5602)

        self.assertEqual(self.renderer.slot_target(5602), (0, 2))
        self.assertEqual(self.controls[5602].values["setPosition"], (441, 417))
        self.assertEqual(self.controls[5602].values["setLabel"], ("zobrazit vše ›",))
        self.assertFalse(self.controls[5301].values["setVisible"][0])

    def test_unchanged_render_does_not_repeat_native_setters(self):
        self.render()
        first_calls = sum(len(control.calls) for control in self.controls.values())
        self.assertGreater(first_calls, 0)
        for control in self.controls.values():
            control.calls[:] = []

        self.render()

        self.assertEqual(sum(len(control.calls) for control in self.controls.values()), 0)
        self.assertEqual(self.renderer.slot_target(5800), (0, 0))
        self.assertEqual(self.controls[5800].values["setLabel"], ("File 0",))
        self.assertTrue(self.controls[5800].values["setVisible"])

    def test_changed_content_and_hidden_slots_commit_exact_final_state(self):
        self.render()
        for control in self.controls.values():
            control.calls[:] = []
        changed = Rail("files", "Renamed", (card("new", "Replacement"),), status="content")
        document = build_grid_document((changed,), 385, file_rows=True)
        self.renderer.render(document, (changed,), 0, (0, 0), 5800)
        self.assertEqual(self.controls[5800].values["setLabel"], ("Replacement",))
        self.assertEqual(self.controls[5850].values["setVisible"], (True,))

        empty = Rail("files", "Empty", (), status="error", error="Offline")
        document = build_grid_document((empty,), 385, file_rows=True)
        self.renderer.render(document, (empty,), 0, (0, 0), 5650)
        self.assertEqual(self.controls[5800].values["setVisible"], (False,))
        self.assertEqual(self.controls[5850].values["setVisible"], (False,))
        self.assertEqual(self.controls[5650].values["setLabel"], ("Offline",))

    def test_failed_setter_is_not_cached_and_is_retried(self):
        self.render()
        control = self.controls[5800]
        control.calls[:] = []
        control.fail_next = "setLabel"
        replacement = Rail("files", "Files", (card("0", "New title"),), status="content")
        document = build_grid_document((replacement,), 385, file_rows=True)
        with self.assertRaisesRegex(RuntimeError, "native setter failed"):
            self.renderer.render(document, (replacement,), 0, (0, 0), 5800)

        control.calls[:] = []
        self.renderer.render(document, (replacement,), 0, (0, 0), 5800)
        self.assertIn(("setLabel", ("New title",)), control.calls)
        self.assertEqual(control.values["setLabel"], ("New title",))


if __name__ == "__main__":
    unittest.main()
