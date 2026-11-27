from dataclasses import replace
from unittest import mock

from tests.test_netflix_window import (
    BASE, Addon, ListItem, NativeWindowTests, Providers, WindowXML, media_card,
)
from yawsp_app.netflix_data import Card
from yawsp_app.netflix_window import create_window
from yawsp_app.webshare import WebshareError
from yawsp_app.webshare_operations import SearchResult


def file_card(ident="file-1", title="Film.mkv"):
    return Card(
        media="file", media_id=ident, title=title, original_title=title, year=0,
        genres=(), rating=0.0, plot="", art={"thumb": "http://127.0.0.1/file.jpg"},
        action=BASE + "?action=play&ident=" + ident + "&name=" + title,
        original_action=BASE + "?action=info&ident=" + ident,
    )


class Runtime:
    base_url = BASE

    def __init__(self):
        self.answer = None
        self.ask_calls = []
        self.builtins = []
        self.notifications = []
        self.reentry = None

    def ask(self, default, heading):
        self.ask_calls.append((default, heading))
        return self.answer

    def execute_builtin(self, command):
        self.builtins.append(command)
        if self.reentry is not None:
            callback, self.reentry = self.reentry, None
            callback()

    def notify(self, message):
        self.notifications.append(message)


class WebshareProviders(Providers):
    def __init__(self):
        super().__init__()
        self.runtime = Runtime()
        self.searches = []
        self.queries = ["Old query"]
        self.removed_queries = []
        self.collection_calls = []
        self.mutations = []
        self.following = None
        self.files = (file_card(),)

    def search_menu(self):
        cards = [media_card(0, "New search", "new_query", "")]
        cards.extend(
            replace(media_card(index + 50, value, "query", ""), original_title=value)
            for index, value in enumerate(self.queries)
        )
        cards.append(media_card(60, "Recent", "browse_recent", ""))
        cards.append(media_card(61, "Largest", "browse_largest", ""))
        from yawsp_app.netflix_data import Rail
        return Rail("search", "Search", cards)

    def remember_query(self, query):
        if query not in self.queries:
            self.queries.insert(0, query)

    def remove_query(self, query):
        self.removed_queries.append(query)
        self.queries.remove(query)

    def webshare_search(self, what, offset=0, category=None, sort=None):
        self.searches.append((what, offset, category, sort))
        self.calls.append(("webshare", what, offset, category, sort))
        return SearchResult(self.files, 501 if self.following else len(self.files), 0 if offset else None, self.following)

    def webshare_collection(self, kind):
        self.collection_calls.append(kind)
        from yawsp_app.netflix_data import Rail
        return Rail(kind, kind, self.files, status="content")

    def webshare_mutation(self, operation, ident):
        self.mutations.append((operation, ident))
        return True

    def trailer_action(self, card):
        return BASE + "?action=tmdb_trailer&media=" + card.media + "&id=" + str(card.media_id)


