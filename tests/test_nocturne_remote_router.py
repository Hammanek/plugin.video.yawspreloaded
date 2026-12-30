import unittest
from unittest import mock

from yawsp_app.netflix_data import Rail
from yawsp_app.nocturne_grid import build_grid_document
from yawsp_app.nocturne_remote_router import (
    ActionRouteTargets, GridRouteTargets, NavigationRouteTargets,
    PresentationRouteState, RouteCommand, RemoteRouter, navigation_for_screen,
)


class FakeClock:
    def __init__(self, value=0.0):
        self.value = value

    def __call__(self):
        return self.value

    def advance(self, delta):
        self.value += delta


class RemoteRouterTests(unittest.TestCase):
    def test_local_screens_and_details_keep_local_navigation_active(self):
        for origin in ("local_library", "local_seasons", "local_episodes"):
            with self.subTest(origin=origin):
                self.assertEqual(2009, navigation_for_screen(origin, origin, None))
                self.assertEqual(2009, navigation_for_screen("detail", origin, None))

    def test_click_select_echo_is_consumed_once_and_cannot_cross_epoch(self):
        clock = FakeClock()
        router = RemoteRouter(clock)
        router.note_click(2006, "detail", 8)

        clock.advance(0.01)
        self.assertTrue(router.should_suppress_select("detail", 8))
        self.assertFalse(router.should_suppress_select("detail", 8))

        router.note_click(2006, "detail", 8)
        self.assertFalse(router.should_suppress_select("queue", 9))
        self.assertFalse(router.should_suppress_select("detail", 8))

    def test_action_only_select_activates_current_file_once(self):
        router = RemoteRouter(FakeClock())

        command = router.route_action(7, 5800, "files", 3)

        self.assertEqual(command, RouteCommand("ACTIVATE", 5800))

    def test_every_independent_scroll_cancels_pending_echo(self):
        for action_id in (5, 6, 104, 105):
            with self.subTest(action_id=action_id):
                router = RemoteRouter(FakeClock())
                router.note_click(5600, "movies", 2)

                command = router.route_action(action_id, 5600, "movies", 2)

                self.assertEqual(command, RouteCommand("SCROLL", action_id))
                self.assertEqual(
                    router.route_action(7, 5601, "movies", 2),
                    RouteCommand("ACTIVATE", 5601),
                )

    def test_missing_echo_never_suppresses_select_after_250ms(self):
        clock = FakeClock()
        router = RemoteRouter(clock)
        router.note_click(5001, "files", 4)

        clock.advance(0.250)

        self.assertEqual(
            router.route_action(7, 5800, "files", 4),
            RouteCommand("ACTIVATE", 5800),
        )

    def test_missing_echo_before_250ms_is_natively_ambiguous_but_bounded(self):
        clock = FakeClock(0.0)
        router = RemoteRouter(clock)
        router.note_click(5001, "movies", 4)

        clock.advance(0.249)
        self.assertEqual(
            router.route_action(7, 5800, "movies", 4),
            RouteCommand("NOP"),
        )
        clock.advance(0.001)
        self.assertEqual(
            router.route_action(7, 5800, "files", 5),
            RouteCommand("ACTIVATE", 5800),
        )

    def test_independent_actions_and_new_click_cancel_pending_echo(self):
        for action_id in (1, 2, 3, 4, 9, 10, 92, 100, 106, 9999):
            with self.subTest(action_id=action_id):
                router = RemoteRouter(FakeClock())
                router.note_click(5600, "movies", 2)
                router.route_action(action_id, 5600, "movies", 2)
                self.assertEqual(
                    router.route_action(7, 5601, "movies", 2),
                    RouteCommand("ACTIVATE", 5601),
                )

        router = RemoteRouter(FakeClock())
        router.note_click(5600, "movies", 2)
        router.note_click(5601, "movies", 2)
        self.assertEqual(router.route_action(7, 5601, "movies", 2), RouteCommand("NOP"))
        self.assertEqual(
            router.route_action(7, 5601, "movies", 2),
            RouteCommand("ACTIVATE", 5601),
        )

    def test_more_right_reconciles_to_the_visible_grid_selection(self):
        router = RemoteRouter(FakeClock())
        rails = (Rail("popular_movies", "Movies", (None, None), status="content"),)
        state = PresentationRouteState(
            screen="movies",
            epoch=1,
            focus_id=5301,
            selected_target=(0, 1),
            navigation_targets=NavigationRouteTargets((2001, 2002), 2002),
            action_targets=ActionRouteTargets((), ()),
            grid_targets=GridRouteTargets(
                slots={5600: (0, 0), 5601: (0, 1)},
                document=build_grid_document(rails, 385),
                fully_visible=frozenset((5600, 5601)),
                positions={0: 1},
                visited=frozenset((0,)),
            ),
            more_targets={5301: 0},
            status_roles={0: "content"},
        )

        command = router.route_direction(2, state)

        self.assertEqual(command, RouteCommand("FOCUS", 5601))

    def test_notification_focus_never_replaces_the_stable_focus_lease(self):
        router = RemoteRouter(FakeClock())
        router.note_focus(5800)
        for invalid_focus in (59999, None, "1005", True, 0, -1):
            router.note_focus(invalid_focus)

        resolved = router.restore_focus_after_notification(59999, lambda control_id: control_id)

        self.assertEqual(resolved, 5800)
        self.assertIsNone(router.restore_focus_after_notification(59999, lambda control_id: None))

    def test_newer_user_focus_bypasses_notification_restoration(self):
        router = RemoteRouter(FakeClock())
        router.note_focus(5800)
        resolve = mock.Mock(return_value=5800)

        self.assertEqual(router.restore_focus_after_notification(1005, resolve), 1005)
        resolve.assert_not_called()
        router.note_focus(59999)
        self.assertEqual(router.restore_focus_after_notification(59999, lambda control_id: control_id), 5800)


if __name__ == "__main__":
    unittest.main()
