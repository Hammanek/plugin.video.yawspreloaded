import dataclasses
import threading
import unittest
from dataclasses import FrozenInstanceError
from types import MappingProxyType
from unittest import mock

from tests.test_netflix_window import media_card
from yawsp_app.netflix_controller import NetflixController
from yawsp_app.netflix_data import Rail
from yawsp_app.nocturne_session import ViewState, capture_snapshot, restore_controller_model


class FakePresentation:
    def __init__(self, controller=None):
        self.controller = controller or NetflixController()
        self.screen = self.controller.screen
        self.detail_card = None
        self.detail_origin = None
        self._detail_source_key = None
        self._season_show_card = None
        self._rail_positions = {}
        self._visible_start = 0
        self._grid_offset = 0
        self.search_query = ""
        self.search_offset = 0
        self.search_category = None
        self.search_sort = None
        self.previous_offset = None
        self.next_offset = None
        self._presentation_history = []
        self.focus_id = None

        # Runtime-owned objects may coexist on the adapter but are never presentation values.
        self.providers = object()
        self.runtime = object()
        self.getControl = mock.Mock(side_effect=AssertionError("snapshot touched Kodi controls"))
        self.monitor = object()
        self.thread = object()
        self.logger = object()
        self.session = object()

    def getFocusId(self):
        return self.focus_id