class NetflixWebshareTests(NativeWindowTests):
    def setUp(self):
        self.xbmc = mock.Mock()
        self.xbmcgui = mock.Mock(WindowXML=WindowXML, ListItem=ListItem)
        self.providers = WebshareProviders()
        self.window = create_window(Addon(), providers=self.providers, gui=self.xbmcgui)

    def open_search(self):
        self.window.doModal()
        self.window.onClick(2005)

    def open_file(self):
        self.open_search()
        self.window.onClick(2005)
        self.providers.runtime.answer = "Příliš žluťoučký kůň"
        self.window.onClick(5001)
        self.window.onClick(5001)

    def test_keyboard_cancel_keeps_menu_and_confirm_searches_unicode(self):
        self.open_search()
        self.window.onClick(5001)
        self.assertEqual(self.window.screen, "search")
        self.assertEqual(self.providers.searches, [])
        self.providers.runtime.answer = "Příliš žluťoučký kůň"
        self.window.onClick(5001)
        self.assertEqual(self.providers.searches[0][0], "Příliš žluťoučký kůň")
        self.assertIn("Příliš žluťoučký kůň", self.providers.queries)
        self.assertEqual(self.window.screen, "files")

    def test_recent_and_largest_use_existing_default_category(self):
        self.open_search()
        self.providers.following = 500
        self.window.getControl(5001).selectItem(2)
        self.window.onClick(5001)
        self.assertEqual(self.providers.searches[-1], ("%#NONE#%", 0, None, "recent"))
        self.window.onClick(2005)
        self.window.getControl(5001).selectItem(3)
        self.window.onClick(5001)
        self.assertEqual(self.providers.searches[-1], ("%#NONE#%", 0, None, "largest"))

    def test_visible_empty_preserves_following_page_and_paging(self):
        self.open_search()
        self.providers.files = ()
        self.providers.following = 500
        self.providers.runtime.answer = "nothing"
        self.window.onClick(5001)
        self.assertEqual(self.window.screen, "files")
        self.assertEqual(self.window.getControl(1004).label, "Žádné výsledky")
        self.assertTrue(self.window.next_offset == 500)
        self.window.onClick(1010)
        self.assertEqual(self.providers.searches[-1][1], 500)
        self.assertFalse(self.window.closed_by_kodi)

    def test_file_play_closes_once_while_info_download_and_trailer_stay_open(self):
        self.open_file()
        self.assertEqual(self.window.getControl(1005).label, "Přehrát")
        self.providers.runtime.reentry = lambda: self.window.onAction(mock.Mock(getId=lambda: 7))
        self.window.onClick(1006)
        self.window.onClick(1007)
        self.window = create_window(Addon(), providers=self.providers, gui=self.xbmcgui)
        self.window.doModal()
        self.window.onClick(5001)
        self.window.onClick(1009)
        self.assertEqual(self.providers.runtime.builtins, [
            "RunPlugin(" + BASE + "?action=info&ident=file-1)",
            "RunPlugin(" + BASE + "?action=download&ident=file-1)",
            "RunPlugin(" + BASE + "?action=tmdb_trailer&media=movie&id=1)",
        ])
        self.assertFalse(self.window.closed_by_kodi)
        self.assertNotIn("token", " ".join(self.providers.runtime.builtins).lower())
        self.window.onClick(1005)
        self.window.onClick(1005)
        self.assertEqual(self.window.closed_by_kodi, 1)
        self.assertIn("action=play", self.window.destination)

    def test_queue_history_and_query_mutations_refresh_without_closing(self):
        self.open_file()
        self.window.onClick(1008)
        self.assertIn(("queue", "file-1"), self.providers.mutations)
        self.assertFalse(self.window.closed_by_kodi)
        self.window.onClick(2006)
        self.window.onClick(5001)
        self.window.onClick(1008)
        self.assertIn(("dequeue", "file-1"), self.providers.mutations)
        self.window.onClick(2007)
        self.window.onClick(5001)
        self.window.onClick(1008)
        self.assertIn(("queue", "file-1"), self.providers.mutations)
        self.window.onClick(1009)
        self.assertIn(("remove_history", "file-1"), self.providers.mutations)
        self.open_search()
        self.window.onClick(5001)
        self.assertEqual(self.providers.removed_queries, [])

    def test_existing_query_opens_search_and_can_be_removed(self):
        self.open_search()
        self.window.getControl(5001).selectItem(1)
        self.window.onClick(5001)
        self.assertEqual(self.window.detail_card.title, "Old query")
        self.window.onClick(1006)
        self.assertEqual(self.providers.removed_queries, ["Old query"])
        self.assertFalse(self.window.closed_by_kodi)

    def test_back_restores_results_and_paging_without_stale_detail_context(self):
        self.providers.following = 500
        self.open_file()
        self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(self.window.screen, "files")
        self.assertIsNone(self.window.detail_card)
        self.assertTrue(self.window.getControl(1010).visible)
        self.window.onClick(1010)
        self.assertEqual(self.providers.searches[-1][1], 500)
        self.assertFalse(self.window.closed_by_kodi)

    def test_back_from_utility_restores_home_and_not_old_queue_rows(self):
        self.window.doModal()
        self.window.onClick(2006)
        self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(self.window.screen, "home")
        self.assertEqual(len(self.window.controller.rails), 6)
        self.assertTrue(self.window.controller.rails[0].key.startswith("watchlist_"))

    def test_top_level_queue_dequeues_and_watchlist_has_refresh_without_stale_detail(self):
        self.open_file()
        self.window.onClick(2006)
        self.assertEqual(self.window.getControl(1008).label, "Odebrat z fronty")
        self.window.onClick(1008)
        self.assertIn(("dequeue", "file-1"), self.providers.mutations)
        self.window.onClick(2004)
        self.assertEqual(self.window.getControl(1008).label, "Obnovit")

    def test_directional_action_focus_skips_hidden_buttons(self):
        self.window.doModal()
        self.window.setFocusId(1005)
        self.window.onAction(mock.Mock(getId=lambda: 2))
        self.assertEqual(self.window.getFocusId(), 1009)
        self.window.onAction(mock.Mock(getId=lambda: 1))
        self.assertEqual(self.window.getFocusId(), 1005)

    def test_transport_failure_notifies_and_retains_detail(self):
        self.open_file()
        def fail(operation, ident):
            raise WebshareError("synthetic unavailable")
        self.providers.webshare_mutation = fail
        self.window.onClick(1008)
        self.assertEqual(len(self.providers.runtime.notifications), 1)
        self.assertEqual(self.window.screen, "detail")
        self.assertFalse(self.window.closed)

    def test_watched_uses_nearest_surviving_card_instead_of_first(self):
        self.window.doModal()
        self.window.onClick(2004)
        self.window.getControl(5001).selectItem(1)
        self.window.onClick(5001)
        self.assertEqual(self.window.detail_card.media_id, 2)
        self.providers.watchlist_values = [self.providers.watchlist_values[0]]
        self.window.onClick(1007)
        self.assertEqual(self.window.controller.hero.media_id, 1)
        self.providers.watchlist_values = []
        self.window.onClick(1007)
        self.assertEqual(self.window.controller.hero.media_id, 3)
        self.assertFalse(self.window.closed)

    def test_focus_restores_to_nearest_card_after_mutation(self):
        self.open_file()
        self.window.onClick(1008)
        self.assertEqual(self.window.screen, "files")
        self.assertFalse(self.window.closed)
        self.assertIsNotNone(self.window.controller.hero)
