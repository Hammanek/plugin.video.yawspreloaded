import random
import threading
import unittest
from dataclasses import replace
from unittest import mock

from tests.test_netflix_window import (
    BASE, Addon, KodiOnlyControl, ListItem, NativeWindowTests, OwnerDrainedWindow, Providers, WindowXML,
    create_window, legacy_grid_slots, media_card,
)
from yawsp_app.netflix_data import Card, Rail
from yawsp_app.netflix_providers import NetflixProviders
from yawsp_app.nocturne_remote_router import RemoteRouter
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

    def list_item(self, label, path=""):
        return ListItem(label, path)

    def localized(self, string_id):
        return {
            30104: "Historie upravena", 30105: "Přidáno staré", 30106: "Odebráno staré", 30107: "Chyba Webshare",
            30478: "Přidáno do fronty", 30479: "Odebráno z fronty",
        }.get(string_id, str(string_id))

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
        self.playback_calls = []
        self.following = None
        self.files = (file_card(),)
        self.webshare = mock.Mock()
        self.webshare.queue_file.return_value = True
        self.webshare.dequeue_file.return_value = True
        self.webshare.remove_history.return_value = True
        self._webshare_token = lambda: "synthetic-token"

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
        return True

    def remove_query(self, query):
        self.removed_queries.append(query)
        self.queries.remove(query)
        return True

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
        return NetflixProviders.webshare_mutation(self, operation, ident)

    def webshare_playback(self, ident, name):
        from yawsp_app.runtime import PlaybackResult

        self.playback_calls.append((ident, name))
        item = ListItem(name, "https://cdn.invalid/resolved.mkv")
        item.setProperty("mimetype", "application/octet-stream")
        return PlaybackResult(True, item)

    def resolve_webshare_action(self, operation, ident, name=None):
        if operation == "play":
            from yawsp_app.nocturne_actions import ResolvedPlayback

            playback = self.webshare_playback(ident, name)
            resolved = ResolvedPlayback(name, playback.list_item.path) if playback.succeeded else None
            return ("success" if playback.succeeded else "link_failure"), resolved
        self.mutations.append((operation, ident))
        token = self._webshare_token()
        if not token:
            return "missing_token", None
        method = {
            "queue": self.webshare.queue_file,
            "dequeue": self.webshare.dequeue_file,
            "remove_history": self.webshare.remove_history,
        }[operation]
        return ("success" if method(token, ident) else "rejected"), None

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

    def open_files(self):
        self.open_search()
        self.window.onClick(2005)
        self.providers.runtime.answer = "Příliš žluťoučký kůň"
        self.window.onClick(5001)

    def open_file(self):
        self.open_files()
        self.window._window._open_detail(self.window.controller.hero)

    def test_action_only_native_select_opens_new_search(self):
        self.window.doModal()
        self.window._window._show_utility("search")
        OwnerDrainedWindow.drain(self.window._window)
        self.providers.runtime.answer = "NopeNoMatch"
        self.window.onAction(mock.Mock(getId=lambda: 7))
        self.assertEqual(self.providers.runtime.ask_calls, [("", "Nové hledání")])
        self.assertEqual(self.window.screen, "files")
        self.assertEqual(self.providers.searches[-1], ("NopeNoMatch", 0, None, None))

    def test_primary_actions_of_empty_search_cards_use_existing_commands(self):
        original_menu = self.providers.search_menu
        self.providers.search_menu = lambda: Rail(
            "search", "Search",
            tuple(replace(card, action="", original_action="") if card.media in ("new_query", "browse_recent", "browse_largest") else card for card in original_menu().cards),
        )
        self.open_search()
        for media in ("new_query", "browse_recent", "browse_largest"):
            with self.subTest(media=media):
                index = next(index for index, card in enumerate(self.window.controller.rails[0].cards) if card.media == media)
                self.assertEqual(self.window.controller.rails[0].cards[index].action, "")
                self.window.getControl(5001).selectItem(index)
                self.window.onFocus(5001)
                self.assertFalse(self.window.closed)
                self.window.onClick(1005)
                self.assertFalse(self.window.closed)
                self.assertIsNone(self.window.destination)
                if media == "new_query":
                    self.assertEqual(self.providers.runtime.ask_calls[-1], ("", "Nové hledání"))
                    self.assertEqual(self.window.screen, "search")
                else:
                    self.assertEqual(self.providers.searches[-1], ("%#NONE#%", 0, None, "recent" if media == "browse_recent" else "largest"))
                    self.assertEqual(self.window.screen, "files")
                self.window.onClick(2005)

    def test_fresh_query_failure_does_not_inherit_another_query_offset(self):
        self.window.doModal()
        self.providers.following = 500
        self.window.onClick(5001)
        self.assertEqual(self.window.next_offset, 500)
        self.assertEqual(self.window.search_query, "Alpha")
        self.window.onClick(2001)
        original_search = self.providers.webshare_search
        attempts = []

        def failing_then_recover(what, offset=0, category=None, sort=None):
            attempts.append((what, offset, category, sort))
            if len(attempts) == 1:
                raise WebshareError("offline")
            return original_search(what, offset, category, sort)

        self.providers.webshare_search = failing_then_recover
        self.window.onClick(1006)
        self.assertEqual(self.window.search_query, "Alpha Original")
        self.assertIsNone(self.window.next_offset)
        self.assertIsNone(self.window.previous_offset)
        self.assertFalse(self.window.getControl(1010).visible)
        self.window.onClick(5001)
        self.assertEqual(attempts, [("Alpha Original", 0, None, "largest")] * 2)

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

    def test_recent_and_largest_result_titles_are_localized_without_changing_provider_identity(self):
        for position, sort, title in (
            (2, "recent", "Nejnovější na Webshare"),
            (3, "largest", "Největší na Webshare"),
        ):
            with self.subTest(sort=sort):
                self.setUp()
                addon = Addon()
                get_localized = addon.getLocalizedString
                addon.getLocalizedString = lambda string_id: {
                    30208: "Nejnovější na Webshare",
                    30209: "Největší na Webshare",
                }.get(string_id, get_localized(string_id))
                self.window = create_window(addon, providers=self.providers, gui=self.xbmcgui)
                self.open_search()
                self.window.getControl(5001).selectItem(position)
                self.window.onClick(5001)
                self.assertEqual(self.providers.searches[-1], ("%#NONE#%", 0, None, sort))
                self.assertEqual(self.window.search_query, "%#NONE#%")
                self.assertEqual(self.window.controller.rails[0].title, title)
                self.assertEqual(self.window.getControl(5660).label, title)

    def test_ordinary_largest_query_keeps_query_as_result_title(self):
        self.window.doModal()
        self.window.onClick(5001)
        self.assertEqual(self.providers.searches[-1], ("Alpha", 0, None, "largest"))
        self.assertEqual(self.window.search_query, "Alpha")
        self.assertEqual(self.window.controller.rails[0].title, "Alpha")
        self.assertEqual(self.window.getControl(5660).label, "Alpha")

    def test_webshare_loading_is_replaced_and_error_retry_preserves_the_query(self):
        states = []
        attempts = []
        original_search = self.providers.webshare_search

        def search(what, offset=0, category=None, sort=None):
            attempts.append((what, offset, category, sort))
            states.append((self.window.controller.rails[0].status, self.window.getControl(5001).items[0].label))
            if len(states) == 1:
                raise WebshareError("secret transport details must not be shown")
            return original_search(what, offset, category, sort)

        self.providers.webshare_search = search
        self.providers.category = "videos"
        self.providers.following = 500
        self.open_search()
        self.providers.runtime.answer = "Duna"
        self.providers.search_category = "videos"
        self.window.onClick(5001)
        self.assertEqual(self.window.getControl(1002).label, "Chyba")
        self.assertEqual(self.window.getControl(5001).items[0].label, "Zkusit znovu")
        self.assertNotIn("secret", self.window.getControl(5001).items[0].label)
        self.window.onClick(5001)
        self.assertEqual(states, [("loading", "Načítám…"), ("loading", "Načítám…")])
        self.assertEqual(attempts, [("Duna", 0, None, None)] * 2)
        self.assertEqual(self.window.next_offset, 500)
        self.window._window._open_detail(self.window.controller.hero)
        self.assertEqual(self.window.screen, "detail")
        self.assertEqual(self.window.detail_origin, "files")
        self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(self.window.controller.rails[0].status, "content")

    def test_queue_and_history_errors_offer_retry(self):
        base_collection = self.providers.webshare_collection
        for name in ("queue", "history"):
            with self.subTest(collection=name):
                self.open_search()
                original_collection = base_collection
                outcome = iter((WebshareError("offline"), None))
                attempts = []

                def collection(kind, original=original_collection):
                    attempts.append(kind)
                    error = next(outcome)
                    if error is not None:
                        raise error
                    return original(kind)

                self.providers.webshare_collection = collection
                index = next(index for index, card in enumerate(self.window.controller.rails[0].cards) if card.media == name)
                self.window.getControl(5001).selectItem(index)
                self.window.onClick(5001)
                self.assertEqual(self.window.getControl(1002).label, "Chyba")
                self.assertEqual(self.window.getControl(5001).items[0].label, "Zkusit znovu")
                self.window.onClick(5001)
                self.assertEqual(attempts, [name, name])
                self.window._window._open_detail(self.window.controller.hero)
                self.assertEqual(self.window.screen, "detail")
                self.assertEqual(self.window.detail_origin, name)
                self.assertEqual(self.window.detail_card.media, "file")

    def test_loading_never_leaves_a_failed_public_rail_in_loading_state(self):
        self.providers.load_discovery = lambda source, retry_generation=0: (
            Rail("popular_movies", "Filmy / Populární", status="error", error="Chyba")
            if source == "popular_movies" else Rail(source, source, ())
        )
        self.window.doModal()
        self.providers.load_discovery = lambda source, retry_generation=0: (_ for _ in ()).throw(WebshareError("offline"))
        self.window._synchronize_rail_slots(start=2)
        self.window._render_rail_controls()
        self.window.setFocusId(5001)
        self.window.onClick(5001)
        self.assertEqual(self.window.controller.rails[2].status, "error")
        error_control = next(control_id for control_id, index in legacy_grid_slots(self.window).items() if index == 2)
        self.assertEqual(self.window.getControl(error_control).items[0].label, "Zkusit znovu")

    def test_queue_and_history_empty_states_name_the_actual_collection(self):
        self.providers.files = ()
        self.window.doModal()
        self.window.onClick(2006)
        self.assertEqual(self.window.getControl(1002).label, "Fronta je prázdná")
        self.window.onClick(2007)
        self.assertEqual(self.window.getControl(1002).label, "Historie je prázdná")

    def test_empty_collection_text_never_replaces_loading_or_error(self):
        self.providers.files = ()
        self.window.doModal()
        observations = []
        original_collection = self.providers.webshare_collection

        def collection(kind):
            observations.append(self.window.getControl(5001).items[0].label)
            raise WebshareError("private error details")

        self.providers.webshare_collection = collection
        self.window.onClick(2006)
        self.assertEqual(observations, ["Načítám…"])
        self.assertEqual(self.window.getControl(1002).label, "Chyba")
        self.assertEqual(self.window.getControl(5001).items[0].label, "Zkusit znovu")


    def test_error_rail_shows_localized_headline_and_a_focused_retry(self):
        original_collection = self.providers.webshare_collection
        attempts = []
        failed_once = [False]
        def flaky_collection(kind):
            attempts.append(kind)
            if not failed_once[0]:
                failed_once[0] = True
                raise WebshareError("private failure path")
            return original_collection(kind)
        self.providers.webshare_collection = flaky_collection
        self.window.doModal()
        self.window.onClick(2006)
        self.assertEqual(self.window.getControl(1002).label, "Chyba")
        self.assertEqual(self.window.getControl(5101).label, "Fronta")
        self.assertEqual(self.window.getControl(5001).items[0].label, "Zkusit znovu")
        self.assertTrue(self.window.getControl(5401).visible)
        self.window.onClick(5001)
        self.window._window._open_detail(self.window.controller.hero)
        self.assertEqual(self.window.screen, "detail")
        self.assertEqual(attempts, ["queue", "queue"])

    def test_empty_collections_are_display_only_and_focus_navigation(self):
        self.providers.files = ()
        self.window.doModal()
        for control_id, label in ((2006, "Fronta je prázdná"), (2007, "Historie je prázdná")):
            with self.subTest(control_id=control_id):
                self.window.onClick(control_id)
                self.assertEqual(self.window.getControl(5001).size(), 0)
                self.assertEqual(self.window.getControl(1002).label, label)
                self.assertFalse(self.window.getControl(1005).visible)
                self.assertEqual(self.window.getFocusId(), 2001)
                self.assertFalse(self.window.getControl(5401).visible)

    def test_empty_files_offer_new_search_and_cancel_preserves_query(self):
        self.open_search()
        self.providers.files = ()
        self.providers.runtime.answer = "NopeNoMatch"
        self.window.onClick(5001)
        self.assertEqual(self.window.getControl(1002).label, "Žádné výsledky")
        self.assertEqual(self.window.getControl(5101).label, "NopeNoMatch")
        self.assertEqual(self.window.getControl(5001).items[0].label, "Nové hledání")
        self.assertFalse(self.window.getControl(5401).visible)
        before = list(self.providers.searches)
        self.providers.runtime.answer = None
        self.window.onClick(5001)
        self.assertEqual(self.providers.searches, before)
        self.assertEqual(self.window.search_query, "NopeNoMatch")
        self.assertEqual(self.window.search_offset, 0)
        self.providers.runtime.answer = "AnotherQuery"
        self.window.onClick(5001)
        self.assertEqual(self.providers.searches[-1], ("AnotherQuery", 0, None, None))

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

    def test_original_card_survives_direct_webshare_back(self):
        self.window.doModal()
        self.window.getControl(5001).selectItem(1)
        self.window.onFocus(5001)
        original_card = self.window.controller.hero

        self.window.onClick(5001)
        self.assertEqual(self.window.screen, "files")
        self.window.onAction(mock.Mock(getId=lambda: 92))

        self.assertEqual(self.window.screen, "home")
        self.assertIsNone(self.window.detail_card)
        self.assertEqual(self.window.getControl(1002).label, "Beta")
        self.assertIs(self.window.hero, original_card)
        self.assertEqual(
            self.window._grid_renderer.slot_target(self.window.getFocusId()),
            (self.window.controller.section_index, 1),
        )
        self.assertEqual(self.window.getControl(5001).getSelectedPosition(), 1)

    def test_original_detail_native_rails_survive_entry_and_webshare_back_in_both_layouts(self):
        for layout_filename in ("NetflixHome.xml", "NetflixFontsetHome.xml"):
            with self.subTest(layout=layout_filename):
                self.setUp()
                self.window = create_window(
                    Addon(), providers=self.providers, gui=self.xbmcgui,
                    layout_filename=layout_filename,
                )
                self.window.doModal()
                self.window._synchronize_rail_slots(start=0)
                self.window._render_rail_controls()
                self.window.getControl(5001).selectItem(1)
                self.window.onFocus(5001)
                original_rails = self.window.controller.rails
                expected = tuple(
                    (rail.key, tuple((card.media, card.media_id) for card in rail.cards))
                    for rail in original_rails[:2]
                )
                original_section = self.window.controller.section_index
                original_index = self.window.controller.card_index
                original_positions = dict(self.window._rail_positions)

                def assert_native_origin_rails():
                    self.assertEqual(self.window.controller.rails, original_rails)
                    self.assertTrue(all(
                        current is original
                        for current, original in zip(self.window.controller.rails, original_rails)
                    ))
                    self.assertEqual(len(legacy_grid_slots(self.window)), 2)
                    self.assertEqual(
                        tuple(
                            (self.window.controller.rails[index].key, control_id)
                            for control_id, index in sorted(legacy_grid_slots(self.window).items())
                        ),
                        ((expected[0][0], 5001), (expected[1][0], 5002)),
                    )
                    for control_id, index in sorted(legacy_grid_slots(self.window).items()):
                        control = self.window.getControl(control_id)
                        rail = self.window.controller.rails[index]
                        self.assertTrue(control.visible)
                        self.assertTrue(self.window.getControl(control_id + 100).visible)
                        self.assertEqual(control.size(), len(rail.cards))
                        self.assertEqual(
                            tuple(item.label for item in control.items),
                            tuple(card.title for card in rail.cards),
                        )
                        self.assertEqual(
                            control.getSelectedPosition(),
                            original_positions.get(rail.key, 0),
                        )
                    self.assertEqual(self.window.controller.section_index, original_section)
                    self.assertEqual(self.window.controller.card_index, original_index)

                self.assertEqual(expected, (
                    ("watchlist_movies", (("movie", 1), ("movie", 2))),
                    ("watchlist_shows", (("tvshow", 3),)),
                ))
                original_card = self.window.controller.hero
                self.window.onClick(5001)
                self.assertEqual(self.window.screen, "files")
                self.window.onAction(mock.Mock(getId=lambda: 92))

                self.assertEqual(self.window.screen, "home")
                self.assertIsNone(self.window.detail_card)
                self.assertIs(self.window.controller.hero, original_card)
                self.assertEqual(
                    self.window._grid_renderer.slot_target(self.window.getFocusId()),
                    (original_section, original_index),
                )
                assert_native_origin_rails()

    def test_webshare_primary_uses_search_except_real_file_play(self):
        for media in ("movie", "episode", "query", "file"):
            with self.subTest(media=media):
                self.setUp()
                if media == "movie":
                    self.window.doModal()
                    self.window.onClick(5001)
                elif media == "episode":
                    self.window.doModal()
                    self.window.onClick(2003)
                    self.window.onFocus(5002)
                    self.window.onClick(5002)
                    self.window.onClick(1005)
                    self.window.onClick(5001)
                    self.window.onClick(5001)
                elif media == "query":
                    self.open_search()
                    self.window.getControl(5001).selectItem(1)
                    self.window.onClick(5001)
                else:
                    self.open_file()

                if media in ("movie", "query"):
                    self.assertEqual(self.window.screen, "files")
                    self.assertIsNone(self.window.detail_card)
                    self.assertFalse(self.window.getControl(1013).visible)
                    continue

                self.assertEqual(self.window.detail_card.media, media)
                self.assertFalse(self.window.getControl(1013).visible)
                if media == "file":
                    continue

                self.window.onClick(1005)
                self.assertEqual(self.window.screen, "files")
                self.assertIsNone(self.window.destination)
                self.assertFalse(self.window.closed)
                if media == "movie":
                    self.assertEqual(
                        self.providers.searches[-1], ("Alpha", 0, None, "largest"),
                    )
                    self.assertFalse(self.window.getControl(1013).visible)

    def test_file_play_closes_once_while_info_download_and_trailer_stay_open(self):
        self.open_file()
        self.assertEqual(self.window.getControl(1005).label, "Přehrát")
        self.providers.runtime.reentry = lambda: self.window.onAction(mock.Mock(getId=lambda: 7))
        self.window.onClick(1006)
        self.window.onClick(1007)
        self.window = create_window(Addon(), providers=self.providers, gui=self.xbmcgui)
        self.window.doModal()
        self.window.onClick(1009)
        self.assertEqual([
            command for command in self.providers.runtime.builtins
            if command.startswith("RunPlugin(")
        ], [
            "RunPlugin(" + BASE + "?action=info&ident=file-1)",
            "RunPlugin(" + BASE + "?action=download&ident=file-1)",
            "RunPlugin(" + BASE + "?action=tmdb_trailer&media=movie&id=1)",
        ])
        self.assertFalse(self.window.closed_by_kodi)
        self.assertNotIn("token", " ".join(self.providers.runtime.builtins).lower())
        self.window.onClick(1005)
        self.window.onClick(1005)
        self.assertEqual(self.window.closed_by_kodi, 1)
        self.assertEqual(self.providers.playback_calls, [("file-1", "Film.mkv")])
        self.assertTrue(self.window.destination.succeeded)
        self.assertEqual(self.window.destination.list_item.path, "https://cdn.invalid/resolved.mkv")
        self.assertNotIn("action=play", self.window.destination.list_item.path)

    def test_failed_direct_stream_resolution_keeps_file_list_open_without_playback_destination(self):
        from yawsp_app.runtime import PlaybackResult

        self.open_search()
        self.providers.runtime.answer = "matrix"
        self.window.onClick(5001)
        self.providers.webshare_playback = lambda ident, name: PlaybackResult(False, ListItem(name))
        self.window.onClick(self.window.getFocusId())

        self.assertEqual(self.window.closed_by_kodi, 0)
        self.assertIsNone(self.window.destination)
        self.assertEqual(self.window.screen, "files")
        self.assertIsNone(self.window.detail_card)

    def test_link_failure_notifies_and_preserves_focus_for_retry(self):
        from yawsp_app.runtime import PlaybackResult

        self.open_files()
        real = self.window._window
        file_focus = real.getFocusId()
        attempts = []

        def failed_playback(ident, name):
            attempts.append((ident, name))
            return PlaybackResult(False, ListItem("secret-link-detail"))

        self.providers.webshare_playback = failed_playback

        self.window.onClick(file_focus)

        self.assertEqual(real.getFocusId(), file_focus)
        self.assertEqual(self.providers.runtime.notifications, ["30107"])
        self.assertNotIn("secret-link-detail", " ".join(self.providers.runtime.notifications))
        self.assertIsNone(self.window.destination)
        self.assertEqual(real.closed_by_kodi, 0)

        real.setFocusId(59999)
        self.assertEqual(real.getFocusId(), file_focus)
        self.window.onAction(mock.Mock(getId=lambda: 2))
        self.assertEqual(real.getFocusId(), file_focus)
        self.window.onAction(mock.Mock(getId=lambda: 7))

        self.assertEqual(attempts, [("file-1", "Film.mkv")] * 2)
        self.assertEqual(self.providers.runtime.notifications, ["30107"] * 2)
        self.assertEqual(real.getFocusId(), file_focus)

    def test_file_info_download_and_queue_actions_are_reachable_through_public_cta_routes(self):
        self.open_files()
        self.assertIsNotNone(self.window._grid_renderer.slot_target(self.window.getFocusId()))

        self.window.onAction(mock.Mock(getId=lambda: 3))
        self.assertEqual(self.window.getFocusId(), 1005)
        self.window.onAction(mock.Mock(getId=lambda: 2))
        self.assertEqual(self.window.getFocusId(), 1006)
        self.assertEqual(self.window.getControl(1006).label, "Informace")
        self.window.onAction(mock.Mock(getId=lambda: 7))
        self.assertEqual(self.window.getFocusId(), 1006)

        self.window.onAction(mock.Mock(getId=lambda: 2))
        self.assertEqual(self.window.getFocusId(), 1007)
        self.assertEqual(self.window.getControl(1007).label, "Stáhnout")
        self.window.onClick(1007)

        self.window.onAction(mock.Mock(getId=lambda: 2))
        self.assertEqual(self.window.getFocusId(), 1008)
        self.assertEqual(self.window.getControl(1008).label, "Přidat do fronty")
        self.window.onAction(mock.Mock(getId=lambda: 7))

        self.assertEqual([
            command for command in self.providers.runtime.builtins
            if command.startswith("RunPlugin(")
        ], [
            "RunPlugin(" + BASE + "?action=info&ident=file-1)",
            "RunPlugin(" + BASE + "?action=download&ident=file-1)",
        ])
        self.assertEqual(self.providers.mutations, [("queue", "file-1")])
        self.assertEqual(self.providers.runtime.notifications, ["Přidáno do fronty"])
        self.assertEqual(self.window.getControl(1008).label, "Odebrat z fronty")
        self.assertEqual(self.window.getFocusId(), 1008)
        self.assertFalse(self.window.closed)

    def test_history_remove_action_is_reachable_without_private_open_detail(self):
        self.window.doModal()
        self.window.onClick(2007)
        self.assertIsNone(self.window.detail_card)
        self.assertIsNotNone(self.window._grid_renderer.slot_target(self.window.getFocusId()))

        self.window.onAction(mock.Mock(getId=lambda: 3))
        self.assertEqual(self.window.getFocusId(), 1005)
        for expected in (1006, 1007, 1008, 1009):
            self.window.onAction(mock.Mock(getId=lambda: 2))
            self.assertEqual(self.window.getFocusId(), expected)
        self.assertEqual(self.window.getControl(1009).label, "Odebrat z historie")

        self.window.onAction(mock.Mock(getId=lambda: 7))

        self.assertEqual(self.providers.mutations, [("remove_history", "file-1")])
        self.assertEqual(self.providers.runtime.notifications, ["30104"])
        self.assertEqual(self.window.screen, "history")
        self.assertEqual(self.window.getFocusId(), 1009)
        self.assertFalse(self.window.closed)

    def test_successful_direct_playback_preserves_exact_snapshot_and_back_after_recreate(self):
        self.open_files()
        expected = self.window.capture_presentation_snapshot()
        self.assertEqual(expected.current.screen, "files")
        self.assertIsNotNone(self.window._grid_renderer.slot_target(expected.current.focus_id))

        self.window.onAction(mock.Mock(getId=lambda: 7))
        self.window.onAction(mock.Mock(getId=lambda: 7))

        self.assertEqual(self.providers.playback_calls, [("file-1", "Film.mkv")])
        self.assertEqual(self.window.closed_by_kodi, 1)
        self.assertTrue(self.window.destination.succeeded)
        self.assertEqual(self.window.destination.list_item.path, "https://cdn.invalid/resolved.mkv")
        snapshot = self.window.capture_presentation_snapshot()
        self.assertEqual(snapshot, expected)

        self.window = create_window(
            Addon(), providers=self.providers, gui=self.xbmcgui,
            presentation_snapshot=snapshot,
        )
        self.window.doModal()
        self.assertEqual(self.window.capture_presentation_snapshot(), expected)

        self.window.onAction(mock.Mock(getId=lambda: 92))

        self.assertEqual(self.window.screen, "search")
        self.assertIsNone(self.window.detail_card)
        self.assertFalse(self.window.closed)
        self.assertEqual(self.providers.playback_calls, [("file-1", "Film.mkv")])

    def test_action_geometry_uses_kodi_integer_dimensions_and_positions(self):
        for origin in ("home", "files", "history"):
            with self.subTest(origin=origin):
                self.setUp()
                self.providers.following = 500
                if origin == "home":
                    self.window.doModal()
                elif origin == "files":
                    self.open_file()
                else:
                    self.window.doModal()
                    self.window.onClick(2007)
                    self.window._window._open_detail(self.window.controller.hero)
                for control_id in self.window._visible_actions:
                    control = self.window.getControl(control_id)
                    self.assertIsInstance(control.getWidth(), int)
                    self.assertIsInstance(control.position[0], int)
                    self.assertIsInstance(control.position[1], int)

    def test_history_remove_action_has_room_for_the_full_label(self):
        self.window.doModal()
        self.window.onClick(2007)
        self.window._window._open_detail(self.window.controller.hero)
        self.assertEqual(self.window.getControl(1009).label, "Odebrat z historie")
        self.assertEqual(self.window.getControl(1009).getWidth(), 150)
        self.assertEqual(self.window.getControl(1009).position, (621, 335))
        self.window.onClick(2001)
        self.assertEqual(self.window.getControl(1009).getWidth(), 69)
        self.assertFalse(self.window.closed)

    def test_queue_history_and_query_mutations_refresh_without_closing(self):
        self.open_file()
        self.window.onClick(1008)
        self.assertIn(("queue", "file-1"), self.providers.mutations)
        self.assertFalse(self.window.closed_by_kodi)
        self.window.onClick(2006)
        self.window._window._open_detail(self.window.controller.hero)
        self.window.onClick(1008)
        self.assertIn(("dequeue", "file-1"), self.providers.mutations)
        self.window.onClick(2007)
        self.window._window._open_detail(self.window.controller.hero)
        self.window.onClick(1008)
        self.assertIn(("queue", "file-1"), self.providers.mutations)
        self.window.onClick(1009)
        self.assertIn(("remove_history", "file-1"), self.providers.mutations)
        self.open_search()
        self.window.onClick(5001)
        self.assertEqual(self.providers.removed_queries, [])

    def test_existing_query_can_be_removed_from_focused_secondary_action(self):
        self.open_search()
        self.window.getControl(5001).selectItem(1)
        self.window.onFocus(5001)
        self.assertIsNone(self.window.detail_card)
        self.assertEqual(self.window.screen, "search")
        self.window.onClick(1006)
        self.assertEqual(self.providers.removed_queries, ["Old query"])
        self.assertFalse(self.window.closed_by_kodi)

    def test_queue_retry_restores_verified_membership_before_toggle(self):
        original_collection = self.providers.webshare_collection
        attempts = []
        def collection(kind):
            attempts.append(kind)
            if len(attempts) == 1:
                raise WebshareError("initial retry failure")
            return original_collection(kind)
        self.providers.webshare_collection = collection
        self.window.doModal()
        self.window.onClick(2006)
        self.assertIsNone(self.window._queue_membership)
        self.window.onClick(5001)
        self.assertEqual(self.window._queue_membership, {"file-1"})
        self.window._window._open_detail(self.window.controller.hero)
        self.assertEqual(self.window.getControl(1008).label, "Odebrat z fronty")
        self.window.onClick(1008)
        self.assertEqual(self.providers.mutations, [("dequeue", "file-1")])
        self.assertEqual(attempts, ["queue", "queue", "queue"])

    def test_settings_retries_only_failed_rails_from_mixed_watchlist(self):
        for failed_category in ("shows", "movies"):
            with self.subTest(failed_category=failed_category):
                self.setUp()
                attempts = {}

                def open_watchlist(category, manual_refresh=False):
                    key = (category, manual_refresh)
                    attempts[key] = attempts.get(key, 0) + 1
                    if category == failed_category and attempts[key] == 1:
                        from yawsp_app.tmdb import TMDBError
                        raise TMDBError("initial mixed watchlist failure")
                    token = "recovered:" if category == failed_category else "stable:"
                    return Rail(
                        "watchlist_" + category, category,
                        (media_card(
                            1 if category == "movies" else 3,
                            token + category,
                            "movie" if category == "movies" else "tvshow",
                        ),),
                        status="content",
                    )

                self.providers.open_watchlist = open_watchlist
                self.window.doModal()
                self.window.onClick(2004)
                self.assertEqual(
                    self.window.controller.rails[0].status,
                    "error" if failed_category == "movies" else "content",
                )
                self.assertEqual(
                    self.window.controller.rails[1].status,
                    "error" if failed_category == "shows" else "content",
                )
                before = self.window._nocturne_sequence

                self.window.onClick(2008)

                self.assertEqual(self.window._nocturne_sequence - before, 1)
                successful_category = "movies" if failed_category == "shows" else "shows"
                self.assertEqual(attempts[(failed_category, False)], 2)
                self.assertEqual(attempts[(successful_category, False)], 1)
                for category in ("movies", "shows"):
                    rail = self.window.controller.rails[0 if category == "movies" else 1]
                    prefix = "recovered:" if category == failed_category else "stable:"
                    self.assertEqual(rail.status, "content")
                    self.assertEqual(rail.cards[0].title, prefix + category)

    def test_settings_resume_restarts_current_screen_reads(self):
        for name in ("queue", "history"):
            with self.subTest(collection=name):
                self.setUp()
                original_collection = self.providers.webshare_collection
                attempts = []

                def collection(kind):
                    attempts.append(kind)
                    token = "old-" if len(attempts) == 1 else "new-"
                    self.providers.files = (file_card(token + kind, token + kind),)
                    if len(attempts) == 1:
                        self.window._window._open_settings()
                    return original_collection(kind)

                self.providers.webshare_collection = collection
                self.window.doModal()
                self.window.onClick(2006 if name == "queue" else 2007)

                self.assertEqual(attempts, [name, name])
                self.assertEqual(self.window.screen, name)
                self.assertEqual(self.window.controller.rails[0].status, "content")
                self.assertEqual(self.window.controller.rails[0].cards[0].media_id, "new-" + name)

    def test_settings_reload_and_retry_replace_stale_queue_rows(self):
        for mode in ("reload", "retry"):
            with self.subTest(mode=mode):
                self.setUp()
                original_collection = self.providers.webshare_collection
                fail_initial = [mode == "retry"]
                reset_during_load = [False]
                def collection(kind):
                    if fail_initial[0]:
                        fail_initial[0] = False
                        raise WebshareError("initial retry failure")
                    if reset_during_load[0]:
                        self.window._open_settings()
                    return original_collection(kind)
                self.providers.webshare_collection = collection
                self.window.doModal()
                self.window.onClick(2006)
                reset_during_load[0] = True
                if mode == "retry":
                    self.window.onClick(5001)
                else:
                    self.window._show_collection("queue")
                self.assertEqual(self.window._queue_membership, {"file-1"})
                self.assertEqual(self.window.screen, "queue")
                self.assertEqual(self.window.controller.rails[0].status, "content")
                self.assertEqual(self.window.controller.rails[0].cards[0].media_id, "file-1")
                self.window.onClick(5001)
                self.assertEqual(self.providers.mutations, [])

    def test_empty_webshare_has_primary_new_search_and_preserves_cancel(self):
        self.open_search()
        self.providers.files = ()
        self.providers.runtime.answer = "NopeNoMatch"
        self.window.onClick(5001)
        self.assertEqual(self.window.getControl(1002).label, "Žádné výsledky")
        self.assertTrue(self.window.getControl(1005).visible)
        self.assertEqual(self.window.getControl(1005).label, "Nové hledání")
        self.assertEqual(self.window.getFocusId(), 1005)
        self.window.onClick(5001)
        before = list(self.providers.searches)
        self.providers.runtime.answer = None
        self.window.onClick(1005)
        self.assertEqual(self.providers.searches, before)
        self.assertEqual(self.window.search_query, "NopeNoMatch")
        self.providers.runtime.answer = "AnotherQuery"
        self.window.onClick(1005)
        self.assertEqual(self.providers.searches[-1], ("AnotherQuery", 0, None, None))

    def test_history_removal_keeps_remove_action_focus_with_a_surviving_file(self):
        self.providers.files = (file_card("first"), file_card("second"))
        self.window.doModal()
        self.window.onClick(2007)
        self.window._window._open_detail(self.window.controller.hero)
        original_remove = self.providers.webshare.remove_history
        def remove_history(token, ident):
            result = original_remove(token, ident)
            if result:
                self.providers.files = self.providers.files[1:]
            return result
        self.providers.webshare.remove_history = remove_history
        self.window.setFocusId(1009)
        self.window.onClick(1009)
        self.assertEqual(self.window.screen, "history")
        self.assertTrue(self.window.getControl(1009).visible)
        self.assertEqual(self.window.getFocusId(), 1009)

    def test_verified_queue_membership_drives_toggle_without_detail_queue_fetch(self):
        self.window.doModal()
        self.window.onClick(2006)
        self.assertEqual(self.window._queue_membership, {"file-1"})
        self.open_file()
        self.assertEqual(self.providers.collection_calls, ["queue"])
        self.assertEqual(self.window.getControl(1008).label, "Odebrat z fronty")
        self.window.onClick(1008)
        self.assertEqual(self.providers.mutations[-1], ("dequeue", "file-1"))
        self.assertEqual(self.window._queue_membership, set())
        self.assertEqual(self.window.getControl(1008).label, "Přidat do fronty")
        self.window.onClick(1008)
        self.assertEqual(self.providers.mutations[-1], ("queue", "file-1"))
        self.assertEqual(self.window._queue_membership, {"file-1"})
        self.assertEqual(self.window.getControl(1008).label, "Odebrat z fronty")
        self.assertEqual(self.window.getFocusId(), 1008)
        self.assertEqual(self.providers.collection_calls, ["queue"])
        self.assertEqual(self.providers.runtime.notifications, ["Odebráno z fronty", "Přidáno do fronty"])

    def test_queue_restore_and_settings_label_match_dequeued_mutation(self):
        for mode in ("restore", "settings"):
            with self.subTest(mode=mode):
                self.setUp()
                self.window.doModal()
                self.window.onClick(2006)
                self.assertEqual(self.window._queue_membership, {"file-1"})

                if mode == "restore":
                    self.window.onClick(self.window.getFocusId())
                    snapshot = self.window.capture_presentation_snapshot()
                    self.assertTrue(self.window.destination.succeeded)
                    self.assertEqual(self.window.closed_by_kodi, 1)
                    self.window = create_window(
                        Addon(), providers=self.providers, gui=self.xbmcgui,
                        presentation_snapshot=snapshot,
                    )
                    self.window.doModal()
                else:
                    self.window.onClick(2008)

                self.assertEqual(self.window.screen, "queue")
                self.assertIsNone(self.window._queue_membership)
                self.assertIsNotNone(self.window._grid_renderer.slot_target(self.window.getFocusId()))
                self.window.onAction(mock.Mock(getId=lambda: 3))
                self.assertEqual(self.window.getFocusId(), 1005)
                for expected in (1006, 1007, 1008):
                    self.window.onAction(mock.Mock(getId=lambda: 2))
                    self.assertEqual(self.window.getFocusId(), expected)
                self.assertEqual(self.window.getControl(1008).label, "Odebrat z fronty")

                self.window.onAction(mock.Mock(getId=lambda: 7))

                self.assertEqual(self.providers.mutations, [("dequeue", "file-1")])
                self.assertEqual(self.providers.runtime.notifications, ["Odebráno z fronty"])
                self.assertEqual(self.window.getControl(1008).label, "Odebrat z fronty")
                self.assertEqual(self.window.getFocusId(), 1008)

    def test_unknown_membership_does_not_prevent_normal_queue_addition(self):
        self.open_file()
        self.assertIsNone(self.window._queue_membership)
        self.window.onClick(1008)
        self.assertEqual(self.providers.mutations, [("queue", "file-1")])
        self.assertEqual(self.window._queue_membership, {"file-1"})
        self.assertEqual(self.window.getControl(1008).label, "Odebrat z fronty")
        self.assertEqual(self.providers.runtime.notifications, ["Přidáno do fronty"])

    def test_failed_queue_reload_preserves_verified_membership_and_settings_resets_it(self):
        self.window.doModal()
        self.window.onClick(2006)
        self.assertEqual(self.window._queue_membership, {"file-1"})
        self.providers.webshare_collection = lambda kind: (_ for _ in ()).throw(WebshareError("offline reload"))
        self.window._show_collection("queue")
        self.assertEqual(self.window._queue_membership, {"file-1"})
        self.assertEqual(self.window.getControl(5001).items[0].label, "Zkusit znovu")
        original_open_settings = self.window._open_settings
        self.window._open_settings = mock.Mock(wraps=original_open_settings)
        self.window.onClick(2008)
        self.assertIsNone(self.window._queue_membership)
        self.window._open_settings.assert_called_once_with()

    def test_failed_page_clears_stale_pagination_and_retry_reuses_failed_offset(self):
        self.providers.following = 500
        self.open_file()
        self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(
            (self.window.search_offset, self.window.previous_offset, self.window.next_offset),
            (0, None, 500),
        )
        original_search = self.providers.webshare_search
        observations = []

        def fail_then_recover(what, offset=0, category=None, sort=None):
            observations.append((
                offset,
                self.window.previous_offset,
                self.window.next_offset,
                self.window.controller.rails[0].status,
            ))
            if len(observations) == 1:
                raise WebshareError("offline page transition")
            return original_search(what, offset, category, sort)

        self.providers.webshare_search = fail_then_recover
        self.window.onClick(1010)

        self.assertEqual(self.window.search_offset, 500)
        self.assertEqual(self.window.controller.rails[0].status, "error")
        self.assertIsNone(self.window.previous_offset)
        self.assertIsNone(self.window.next_offset)
        self.assertFalse(self.window.getControl(1010).visible)
        self.assertFalse(self.window.getControl(1011).visible)

        self.window.onClick(5001)
        self.assertEqual(observations, [
            (500, None, 500, "loading"),
            (500, None, None, "loading"),
        ])
        self.assertEqual(
            (self.window.previous_offset, self.window.next_offset),
            (0, 500),
        )
        self.assertEqual(
            self.providers.searches[-1],
            ("Příliš žluťoučký kůň", 500, None, None),
        )
        self.window.onClick(5001)
        self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertTrue(self.window.getControl(1010).visible)
        self.assertTrue(self.window.getControl(1011).visible)

    def test_file_list_navigation_top_retry_and_partial_rows_use_visible_targets(self):
        self.providers.files = tuple(
            replace(
                file_card("file-{0}".format(index), "Dlouhý soubor 😀 {0} ".format(index) + "x" * 150),
                original_title="Dlouhý soubor 😀 {0} ".format(index) + "x" * 150,
                size_label="1.00GB",
            ) for index in range(40)
        )
        self.open_file()
        self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(self.window.screen, "files")
        primary = mock.Mock(wraps=self.window._primary)
        self.window._primary = primary

        self.assertTrue(all(block.kind != "cards" for block in self.window._grid_document.blocks))
        first = self.window.getControl(5800)
        self.assertEqual(first.label, self.providers.files[0].original_title)
        self.assertEqual(self.window.getControl(5850).label, "1.00GB")
        self.window.setFocusId(2001)
        self.window.onAction(mock.Mock(getId=lambda: 4))
        self.assertIn(self.window.getFocusId(), range(5800, 5812))

        self.window.onAction(mock.Mock(getId=lambda: 105))
        self.assertEqual(self.window._grid_offset, 68)
        for _ in range(20):
            self.window.onAction(mock.Mock(getId=lambda: 4))
        focus = self.window.getFocusId()
        self.assertIn(focus, range(5800, 5812))
        self.assertEqual(self.window._grid_renderer.slot_target(focus), (0, 20))
        self.assertEqual(self.window.getControl(focus).getHeight(), 56)
        self.assertGreaterEqual(self.window.getControl(focus).getY(), self.window._grid_renderer.viewport_top)
        self.assertLessEqual(
            self.window.getControl(focus).getY() + 56,
            self.window._grid_renderer.viewport_bottom,
        )

        offset_before_pages = self.window._grid_offset
        self.window.onAction(mock.Mock(getId=lambda: 6))
        self.assertGreater(self.window._grid_offset, offset_before_pages)
        self.assertLessEqual(self.window._grid_offset, self.window._grid_renderer.max_offset)
        focus = self.window.getFocusId()
        self.assertIn(focus, range(5800, 5812))
        self.assertEqual(self.window.getControl(focus).getHeight(), 56)
        self.window.onAction(mock.Mock(getId=lambda: 5))
        self.assertEqual(self.window._grid_offset, offset_before_pages)
        self.assertIn(self.window.getFocusId(), range(5800, 5812))
        activation_control = self.window.getFocusId()
        expected_playback = self.window.controller.hero
        self.window.onAction(mock.Mock(getId=lambda: 7))
        primary.assert_called_once_with(expected_playback)
        self.assertEqual(self.window.closed_by_kodi, 1)
        snapshot = self.window.capture_presentation_snapshot()
        self.assertEqual(snapshot.current.screen, "files")
        self.assertEqual(snapshot.current.focus_id, activation_control)
        self.assertIn(snapshot.current.focus_id, range(5800, 5812))
        self.window = create_window(
            Addon(), providers=self.providers, gui=self.xbmcgui,
            presentation_snapshot=snapshot,
        )
        self.window.doModal()
        self.assertEqual(self.window.screen, "files")
        self.assertEqual(self.window.controller.hero.media_id, expected_playback.media_id)
        self.assertFalse(self.window.closed)
        primary = mock.Mock(wraps=self.window._primary)
        self.window._primary = primary
        self.window.setFocusId(5703)
        self.window.onAction(mock.Mock(getId=lambda: 100, getPosY=lambda: 381))
        self.assertGreater(self.window._grid_offset, 0)
        self.assertLess(self.window._grid_offset, self.window._grid_renderer.max_offset)
        primary.assert_not_called()

        self.providers.webshare_search = mock.Mock(side_effect=WebshareError("offline"))
        self.open_search()
        self.providers.runtime.answer = "Retry"
        self.window.onClick(5001)
        self.window.setFocusId(2001)
        self.window.onAction(mock.Mock(getId=lambda: 4))
        retry = self.window.getFocusId()
        self.assertIn(retry, range(5650, 5656))
        self.assertEqual(self.window.getControl(retry).getHeight(), 120)

    def test_file_detail_queues_cta_focus_after_native_click_completes(self):
        self.providers.runtime.builtins.clear()

        self.open_file()

        self.assertEqual(self.providers.runtime.builtins, ["SetFocus(1005)"])
        self.assertEqual(self.window.getFocusId(), 1005)

    def test_cta_focus_at_exposed_hero_does_not_rebuild_grid_and_steal_native_focus(self):
        self.open_file()
        self.window._grid_offset = 0
        render = mock.Mock(wraps=self.window._render_rail_controls)
        self.window._render_rail_controls = render

        self.window.onFocus(1005)

        render.assert_not_called()
        self.assertEqual(self.window.getFocusId(), 1005)

    def test_queue_history_click_select_never_plays_first_file(self):
        for screen, control_id in (("queue", 2006), ("history", 2007)):
            with self.subTest(screen=screen):
                self.setUp()
                self.open_file()
                searches_before = len(self.providers.searches)

                self.window.onClick(control_id)
                self.window.onAction(mock.Mock(getId=lambda: 7))

                self.assertEqual(self.window.screen, screen)
                self.assertEqual(self.providers.collection_calls, [screen])
                self.assertEqual(self.providers.playback_calls, [])
                self.assertFalse(self.window.closed)
                self.assertEqual(len(self.providers.searches), searches_before)

    def test_retry_click_select_never_plays_first_file(self):
        self.window.doModal()
        original_search = self.providers.webshare_search
        self.providers.webshare_search = mock.Mock(side_effect=WebshareError("offline"))
        self.open_search()
        self.providers.runtime.answer = "Retry"
        self.window.onClick(5001)
        self.window.setFocusId(2001)
        self.window.onAction(mock.Mock(getId=lambda: 4))
        retry = self.window.getFocusId()
        self.assertIn(retry, range(5650, 5656))
        self.providers.webshare_search = original_search
        searches_before = len(self.providers.searches)

        self.window.onClick(retry)
        self.window.onAction(mock.Mock(getId=lambda: 7))

        self.assertEqual(self.window.screen, "files")
        self.assertEqual(len(self.providers.searches), searches_before + 1)
        self.assertEqual(self.providers.searches[-1], ("Retry", 0, None, None))
        self.assertEqual(self.providers.playback_calls, [])
        self.assertFalse(self.window.closed)

    def test_movie_results_first_new_action_only_enter_still_plays_once(self):
        self.window.doModal()
        self.window._show_webshare_results("matrix")
        self.assertEqual(self.window.screen, "files")
        focused_file = self.window.getFocusId()
        self.assertIn(focused_file, range(5800, 5812))

        self.window.onAction(mock.Mock(getId=lambda: 7))
        self.window.onAction(mock.Mock(getId=lambda: 7))

        self.assertEqual(self.providers.playback_calls, [("file-1", "Film.mkv")])
        self.assertEqual(self.window.capture_presentation_snapshot().current.focus_id, focused_file)
        self.assertEqual(self.window.closed_by_kodi, 1)
        self.assertTrue(self.window.destination.succeeded)

    def test_file_row_enter_preserves_play_focus_and_one_play_handoff(self):
        self.open_file()
        self.window.onAction(mock.Mock(getId=lambda: 92))
        self.window.setFocusId(5800)
        primary = mock.Mock(wraps=self.window._primary)
        close_once = mock.Mock(wraps=self.window._close_once)
        self.window._primary = primary
        self.window._close_once = close_once

        self.window.onAction(mock.Mock(getId=lambda: 7))

        primary.assert_called_once()
        close_once.assert_called_once()
        self.assertEqual(self.window.capture_presentation_snapshot().current.focus_id, 5800)
        self.assertTrue(self.window.destination.succeeded)
        self.assertEqual(self.window.destination.list_item.path, "https://cdn.invalid/resolved.mkv")
        self.assertEqual(self.providers.playback_calls, [("file-1", "Film.mkv")])

    def test_mouse_file_click_does_not_swallow_the_next_cta_enter(self):
        self.open_file()
        self.assertEqual(self.window.getFocusId(), 1005)
        self.assertEqual(self.providers.playback_calls, [])

        self.window.onAction(mock.Mock(getId=lambda: 7))

        self.assertEqual(self.providers.playback_calls, [("file-1", "Film.mkv")])
        self.assertEqual(self.window.closed_by_kodi, 1)
        self.assertTrue(self.window.destination.succeeded)
        self.window.onAction(mock.Mock(getId=lambda: 7))
        self.assertEqual(self.providers.playback_calls, [("file-1", "Film.mkv")])

    def test_async_play_locks_conflicts_and_preserves_invocation_snapshot(self):
        import threading
        from tests.test_netflix_window import OwnerDrainedWindow

        self.open_file()
        real_window = self.window._window
        entered = threading.Event()
        release = threading.Event()
        original = self.providers.webshare_playback
        threads = []

        def blocked(ident, name):
            threads.append(threading.current_thread())
            entered.set()
            if not release.wait(2):
                raise AssertionError("timed-out fake playback was not released")
            return original(ident, name)

        self.providers.webshare_playback = blocked
        real_window.onClick(1005)
        self.assertTrue(entered.wait(2))
        real_window.onClick(1005)
        real_window.onClick(1008)
        real_window.setFocusId(59999)
        self.assertEqual(self.providers.playback_calls, [])
        self.assertEqual(self.providers.mutations, [])
        release.set()
        OwnerDrainedWindow.drain(real_window)

        self.assertEqual(self.providers.playback_calls, [("file-1", "Film.mkv")])
        self.assertEqual(real_window.closed_by_kodi, 1)
        self.assertEqual(len(threads), 1)
        self.assertIsNot(threads[0], threading.current_thread())
        snapshot = real_window.capture_presentation_snapshot()
        self.assertEqual(snapshot.current.focus_id, 1005)
        self.assertNotEqual(snapshot.current.focus_id, 59999)
        public_history = repr(real_window._operation_coordinator.presented_history)
        self.assertIn("ActionReceipt", public_history)
        self.assertNotIn("resolved.mkv", public_history)
        self.assertNotIn("Cookie", public_history)

    def test_enter_on_file_after_query_click_is_not_swallowed_by_stale_marker(self):
        self.open_search()
        self.providers.runtime.answer = "matrix"
        self.window.onClick(5001)
        self.window.onAction(mock.Mock(getId=lambda: 7))
        search_count = len(self.providers.searches)

        self.window.onAction(mock.Mock(getId=lambda: 7))

        self.assertEqual(self.providers.playback_calls, [("file-1", "Film.mkv")])
        self.assertEqual(self.window.closed_by_kodi, 1)
        self.assertTrue(self.window.destination.succeeded)
        self.assertEqual(self.window.destination.list_item.path, "https://cdn.invalid/resolved.mkv")
        self.assertEqual(len(self.providers.searches), search_count)

    def test_first_file_at_hidden_hero_boundary_reveals_cta_before_navigation(self):
        self.providers.files = tuple(
            file_card("file-{0}".format(index), "Film {0}.mkv".format(index))
            for index in range(100)
        )
        self.open_file()
        self.window._grid_offset = 320
        self.window._render_rail_controls()
        self.window.setFocusId(5800)
        self.assertEqual((self.window.controller.section_index, self.window.controller.card_index), (0, 0))
        self.assertGreater(self.window._grid_offset, 0)
        self.assertFalse(self.window._cta_fully_visible(1005))

        self.window.onAction(mock.Mock(getId=lambda: 3))
        self.assertEqual(self.window._grid_offset, 0)
        self.assertEqual(self.window.getFocusId(), 1005)
        self.window.onAction(mock.Mock(getId=lambda: 3))
        self.assertEqual(self.window.getFocusId(), 2005)

    def test_return_to_first_file_reveals_hero_and_up_reaches_navigation(self):
        self.providers.files = tuple(
            file_card("file-{0}".format(index), "Film {0}.mkv".format(index))
            for index in range(100)
        )
        self.open_search()
        self.providers.runtime.answer = "matrix"
        self.window.onClick(5001)
        for unused in range(12):
            self.window.onAction(mock.Mock(getId=lambda: 4))
        self.assertGreater(self.window._grid_offset, 0)

        for unused in range(30):
            if (self.window.controller.section_index, self.window.controller.card_index) == (0, 0):
                break
            self.window.onAction(mock.Mock(getId=lambda: 3))

        self.assertEqual((self.window.controller.section_index, self.window.controller.card_index), (0, 0))
        self.assertEqual(self.window._grid_offset, 0)
        self.assertTrue(self.window.getControl(1002).visible)
        self.window.onAction(mock.Mock(getId=lambda: 3))
        self.assertEqual(self.window.getFocusId(), 1005)
        self.assertTrue(self.window.getControl(1002).visible)
        self.window.onAction(mock.Mock(getId=lambda: 3))
        self.assertIn(self.window.getFocusId(), range(2001, 2009))
        self.assertEqual(self.window._grid_offset, 0)
        self.assertTrue(self.window.getControl(1002).visible)

    def test_file_list_paging_restores_identity_without_cross_slot_activation(self):
        self.providers.following = 500
        self.providers.files = tuple(
            replace(file_card("file-{0}".format(index)), size_label="1.00GB")
            for index in range(1, 4)
        )
        self.open_file()
        self.window.onAction(mock.Mock(getId=lambda: 92))
        self.window._apply_grid_target((0, 1))
        self.window.setFocusId(self.window._grid_control_for_target(0, 1))
        expected = self.window.controller.hero

        self.window.onClick(1010)
        self.assertEqual(self.window.search_offset, 500)
        self.window.onClick(1011)
        self.assertEqual(self.window.search_offset, 0)
        self.assertEqual(
            (self.window.controller.hero.media, self.window.controller.hero.media_id),
            (expected.media, expected.media_id),
        )
        focus = self.window._grid_control_for_target(
            self.window.controller.section_index, self.window.controller.card_index,
        )
        self.assertIn(focus, range(5800, 5812))
        self.assertEqual(self.window.getControl(focus).label, expected.original_title)
        self.assertEqual(self.window.getControl(5850 + focus - 5800).label, "1.00GB")

        self.window.setFocusId(focus)
        self.window.onClick(focus)
        self.assertTrue(self.window.destination.succeeded)
        self.assertEqual(self.providers.playback_calls, [(expected.media_id, expected.original_title)])
        snapshot = self.window.capture_presentation_snapshot()
        self.assertEqual(snapshot.current.focus_id, focus)
        self.assertEqual(snapshot.current.search_offset, 0)
        self.assertEqual(snapshot.current.rails[0].cards[1].media_id, expected.media_id)

    def test_back_between_result_pages_restores_the_page_offsets_and_retry_arguments(self):
        self.providers.following = 500
        self.open_file()
        self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(self.window.screen, "files")
        self.window.onClick(1010)
        self.assertEqual(self.window.search_offset, 500)
        self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(self.window.screen, "files")
        self.assertEqual(
            (self.window.search_offset, self.window.previous_offset, self.window.next_offset),
            (0, None, 500),
        )
        original_search = self.providers.webshare_search
        calls = []
        self.providers.webshare_search = lambda *args, **kwargs: calls.append((args, kwargs)) or original_search(*args, **kwargs)
        self.window.controller.replace_rail(Rail("files", self.window.controller.rails[0].title, status="error", error="Chyba"))
        self.window.onClick(5001)
        self.assertEqual(calls, [(("Příliš žluťoučký kůň", 0, None, None), {})])
        retry_before_history = list(self.providers.searches)
        self.window.onClick(1011)
        self.assertEqual(self.providers.searches, retry_before_history)

    def test_three_card_watched_removal_keeps_hero_and_selected_card_in_agreement(self):
        third = media_card(3, "Third")
        self.providers.watchlist_values = list(self.providers.watchlist_values) + [third]
        self.window.doModal()
        self.window.onClick(2004)
        self.window.getControl(5001).selectItem(2)
        self.window.onFocus(5001)
        self.assertEqual(self.window.controller.hero.media_id, 3)
        self.window.onClick(1007)
        selected = self.window.getControl(5001).getSelectedPosition()
        self.assertEqual(selected, 1)
        self.assertEqual(self.window.controller.hero.media_id, 2)
        self.window.setFocusId(5001)
        self.assertEqual(self.window.getControl(5001).items[selected].label, self.window.controller.hero.title)

    def test_watchlist_error_retry_to_empty_performs_only_one_read(self):
        calls = []
        self.providers.open_watchlist = lambda category, manual_refresh=False: calls.append((category, manual_refresh)) or Rail("watchlist_" + category, category, ())
        self.window.doModal()
        self.window.screen = "watchlist"
        self.window._reset_rails([Rail("watchlist_movies", "movies", status="error", error="Chyba")])
        self.window.setFocusId(5001)
        self.window.onClick(5001)
        self.assertEqual(calls, [("movies", False)])
        self.assertFalse(self.window.closed)

    def test_home_watchlist_error_retry_to_empty_restores_a_visible_public_rail(self):
        self.window.doModal()
        self.window.screen = "home"
        self.window._reset_rails([
            Rail("watchlist_movies", "Můj watchlist", status="error", error="Chyba"),
            Rail("popular_movies", "Populární filmy", (media_card(20, "Public"),), status="content"),
        ])
        self.providers.open_watchlist = lambda category, manual_refresh=False: Rail("watchlist_" + category, category, ())
        self.window._synchronize_rail_slots(start=0)
        self.window._render_rail_controls()
        self.window.controller.section_index = 0
        self.window.setFocusId(5001)
        self.window.onClick(5001)
        control_id = self.window.getFocusId()
        self.assertTrue(self.window.getControl(control_id).visible)
        self.assertEqual(self.window._grid_renderer.slot_target(control_id)[0], self.window.controller.section_index)
        self.assertEqual(self.window.controller.hero.title, "Public")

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

    def test_first_visible_home_card_reveals_hero_and_cta_reaches_navigation(self):
        self.providers.read_watchlist_preview = lambda category: Rail(
            "watchlist_" + category, category, (), status="cache",
        )
        self.window.doModal()
        first_section = self.window._display_rail_indices()[0]
        for unused in range(5):
            self.window.onAction(mock.Mock(getId=lambda: 4))
        for unused in range(12):
            if (self.window.controller.section_index, self.window.controller.card_index) == (first_section, 0):
                break
            self.window.onAction(mock.Mock(getId=lambda: 3))
        self.assertEqual(self.window.controller.card_index, 0)
        self.assertGreater(first_section, 0)
        self.assertEqual(self.window._grid_offset, 0)
        self.assertTrue(self.window.getControl(1002).visible)
        self.window.onAction(mock.Mock(getId=lambda: 3))
        self.assertEqual(self.window.getFocusId(), 1005)
        self.window.onAction(mock.Mock(getId=lambda: 3))
        self.assertIn(self.window.getFocusId(), range(2001, 2009))

    def test_first_card_up_reveals_hidden_hero_before_navigation(self):
        self.window.doModal()
        self.window._grid_offset = 320
        self.window._render_rail_controls()
        self.window.setFocusId(5600)
        self.assertEqual((self.window.controller.section_index, self.window.controller.card_index), (0, 0))
        self.assertGreater(self.window._grid_offset, 0)
        self.assertTrue(self.window._grid_slot_fully_visible(5600))
        self.assertFalse(self.window._cta_fully_visible(1005))

        self.window.onAction(mock.Mock(getId=lambda: 3))

        self.assertEqual(self.window._grid_offset, 0)
        self.assertTrue(self.window.getControl(1002).visible)
        self.assertEqual(self.window.getFocusId(), 1005)
        self.window.onAction(mock.Mock(getId=lambda: 3))
        self.assertEqual(self.window.getFocusId(), 2001)

    def test_second_card_up_reveals_hidden_hero_before_navigation(self):
        self.window.doModal()
        self.window._grid_offset = 320
        self.window._render_rail_controls()
        self.window.setFocusId(5600)
        self.window.onAction(mock.Mock(getId=lambda: 2))
        self.assertEqual((self.window.controller.section_index, self.window.controller.card_index), (0, 1))
        self.assertGreater(self.window._grid_offset, 0)
        self.assertFalse(self.window._cta_fully_visible(1005))

        self.window.onAction(mock.Mock(getId=lambda: 3))

        self.assertEqual(self.window._grid_offset, 0)
        self.assertTrue(self.window.getControl(1002).visible)
        self.assertEqual(self.window.getFocusId(), 1005)
        self.window.onAction(mock.Mock(getId=lambda: 3))
        self.assertEqual(self.window.getFocusId(), 2001)

    def test_navigation_and_cta_have_single_direction_owner_in_window_xml(self):
        import xml.etree.ElementTree as ET
        from pathlib import Path

        for filename in ("NetflixHome.xml", "NetflixFontsetHome.xml"):
            path = Path(__file__).parents[1] / "resources/skins/default/720p" / filename
            root = ET.parse(str(path)).getroot()
            directed = {
                int(control.attrib["id"])
                for control in root.iter("control")
                if any(child.tag in ("onleft", "onright", "onup", "ondown") for child in control)
            }
            self.assertFalse(directed.intersection(
                set(range(2001, 2009)) | set(range(1005, 1012)) | set(range(5301, 5307))
            ))

    def test_movie_detail_cta_up_also_reaches_top_navigation(self):
        self.window.doModal()
        self.window._window._open_detail(media_card(3, "Series", "tvshow"))
        self.assertEqual(self.window.screen, "detail")
        self.assertTrue(self.window._is_first_grid_target(
            (self.window.controller.section_index, self.window.controller.card_index)
        ))
        self.window.onAction(mock.Mock(getId=lambda: 3))
        self.assertIn(self.window.getFocusId(), range(2001, 2009))

    def test_first_file_enter_from_movie_results_starts_playback(self):
        self.window.doModal()
        self.window._show_webshare_results("matrix")
        self.assertEqual(self.window.screen, "files")

        self.window.onAction(mock.Mock(getId=lambda: 7))

        self.assertEqual(self.providers.playback_calls, [("file-1", "Film.mkv")])
        self.assertEqual(self.window.closed_by_kodi, 1)
        self.assertTrue(self.window.destination.succeeded)

    def test_queue_history_active_navigation_and_cta_up_match_2006_2007(self):
        for screen, control_id in (("queue", 2006), ("history", 2007)):
            with self.subTest(screen=screen):
                self.setUp()
                self.window.doModal()
                self.window.onClick(control_id)
                self.assertEqual(self.window.screen, screen)
                self.assertEqual(self.window._active_navigation(), control_id)
                self.assertEqual(self.window.getControl(control_id).textcolor, "FFF6F6F7")
                self.assertEqual(self.window.getControl(2005).textcolor, "FF9D9D9D")
                self.window.setFocusId(1005)

                self.window.onAction(mock.Mock(getId=lambda: 3))

                self.assertEqual(self.window.getFocusId(), control_id)

    def test_popular_show_more_selects_popular_destination_for_movies_and_series(self):
        for category in ("movies", "shows"):
            with self.subTest(category=category):
                self.setUp()
                real = self.window._window
                real.initialized = True
                source = "popular_" + category
                media = "movie" if category == "movies" else "tvshow"
                selected = media_card(1, "Selected popular", media)
                real._reset_rails([
                    Rail("watchlist_" + category, "Watchlist", (media_card(90, "Watchlist", media),), status="content"),
                    Rail(source, "Popular", (selected,), status="content"),
                    Rail("top_rated_" + category, "Top rated", (media_card(91, "Top rated", media),), status="content"),
                ])
                real.controller.focus(1, 0)
                real._render_rail_controls()
                more = next(
                    control_id for control_id in range(5301, 5307)
                    if self.window._grid_renderer.more_target(control_id) == 1
                )

                def discovery(key, retry_generation=0):
                    return Rail(
                        key, key, (media_card(100, "Replacement " + key, media),), status="content",
                    )

                self.providers.load_discovery = discovery
                self.window.onClick(more)

                selected_rail = self.window.controller.rails[self.window.controller.section_index]
                self.assertEqual(selected_rail.key, source)

    def test_top_rated_show_more_still_selects_top_rated(self):
        real = self.window._window
        real.initialized = True
        selected = media_card(1, "Shared identity")
        real._reset_rails([
            Rail("popular_movies", "Popular", (media_card(2, "Popular"),), status="content"),
            Rail("top_rated_movies", "Top rated", (selected,), status="content"),
        ])
        real.controller.focus(1, 0)
        real._render_rail_controls()
        more = next(
            control_id for control_id in range(5301, 5307)
            if self.window._grid_renderer.more_target(control_id) == 1
        )

        def discovery(key, retry_generation=0):
            return Rail(key, key, (media_card(100, "Replacement " + key),), status="content")

        self.providers.load_discovery = discovery
        self.window.onClick(more)

        selected_rail = self.window.controller.rails[self.window.controller.section_index]
        self.assertEqual(selected_rail.key, "top_rated_movies")

    def test_search_utility_back_restores_search_selection_then_back_continues(self):
        for layout in ("combined", "separated"):
            with self.subTest(layout=layout):
                self.setUp()
                if layout == "separated":
                    self.providers.search_menu = lambda: (_ for _ in ()).throw(WebshareError("offline"))
                self.open_search()
                real = self.window._window
                target = next(
                    (section, index)
                    for section, rail in enumerate(self.window.controller.rails)
                    for index, card in enumerate(rail.cards)
                    if card.media == "queue"
                )
                utility_control = real._grid_control_for_target(*target)
                self.assertIsNotNone(utility_control)
                real.setFocusId(utility_control)
                self.assertEqual(
                    (self.window.controller.section_index, self.window.controller.card_index), target,
                )

                self.window.onClick(utility_control)
                self.assertEqual(self.window.screen, "queue")
                self.window.onAction(mock.Mock(getId=lambda: 10))

                self.assertEqual(self.window.screen, "search")
                self.assertEqual(self.window.controller.hero.media, "queue")
                self.assertEqual(
                    (self.window.controller.section_index, self.window.controller.card_index), target,
                )
                self.assertEqual(
                    self.window._grid_renderer.slot_target(self.window.getFocusId()), target,
                )

                self.window.onAction(mock.Mock(getId=lambda: 10))

                self.assertEqual(self.window.screen, "home")

    def test_navigation_utility_back_retains_top_level_home_convention(self):
        for control_id, screen in ((2006, "queue"), (2007, "history")):
            with self.subTest(screen=screen):
                self.setUp()
                self.window.doModal()
                self.window.onClick(control_id)
                self.assertEqual(self.window.screen, screen)

                self.window.onAction(mock.Mock(getId=lambda: 10))

                self.assertEqual(self.window.screen, "home")

    def test_queue_history_settings_are_visible_arrow_targets(self):
        self.window.doModal()
        for control_id in (2006, 2007, 2008):
            self.assertTrue(self.window.getControl(control_id).visible)
            self.window.getControl(control_id).setVisible(False)
        self.window._update_navigation()
        for control_id in (2006, 2007, 2008):
            self.assertTrue(self.window.getControl(control_id).isVisible())

    def test_native_select_during_loading_does_not_start_another_search(self):
        import threading
        from tests.test_netflix_window import OwnerDrainedWindow

        self.open_search()
        self.providers.runtime.answer = "matrix"
        entered = threading.Event()
        release = threading.Event()
        original = self.providers.webshare_search
        searches = []

        def blocked(*args):
            searches.append(args)
            entered.set()
            if not release.wait(2):
                raise AssertionError("pending search fixture was not released")
            return original(*args)

        self.providers.webshare_search = blocked
        real = self.window._window
        real.onClick(real.getFocusId())
        self.assertTrue(entered.wait(2))
        real.onAction(mock.Mock(getId=lambda: 7))
        self.assertEqual(len(searches), 1)
        self.assertEqual(self.providers.playback_calls, [])
        release.set()
        OwnerDrainedWindow.drain(real)

    def test_remote_arrows_reach_every_top_navigation_item_in_both_directions(self):
        self.window.doModal()
        self.window.setFocusId(2001)
        for expected in (2002, 2003, 2004, 2005, 2009, 2006, 2007, 2008):
            self.window.onAction(mock.Mock(getId=lambda: 2))
            self.assertEqual(self.window.getFocusId(), expected)
        self.window.onAction(mock.Mock(getId=lambda: 2))
        self.assertEqual(self.window.getFocusId(), 2001)
        self.window.onAction(mock.Mock(getId=lambda: 1))
        self.assertEqual(self.window.getFocusId(), 2008)
        for expected in (2007, 2006, 2009, 2005, 2004, 2003, 2002, 2001):
            self.window.onAction(mock.Mock(getId=lambda: 1))
            self.assertEqual(self.window.getFocusId(), expected)

    def test_grid_reaches_show_more_and_returns_by_arrow_and_cta_returns_to_grid(self):
        self.window.doModal()
        self.assertTrue(self.window.getControl(5301).visible)
        self.window.setFocusId(self.window._grid_control_for_target(0, 0))
        self.window.onAction(mock.Mock(getId=lambda: 2))
        self.assertEqual(self.window.getFocusId(), 5601)
        self.window.onAction(mock.Mock(getId=lambda: 2))
        self.assertEqual(self.window.getFocusId(), 5301)
        self.window.onAction(mock.Mock(getId=lambda: 1))
        self.assertEqual(self.window.getFocusId(), 5601)

        self.window.setFocusId(1005)
        self.window.onAction(mock.Mock(getId=lambda: 4))
        self.assertIsNotNone(self.window._grid_renderer.slot_target(self.window.getFocusId()))

    def test_directional_action_focus_skips_hidden_buttons(self):
        self.window.doModal()
        self.window.setFocusId(1005)
        for expected in (1006, 1007, 1009):
            self.window.onAction(mock.Mock(getId=lambda: 2))
            self.assertEqual(self.window.getFocusId(), expected)
        self.window.onAction(mock.Mock(getId=lambda: 1))
        self.window.onAction(mock.Mock(getId=lambda: 1))
        self.window.onAction(mock.Mock(getId=lambda: 1))
        self.assertEqual(self.window.getFocusId(), 1005)

    def test_transport_failure_notifies_and_retains_detail(self):
        self.open_file()
        self.providers.webshare.queue_file.side_effect = WebshareError("synthetic unavailable")
        self.window.onClick(1008)
        self.assertEqual(len(self.providers.runtime.notifications), 1)
        self.assertEqual(self.window.screen, "detail")
        self.assertFalse(self.window.closed)

    def test_watched_moves_focus_from_the_hidden_button_to_a_visible_action(self):
        self.window.doModal()
        self.window.onClick(2004)
        self.window.onFocus(5001)
        self.window.setFocusId(1007)
        self.window.onClick(1007)
        self.assertIn(self.window.getFocusId(), self.window._visible_actions)
        self.assertTrue(self.window.getControl(self.window.getFocusId()).visible)

    def test_removing_last_collection_card_does_not_leave_focus_on_a_hidden_action(self):
        self.window.doModal()
        self.window.onClick(2006)
        original_collection = self.providers.webshare_collection

        def collection(kind):
            result = original_collection(kind)
            return result.__class__(result.key, result.title, (), status="content")

        self.window._window._open_detail(self.window.controller.hero)
        self.providers.webshare_collection = collection
        self.window.setFocusId(1008)
        self.window.onClick(1008)
        self.assertEqual(self.window.getFocusId(), 2001)
        self.assertFalse(self.window.getControl(1008).visible)

    def test_focus_fallback_does_not_require_a_python_visible_attribute(self):
        self.window.doModal()
        self.window.onClick(2004)
        self.window.onFocus(5001)
        self.window.setFocusId(1007)
        self.window.controls[1007] = KodiOnlyControl(1007)
        self.window._position_grid_hero()
        self.window.onClick(1007)
        self.assertIn(self.window.getFocusId(), self.window._visible_actions)

    def test_empty_collection_focus_does_not_require_a_list_visible_attribute(self):
        self.window.doModal()
        self.window.onClick(2006)
        original_collection = self.providers.webshare_collection
        self.providers.webshare_collection = lambda kind: original_collection(kind).__class__(kind, kind, (), status="content")
        self.window._window._open_detail(self.window.controller.hero)
        self.window.setFocusId(1008)
        self.window.controls[5001] = KodiOnlyControl(5001)
        self.window.onClick(1008)
        self.assertEqual(self.window.getFocusId(), 2001)

    def test_native_action_and_click_do_not_duplicate_trailer_handoff(self):
        self.window.doModal()
        original_trailer = self.providers.trailer_action
        reentered = [False]

        def trailer(card):
            if not reentered[0]:
                reentered[0] = True
                self.window.onClick(1009)
            return original_trailer(card)

        self.providers.trailer_action = trailer
        self.window.setFocusId(1009)
        self.window.onClick(1009)
        self.window.onAction(mock.Mock(getId=lambda: 7))
        self.assertEqual(self.providers.runtime.builtins.count(
            "RunPlugin(" + BASE + "?action=tmdb_trailer&media=movie&id=1)"
        ), 1)

    def test_watched_focus_recovery_overrides_an_inadvertent_row_focus(self):
        self.window.doModal()
        self.window.onClick(2004)
        self.window.onClick(5001)
        original_mark = self.providers.mark_watched

        def mark(media_id, category):
            result = original_mark(media_id, category)
            self.window.setFocusId(5001)
            return result

        self.providers.mark_watched = mark
        self.window.setFocusId(1007)
        self.window.onClick(1007)
        self.assertIn(self.window.getFocusId(), self.window._visible_actions)
        self.assertFalse(self.window.closed)

    def test_watched_uses_nearest_surviving_card_instead_of_first(self):
        self.window.doModal()
        self.window.onClick(2004)
        self.window.getControl(5001).selectItem(1)
        self.window.onFocus(5001)
        self.assertEqual(self.window.controller.hero.media_id, 2)
        self.providers.watchlist_values = [self.providers.watchlist_values[0]]
        self.window.onClick(1007)
        self.assertEqual(self.window.controller.hero.media_id, 1)
        self.providers.watchlist_values = []
        self.window.onClick(1007)
        self.assertEqual(self.window.controller.hero.media_id, 3)
        self.assertFalse(self.window.closed)

    def test_focus_restores_to_nearest_card_after_mutation(self):
        self.open_file()
        searches_before = len(self.providers.searches)
        self.window.onClick(1008)
        self.assertEqual(self.window.screen, "files")
        self.assertEqual(len(self.providers.searches), searches_before)
        self.assertFalse(self.window.closed)
        self.assertIsNotNone(self.window.controller.hero)

    def test_missing_revealed_slot_restores_visible_replacement_after_notification(self):
        real = self.window._window
        real.initialized = True
        real.screen = "movies"
        real._reset_rails([Rail(
            "popular_movies", "Movies",
            (media_card(1, "Missing"), media_card(2, "Replacement")), status="content",
        )])
        real.setFocusId(real._grid_control_for_target(0, 0))
        replacement_focus = real._grid_control_for_target(0, 1)
        original_fully_visible = real._grid_slot_fully_visible

        def selected_slot_is_not_fully_visible(control_id):
            if real._grid_renderer.slot_target(control_id) == (0, 0):
                return False
            return original_fully_visible(control_id)

        real._grid_slot_fully_visible = selected_slot_is_not_fully_visible

        real.setFocusId(59999)

        self.assertEqual(real.getFocusId(), replacement_focus)
        self.assertEqual((real.controller.section_index, real.controller.card_index), (0, 1))
        self.assertEqual(real.hero.media_id, 2)
        self.assertEqual(real._grid_renderer.slot_target(real.getFocusId()), (0, 1))
        self.assertTrue(original_fully_visible(replacement_focus))

    def test_same_slot_user_navigation_wins_over_stale_read_identity(self):
        import threading

        real = self.window._window
        self.addCleanup(real.close_resources)
        real.initialized = True
        real.screen = "movies"
        real._grid_reads_enabled = False
        original = media_card(1, "Original")
        newer = media_card(2, "Newer user selection")
        real._reset_rails([
            Rail("popular_movies", "Popular", (original,), status="content"),
            Rail("top_rated_movies", "Top", (newer,), status="content"),
        ])
        control = real._grid_control_for_target(0, 0)
        real.setFocusId(control)
        started = threading.Event()
        release = threading.Event()

        def load(source, retry_generation=0):
            started.set()
            if not release.wait(2):
                raise AssertionError("pending identity read was not released")
            return Rail(source, source, (original,), status="content")

        self.providers.load_discovery = load
        self.assertTrue(real._begin_nocturne_read(
            "discovery", ("popular_movies", 0, "Popular"), (0,),
        ))
        sequence = real._nocturne_active_intent.sequence
        self.assertTrue(started.wait(2))
        worker = next(
            worker for worker in real._operation_coordinator.workers
            if worker.name.endswith("-" + str(sequence))
        )

        real.setFocusId(2002)
        rebound = real._grid_control_for_target(1, 0)
        self.assertEqual(rebound, control)
        real.setFocusId(rebound)
        real.setFocusId(2002)
        real.setFocusId(rebound)
        self.assertIs(real.hero, newer)
        self.assertEqual(real._grid_renderer.slot_target(control), (1, 0))

        release.set()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        real.setFocusId(59999)

        self.assertIs(real.hero, newer)
        self.assertEqual((real.controller.section_index, real.controller.card_index), (1, 0))
        self.assertEqual(real._grid_renderer.slot_target(real.getFocusId()), (1, 0))
        self.assertEqual(real.getFocusId(), real._grid_control_for_target(1, 0))

    def test_grouped_read_same_slot_user_navigation_preserves_new_identity(self):
        import threading

        real = self.window._window
        self.addCleanup(real.close_resources)
        real.initialized = True
        real.screen = "home"
        real._grid_reads_enabled = False
        original = media_card(1, "Grouped original")
        newer = media_card(2, "Grouped newer user selection")
        real._reset_rails([
            Rail("watchlist_movies", "Watchlist movies", (original,), status="cache"),
            Rail("watchlist_shows", "Watchlist shows", (media_card(3, "Watchlist show"),), status="cache"),
            Rail("popular_movies", "Popular movies", (media_card(4, "Popular movie"),), status="content"),
            Rail("popular_shows", "Popular shows", (newer,), status="content"),
        ])
        control = real._grid_control_for_target(0, 0)
        real.setFocusId(control)
        started = threading.Event()
        release = threading.Event()

        def preview(category):
            started.set()
            if not release.wait(2):
                raise AssertionError("pending grouped preview was not released")
            if category == "movies":
                return Rail("watchlist_movies", "Watchlist movies", (original,), status="cache")
            return Rail(
                "watchlist_shows", "Watchlist shows", (media_card(3, "Watchlist show"),), status="cache",
            )

        self.providers.read_watchlist_preview = preview
        self.assertTrue(real._begin_nocturne_read(
            "previews",
            (
                "home", "watchlist_movies", "watchlist_shows", "popular_movies",
                "Watchlist movies", "Watchlist shows", "Popular movies",
            ),
            (0, 1, 2),
        ))
        sequence = real._nocturne_active_intent.sequence
        self.assertTrue(started.wait(2))
        worker = next(
            worker for worker in real._operation_coordinator.workers
            if worker.name.endswith("-" + str(sequence))
        )

        real.setFocusId(2001)
        rebound = real._grid_control_for_target(3, 0)
        self.assertEqual(rebound, control)
        real.setFocusId(rebound)
        real.setFocusId(2001)
        real.setFocusId(rebound)
        self.assertIs(real.hero, newer)
        self.assertEqual(real._grid_renderer.slot_target(control), (3, 0))

        release.set()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        real.setFocusId(59999)

        self.assertIs(real.hero, newer)
        self.assertEqual((real.controller.section_index, real.controller.card_index), (3, 0))
        self.assertEqual(real._grid_renderer.slot_target(real.getFocusId()), (3, 0))
        self.assertEqual(real.getFocusId(), real._grid_control_for_target(3, 0))

    def test_reverse_rail_completion_preserves_visible_selection(self):
        import threading

        real = self.window._window
        self.addCleanup(real.close_resources)
        real.initialized = True
        real.screen = "movies"
        real._grid_reads_enabled = False
        popular = tuple(media_card(100 + index, "Popular {0}".format(index)) for index in range(8))
        top_rated = tuple(media_card(200 + index, "Top {0}".format(index)) for index in range(8))
        real._reset_rails([
            Rail("popular_movies", "Popular", popular, status="content"),
            Rail("top_rated_movies", "Top rated", top_rated, status="content"),
        ])
        focus = real._grid_control_for_target(0, 7)
        real.setFocusId(focus)
        self.assertIs(real.hero, popular[7])

        started = {source: threading.Event() for source in ("popular_movies", "top_rated_movies")}
        release = {source: threading.Event() for source in started}
        cards = {"popular_movies": popular, "top_rated_movies": top_rated}

        def load(source, retry_generation=0):
            started[source].set()
            if not release[source].wait(2):
                raise AssertionError("controlled discovery read was not released")
            return Rail(source, source, cards[source], status="content")

        self.providers.load_discovery = load
        self.assertTrue(real._begin_nocturne_read(
            "discovery", ("popular_movies", 0, "Popular"), (0,),
        ))
        popular_sequence = real._nocturne_active_intent.sequence
        self.assertTrue(real._begin_nocturne_read(
            "discovery", ("top_rated_movies", 0, "Top rated"), (1,),
        ))
        top_sequence = real._nocturne_active_intent.sequence
        self.assertTrue(started["popular_movies"].wait(2))
        self.assertTrue(started["top_rated_movies"].wait(2))
        workers = {
            int(worker.name.rsplit("-", 1)[1]): worker
            for worker in real._operation_coordinator.workers
        }

        def assert_visible_identity():
            selected = (real.controller.section_index, real.controller.card_index)
            focused = real.getFocusId()
            self.assertEqual(real._grid_renderer.slot_target(focused), selected)
            self.assertIs(real.hero, real.controller.rails[selected[0]].cards[selected[1]])
            self.assertEqual(real.getControl(focused).label, real.hero.title)
            self.assertTrue(real._grid_slot_fully_visible(focused))

        release["top_rated_movies"].set()
        workers[top_sequence].join(2)
        self.assertFalse(workers[top_sequence].is_alive())
        real.setFocusId(59999)
        assert_visible_identity()

        release["popular_movies"].set()
        workers[popular_sequence].join(2)
        self.assertFalse(workers[popular_sequence].is_alive())
        real.setFocusId(59999)
        assert_visible_identity()
        self.assertEqual((real.controller.section_index, real.controller.card_index), (0, 7))
        self.assertEqual((real.hero.media, real.hero.media_id), ("movie", 107))
        self.assertEqual(real.hero.title, "Popular 7")

    def test_navigation_focus_survives_movies_series_search_and_watchlist_load(self):
        for navigation, screen in ((2002, "movies"), (2003, "shows"), (2005, "search"), (2004, "watchlist")):
            with self.subTest(navigation=navigation):
                self.setUp()
                self.window.doModal()
                self.window.setFocusId(navigation)

                self.window.onClick(navigation)

                self.assertEqual(self.window.screen, screen)
                self.assertEqual(self.window.getFocusId(), navigation)
                self.assertNotEqual(self.window.getFocusId(), 59999)

    def test_cta_focus_survives_load_when_action_remains(self):
        self.providers.files = (file_card("first"), file_card("second"))
        self.window.doModal()
        self.window.onClick(2007)
        self.window._window._open_detail(self.window.controller.hero)
        original_remove = self.providers.webshare.remove_history

        def remove_history(token, ident):
            result = original_remove(token, ident)
            if result:
                self.providers.files = self.providers.files[1:]
            return result

        self.providers.webshare.remove_history = remove_history
        self.window.setFocusId(1009)

        self.window.onClick(1009)

        self.assertTrue(self.window.getControl(1009).visible)
        self.assertIn(1009, self.window._visible_actions)
        self.assertEqual(self.window.getFocusId(), 1009)
        self.assertEqual(self.window.hero.media_id, "second")

    def test_removed_card_and_short_last_row_choose_nearest_visible_identity(self):
        real = self.window._window
        real.initialized = True
        real.screen = "movies"
        original = tuple(media_card(index, "Card {0}".format(index)) for index in range(8))
        selected = original[7]
        cases = (
            ("moved", original[1:] + (media_card(8, "Replacement"),), selected, 6),
            ("removed", original[:7], original[6], 6),
        )
        for name, replacement, expected, expected_index in cases:
            with self.subTest(name=name):
                real._reset_rails([Rail("popular_movies", "Movies", original, status="content")])
                focus = real._grid_control_for_target(0, 7)
                real.setFocusId(focus)
                self.assertIs(real.hero, selected)

                real._present_rail(
                    0, Rail("popular_movies", "Movies", replacement, status="content"), focus,
                    focused_target=(0, 7),
                )

                self.assertIs(real.hero, expected)
                self.assertEqual((real.controller.section_index, real.controller.card_index), (0, expected_index))
                self.assertEqual(real._grid_renderer.slot_target(real.getFocusId()), (0, expected_index))
                self.assertEqual(real.getControl(real.getFocusId()).label, expected.title)
                self.assertTrue(real._grid_slot_fully_visible(real.getFocusId()))

    def test_first_empty_status_up_skips_to_navigation(self):
        real = self.window._window
        real.initialized = True
        real.screen = "movies"
        real._reset_rails([
            Rail("top_rated_movies", "Empty", status="content"),
            Rail("popular_movies", "Movies", (media_card(1, "Visible"),), status="content"),
        ])
        status = real._grid_control_for_target(0, 0)
        self.assertIn(status, range(5650, 5656))
        real.setFocusId(status)

        real.onAction(mock.Mock(getId=lambda: 3))

        self.assertEqual(real.getFocusId(), 2002)
        self.assertNotEqual(real.getFocusId(), status)

    def test_utility_card_without_cta_up_reaches_navigation(self):
        self.open_search()
        utility = next(
            index for index, card in enumerate(self.window.controller.rails[0].cards)
            if card.media == "queue"
        )
        self.window.getControl(5001).selectItem(utility)
        self.window.onFocus(5001)
        self.assertEqual(self.window.hero.media, "queue")
        self.assertEqual(self.window._visible_actions, [])

        self.window.onAction(mock.Mock(getId=lambda: 3))

        self.assertEqual(self.window.getFocusId(), 2005)

    def test_first_visible_card_still_reveals_hero_then_cta_then_navigation(self):
        real = self.window._window
        real.initialized = True
        real.screen = "movies"
        real._reset_rails([
            Rail("popular_movies", "Movies", tuple(
                media_card(index, "Card {0}".format(index)) for index in range(8)
            ), status="content"),
            Rail("top_rated_movies", "Top", tuple(
                media_card(20 + index, "Top {0}".format(index)) for index in range(8)
            ), status="content"),
        ])
        real._apply_grid_target((1, 7))
        real._reconcile_grid_focus(1)
        for unused in range(12):
            if (real.controller.section_index, real.controller.card_index) == (0, 0):
                break
            real.onAction(mock.Mock(getId=lambda: 3))

        self.assertEqual((real.controller.section_index, real.controller.card_index), (0, 0))
        self.assertEqual(real._grid_offset, 0)
        self.assertTrue(real.getControl(1002).visible)
        real.onAction(mock.Mock(getId=lambda: 3))
        self.assertEqual(real.getFocusId(), 1005)
        self.assertTrue(real.getControl(1002).visible)
        real.onAction(mock.Mock(getId=lambda: 3))
        self.assertEqual(real.getFocusId(), 2002)
        self.assertTrue(real.getControl(1002).visible)

    def test_empty_and_error_collections_restore_focus_after_sentinel_for_all_arrows(self):
        for status in ("empty", "error"):
            for collection, navigation in (("queue", 2006), ("history", 2007)):
                with self.subTest(status=status, collection=collection):
                    self.setUp()
                    self.providers.files = () if status == "empty" else self.providers.files
                    if status == "error":
                        self.providers.webshare_collection = lambda kind: (_ for _ in ()).throw(
                            WebshareError("offline")
                        )
                    self.window.doModal()
                    self.window.onClick(navigation)
                    real = self.window._window
                    stable_focus = real.getFocusId()
                    if status == "empty":
                        self.assertEqual(stable_focus, 2001)
                    else:
                        self.assertIn(stable_focus, range(5650, 5656))
                    selected = (
                        self.window.controller.section_index,
                        self.window.controller.card_index,
                    )

                    for action_id in (3, 4, 1, 2):
                        with self.subTest(status=status, collection=collection, action_id=action_id):
                            real.setFocusId(stable_focus)
                            real.setFocusId(59999)
                            self.assertEqual(real.getFocusId(), stable_focus)

                            real.onAction(mock.Mock(getId=lambda: action_id))

                            focus = real.getFocusId()
                            self.assertNotEqual(focus, 59999)
                            target = self.window._grid_renderer.slot_target(focus)
                            current = (
                                self.window.controller.section_index,
                                self.window.controller.card_index,
                            )
                            self.assertEqual(current, selected)
                            if target is not None:
                                self.assertEqual(target, current)
                                selected_control = self.window._grid_control_for_target(*current)
                                self.assertEqual(
                                    self.window._grid_renderer.slot_target(selected_control), current,
                                )

    def test_failed_playback_restores_file_after_sentinel(self):
        from yawsp_app.runtime import PlaybackResult

        self.open_search()
        self.providers.runtime.answer = "matrix"
        self.window.onClick(5001)
        real = self.window._window
        file_focus = real.getFocusId()
        file_target = self.window._grid_renderer.slot_target(file_focus)
        attempts = []

        def failed_playback(ident, name):
            attempts.append((ident, name))
            return PlaybackResult(False, ListItem(name))

        self.providers.webshare_playback = failed_playback

        real.onClick(file_focus)
        for worker in real._operation_coordinator.workers:
            worker.join(2)
            self.assertFalse(worker.is_alive())
        real.setFocusId(59999)

        self.assertEqual(real.getFocusId(), file_focus)
        self.assertEqual(self.window._grid_renderer.slot_target(file_focus), file_target)
        self.assertEqual(
            (self.window.controller.section_index, self.window.controller.card_index), file_target,
        )
        self.assertIsNone(self.window.destination)
        self.assertEqual(real.closed_by_kodi, 0)

        real.onAction(mock.Mock(getId=lambda: 2))
        self.assertEqual(real.getFocusId(), file_focus)
        self.window.onAction(mock.Mock(getId=lambda: 7))

        self.assertEqual(attempts, [("file-1", "Film.mkv")] * 2)
        self.assertEqual(real.getFocusId(), file_focus)
        self.assertIsNone(self.window.destination)

    def test_notification_restore_does_not_reapply_stable_focus_side_effects(self):
        self.open_file()
        real = self.window._window
        stable_focus = real.getFocusId()
        self.assertEqual(stable_focus, 1005)
        real._grid_offset = 137

        real.setFocusId(59999)

        self.assertEqual(real.getFocusId(), stable_focus)
        self.assertEqual(real._grid_offset, 137)

    def test_notification_during_init_and_after_close_is_safe(self):
        real = self.window._window
        real.setFocusId(59999)
        self.assertEqual(real._operation_coordinator._seen_keys, set())
        self.assertEqual(real._operation_coordinator.workers, ())

        self.window.doModal()
        seen = tuple(real._operation_coordinator._seen_keys)
        real.setFocusId(59999)
        self.assertEqual(tuple(real._operation_coordinator._seen_keys), seen)
        self.assertNotEqual(real.getFocusId(), 59999)

        drain = mock.Mock(wraps=real._drain_nocturne_operations)
        real._drain_nocturne_operations = drain
        real.close_resources()
        real.setFocusId(59999)

        drain.assert_not_called()
        self.assertTrue(real.closed)
        self.assertEqual(tuple(real._operation_coordinator._seen_keys), seen)

    def test_hidden_scrollbar_lease_restores_selected_grid_fallback(self):
        self.window.initialized = True
        self.window._reset_rails([Rail(
            "popular_movies", "Movies",
            tuple(media_card(index, "Card {0}".format(index)) for index in range(36)),
            status="content",
        )])
        real = self.window._window
        selected = (self.window.controller.section_index, self.window.controller.card_index)
        fallback = self.window._grid_control_for_target(*selected)
        self.assertIsNotNone(fallback)
        real.setFocusId(5703)
        self.assertGreater(real._grid_renderer.max_offset, 0)
        self.assertTrue(real.getControl(5703).isVisible())
        drain = real._operation_coordinator.drain

        def drain_and_hide_scrollbar():
            outcomes = drain()
            real.controller.replace_rail(Rail(
                "popular_movies", "Movies", (media_card(1, "Only card"),), status="content",
            ))
            real.controller.focus(0, 0)
            real._synchronize_rail_slots(start=0)
            real._grid_offset = 0
            real._render_rail_controls()
            return outcomes

        real._operation_coordinator.drain = drain_and_hide_scrollbar
        real.setFocusId(59999)

        self.assertFalse(real.getControl(5703).isVisible())
        self.assertEqual(real._grid_renderer.max_offset, 0)
        self.assertEqual(real.getFocusId(), fallback)
        self.assertEqual(self.window._grid_renderer.slot_target(real.getFocusId()), selected)

    def test_user_focus_during_drain_wins_over_stale_lease(self):
        self.window.doModal()
        real = self.window._window
        real.setFocusId(2001)
        drain = real._operation_coordinator.drain
        calls = []

        def drain_with_new_user_focus():
            calls.append("drain")
            outcomes = drain()
            real.setFocusId(1005)
            return outcomes

        real._operation_coordinator.drain = drain_with_new_user_focus
        real.setFocusId(59999)

        self.assertEqual(calls, ["drain"])
        self.assertEqual(real.getFocusId(), 1005)
        self.assertIn(real.getFocusId(), real._visible_actions)

    def test_enter_on_file_loading_does_not_open_dialog_or_start_search(self):
        import threading

        self.open_search()
        self.providers.runtime.answer = "matrix"
        real = self.window._window
        started = threading.Event()
        second_started = threading.Event()
        release = threading.Event()
        searches = []

        def blocked(what, offset=0, category=None, sort=None):
            searches.append((what, offset, category, sort))
            started.set()
            if len(searches) == 2:
                second_started.set()
            if not release.wait(2):
                raise AssertionError("pending file search was not released")
            return SearchResult(self.providers.files, len(self.providers.files), None, None)

        self.providers.webshare_search = blocked
        workers_before = set(real._operation_coordinator.workers)
        try:
            real.onClick(real.getFocusId())
            self.assertTrue(started.wait(2))
            new_workers = set(real._operation_coordinator.workers) - workers_before
            for worker in new_workers:
                if worker.name.startswith("Nocturne-webshare_history_mutate-"):
                    worker.join(2)
                    self.assertFalse(worker.is_alive())
            initial_workers = {worker for worker in new_workers if worker.is_alive()}
            self.assertEqual(len(initial_workers), 1)
            self.assertEqual(real.controller.rails[0].status, "loading")

            ask_before = list(self.providers.runtime.ask_calls)
            real.setFocusId(real._grid_control_for_target(0, 0))
            real._remote_router.cancel_select_echo()
            real.onAction(mock.Mock(getId=lambda: 7))

            current_workers = {
                worker
                for worker in set(real._operation_coordinator.workers) - workers_before
                if worker.is_alive()
            }
            if len(current_workers) > 1:
                self.assertTrue(second_started.wait(2))
            self.assertEqual(len(current_workers), 1)
            self.assertEqual(searches, [("matrix", 0, None, None)])
            self.assertEqual(self.providers.playback_calls, [])
        finally:
            release.set()
            OwnerDrainedWindow.drain(real)
        self.assertEqual(self.providers.runtime.ask_calls, ask_before)

    def test_search_menu_error_has_working_retry_and_live_utility_cards(self):
        original_menu = self.providers.search_menu
        failing = [True]
        attempts = []

        def search_menu():
            attempts.append("search")
            if failing[0]:
                raise WebshareError("offline search menu")
            return original_menu()

        self.providers.search_menu = search_menu
        self.open_search()
        self.assertEqual(self.window.controller.rails[0].status, "error")

        utility_section, utility_index = next(
            (section, index)
            for section, rail in enumerate(self.window.controller.rails)
            for index, card in enumerate(rail.cards)
            if card.media == "queue"
        )
        utility_control = self.window._grid_control_for_target(utility_section, utility_index)
        self.window.onClick(utility_control)
        self.assertEqual(self.window.screen, "queue")

        self.window.onClick(2005)
        self.assertEqual(self.window.controller.rails[0].status, "error")
        retry_control = self.window._grid_control_for_target(0, 0)
        command = self.window._remote_router.route_grid_activation(
            retry_control, self.window._presentation_route_state(retry_control),
        )
        self.assertEqual(command.kind, "RETRY")
        failing[0] = False
        self.window.onClick(retry_control)

        self.assertEqual(self.window.screen, "search")
        self.assertEqual(self.window.controller.rails[0].status, "content")
        self.assertIn("new_query", {card.media for card in self.window.controller.rails[0].cards})
        utility_rail = next(rail for rail in self.window.controller.rails if rail.key == "search_utilities")
        self.assertEqual(utility_rail.status, "content")
        self.assertEqual({card.media for card in utility_rail.cards}, {"queue", "history", "settings"})
        self.assertEqual(attempts, ["search", "search", "search"])

    def test_retry_preserves_query_offset_category_sort_and_collection(self):
        for source in ("files", "queue", "history"):
            with self.subTest(source=source):
                self.setUp()
                self.window.doModal()
                if source == "files":
                    original = self.providers.webshare_search
                    attempts = []

                    def flaky(what, offset=0, category=None, sort=None):
                        attempts.append((what, offset, category, sort))
                        if len(attempts) == 1:
                            raise WebshareError("offline query")
                        return original(what, offset, category, sort)

                    self.providers.webshare_search = flaky
                    self.window.search_category = "videos"
                    self.window.search_sort = "largest"
                    self.window._show_webshare_results("Duna", offset=500)
                else:
                    original = self.providers.webshare_collection
                    attempts = []

                    def flaky_collection(kind):
                        attempts.append(kind)
                        if len(attempts) == 1:
                            raise WebshareError("offline collection")
                        return original(kind)

                    self.providers.webshare_collection = flaky_collection
                    self.window.onClick(2006 if source == "queue" else 2007)

                retry_control = self.window._grid_control_for_target(0, 0)
                command = self.window._remote_router.route_grid_activation(
                    retry_control, self.window._presentation_route_state(retry_control),
                )
                self.assertEqual(command.kind, "RETRY")
                self.window.onClick(retry_control)

                expected = ("Duna", 500, "videos", "largest") if source == "files" else source
                self.assertEqual(attempts, [expected, expected])
                self.assertEqual(self.window.controller.rails[0].status, "content")
                if source == "files":
                    self.assertEqual(
                        self.providers.searches[-1], ("Duna", 500, "videos", "largest"),
                    )
                else:
                    self.assertEqual(self.providers.collection_calls, [source])

    def test_retry_reloads_only_failed_rail_preserving_successful_rails(self):
        original_preview = self.providers.read_watchlist_preview
        preview_calls = []
        failed = [False]

        def preview(category):
            preview_calls.append(category)
            if category == "movies" and not failed[0]:
                failed[0] = True
                return Rail("watchlist_movies", "Moje filmy", status="error", error="Chyba")
            return original_preview(category)

        self.providers.read_watchlist_preview = preview
        self.window.doModal()
        self.assertEqual(self.window.controller.rails[0].status, "error")
        successful_shows = self.window.controller.rails[1]
        successful_popular = self.window.controller.rails[2]
        discovery_before = [call for call in self.providers.calls if call[0] == "discover"]
        preview_calls.clear()

        retry_control = self.window._grid_control_for_target(0, 0)
        command = self.window._remote_router.route_grid_activation(
            retry_control, self.window._presentation_route_state(retry_control),
        )
        self.assertEqual(command.kind, "RETRY")
        self.window.onClick(retry_control)

        self.assertEqual(preview_calls, ["movies"])
        self.assertEqual([call for call in self.providers.calls if call[0] == "discover"], discovery_before)
        self.assertIs(self.window.controller.rails[1], successful_shows)
        self.assertIs(self.window.controller.rails[2], successful_popular)
        self.assertEqual(self.window.controller.rails[0].status, "cache")

    def test_empty_query_and_empty_collection_follow_distinct_activation_roles(self):
        real = self.window._window
        real.initialized = True
        real.screen = "files"
        real._reset_rails([Rail("files", "No results", status="content")])
        query_control = real._grid_control_for_target(0, 0)
        real.setFocusId(query_control)
        query_command = real._remote_router.route_grid_activation(
            query_control, real._presentation_route_state(query_control),
        )

        self.assertEqual(query_command.kind, "EMPTY_QUERY")
        self.providers.runtime.answer = None
        real.onAction(mock.Mock(getId=lambda: 7))
        self.assertEqual(self.providers.runtime.ask_calls, [("", "Nové hledání")])
        self.assertEqual(self.providers.searches, [])

        real.screen = "queue"
        real._reset_rails([Rail("queue", "Queue", status="content")])
        empty_control = real._grid_control_for_target(0, 0)
        real.setFocusId(empty_control)
        empty_command = real._remote_router.route_grid_activation(
            empty_control, real._presentation_route_state(empty_control),
        )

        self.assertEqual(empty_command.kind, "NOP")
        asks_before = list(self.providers.runtime.ask_calls)
        real.onAction(mock.Mock(getId=lambda: 7))
        self.assertEqual(self.providers.runtime.ask_calls, asks_before)
        self.assertEqual(self.providers.collection_calls, [])
        self.assertEqual(real.controller.rails[0].status, "content")