class SessionSnapshotTests(unittest.TestCase):
    def detailed_presentation(self):
        first = media_card(1, "First")
        selected = media_card(2, "Selected", "tvshow")
        controller = NetflixController()
        controller.rails = (
            Rail("watchlist_movies", "Movies", (first,), status="cache"),
            Rail("popular_shows", "Shows", (selected, media_card(3, "Nearest", "tvshow"))),
        )
        origin_rails = controller.rails
        controller.screen = "detail"
        controller.section_index = 1
        controller.card_index = 0
        controller._history.append(("shows", origin_rails, 1, 0))
        window = FakePresentation(controller)
        window.screen = "detail"
        window.detail_card = selected
        window.detail_origin = "shows"
        window._detail_source_key = "popular_shows"
        window._season_show_card = selected
        window._rail_positions = {"watchlist_movies": 0, "popular_shows": 1}
        window._visible_start = 1
        window._grid_offset = 396
        window.search_query = "Duna"
        window.search_offset = 500
        window.search_category = "video"
        window.search_sort = "recent"
        window.previous_offset = 0
        window.next_offset = 1000
        window.focus_id = 1009
        window._presentation_history = [{
            "focus_id": 5606,
            "detail_card": selected,
            "detail_origin": "shows",
            "detail_source_key": "popular_shows",
            "season_show_card": selected,
            "rail_positions": {"popular_shows": 0},
            "visible_start": 1,
            "grid_offset": 132,
            "search_query": "",
            "search_offset": 0,
            "search_category": None,
            "search_sort": None,
            "previous_offset": None,
            "next_offset": None,
        }]
        return window

    def test_detail_history_scroll_search_round_trip_excludes_runtime_ownership(self):
        window = self.detailed_presentation()

        snapshot = capture_snapshot(window)

        current = snapshot.current
        self.assertIsInstance(current, ViewState)
        self.assertEqual(current.screen, "detail")
        self.assertIs(current.detail_card, window.detail_card)
        self.assertIs(current.season_show_card, window._season_show_card)
        self.assertEqual((current.section_index, current.card_index), (1, 0))
        self.assertEqual(current.rails[1].cards[1].title, "Nearest")
        self.assertEqual(current.focus_id, 1009)
        self.assertEqual(current.visible_start, 1)
        self.assertEqual(current.grid_offset, 396)
        self.assertEqual(current.rail_positions["popular_shows"], 1)
        self.assertIsInstance(current.rail_positions, MappingProxyType)
        self.assertEqual(
            (current.search_query, current.search_offset, current.search_category, current.search_sort),
            ("Duna", 500, "video", "recent"),
        )
        self.assertEqual((current.previous_offset, current.next_offset), (0, 1000))
        self.assertEqual(len(snapshot.controller_history), 1)
        self.assertEqual(snapshot.controller_history[0].screen, "shows")
        self.assertEqual(len(snapshot.presentation_history), 1)
        self.assertEqual(snapshot.presentation_history[0].focus_id, 5606)
        self.assertEqual(snapshot.presentation_history[0].grid_offset, 132)
        self.assertEqual(snapshot.presentation_history[0].detail_card, window.detail_card)
        self.assertEqual(snapshot.presentation_history[0].rails, window.controller.rails)
        self.assertEqual(snapshot.presentation_history[0].section_index, 1)

        window._rail_positions["watchlist_movies"] = 99
        window._presentation_history[0]["rail_positions"]["popular_shows"] = 99
        self.assertEqual(current.rail_positions["watchlist_movies"], 0)
        self.assertEqual(snapshot.presentation_history[0].rail_positions["popular_shows"], 0)
        with self.assertRaises(FrozenInstanceError):
            current.grid_offset = 0
        with self.assertRaises(TypeError):
            current.rail_positions["popular_shows"] = 99
        window.getControl.assert_not_called()

        forbidden = tuple(
            getattr(window, name) for name in (
                "providers", "runtime", "getControl", "monitor", "thread", "logger", "session",
            )
        )

        def assert_no_owned(value):
            self.assertNotIn(value, forbidden)
            for field in dataclasses.fields(value):
                nested = getattr(value, field.name)
                if dataclasses.is_dataclass(nested):
                    assert_no_owned(nested)
                elif field.name == "rail_positions" and isinstance(nested, MappingProxyType):
                    self.assertTrue(all(type(item) is int for item in nested.values()))

        assert_no_owned(snapshot)

    def test_empty_optional_values_are_retained_and_bad_adapter_values_are_rejected(self):
        empty = FakePresentation()
        snapshot = capture_snapshot(empty)
        self.assertEqual(snapshot.current.screen, "home")
        self.assertEqual(snapshot.current.rails, ())
        self.assertIsNone(snapshot.current.focus_id)
        self.assertIsNone(snapshot.current.detail_card)
        self.assertIsNone(snapshot.current.next_offset)
        self.assertEqual(snapshot.current.grid_offset, 0)
        self.assertEqual(snapshot.current.rail_positions, {})
        self.assertEqual(snapshot.controller_history, ())
        self.assertEqual(snapshot.presentation_history, ())

        for field, value in (("search_offset", mock.Mock()), ("detail_card", object()), ("_rail_positions", {"bad": mock.Mock()})):
            with self.subTest(field=field):
                invalid = FakePresentation()
                setattr(invalid, field, value)
                with self.assertRaises(TypeError):
                    capture_snapshot(invalid)

    def test_restore_controller_model_preserves_exact_indices_rails_and_history(self):
        source = self.detailed_presentation()
        snapshot = capture_snapshot(source)
        controller = NetflixController(provider=object())
        controller._history.append(("files", (), 99, 99))

        restore_controller_model(snapshot, controller)

        self.assertEqual(controller.screen, "detail")
        self.assertEqual(controller.rails, snapshot.current.rails)
        self.assertIs(controller.hero, source.detail_card)
        self.assertEqual((controller.section_index, controller.card_index), (1, 0))
        self.assertEqual(controller._history, [("shows", source.controller.rails, 1, 0)])
        self.assertIs(controller.rails[1].cards[1], source.controller.rails[1].cards[1])

    def test_snapshot_never_retains_monitor_or_thread(self):
        forbidden = {threading.current_thread(), mock.Mock()}
        window = FakePresentation()
        snapshot = capture_snapshot(window)
        for forbidden_value in forbidden:
            self.assertNotIn(forbidden_value, (snapshot.current, snapshot.current.rails))


if __name__ == "__main__":
    unittest.main()
