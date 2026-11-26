import unittest

from yawsp_app.netflix_controller import NetflixController
from yawsp_app.netflix_data import Card, Rail


def card(index, action=None):
    return Card(
        media="movie", media_id=index, title="Film {0}".format(index),
        original_title="Origin {0}".format(index), year=2024,
        genres=("Drama",), rating=7.0, plot="Plot {0}".format(index),
        art={"poster": "poster-{0}".format(index)},
        action=action or "plugin://search/{0}".format(index),
    )


def rail(key="popular", count=2, status="content", error=""):
    return Rail(key=key, title=key.title(), cards=tuple(card(i + 1) for i in range(count)), status=status, error=error)


class UnusableProvider:
    def __getattr__(self, name):
        raise AssertionError("focus/render must not call provider method " + name)


class NetflixControllerTests(unittest.TestCase):
    def setUp(self):
        self.controller = NetflixController(provider=UnusableProvider())

    def test_focus_changes_hero_and_clamps_after_watched_deletion(self):
        controller = self.controller
        controller.replace_rail(rail(count=3))
        controller.focus(0, 1)
        self.assertEqual(controller.hero.title, "Film 2")

        controller.focus(0, 2)
        controller.replace_rail(rail(count=1))
        self.assertEqual(controller.hero.title, "Film 1")
        self.assertEqual((controller.section_index, controller.card_index), (0, 0))

        controller.replace_rail(rail(count=0, status="empty"))
        self.assertIsNone(controller.hero)
        self.assertEqual(controller.card_index, 0)

    def test_focus_rejects_out_of_bounds_without_provider_or_navigation(self):
        controller = self.controller
        controller.replace_rail(rail())
        for section, position in ((-1, 0), (0, -1), (1, 0), (0, 99)):
            with self.subTest(section=section, position=position):
                with self.assertRaises(IndexError):
                    controller.focus(section, position)
        self.assertEqual(controller.activate(), "plugin://search/1")

    def test_back_walks_detail_and_home_hierarchy_then_requests_close(self):
        controller = self.controller
        controller.show_home()
        controller.push_screen("details", (rail("details"),))
        controller.push_screen("episode", (rail("episode"),))

        self.assertEqual(controller.back(), "details")
        self.assertEqual(controller.screen, "details")
        self.assertEqual(controller.back(), "home")
        self.assertEqual(controller.screen, "home")
        self.assertEqual(controller.back(), "close")

    def test_activate_is_exactly_once_until_handoff_finishes(self):
        controller = self.controller
        controller.replace_rail(rail())
        self.assertEqual(controller.activate(), "plugin://search/1")
        self.assertIsNone(controller.activate())
        self.assertTrue(controller.handoff_pending)
        self.assertIsNone(controller.back())

        self.assertEqual(controller.finish_handoff(), "plugin://search/1")
        self.assertFalse(controller.handoff_pending)
        self.assertEqual(controller.activate(), "plugin://search/1")

    def test_retry_marks_only_selected_error_rail_loading_and_returns_typed_key(self):
        controller = self.controller
        controller.replace_rail(rail("popular", count=0, status="error", error="offline"))
        controller.replace_rail(rail("watchlist", count=1))
        self.assertEqual(controller.activate(), "plugin://search/1")

        self.assertEqual(controller.retry_rail("popular"), ("retry", "popular"))
        popular = next(value for value in controller.rails if value.key == "popular")
        self.assertIsNotNone(controller.hero)  # focus remains on usable watchlist
        self.assertEqual(popular.status, "loading")
        self.assertEqual(popular.error, "")

    def test_empty_and_error_rails_never_construct_fake_destinations(self):
        controller = self.controller
        controller.replace_rail(rail("empty", count=0, status="empty"))
        self.assertIsNone(controller.activate())
        controller.replace_rail(rail("error", count=0, status="error", error="failed"))
        self.assertIsNone(controller.activate())
        self.assertIsNone(controller.destination)

    def test_show_home_restores_home_without_render_side_effects(self):
        controller = self.controller
        controller.replace_rail(rail())
        controller.push_screen("queue", ())
        self.assertEqual(controller.show_home(), "home")
        self.assertEqual(controller.screen, "home")
        self.assertEqual(controller.back(), "close")


if __name__ == "__main__":
    unittest.main()