class DeterministicRemoteMatrixTests(unittest.TestCase):
    """Seeded remote journeys through the real WindowXML/native-router adapter."""

    NAVIGATION = (
        (2001, "home"), (2002, "movies"), (2003, "shows"),
        (2004, "watchlist"), (2005, "search"),
        (2006, "queue"), (2007, "history"),
    )

    def setUp(self):
        self._replace_window()

    def _replace_window(self):
        previous = getattr(self, "real", None)
        if previous is not None:
            previous.close_resources()
        self.providers = WebshareProviders()
        self.providers.files = tuple(
            file_card("matrix-{0}".format(index), "Matrix {0}.mkv".format(index))
            for index in range(19)  # a partial final file row, not a whole slot page
        )
        self.providers.following = None
        self.providers.runtime.answer = "Seeded matrix"
        self.menu_calls = []
        original_menu = self.providers.search_menu

        def search_menu():
            self.menu_calls.append("search")
            return original_menu()

        self.providers.search_menu = search_menu
        self.xbmcgui = mock.Mock(WindowXML=WindowXML, ListItem=ListItem)
        self.window = create_window(Addon(), providers=self.providers, gui=self.xbmcgui)
        self.real = self.window._window
        self.addCleanup(self.real.close_resources)
        self.inputs = set()
        self.screens = set()
        self.steps = 0

    @staticmethod
    def _native_action(action_id):
        return mock.Mock(getId=lambda: action_id)

    def _effects(self):
        return {
            "queries": len(self.providers.searches),
            "plays": len(self.providers.playback_calls),
            "mutations": len(self.providers.mutations),
            "asks": len(self.providers.runtime.ask_calls),
            "menus": len(self.menu_calls),
            "collections": len(self.providers.collection_calls),
            "provider_calls": len(self.providers.calls),
        }

    def _assert_stable(self, allow_pending=False):
        real = self.real
        self.assertFalse(real.closed)
        focus = real.getFocusId()
        self.assertIs(type(focus), int)
        self.assertGreater(focus, 0)
        self.assertNotEqual(focus, 59999)
        state = real._presentation_route_state(focus)
        visible_controls = set(state.grid_targets.slots)
        visible_controls.update(state.navigation_targets.visible)
        visible_controls.update(state.action_targets.visible)
        visible_controls.update(state.more_targets)
        if real.getControl(5703).isVisible():
            visible_controls.add(5703)
        self.assertIn(focus, visible_controls)
        is_visible = getattr(real.getControl(focus), "isVisible", None)
        if callable(is_visible):
            self.assertTrue(is_visible())

        selected = state.selected_target
        section, card_index = selected
        self.assertTrue(0 <= section < len(real.controller.rails))
        selected_rail = real.controller.rails[section]
        if selected_rail.cards:
            self.assertTrue(0 <= card_index < len(selected_rail.cards))
            self.assertIs(real.controller.hero, selected_rail.cards[card_index])
        focused_target = real._grid_renderer.slot_target(focus)
        if focused_target is not None:
            self.assertEqual(focused_target, selected)
            self.assertIn(focus, state.grid_targets.fully_visible)
            if selected_rail.cards:
                self.assertEqual(real.getControl(focus).label, real.controller.hero.title)
        self.assertLessEqual(len(state.grid_targets.slots), 54)
        self.assertEqual(
            len(set(state.grid_targets.slots.values())), len(state.grid_targets.slots),
        )
        if not allow_pending:
            self.assertFalse(any(
                worker.is_alive() for worker in real._operation_coordinator.workers
            ))
        self.screens.add(real.screen)
        return state

    def _drain(self):
        OwnerDrainedWindow.drain(self.real)
        if not self.real.closed:
            self._assert_stable()

    def _action(self, action_id):
        self.assertLess(self.steps, 400, "seeded remote journey exceeded its deterministic bound")
        self.steps += 1
        self.inputs.add(action_id)
        before = self._effects()
        self.real.onAction(self._native_action(action_id))
        self._drain()
        after = self._effects()
        for key in ("queries", "plays", "mutations"):
            delta = after[key] - before[key]
            if action_id == 7:
                self.assertIn(delta, (0, 1), "duplicate {0} after SELECT".format(key))
            else:
                self.assertEqual(delta, 0, "remote {0} caused {1}".format(action_id, key))
        return before, after

    def _activate_at(self, control_id):
        self.real.setFocusId(control_id)
        self._assert_stable()
        return self._action(7)

    def _sentinel(self, allow_pending=False):
        before = self._effects()
        self.real.setFocusId(59999)
        self._assert_stable(allow_pending=allow_pending)
        after = self._effects()
        self.assertEqual(after, before)

    def _wander(self, seed, count=12):
        rng = random.Random(seed)
        for index in range(count):
            self._action(rng.choice((1, 2, 3, 4, 5, 6, 104, 105)))
            if index % 3 == 2:
                self._sentinel()

    def _navigate(self, control_id, screen):
        self.real.onClick(control_id)
        self._drain()
        self.assertEqual(self.real.screen, screen)
        self.assertEqual(self.real._active_navigation(), control_id)
        self._assert_stable()

    def _focus_card(self, media, rail_key=None):
        target = next(
            (section, index)
            for section, rail in enumerate(self.real.controller.rails)
            for index, card in enumerate(rail.cards)
            if card.media == media and (rail_key is None or rail.key == rail_key)
        )
        control = self.real._focus_grid_route_target(target, direction="down")
        self.assertIsNotNone(control)
        self._drain()
        self.assertEqual(self.real._grid_renderer.slot_target(self.real.getFocusId()), target)
        return control

    def test_seeded_full_navigation_and_terminal_action_matrix(self):
        self.window.doModal()
        for seed, (navigation, screen) in enumerate(self.NAVIGATION, 800):
            with self.subTest(stage="screen-inputs", screen=screen):
                self._navigate(navigation, screen)
                self._wander(seed)
                before = self._effects()
                self._activate_at(navigation)
                after = self._effects()
                self.assertEqual(self.real.screen, screen)
                self.assertGreater(
                    sum(after[key] - before[key] for key in ("menus", "collections", "provider_calls")),
                    0, "actionable navigation SELECT was a no-op on " + screen,
                )
                self.assertEqual(after["queries"], before["queries"])
                self.assertEqual(after["plays"], before["plays"])
                self.assertEqual(after["mutations"], before["mutations"])

        with self.subTest(stage="home-files-back"):
            self._navigate(2001, "home")
            self._wander(899)
            self._focus_card("movie")
            before, after = self._activate_at(self.real.getFocusId())
            self.assertEqual(self.real.screen, "files")
            self.assertEqual(after["queries"] - before["queries"], 1)
            self._wander(900)
            self._action(92)
            self.assertEqual(self.real.screen, "home")

        with self.subTest(stage="movies-files-back"):
            self._navigate(2002, "movies")
            self._wander(910)
            self._focus_card("movie")
            before, after = self._activate_at(self.real.getFocusId())
            self.assertEqual(self.real.screen, "files")
            self.assertEqual(after["queries"] - before["queries"], 1)
            self._wander(911)
            self._action(92)
            self.assertEqual(self.real.screen, "movies")

        with self.subTest(stage="detail-seasons-episodes-files-back-chain"):
            self._navigate(2003, "shows")
            self._wander(920)
            self._focus_card("tvshow")
            self._activate_at(self.real.getFocusId())
            self.assertEqual(self.real.screen, "detail")
            self._wander(921)
            self._activate_at(1005)
            self.assertEqual(self.real.screen, "seasons")
            self._wander(922)
            self._focus_card("season")
            self._activate_at(self.real.getFocusId())
            self.assertEqual(self.real.screen, "episodes")
            self._wander(923)
            for destination in ("seasons", "detail", "shows"):
                self._action(92)
                self.assertEqual(self.real.screen, destination)

            self._focus_card("tvshow")
            self._activate_at(self.real.getFocusId())
            self.assertEqual(self.real.screen, "detail")
            self._activate_at(1005)
            self.assertEqual(self.real.screen, "seasons")
            self._focus_card("season")
            self._activate_at(self.real.getFocusId())
            self.assertEqual(self.real.screen, "episodes")
            before, after = self._activate_at(1005)
            self.assertEqual(self.real.screen, "files")
            self.assertEqual(after["queries"] - before["queries"], 1)
            self._wander(924)
            self._action(92)
            self.assertEqual(self.real.screen, "home")

        with self.subTest(stage="watchlist-files-back"):
            self._navigate(2004, "watchlist")
            self._wander(930)
            self._focus_card("movie", "watchlist_movies")
            self._activate_at(self.real.getFocusId())
            self.assertEqual(self.real.screen, "files")
            self._action(92)
            self.assertEqual(self.real.screen, "watchlist")

        with self.subTest(stage="search-single-query"):
            self._navigate(2005, "search")
            self._wander(940)
            self._focus_card("new_query")
            before, after = self._activate_at(self.real.getFocusId())
            self.assertEqual(self.real.screen, "files")
            self.assertEqual(after["asks"] - before["asks"], 1)
            self.assertEqual(after["queries"] - before["queries"], 1)
            self._action(92)
            self.assertEqual(self.real.screen, "search")

        for navigation, screen, action_control in (
            (2006, "queue", 1008), (2007, "history", 1009),
        ):
            with self.subTest(stage="single-mutation", screen=screen):
                self._navigate(navigation, screen)
                self._wander(950 + navigation)
                before, after = self._activate_at(action_control)
                self.assertEqual(self.real.screen, screen)
                self.assertEqual(after["mutations"] - before["mutations"], 1)
                self.assertEqual(after["plays"], before["plays"])

        with self.subTest(stage="file-playback-and-exact-restore"):
            self._navigate(2005, "search")
            self._wander(970)
            self._focus_card("new_query")
            self._activate_at(self.real.getFocusId())
            self.assertEqual(self.real.screen, "files")
            self._wander(971)
            self._focus_card("file")
            snapshot = self.real.capture_presentation_snapshot()
            before, after = self._activate_at(self.real.getFocusId())
            self.assertEqual(after["plays"] - before["plays"], 1)
            self.assertEqual(after["queries"], before["queries"])
            self.assertEqual(self.real.closed_by_kodi, 1)
            self.assertEqual(self.real.capture_presentation_snapshot(), snapshot)

        self.assertEqual(
            self.screens,
            {"home", "movies", "shows", "watchlist", "search", "queue", "history",
             "detail", "seasons", "episodes", "files"},
        )
        self.assertTrue({1, 2, 3, 4, 5, 6, 7, 92, 104, 105}.issubset(self.inputs))
        self.assertLessEqual(self.steps, 400)

    def test_loading_error_empty_and_partial_activation_matrix(self):
        for source in ("files", "queue", "history"):
            with self.subTest(status="loading", source=source):
                self._replace_window()
                self.window.doModal()
                started = threading.Event()
                release = threading.Event()
                if source == "files":
                    original = self.providers.webshare_search

                    def blocked(*args):
                        started.set()
                        if not release.wait(2):
                            raise AssertionError("pending matrix search was not released")
                        return original(*args)

                    self.providers.webshare_search = blocked
                    self._navigate(2005, "search")
                    self._focus_card("new_query")
                    workers_before = set(self.real._operation_coordinator.workers)
                    self.real.onClick(self.real.getFocusId())
                else:
                    original = self.providers.webshare_collection

                    def blocked(kind):
                        started.set()
                        if not release.wait(2):
                            raise AssertionError("pending matrix collection was not released")
                        return original(kind)

                    self.providers.webshare_collection = blocked
                    workers_before = set(self.real._operation_coordinator.workers)
                    self.real.onClick(2006 if source == "queue" else 2007)
                self.assertTrue(started.wait(2))
                try:
                    self.assertEqual(self.real.controller.rails[0].status, "loading")
                    self._sentinel(allow_pending=True)
                    loading_control = self.real._grid_control_for_target(0, 0)
                    self.real._remote_router.cancel_select_echo()
                    before = self._effects()
                    self.real.setFocusId(loading_control)
                    self.real.onAction(self._native_action(7))
                    after = self._effects()
                    self.assertEqual(after, before)
                    current_workers = set(self.real._operation_coordinator.workers) - workers_before
                    self.assertEqual(len(current_workers), 1)
                finally:
                    release.set()
                self._drain()
                self.assertEqual(self.real.controller.rails[0].status, "content")
                self._wander(1000 + len(source), 6)

        for status in ("error", "empty"):
            for source, navigation in (("queue", 2006), ("history", 2007)):
                with self.subTest(status=status, source=source):
                    self._replace_window()
                    attempts = []

                    def collection(kind):
                        attempts.append(kind)
                        if status == "error" and len(attempts) == 1:
                            raise WebshareError("deterministic matrix failure")
                        return Rail(
                            kind, kind,
                            () if status == "empty" else self.providers.files,
                            status="content",
                        )

                    self.providers.webshare_collection = collection
                    self.window.doModal()
                    self._navigate(navigation, source)
                    status_control = self.real._grid_control_for_target(0, 0)
                    self.real._remote_router.cancel_select_echo()
                    self.real.setFocusId(status_control)
                    command = self.real._remote_router.route_grid_activation(
                        status_control, self.real._presentation_route_state(status_control),
                    )
                    before = self._effects()
                    self._activate_at(status_control)
                    after = self._effects()
                    if status == "error":
                        self.assertEqual(command.kind, "RETRY")
                        self.assertEqual(attempts, [source, source])
                        self.assertEqual(self.real.controller.rails[0].status, "content")
                    else:
                        self.assertEqual(command.kind, "NOP")
                        self.assertEqual(attempts, [source])
                        self.assertEqual(after, before)
                    self.assertEqual(after["plays"], before["plays"])
                    self.assertEqual(after["mutations"], before["mutations"])
                    self._sentinel()

        with self.subTest(status="empty-actionable", source="files"):
            self._replace_window()
            self.providers.files = ()
            self.window.doModal()
            self.window._show_webshare_results("No results")
            empty_control = self.real._grid_control_for_target(0, 0)
            self.real._remote_router.cancel_select_echo()
            self.real.setFocusId(empty_control)
            command = self.real._remote_router.route_grid_activation(
                empty_control, self.real._presentation_route_state(empty_control),
            )
            self.assertEqual(command.kind, "EMPTY_QUERY")
            self.providers.runtime.answer = None
            before, after = self._activate_at(empty_control)
            self.assertEqual(after["asks"] - before["asks"], 1)
            self.assertEqual(after["queries"], before["queries"])
            self.assertEqual(after["plays"], before["plays"])
            self._wander(1100, 6)

    def test_fake_clock_native_absence_early_and_late_select_matrix(self):
        """Fake clocks verify the contract boundary, not universal Kodi event timing."""
        late_destinations = {
            "home": "files", "movies": "files", "shows": "detail",
            "watchlist": "files", "search": "files",
            "queue": "queue", "history": "history",
        }
        for variant in ("absence", "early", "late"):
            for navigation, screen in self.NAVIGATION:
                with self.subTest(variant=variant, screen=screen):
                    self._replace_window()
                    clock = [0.0]
                    self.real._remote_router = RemoteRouter(lambda: clock[0])
                    self.window.doModal()
                    self.providers.runtime.answer = "Late matrix"
                    self.real.onClick(navigation)
                    self._drain()
                    self.assertEqual(self.real.screen, screen)
                    before = self._effects()
                    clock[0] = 0.250 if variant != "early" else 0.249
                    if variant != "absence":
                        self._action(7)
                    after = self._effects()
                    if variant != "late":
                        self.assertEqual(self.real.screen, screen)
                        self.assertEqual(after, before)
                        self._sentinel()
                        continue

                    self.assertEqual(self.real.screen, late_destinations[screen])
                    if screen in ("queue", "history"):
                        self.assertEqual(after["plays"] - before["plays"], 1)
                        self.assertEqual(self.real.closed_by_kodi, 1)
                        self.assertEqual(after["queries"], before["queries"])
                    else:
                        expected_queries = 0 if screen == "shows" else 1
                        self.assertEqual(after["queries"] - before["queries"], expected_queries)
                        self.assertEqual(after["plays"], before["plays"])
                        self._assert_stable()
                    self.assertEqual(after["mutations"], before["mutations"])

    def test_single_read_preserves_newer_off_grid_focus_after_notification(self):
        for destination in (2002, 1005):
            with self.subTest(destination=destination):
                self._replace_window()
                real = self.real
                real.initialized = True
                real.screen = "movies"
                real._grid_reads_enabled = False
                original = media_card(42, "Original selection")
                real._reset_rails([
                    Rail("popular_movies", "Popular", (original,), status="content"),
                    Rail("top_rated_movies", "Top rated", status="cold"),
                ])
                original_focus = real._grid_control_for_target(0, 0)
                real.setFocusId(original_focus)
                self.assertIs(real.hero, original)
                self.assertIn(1005, real._visible_actions)
                self.assertTrue(real.getControl(1005).isVisible())

                started = threading.Event()
                release = threading.Event()

                def load(source, retry_generation=0):
                    started.set()
                    if not release.wait(2):
                        raise AssertionError("pending off-grid discovery read was not released")
                    return Rail(source, source, (media_card(100, "Loaded top rated"),), status="content")

                self.providers.load_discovery = load
                real._grid_reads_enabled = True
                real.onFocus(original_focus)
                self.assertTrue(started.wait(2))
                sequence = real._nocturne_active_intent.sequence
                worker = next(
                    worker for worker in real._operation_coordinator.workers
                    if worker.name.endswith("-" + str(sequence))
                )

                real.setFocusId(destination)
                try:
                    release.set()
                    worker.join(2)
                    self.assertFalse(worker.is_alive())
                    real.setFocusId(59999)
                finally:
                    release.set()

                self.assertEqual(real.getFocusId(), destination)
                self.assertTrue(real.getControl(destination).isVisible())
                self.assertIs(real.hero, original)

    def test_grouped_read_preserves_newer_off_grid_focus_after_notification(self):
        for destination in (2004, 1008):
            with self.subTest(destination=destination):
                self._replace_window()
                real = self.real
                self.window.doModal()
                self.window.onClick(2004)
                self.assertEqual(real.screen, "watchlist")
                original = real.hero
                original_target = (real.controller.section_index, real.controller.card_index)
                original_focus = real._grid_control_for_target(*original_target)
                real.setFocusId(original_focus)
                self.assertIs(real.hero, original)

                started = threading.Event()
                release = threading.Event()
                original_open = self.providers.open_watchlist

                def open_watchlist(category, manual=False):
                    started.set()
                    if not release.wait(2):
                        raise AssertionError("pending off-grid grouped read was not released")
                    return original_open(category, manual)

                self.providers.open_watchlist = open_watchlist
                real.onClick(2004)
                self.assertTrue(started.wait(2))
                sequence = real._nocturne_active_intent.sequence
                self.assertEqual(
                    real._nocturne_read_contexts[sequence]["intent"].kind,
                    "watchlist_open",
                )
                worker = next(
                    worker for worker in real._operation_coordinator.workers
                    if worker.name.endswith("-" + str(sequence))
                )
                self.assertIn(1008, real._visible_actions)
                self.assertTrue(real.getControl(1008).isVisible())

                real.setFocusId(destination)
                try:
                    release.set()
                    worker.join(2)
                    self.assertFalse(worker.is_alive())
                    real.setFocusId(59999)
                finally:
                    release.set()

                self.assertEqual(real.getFocusId(), destination)
                self.assertTrue(real.getControl(destination).isVisible())
                self.assertEqual(
                    (real.hero.media, real.hero.media_id, real.hero.title),
                    (original.media, original.media_id, original.title),
                )

    def test_show_more_duplicate_identity_survives_both_reverse_completion_orders(self):
        for select_echo, order in (
            (False, ("non_preferred", "preferred")),
            (False, ("preferred", "non_preferred")),
            (True, ("non_preferred", "preferred")),
            (True, ("preferred", "non_preferred")),
        ):
            with self.subTest(completion_order=order, select_echo=select_echo):
                self._replace_window()
                real = self.real
                real.initialized = True
                real.screen = "movies"
                real._grid_reads_enabled = True
                preferred_original = media_card(42, "Preferred original")
                duplicate_original = media_card(42, "Wrong-rail duplicate")
                real._reset_rails([
                    Rail("popular_movies", "Popular", (duplicate_original,), status="content"),
                    Rail("top_rated_movies", "Top rated", (preferred_original,), status="content"),
                ])
                real.controller.focus(1, 0)
                real._render_rail_controls()
                more = next(
                    control for control in range(5301, 5307)
                    if real._grid_renderer.more_target(control) == 1
                )
                real.setFocusId(more)

                started = {key: threading.Event() for key in ("preferred", "non_preferred")}
                release = {key: threading.Event() for key in started}
                source_roles = {"top_rated_movies": "preferred", "popular_movies": "non_preferred"}
                replacements = {
                    "preferred": (
                        media_card(100, "Preferred predecessor"),
                        media_card(42, "Preferred replacement"),
                    ),
                    "non_preferred": (
                        media_card(42, "Wrong-rail replacement"),
                        media_card(101, "Other popular card"),
                    ),
                }

                def load(source, retry_generation=0):
                    role = source_roles[source]
                    started[role].set()
                    if not release[role].wait(2):
                        raise AssertionError("controlled Show More read was not released")
                    return Rail(source, source, replacements[role], status="content")

                self.providers.load_discovery = load
                arrived = {}

                def remember_outcome(outcome):
                    role = source_roles.get(outcome.intent.source_key[0])
                    if role is not None:
                        arrived[role] = outcome.payload_or_symbolic_failure

                real._nocturne_outcome_handler = remember_outcome

                def restore_more_programmatically():
                    real._notification_focus_restore = more
                    try:
                        real.setFocusId(more)
                    finally:
                        real._notification_focus_restore = None

                original_reset = real._reset_rails
                original_begin = real._begin_nocturne_read

                def reset_with_stable_more(*args, **kwargs):
                    result = original_reset(*args, **kwargs)
                    restore_more_programmatically()
                    return result

                def begin_read_with_stable_more(*args, **kwargs):
                    began = original_begin(*args, **kwargs)
                    if began:
                        restore_more_programmatically()
                    return began

                real._reset_rails = reset_with_stable_more
                real._begin_nocturne_read = begin_read_with_stable_more
                real.onClick(more)
                restore_more_programmatically()
                sequences = {
                    source_roles[context["intent"].source_key[0]]: sequence
                    for sequence, context in real._nocturne_read_contexts.items()
                    if context["intent"].source_key[0] in source_roles
                }
                self.assertEqual(set(sequences), {"preferred", "non_preferred"})
                self.assertTrue(all(started[role].wait(2) for role in started))
                workers = {
                    int(worker.name.rsplit("-", 1)[1]): worker
                    for worker in real._operation_coordinator.workers
                }
                if select_echo:
                    self.assertEqual(real.getFocusId(), more)
                    real.onAction(self._native_action(7))
                focus_revision = real._user_focus_revision
                real.onAction(self._native_action(9999))
                self.assertEqual(real.getFocusId(), more)
                self.assertEqual(real._user_focus_revision, focus_revision)
                expected = None

                def assert_preferred():
                    selected = (real.controller.section_index, real.controller.card_index)
                    preferred_rail = real.controller.rails[selected[0]]
                    self.assertEqual(preferred_rail.key, "top_rated_movies")
                    focused = real.getFocusId()
                    self.assertNotEqual(focused, 59999)
                    focused_target = real._grid_renderer.slot_target(focused)
                    if focused_target is None:
                        self.assertEqual(real._grid_renderer.more_target(focused), selected[0])
                    else:
                        self.assertEqual(focused_target, selected)
                        self.assertTrue(real._grid_slot_fully_visible(focused))
                    self.assertTrue(real.getControl(focused).isVisible())
                    if expected is None:
                        self.assertEqual(preferred_rail.status, "loading")
                        self.assertIsNone(real.hero)
                    else:
                        self.assertIs(real.hero, expected)
                        selected_control = real._grid_control_for_target(*selected)
                        self.assertEqual(real.getControl(selected_control).label, expected.title)

                try:
                    for role in order:
                        release[role].set()
                        workers[sequences[role]].join(2)
                        self.assertFalse(workers[sequences[role]].is_alive())
                        real.setFocusId(59999)
                        if role == "preferred":
                            expected = arrived["preferred"].cards[1]
                        assert_preferred()
                finally:
                    for event in release.values():
                        event.set()
                    OwnerDrainedWindow.drain(real)
                    real.close_resources()
