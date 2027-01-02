import json
import logging
import os
import tempfile
import threading
import time
import unittest
from dataclasses import replace
from unittest import mock
import xml.etree.ElementTree as ET

from tests.test_netflix_providers import Background, Genres, Runtime, result
from yawsp_app.json_cache import AtomicJsonCache
from yawsp_app.netflix_data import Card, Rail, episode_search, largest_search
from yawsp_app.netflix_providers import NetflixProviders
from yawsp_app.netflix_window import create_window as create_native_window
from yawsp_app.nocturne_actions import ActionReceipt
from yawsp_app.nocturne_grid import scroll_to_target
from yawsp_app.nocturne_operation_coordinator import Intent, Outcome
from yawsp_app.runtime import PlaybackResult
from yawsp_app.tmdb import TMDBError
from yawsp_app.tmdb_service_store import _new_lock
from yawsp_app.watchlist_snapshot import SnapshotScope, WatchlistSnapshotStore
from yawsp_app.webshare_operations import SearchHistoryStore, SearchResult


BASE = "plugin://plugin.video.yawspreloaded/"


def media_card(media_id, title, media="movie", action=None):
    return Card(
        media=media, media_id=media_id, title=title, original_title=title + " Original",
        year=2024, genres=("Drama",), rating=8.4, plot="Plot for " + title,
        art={"poster": "poster-" + str(media_id), "thumb": "thumb-" + str(media_id), "fanart": "backdrop-" + str(media_id)},
        action=action or ("plugin://show" if media == "tvshow" else largest_search(BASE, title)),
        original_action=largest_search(BASE, title + " Original"),
        season=1 if media == "season" else 0, episode=4 if media == "season" else 0,
    )


def show_all_card(category="movies"):
    return Card(
        media="show_all", media_id=category, title="zobrazit vše ›",
        original_title="zobrazit vše ›", year=0, genres=(), rating=0.0,
        plot="", art={}, action="",
    )


class Addon:
    def __init__(self):
        self.settings = {"tmdb_api_key": "key", "tmdb_access_token": "session", "tmdb_account_id": "42", "tmdb_sort": "0", "tmdb_hide_unreleased": "false", "local_path": "smb://server/share"}

    def getAddonInfo(self, key):
        return {"name": "YAWsP", "path": "C:\\addon"}.get(key, "")

    def getSetting(self, key):
        return self.settings.get(key, "")

    def openSettings(self):
        self.settings_opened = True

    def getLocalizedString(self, string_id):
        return {
            30421: "Filmy", 30422: "Seriály", 30418: "Můj seznam", 30450: "Domů",
            30201: "Hledat", 30202: "Fronta", 30203: "Historie", 30204: "Nastavení",
            30438: "Obnovit", 30452: "Najít na Webshare", 30415: "Trailer", 30414: "Původní název",
            30416: "Zhlédnuto", 30456: "zobrazit vše ›", 30457: "Žádné tituly",
            30459: "Můj seznam", 30460: "POKRAČOVAT VE SLEDOVÁNÍ", 30461: "Můj watchlist", 30462: "Trailer",
            30463: "Hledat", 30464: "Populární filmy", 30465: "Zobrazit sezóny",
            30466: "Načítám…", 30473: "Fronta je prázdná", 30474: "Historie je prázdná",
            30467: "S{0:02d}E{1:02d}", 30468: "{0} min",
            30469: "{0} epizoda", 30470: "{0} epizody", 30471: "{0} epizod", 30475: "Zobrazit epizody",
            30476: "Zkusit znovu", 30477: "Chyba při komunikaci s TMDB API",
            30478: "Přidáno do fronty", 30479: "Odebráno z fronty",
            30480: "Nejlépe hodnocené filmy", 30481: "Populární seriály", 30482: "Nejlépe hodnocené seriály",
            30483: "Přidat do fronty", 30484: "Odebrat z fronty",
            30485: "Moje filmy", 30486: "Moje seriály",
            30491: "Lokální knihovna", 30495: "Filmy", 30496: "Seriály",
            30497: "Nastavte lokální knihovnu", 30498: "Žádná lokální videa",
            30499: "Lokální knihovna není dostupná", 30500: "Neúplný scan",
            30502: "Lokální soubor nelze přehrát",
            30503: "Chci si stáhnout", 30504: "Historie stahování", 30505: "Nastavení",
            30487: "Příprava přehrávání · měřím rychlost stahování… · {0} %",
            30488: "Příprava přehrávání · odhad spuštění za {0} · {1} %",
            30489: "Příprava přehrávání · před spuštěním je nutné stáhnout celý soubor · {0} %",
            30448: "Načítám", 30402: "Chyba", 30408: "Neznámý název", 30410: "Sezóna {0}",
            30440: "Žádné výsledky", 30458: "Přehrát", 30205: "Nové hledání",
            30211: "Informace", 30213: "Odebrat z historie", 30212: "Stáhnout",
            30214: "Přidat do fronty", 30215: "Odebrat z fronty",
        }.get(string_id, str(string_id))


class ListItem:
    def __init__(self, label="", path=""):
        self.label, self.path, self.art, self.properties = label, path, {}, {}

    def setArt(self, values):
        self.art.update(values)

    def setProperty(self, key, value):
        self.properties[key] = value

    def getPath(self):
        return self.path


def legacy_grid_section(window, control_id):
    position = window._visible_start + (control_id - 5001)
    indices = window._display_rail_indices()
    return indices[position] if 0 <= position < len(indices) else control_id - 5001


def reveal_legacy_grid_control(window, control_id, section):
    if not 0 <= section < len(window.controller.rails):
        return None
    rail = window.controller.rails[section]
    card = window.controller.card_index if window.controller.section_index == section else window._rail_positions.get(rail.key, 0)
    document = window._grid_document or window._new_grid_document()
    window._grid_offset = scroll_to_target(
        document, section, card, window._grid_offset,
        window._grid_renderer.viewport_top, window._grid_renderer.viewport_bottom,
        window._grid_renderer.bottom_margin,
    )
    window._render_rail_controls()
    return window._grid_control_for_target(section, card)


def legacy_grid_slots(window):
    """Legacy comparison of source identities behind the first two former rails."""
    indices = window._display_rail_indices()
    start = min(window._visible_start, max(0, len(indices) - 1))
    return {
        5001 + offset: index
        for offset, index in enumerate(indices[start:start + 2])
    }


def legacy_grid_control(window, control_id):
    """Translate a retired physical rail ID into a real rendered grid slot."""
    section = legacy_grid_section(window, control_id)
    if not 0 <= section < len(window.controller.rails):
        return None
    target = window._grid_control_for_target(section)
    return target if target is not None else reveal_legacy_grid_control(window, control_id, section)


class Control:
    def __init__(self, control_id):
        self.control_id, self.items, self.selected = control_id, [], -1
        self.width, self.height = 100, 20
        self.label, self.image, self.visible, self.enabled = "", "", True, True
        self.label2 = ""
        self.textcolor = None

    def reset(self):
        self.items = []

    def addItems(self, values):
        self.items.extend(values)
        if len(self.items) and self.selected < 0:
            self.selected = 0

    def size(self):
        return len(self.items)

    def selectItem(self, index):
        self.selected = index

    def getSelectedPosition(self):
        return self.selected

    def setWidth(self, value):
        self.width = value

    def getWidth(self):
        return self.width

    def getY(self):
        return self.position[1]

    def setHeight(self, value):
        self.height = value

    def getHeight(self):
        return self.height

    def setLabel(self, value, **kwargs):
        self.label = value
        if "textColor" in kwargs:
            self.textcolor = kwargs["textColor"]
        if "focusedColor" in kwargs:
            self.focusedcolor = kwargs["focusedColor"]

    def setImage(self, value, *args):
        self.image = value

    def setVisible(self, value):
        self.visible = value

    def setPosition(self, x, y):
        self.position = (x, y)

    def isVisible(self):
        return self.visible

    def setEnabled(self, value):
        self.enabled = value

    def setText(self, value):
        self.label = value


class LegacyRailControl(Control):
    """Read-only observation and explicit selection adapter for retired test IDs."""

    def __init__(self, control_id, window):
        self._legacy_window = window
        self.control_id = control_id
        super().__init__(control_id)

    @property
    def section(self):
        return legacy_grid_section(self._legacy_window, self.control_id)

    @property
    def rail(self):
        if 0 <= self.section < len(self._legacy_window.controller.rails):
            return self._legacy_window.controller.rails[self.section]
        return Rail("", "", status="error")

    @property
    def items(self):
        if self.rail.cards:
            return tuple(ListItem(label=card.title) for card in self.rail.cards)
        status_control = next((
            control_id for control_id in range(5650, 5656)
            if self._legacy_window._grid_renderer.slot_target(control_id) == (self.section, 0)
        ), None)
        status_label = self._legacy_window.getControl(status_control).label if status_control is not None else ""
        if self.rail.status == "error":
            return (ListItem(label=status_label),)
        if self.rail.status == "loading":
            return (ListItem(label=status_label),)
        if self.rail.key == "files" and self.rail.status == "content":
            return (ListItem(label=status_label),)
        return ()

    @items.setter
    def items(self, unused_value):
        pass

    def size(self):
        return len(self.items)

    def getSelectedPosition(self):
        rail = self.rail
        if self._legacy_window.controller.section_index == self.section:
            return self._legacy_window.controller.card_index
        return self._legacy_window._rail_positions.get(rail.key, 0)

    def selectItem(self, index):
        rail = self.rail
        if not rail:
            raise IndexError("legacy test rail does not exist")
        index = min(max(0, index), len(rail.cards) - 1) if rail.cards else 0
        if rail.cards:
            self._legacy_window.controller.focus(self.section, index)
        else:
            self._legacy_window.controller.section_index = self.section
            self._legacy_window.controller.card_index = 0
        self._legacy_window._rail_positions[rail.key] = index
        Control.selectItem(self, index)
        self._legacy_window._render_rail_controls()
        target = self._legacy_window._grid_control_for_target(self.section, index)
        if target is None:
            target = reveal_legacy_grid_control(self._legacy_window, self.control_id, self.section)
        if target is not None:
            self._legacy_window.setFocusId(target)

    @property
    def visible(self):
        return self._legacy_window._grid_control_for_target(self.section, self.getSelectedPosition()) is not None

    @visible.setter
    def visible(self, unused_value):
        pass


class KodiOnlyControl(Control):
    def __getattribute__(self, name):
        if name == "visible":
            raise AttributeError(name)
        return Control.__getattribute__(self, name)


class WindowXML:
    drain_after_init = True  # legacy native-event pump; delayed tests opt out explicitly

    def __init__(self, *args):
        self.controls = {}
        self.focus = None
        self.closed_by_kodi = 0
        self.close_count = 0

    def getControl(self, control_id):
        if 5101 <= control_id <= 5106:
            control_id = 5660 + (control_id - 5101)
        if control_id not in self.controls:
            if 5001 <= control_id <= 5006:
                self.controls[control_id] = LegacyRailControl(control_id, self)
            else:
                self.controls[control_id] = Control(control_id)
        return self.controls[control_id]

    def setFocusId(self, control_id):
        self.focus = control_id
        self.onFocus(control_id)

    def getFocusId(self):
        return self.focus

    def doModal(self):
        self.onInit()
        if self.drain_after_init:
            OwnerDrainedWindow.drain(self)

    def close(self):
        self.closed_by_kodi += 1

    def clearList(self):
        pass


class Providers:
    def __init__(self):
        self.calls = []
        self.runtime = mock.Mock()
        self.watched = []
        self.watchlist_values = [media_card(1, "Alpha"), media_card(2, "Beta")]
        self.show_values = [media_card(3, "Series", "tvshow")]
        self.local_rails = None
        self.local_playback_result = None
        self.local_cancels = []

    def read_watchlist_preview(self, category):
        self.calls.append(("preview", category))
        values = self.watchlist_values if category == "movies" else self.show_values
        title = "Moje filmy" if category == "movies" else "Moje seriály"
        return Rail("watchlist_" + category, title, values, status="cache")

    def load_discovery(self, source, retry_generation=0):
        self.calls.append(("discover", source))
        media = "tvshow" if "shows" in source else "movie"
        values = [media_card(10, "Discovery " + media, media)]
        return Rail(source, source, values, status="content")

    def open_watchlist(self, category, manual_refresh=False):
        self.calls.append(("watchlist", category, manual_refresh))
        values = self.watchlist_values if category == "movies" else self.show_values
        title = "Moje filmy" if category == "movies" else "Moje seriály"
        return Rail("watchlist_" + category, title, tuple(values), status="content")

    def open_seasons(self, show_id, category="shows"):
        self.calls.append(("seasons", show_id))
        return (media_card(show_id, "Season", "season", "plugin://season"),)

    def open_episodes(self, show_id, season, title):
        self.calls.append(("episodes", show_id, season, title))
        card = media_card(show_id, "Pilot", "episode", episode_search(BASE, title, season, 4))
        return (replace(card, season=season, episode=4, duration=1440, genres=()),)

    def open_local_library(self, cancel=None):
        if cancel is not None:
            self.local_cancels.append(cancel)
        self.calls.append(("local_library",))
        if self.local_rails is not None:
            return self.local_rails() if callable(self.local_rails) else self.local_rails
        movie = media_card("local-file", "Local movie", "movie", "local-file")
        show = media_card("local-show", "Local show", "tvshow", "local-show")
        return (
            Rail("local_movies", "Filmy", (movie,), status="content"),
            Rail("local_shows", "Seriály", (show,), status="content"),
        )

    def open_local_seasons(self, show_id, cancel=None):
        if cancel is not None:
            self.local_cancels.append(cancel)
        self.calls.append(("local_seasons", show_id))
        season = media_card("local-season", "Sezóna 1", "season", "local-show")
        return Rail("local_seasons", "Local show", (season,), status="content")

    def open_local_episodes(self, show_id, season, cancel=None):
        if cancel is not None:
            self.local_cancels.append(cancel)
        self.calls.append(("local_episodes", show_id, season))
        episode = media_card("local-episode", "Local episode", "episode", "local-episode")
        return Rail("local_episodes", "Sezóna 1", (episode,), status="content")

    def local_playback(self, file_id):
        self.calls.append(("local_playback", file_id))
        if self.local_playback_result is not None:
            return self.local_playback_result
        return PlaybackResult(True, ListItem("Local playback", "smb://MINIPC/Elements/Filmy/" + str(file_id)))

    def mark_watched(self, media_id, category):
        self.watched.append(media_id)
        self.watchlist_values = [value for value in self.watchlist_values if value.media_id != media_id]
        return self.open_watchlist(category)

    def search_menu(self):
        return Rail("search", "Search", (media_card(0, "New search", "new_query", ""),))

    def webshare_collection(self, kind):
        self.calls.append(("collection", kind))
        return Rail(kind, kind, (media_card(90, "Collection file", "file"),), status="content")

    def webshare_search(self, what, offset=0, category=None, sort=None):
        self.calls.append(("webshare", what, offset, category, sort))
        result = media_card(90, "Webshare result", "file", "plugin://file")
        return SearchResult((result,), 1, None, None)


class OwnerDrainedWindow:
    """Drive native operators, then explicitly drain their real worker outcomes."""

    OPERATORS = {
        "doModal", "onClick", "onAction", "onFocus", "setFocusId",
        "_show_home", "_show_media", "_show_watchlist", "_show_collection",
        "_show_webshare_results", "_open_detail", "_show_seasons",
        "_retry_or_focus", "_sync_focus",
    }

    def __init__(self, window):
        object.__setattr__(self, "_window", window)

    @staticmethod
    def drain(window):
        coordinator = window._operation_coordinator
        joined = set()
        for unused_round in range(20):
            workers = tuple(worker for worker in coordinator.workers if worker not in joined)
            for worker in workers:
                worker.join(2)
                if worker.is_alive():
                    raise AssertionError("read worker did not finish within the test budget")
                joined.add(worker)
            window.initialized = True  # programmatic operator tests use the same native owner gate
            window.setFocusId(59999)
            remaining = tuple(worker for worker in coordinator.workers if worker not in joined)
            if not remaining and not coordinator.has_inbound():
                return
        raise AssertionError("operator outcomes did not reach a quiescent state")

    def __getattr__(self, name):
        value = getattr(self._window, name)
        if name not in self.OPERATORS or not callable(value) or isinstance(value, mock.Mock):
            return value

        def operator(*args, **kwargs):
            if args and type(args[0]) is int and 5001 <= args[0] <= 5006:
                control = legacy_grid_control(self._window, args[0])
                if control is None:
                    raise AssertionError("retired test rail does not identify a visible grid target")
                args = (control,) + args[1:]
            result = value(*args, **kwargs)
            self.drain(self._window)
            return result

        return operator

    def __setattr__(self, name, value):
        setattr(self._window, name, value)


def create_window(*args, **kwargs):
    kwargs.setdefault("notification_dispatcher", lambda command: None)
    return OwnerDrainedWindow(create_native_window(*args, **kwargs))


class DocumentBackground(Background):
    def bind(self, runtime):
        self.runtime = runtime

    def run_watchlist(self, request):
        self.watchlist_ops.append(request)
        raw_scope = dict(request["params"]["scope"])
        raw_scope["account_id"] = raw_scope.get("account_id") or "42"
        scope = SnapshotScope(**raw_scope)
        saved = self.store.save_complete(
            scope, list(self.watchlist_results[scope.media]), self.runtime.clock()
        )
        self.runtime.settings["tmdb_account_id"] = scope.account_id
        self.runtime.language = scope.language
        return {"scope": dict(scope.__dict__), "revision": saved.revision}

    def run_operation(self, request):
        if request["operation"] != "watchlist.watched":
            return super().run_operation(request)
        self.operations.append(request)
        params = request["params"]
        scope = SnapshotScope(**params["scope"])
        current = self.store.load(scope)
        saved = self.store.save_complete(
            scope,
            [value for value in current.results if value["id"] != int(params["media_id"])],
            current.created_at,
            expected_generation=current.generation,
            increment_generation=True,
        )
        return {"scope": dict(scope.__dict__), "revision": saved.revision}


class BoundedDocumentWindowTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.cache = AtomicJsonCache(
            os.path.join(self.temporary_directory.name, "watchlist.json")
        )
        self.store = WatchlistSnapshotStore(self.cache)
        self.runtime = Runtime()
        self.background = DocumentBackground(self.store)
        self.background.bind(self.runtime)
        self.genres = Genres()
        self.metadata_reads = []

        def metadata_reader(media, ids):
            self.metadata_reads.append((media, list(ids)))
            return ({}, [], self.background.next_shows if media == "tv" else {}, [])

        self.provider = NetflixProviders(
            self.runtime,
            self.background,
            self.genres,
            snapshot_store=self.store,
            language=lambda: self.runtime.language,
            metadata_reader=metadata_reader,
        )
        self.xbmcgui = mock.Mock(WindowXML=WindowXML, ListItem=ListItem)
        self.window = create_window(Addon(), providers=self.provider, gui=self.xbmcgui)

    def save(self, media, values, created_at=90.0, generation=False):
        scope = SnapshotScope("42", media, "en-US")
        return self.store.save_complete(
            scope, values, created_at, increment_generation=generation
        )

    def validation_clock(self, events, advance_category):
        current_time = [299.0]
        original_snapshot = self.store._snapshot

        def advancing_snapshot(scope, record):
            events.append("validate:" + scope.media)
            value = original_snapshot(scope, record)
            if scope.media == advance_category:
                current_time[0] = 300.0
                events.append("advance:300")
            return value

        def clock():
            events.append("clock:{0:.0f}".format(current_time[0]))
            return current_time[0]

        return advancing_snapshot, clock

    def test_home_previews_use_one_document_and_keep_independent_scope_state(self):
        self.save("movies", [result(1, "Movie")], generation=True)
        self.save("tv", [result(2, "Show", media="tv")], created_at=-200.0)
        self.save("tv", [result(2, "Show", media="tv")], created_at=-200.0)

        with mock.patch.object(self.cache, "load", wraps=self.cache.load) as load:
            self.window._show_home()

        self.assertEqual(load.call_count, 1)
        self.assertEqual(self.background.watchlist_ops, [])
        self.assertEqual(self.metadata_reads, [("movie", [1]), ("tv", [2])])
        submissions = self.background.watchlist_submissions
        self.assertEqual([item[0].media for item in submissions], ["movies", "tv"])
        self.assertEqual([item[0].language for item in submissions], ["en-US", "en-US"])
        self.assertEqual([item[1]["generation"] for item in submissions], [1, 0])
        self.assertEqual([item[1]["refresh_due"] for item in submissions], [False, True])
        self.assertEqual(self.genres.calls, [("movie", "en-US"), ("tv", "en-US")])
        self.assertEqual(
            [rail.cards[0].title for rail in self.window.controller.rails[:2]],
            ["Movie", "Show"],
        )
        self.assertEqual(
            [(rail.cards[-1].media, rail.cards[-1].media_id) for rail in self.window.controller.rails[:2]],
            [("show_all", "movies"), ("show_all", "shows")],
        )

    def test_preview_deadlines_use_each_category_clock_after_one_document_read(self):
        movie = self.save("movies", [result(1, "Movie")], created_at=0.0)
        show = self.save("tv", [result(2, "Show", media="tv")], created_at=0.0)
        events = []
        advancing_snapshot, self.runtime.clock = self.validation_clock(events, "tv")
        original_load = self.cache.load

        def checked_load():
            events.append("document")
            return original_load()

        with mock.patch.object(self.cache, "load", side_effect=checked_load) as load, mock.patch.object(
            self.store, "_snapshot", side_effect=advancing_snapshot
        ):
            self.window._show_home()

        self.assertEqual(load.call_count, 1)
        self.assertEqual(
            events,
            [
                "document",
                "validate:movies",
                "clock:299",
                "validate:tv",
                "advance:300",
                "clock:300",
            ],
        )
        self.assertEqual(
            [item[1]["refresh_due"] for item in self.background.watchlist_submissions],
            [False, True],
        )
        self.assertEqual(
            [(card.media_id, card.title, card.genres) for rail in self.window.controller.rails[:2] for card in rail.cards],
            [
                (1, "Movie", ("Drama",)), ("movies", "zobrazit vše ›", ()),
                (2, "Show", ("Drama",)), ("shows", "zobrazit vše ›", ()),
            ],
        )
        self.assertEqual(self.store.load(movie.scope), movie)
        self.assertEqual(self.store.load(show.scope), show)

    def test_second_deadline_crossing_declines_full_pair_without_expiring_first(self):
        self.save("movies", [result(1, "Movie")], created_at=0.0)
        self.save("tv", [result(2, "Show", media="tv")], created_at=0.0)
        events = []
        advancing_snapshot, self.runtime.clock = self.validation_clock(events, "tv")
        states = []
        original_refresh_states = self.store.refresh_states

        def observed_refresh_states(scopes, now):
            value = original_refresh_states(scopes, now)
            states.extend(value)
            return value

        with mock.patch.object(
            self.store, "refresh_states", side_effect=observed_refresh_states
        ), mock.patch.object(self.cache, "load", wraps=self.cache.load) as load, mock.patch.object(
            self.store, "_snapshot", side_effect=advancing_snapshot
        ):
            pair = self.provider.open_watchlists()

        self.assertEqual(load.call_count, 1)
        self.assertEqual(
            [event for event in events if event.startswith("clock:")],
            ["clock:299", "clock:300"],
        )
        self.assertEqual(
            events,
            [
                "validate:movies",
                "clock:299",
                "validate:tv",
                "advance:300",
                "clock:300",
            ],
        )
        self.assertEqual([state.refresh_due for state in states], [False, True])
        self.assertIsNone(pair)
        self.assertEqual(self.metadata_reads, [])
        self.assertEqual(self.background.watchlist_submissions, [])
        self.assertEqual(self.background.watchlist_ops, [])

    def test_incomplete_peer_disables_preview_fast_path(self):
        self.save("movies", [result(1, "Movie")])

        with mock.patch.object(self.cache, "load", wraps=self.cache.load) as load:
            self.assertIsNone(self.provider.read_watchlist_previews())
        self.assertEqual(load.call_count, 1)
        self.assertEqual(self.metadata_reads, [])

        with mock.patch.object(self.cache, "load", wraps=self.cache.load) as load:
            self.window._show_home()
        # One declined pair probe plus the original two sequential reads.
        self.assertEqual(load.call_count, 3)
        self.assertEqual([rail.status for rail in self.window.controller.rails[:2]], ["cache", "cold"])
        self.assertEqual(self.metadata_reads, [("movie", [1])])

    def test_language_change_during_shared_read_disables_fast_path(self):
        self.save("movies", [result(1, "Movie")])
        self.save("tv", [result(2, "Show", media="tv")])
        original_load = self.cache.load

        def changed_language_load():
            document = original_load()
            self.runtime.language = "cs-CZ"
            return document

        with mock.patch.object(self.cache, "load", side_effect=changed_language_load) as load:
            self.assertIsNone(self.provider.open_watchlists())

        self.assertEqual(load.call_count, 1)
        self.assertEqual(self.metadata_reads, [])
        self.assertEqual(self.background.watchlist_submissions, [])

    def test_two_valid_full_categories_use_one_document_without_service(self):
        self.save("movies", [result(1, "Movie")])
        self.save("tv", [result(2, "Show", media="tv")])

        with mock.patch.object(self.cache, "load", wraps=self.cache.load) as load:
            self.window._show_watchlist()

        self.assertEqual(load.call_count, 1)
        self.assertEqual(self.background.watchlist_ops, [])
        self.assertEqual([rail.status for rail in self.window.controller.rails], ["cache", "cache"])
        self.assertEqual(
            [(item[0].media, item[1]["refresh_due"]) for item in self.background.watchlist_submissions],
            [("movies", False), ("tv", False)],
        )

    def test_expired_peer_disables_full_category_fast_path(self):
        self.save("movies", [result(1, "Movie")])
        self.save("tv", [result(2, "Show", media="tv")], created_at=-200.0)

        with mock.patch.object(self.cache, "load", wraps=self.cache.load) as load:
            self.assertIsNone(self.provider.open_watchlists())
        self.assertEqual(load.call_count, 1)

        with mock.patch.object(self.cache, "load", wraps=self.cache.load) as load:
            self.window._show_watchlist()
        # One declined pair probe plus the original two sequential reads.
        self.assertEqual(load.call_count, 3)
        self.assertEqual(self.background.watchlist_ops, [])
        self.assertEqual(
            [item[1]["refresh_due"] for item in self.background.watchlist_submissions],
            [False, True],
        )

    def test_missing_account_resolves_movie_before_reading_existing_show_scope(self):
        self.save("tv", [result(2, "Show", media="tv")])
        self.runtime.settings["tmdb_account_id"] = ""

        self.assertIsNone(self.provider.open_watchlists())
        self.assertEqual(self.background.watchlist_ops, [])
        self.window._show_watchlist()

        self.assertEqual(len(self.background.watchlist_ops), 1)
        request = self.background.watchlist_ops[0]
        self.assertEqual(request["params"]["scope"]["media"], "movies")
        self.assertEqual(request["params"]["scope"]["account_id"], "")
        self.assertEqual(self.runtime.settings["tmdb_account_id"], "42")
        self.assertEqual(self.metadata_reads, [("movie", [1]), ("tv", [2])])

    def test_post_service_operations_do_not_reuse_an_early_shared_document(self):
        self.save("movies", [result(1, "Old")])
        self.save("tv", [result(2, "Show", media="tv")])
        with mock.patch.object(self.cache, "load", wraps=self.cache.load) as load:
            self.assertIsNotNone(self.provider.open_watchlists())
        self.assertEqual(load.call_count, 1)

        self.background.watchlist_results["movies"] = [result(9, "New")]
        with mock.patch.object(self.cache, "load", wraps=self.cache.load) as load:
            manual = self.provider.open_watchlist("movies", manual_refresh=True)
        self.assertEqual(load.call_count, 3)
        self.assertEqual([card.media_id for card in manual.cards], [9])

        with mock.patch.object(self.cache, "load", wraps=self.cache.load) as load:
            watched = self.provider.mark_watched(9, "movies")
        self.assertEqual(load.call_count, 4)
        self.assertEqual(watched.cards, ())
        self.assertEqual(self.store.load(SnapshotScope("42", "movies", "en-US")).results, [])


class NativeWindowTests(unittest.TestCase):
    def setUp(self):
        self.xbmc = mock.Mock()
        self.xbmcgui = mock.Mock(WindowXML=WindowXML, ListItem=ListItem)
        self.providers = Providers()
        self.window = create_window(Addon(), providers=self.providers, gui=self.xbmcgui)

    def test_home_has_six_rails_and_reads_only_viewport_plus_one_row(self):
        self.window.doModal()
        self.assertEqual(len(self.window.controller.rails), 6)
        self.assertEqual(self.providers.calls.count(("discover", "popular_movies")), 1)
        self.assertEqual(self.providers.calls.count(("discover", "popular_shows")), 1)
        self.assertEqual(self.providers.calls.count(("discover", "top_rated_movies")), 1)
        self.assertNotIn(("discover", "top_rated_shows"), self.providers.calls)
        self.assertEqual(self.window.hero.title, "Alpha")
        self.assertEqual(self.window.getControl(1002).label, "Alpha")
        self.assertEqual(self.window.getControl(1005).label, "Najít na Webshare")
        self.assertEqual(self.window.getControl(1012).label, "")
        self.assertFalse(self.window.getControl(1012).visible)
        self.assertIn("backdrop-1", self.window.getControl(1001).image)
        self.assertEqual(self.window.getControl(5001).size(), 2)
        self.assertTrue(self.window.getControl(5401).visible)
        self.assertEqual(self.window.getControl(5401).position, (34, 423))
        self.assertEqual((self.window.getControl(5401).getWidth(), self.window.getControl(5401).getHeight()), (190, 2))
        self.assertEqual(self.window.getControl(5401).position[0], self.window.getControl(5403).position[0] + self.window.getControl(5403).getWidth())
        self.assertEqual(self.window.getControl(5401).position[0] + self.window.getControl(5401).getWidth(), self.window.getControl(5404).position[0])
        self.assertEqual(self.window.getControl(5402).position, (34, 541))
        self.assertEqual(self.window.getControl(5403).position, (32, 423))
        self.assertEqual(self.window.getControl(5404).position, (224, 423))

    def test_media_screens_contain_only_discovery_and_do_not_start_watchlist_reads(self):
        for control_id, category in ((2002, "movies"), (2003, "shows")):
            with self.subTest(category=category):
                window = create_window(Addon(), providers=self.providers, gui=self.xbmcgui)
                self.addCleanup(window.close_resources)
                made = []
                original_make = window._make_rail
                def recording_make(source, status="cold", error=""):
                    made.append((source, status))
                    return original_make(source, status, error)
                window._make_rail = recording_make
                window.doModal()
                self.assertEqual(
                    [rail.key for rail in window.controller.rails[:2]],
                    ["watchlist_movies", "watchlist_shows"],
                )
                made.clear()
                reads = mock.Mock(wraps=window._begin_nocturne_read)
                window._begin_nocturne_read = reads
                top_reads_before = self.providers.calls.count(("discover", "top_rated_" + category))

                window.onClick(control_id)

                expected = ("popular_" + category, "top_rated_" + category)
                self.assertEqual(tuple(rail.key for rail in window.controller.rails), expected)
                self.assertEqual(made, [(expected[0], "loading"), (expected[1], "cold")])
                self.assertTrue(all(call.args[0] != "watchlist" for call in reads.call_args_list))
                self.assertTrue(all(call.args[1][0] != "media" for call in reads.call_args_list))
                window._scroll_grid(10000)
                self.assertEqual(self.providers.calls.count(("discover", expected[1])), top_reads_before + 1)

                window.onClick(2004)
                self.assertEqual(
                    tuple(rail.key for rail in window.controller.rails),
                    ("watchlist_movies", "watchlist_shows"),
                )

    def test_local_navigation_visibility_tracks_saved_setting(self):
        for local_path in ("", " \t ", "\u2003", None):
            with self.subTest(local_path=local_path):
                addon = Addon()
                if local_path is None:
                    addon.settings.pop("local_path")
                else:
                    addon.settings["local_path"] = local_path
                window = create_window(addon, providers=self.providers, gui=self.xbmcgui)
                self.addCleanup(window.close_resources)
                window._update_navigation()
                self.assertFalse(window.getControl(2009).isVisible())
                self.assertTrue(window.getControl(2006).isVisible())

                addon.settings["local_path"] = "smb://server/share"
                window._open_settings()
                self.assertTrue(window.getControl(2009).isVisible())
                state = window._presentation_route_state(2005)
                self.assertEqual(2009, window._remote_router.route_direction("right", state).target)

    def test_blank_local_path_skips_hidden_navigation_when_routing(self):
        for local_path in ("", " \t ", "\u2003", None):
            with self.subTest(local_path=local_path):
                addon = Addon()
                if local_path is None:
                    addon.settings.pop("local_path")
                else:
                    addon.settings["local_path"] = local_path
                window = create_window(addon, providers=self.providers, gui=self.xbmcgui)
                self.addCleanup(window.close_resources)
                window._update_navigation()
                state = window._presentation_route_state(2005)
                self.assertEqual(2006, window._remote_router.route_direction("right", state).target)

    def test_clearing_local_path_leaves_local_screen_with_valid_home_focus(self):
        addon = Addon()
        window = create_window(addon, providers=self.providers, gui=self.xbmcgui)
        self.addCleanup(window.close_resources)
        window.onClick(2009)
        grid_control = window._grid_control_for_target(0, 0)
        self.assertIsNotNone(grid_control)
        window.setFocusId(grid_control)

        addon.settings["local_path"] = ""
        window._open_settings()
        OwnerDrainedWindow.drain(window)

        self.assertEqual("home", window.screen)
        self.assertFalse(window.getControl(2009).isVisible())
        self.assertIsNotNone(window.getFocusId())
        self.assertTrue(window.getControl(window.getFocusId()).isVisible())

    def test_clearing_local_path_on_nonlocal_screen_refreshes_without_home_redirect(self):
        addon = Addon()
        window = create_window(addon, providers=self.providers, gui=self.xbmcgui)
        self.addCleanup(window.close_resources)
        window.onClick(2002)
        self.assertEqual("movies", window.screen)

        addon.settings["local_path"] = " \t "
        window._open_settings()
        OwnerDrainedWindow.drain(window)

        self.assertEqual("movies", window.screen)
        self.assertFalse(window.getControl(2009).isVisible())
        self.assertTrue(window.getControl(2006).isVisible())

    def test_selected_hero_card_hides_frame_on_actions_and_top_navigation(self):
        self.window.doModal()
        self.window.onFocus(5001)
        initial = tuple(
            (self.window.getControl(part).position, self.window.getControl(part).visible)
            for part in range(5401, 5405)
        )
        self.assertEqual(self.window.controller.hero.title, "Alpha")
        self.assertTrue(all(visible for unused_position, visible in initial))

        self.window.setFocusId(1005)
        self.assertEqual(
            tuple((position, False) for position, unused_visible in initial),
            tuple((self.window.getControl(part).position, self.window.getControl(part).visible) for part in range(5401, 5405)),
        )

        self.window.getControl(5001).selectItem(1)
        self.window.onFocus(5001)
        self.assertEqual(self.window.controller.hero.title, "Beta")
        self.assertEqual(self.window.getControl(5401).position, (238, 423))
        self.assertTrue(all(self.window.getControl(part).visible for part in range(5401, 5405)))
        self.window.setFocusId(2001)
        self.assertEqual(self.window.getControl(5401).position, (238, 423))
        self.assertFalse(any(self.window.getControl(part).visible for part in range(5401, 5405)))

        self.window.getControl(5001).selectItem(0)
        self.window.setFocusId(2001)
        self.assertEqual(self.window.controller.hero.title, "Alpha")
        self.assertFalse(any(self.window.getControl(part).visible for part in range(5401, 5405)))

    def test_direct_focus_from_cta_back_to_card_restores_frame(self):
        self.window.doModal()
        card = self.window._active_rail_control
        self.window.setFocusId(1005)
        self.assertFalse(any(self.window.getControl(part).visible for part in range(5401, 5405)))

        self.window.setFocusId(card)

        self.assertTrue(all(self.window.getControl(part).visible for part in range(5401, 5405)))

    def test_direct_focus_from_cta_back_to_file_restores_frame(self):
        self.window.doModal()
        self.window._show_webshare_results("Frame probe")
        file = self.window._active_rail_control
        self.window.setFocusId(file)
        self.assertTrue(all(self.window.getControl(part).visible for part in range(5401, 5405)))
        self.window.setFocusId(1005)
        self.assertFalse(any(self.window.getControl(part).visible for part in range(5401, 5405)))

        self.window.setFocusId(file)

        self.assertTrue(all(self.window.getControl(part).visible for part in range(5401, 5405)))

    def test_navigation_focus_hides_frame_without_rebuilding_exposed_grid(self):
        self.window.doModal()
        render = mock.Mock(wraps=self.window._render_rail_controls)
        self.window._render_rail_controls = render

        self.window.setFocusId(2001)

        render.assert_not_called()
        self.assertFalse(any(self.window.getControl(part).visible for part in range(5401, 5405)))

    def test_no_hero_or_empty_collection_has_no_persistent_card_frame(self):
        self.providers.webshare_collection = lambda kind: Rail(kind, kind, status="content")
        self.window.doModal()
        self.window.onFocus(5001)
        self.window.onClick(2007)
        self.assertIsNone(self.window.controller.hero)
        self.assertTrue(all(not self.window.getControl(part).visible for part in range(5401, 5405)))

    def test_screen_reset_does_not_temporarily_hide_utility_navigation(self):
        self.window.doModal()
        visibility_changes = {control_id: [] for control_id in range(2006, 2009)}
        for control_id, changes in visibility_changes.items():
            control = self.window.getControl(control_id)
            set_visible = control.setVisible
            control.setVisible = lambda visible, changes=changes, set_visible=set_visible: (
                changes.append(visible), set_visible(visible)
            )

        self.window._reset_rails([Rail("home", "Home", status="loading")])

        for control_id, changes in visibility_changes.items():
            with self.subTest(control_id=control_id):
                self.assertNotIn(False, changes)
                self.assertTrue(self.window.getControl(control_id).visible)

    def test_watchlist_more_opens_complete_movies_and_shows_beyond_previews(self):
        self.providers.watchlist_values = [media_card(index, "Movie {0}".format(index)) for index in range(1, 26)]
        self.providers.show_values = [media_card(index, "Show {0}".format(index), "tvshow") for index in range(1, 24)]
        self.window.doModal()
        self.assertEqual(self.window.getControl(2004).label, "Můj seznam")
        self.assertEqual(self.window._grid_renderer.more_target(5301), 0)
        self.assertTrue(self.window.getControl(5301).visible)
        self.assertIsNone(self.window._grid_renderer.more_target(5302))
        for category, count in (("movies", 25), ("shows", 23)):
            with self.subTest(category=category):
                self.window.onFocus(5001 if category == "movies" else 5002)
                more = next(
                    control_id for control_id in range(5301, 5307)
                    if self.window._grid_renderer.more_target(control_id) is not None
                    and self.window.controller.rails[self.window._grid_renderer.more_target(control_id)].key == "watchlist_" + category
                )
                self.assertTrue(self.window.getControl(more).visible, "{0} view-all control must remain visible in full watchlist".format(category))
                self.window.onClick(more)
                self.assertEqual(self.window.screen, "watchlist")
                rails = {rail.key: rail for rail in self.window.controller.rails}
                self.assertEqual(len(rails["watchlist_movies"].cards), 25)
                self.assertEqual(len(rails["watchlist_shows"].cards), 23)
                self.assertEqual(rails["watchlist_" + category].title, "Moje " + ("filmy" if category == "movies" else "seriály"))
                self.window._show_home()

    def test_final_watchlist_actions_open_and_focus_their_own_complete_category(self):
        self.providers.watchlist_values = [media_card(index, "Movie {0}".format(index)) for index in range(1, 26)]
        self.providers.show_values = [media_card(index, "Show {0}".format(index), "tvshow") for index in range(1, 24)]
        for category, expected_section, expected_media in (
            ("movies", 0, "movie"), ("shows", 1, "tvshow"),
        ):
            with self.subTest(category=category):
                real = media_card(100, "Preview", "tvshow" if category == "shows" else "movie")
                rail = Rail(
                    "watchlist_" + category, category.title(),
                    (real, show_all_card(category)), status="cache",
                )
                self.window._reset_rails([rail])
                self.window.initialized = True
                self.window.getControl(5001).selectItem(1)
                control_id = self.window._grid_control_for_target(0, 1)
                details = mock.Mock()
                searches = mock.Mock()
                primary = mock.Mock()
                self.window._open_detail = details
                self.window._show_webshare_results = searches
                self.window._primary = primary

                self.window.onClick(control_id)

                self.assertEqual(self.window.screen, "watchlist")
                self.assertEqual(self.window.controller.section_index, expected_section)
                self.assertEqual(self.window.controller.rails[expected_section].key, "watchlist_" + category)
                self.assertEqual(self.window.controller.hero.media, expected_media)
                self.assertEqual(len(self.window.controller.rails[0].cards), 25)
                self.assertEqual(len(self.window.controller.rails[1].cards), 23)
                self.assertNotIn("show_all", {card.media for card in self.window.controller.rails[expected_section].cards})
                details.assert_not_called()
                searches.assert_not_called()
                primary.assert_not_called()

    def test_twenty_fourth_real_media_keeps_its_original_activation(self):
        cards = tuple(media_card(index, "Movie {0}".format(index)) for index in range(1, 25))
        self.window._reset_rails([Rail("watchlist_movies", "Movies", cards, status="cache")])
        self.window.initialized = True
        self.window.getControl(5001).selectItem(23)
        control_id = self.window._grid_control_for_target(0, 23)
        search = mock.Mock(return_value=True)
        opened = mock.Mock()
        self.window._search_handoff = search
        self.window.open_show_more = opened

        self.window.onClick(control_id)

        search.assert_called_once_with(cards[-1].action)
        opened.assert_not_called()

    def test_more_is_visible_only_for_rails_with_a_real_destination(self):
        self.window.doModal()
        self.assertTrue(self.window.getControl(5301).visible)
        self.window.onClick(2004)
        self.assertTrue(self.window.getControl(5301).visible)
        self.window.onClick(5001)
        self.assertEqual(self.window.screen, "files")
        self.assertFalse(self.window.getControl(5301).visible)
        self.window.onClick(2005)
        self.assertEqual([self.window.getControl(control_id).visible for control_id in range(5301, 5307)], [False] * 6)
        for control_id in (2006, 2007):
            self.window.onClick(control_id)
            self.assertFalse(self.window.getControl(5301).visible)
        self.window.onClick(2003)
        self.window.onFocus(5002)
        self.window.onClick(5002)
        self.window.onClick(1005)
        self.assertEqual(self.window.screen, "seasons")
        self.assertFalse(self.window.getControl(5301).visible)
        self.window.onClick(5001)
        self.assertEqual(self.window.screen, "episodes")
        self.assertFalse(self.window.getControl(5301).visible)

    def test_czech_rating_uses_decimal_comma_while_english_keeps_dot(self):
        self.providers.language = lambda: "cs-CZ"
        self.window.doModal()
        self.assertEqual(self.window.getControl(1003).label, "2024  •  8,4  •  Drama")
        self.providers.language = lambda: "en-US"
        self.window._show_home()
        self.assertEqual(self.window.getControl(1003).label, "2024  •  8.4  •  Drama")

    def test_home_has_eight_nav_items_and_search_keeps_utility_cards(self):
        self.window.doModal()
        for control_id in range(2001, 2009):
            self.assertTrue(self.window.getControl(control_id).isVisible())
        self.window.onClick(2005)
        commands = {card.media for card in self.window.controller.rails[0].cards}
        self.assertEqual({"queue", "history", "settings"}, commands & {"queue", "history", "settings"})

    def test_utility_cards_do_not_offer_an_empty_primary_action(self):
        self.window.doModal()
        self.window.onClick(2005)
        for index, card in enumerate(self.window.controller.rails[0].cards):
            if card.media not in ("queue", "history", "settings"):
                continue
            self.window.getControl(5001).selectItem(index)
            self.window.onFocus(5001)
            self.assertEqual(self.window.controller.hero.media, card.media)
            self.assertFalse(self.window.getControl(1005).visible)
            self.assertEqual(self.window._visible_actions, [])

    def test_empty_secondary_watchlist_does_not_displace_populated_home_rail(self):
        def preview(category):
            cards = (media_card(1, "Alpha"),) if category == "movies" else ()
            return Rail("watchlist_" + category, category, cards, status="cache")
        self.providers.read_watchlist_preview = preview
        self.window.doModal()

        self.assertEqual(legacy_grid_slots(self.window)[5001], 0)
        self.assertEqual(legacy_grid_slots(self.window)[5002], 2)
        self.assertEqual(self.window.getControl(5101).label, "Moje filmy")
        self.assertEqual(self.window.getControl(5102).label, "Populární filmy")
        self.assertTrue(self.window.getControl(5002).visible)
        self.assertEqual(self.window.getControl(5002).size(), 1)
        self.window.onAction(mock.Mock(getId=lambda: 4))
        self.assertEqual(self.window._visible_start, 1)
        self.assertEqual(legacy_grid_slots(self.window)[5001], 2)
        self.assertEqual(self.window.getControl(5102).label, "Populární filmy")
        self.assertTrue(self.window.getControl(5001).visible)
        self.assertEqual(self.window.controller.hero.title, "Discovery movie")

    def test_init_with_only_empty_rails_uses_action_navigation(self):
        self.providers.read_watchlist_preview = lambda category: Rail(
            "watchlist_" + category, category, (), status="cache",
        )
        self.providers.load_discovery = lambda source, retry_generation=0: Rail(
            source, source, (), status="content",
        )

        self.window.doModal()

        self.assertIsNone(self.window.hero)
        self.assertEqual(self.window.getControl(5001).size(), 0)
        self.assertEqual(self.window.getFocusId(), 2001)

        self.setUp()
        self.window.doModal()
        self.assertEqual(self.window.getFocusId(), self.window._active_rail_control)

    def test_first_visit_to_public_rail_starts_at_first_card(self):
        self.providers.load_discovery = lambda source, retry_generation=0: Rail(
            source, source,
            (media_card(10, "Temno", "movie"), media_card(11, "Oppenheimer", "movie")),
            status="content",
        )
        self.providers.read_watchlist_preview = lambda category: Rail(
            "watchlist_" + category, category,
            (media_card(1, "Alpha"), media_card(2, "Beta")) if category == "movies" else (),
            status="cache",
        )
        self.window.doModal()
        self.window.getControl(5001).selectItem(1)
        self.window.onAction(mock.Mock(getId=lambda: 2))
        self.window.onAction(mock.Mock(getId=lambda: 4))

        self.assertEqual(self.window.controller.hero.title, "Temno")
        self.assertEqual(self.window.getControl(5001).getSelectedPosition(), 0)

    def test_watchlist_up_restores_movies_from_shows(self):
        self.window.doModal()
        self.window.onClick(2004)
        self.window.onAction(mock.Mock(getId=lambda: 4))
        self.assertEqual(self.window.hero.media_id, 3)
        self.assertEqual(self.window._visible_start, 1)
        self.window.onAction(mock.Mock(getId=lambda: 3))
        self.assertEqual(self.window.hero.media_id, 1)
        self.assertEqual(self.window._visible_start, 0)

    def test_up_after_kodi_moves_from_secondary_rail_to_cta_restores_primary_rail(self):
        self.window.doModal()
        self.window.onClick(2004)
        self.window._synchronize_rail_slots(start=1)
        self.window._render_rail_controls()
        self.window.controller.section_index = 1
        self.window.setFocusId(5001)
        self.window.setFocusId(1005)
        self.window.onAction(mock.Mock(getId=lambda: 3))
        self.assertEqual(self.window.getFocusId(), self.window._active_rail_control)
        self.assertEqual(self.window.controller.hero.media_id, 1)
        self.assertEqual(self.window._visible_start, 0)

    def test_horizontal_navigation_changes_hero_without_duplicate_catalog_calls(self):
        self.window.doModal()
        self.window.getControl(5001).selectItem(1)
        self.window.onAction(mock.Mock(getId=lambda: 2))
        self.assertEqual(self.window.hero.title, "Beta")
        self.assertEqual(self.window.getControl(1002).label, "Beta")
        self.assertEqual(self.window.getControl(1001).image, "backdrop-2")
        self.assertEqual(self.providers.calls.count(("discover", "popular_movies")), 1)

    def test_focus_frame_uses_fractional_pitch_position_for_last_card(self):
        self.providers.watchlist_values = [media_card(index, "Film {0}".format(index)) for index in range(6)]
        self.window.doModal()
        self.window.getControl(5001).selectItem(5)
        self.window.onAction(mock.Mock(getId=lambda: 2))
        self.assertEqual(self.window.getControl(5401).position, (1056, 423))

    def test_movie_card_activation_goes_directly_to_webshare_without_detail(self):
        for activation in ("click", "enter"):
            with self.subTest(activation=activation):
                window = create_window(Addon(), providers=self.providers, gui=self.xbmcgui)
                self.addCleanup(window.close_resources)
                window.doModal()
                if activation == "click":
                    window.onClick(5001)
                else:
                    window.onAction(mock.Mock(getId=lambda: 7))

                self.assertEqual(window.screen, "files")
                self.assertIsNone(window.detail_card)
                self.assertIsNone(window.destination)
                self.assertFalse(window.closed_by_kodi)
                self.assertEqual(
                    self.providers.calls[-1], ("webshare", "Alpha", 0, None, "largest"),
                )

    def test_saved_query_activation_repeats_query_without_detail_or_stale_filters(self):
        for activation in ("card", "primary"):
            with self.subTest(activation=activation):
                query = replace(
                    media_card(51, "Saved", "query", ""),
                    original_title="Saved", action="", original_action="",
                )
                queries = ["Saved"]
                self.providers.search_menu = lambda: Rail("search", "Search", (query,), status="content")
                self.providers.remember_query = lambda value: queries.append(value)
                window = create_window(Addon(), providers=self.providers, gui=self.xbmcgui)
                self.addCleanup(window.close_resources)
                window.doModal()
                window.onClick(2005)
                window.search_category = "stale"
                window.search_sort = "stale"

                window.onClick(5001 if activation == "card" else 1005)

                self.assertEqual(window.screen, "files")
                self.assertIsNone(window.detail_card)
                self.assertEqual(window.search_query, "Saved")
                self.assertIsNone(window.search_category, activation)
                self.assertIsNone(window.search_sort, activation)
                self.assertEqual(queries, ["Saved"])
                self.assertEqual(
                    self.providers.calls[-1], ("webshare", "Saved", 0, None, None), activation,
                )

    def test_movie_focus_updates_metadata_without_opening_detail_or_search(self):
        self.window.doModal()
        self.window._open_detail = mock.Mock()
        self.window._show_webshare_results = mock.Mock()

        self.window.onFocus(5001)

        self.assertEqual(self.window.getControl(1002).label, "Alpha")
        self.assertEqual(self.window.screen, "home")
        self.window._open_detail.assert_not_called()
        self.window._show_webshare_results.assert_not_called()

    def test_focused_movie_keeps_original_action_without_auto_play(self):
        self.window.doModal()
        self.assertEqual(self.window.screen, "home")
        self.assertIn(1006, self.window._visible_actions)
        self.assertEqual(self.window.getControl(1002).label, "Alpha")

        self.window.onClick(1006)

        self.assertIn(("webshare", "Alpha Original", 0, None, "largest"), self.providers.calls)
        self.assertEqual(self.window.screen, "files")
        self.assertFalse(self.window.closed_by_kodi)
        self.assertIsNone(self.window.destination)

    def test_direct_movie_keeps_largest_search_and_focused_watched_refresh(self):
        self.window.doModal()
        self.window.onClick(1005)
        self.assertIn(("webshare", "Alpha", 0, None, "largest"), self.providers.calls)
        self.window = create_window(Addon(), providers=self.providers, gui=self.xbmcgui)
        self.window.doModal()
        self.assertIn(1007, self.window._visible_actions)

        self.window.onClick(1007)

        self.assertIn(1, self.providers.watched)

    def test_files_queue_mutations_reuse_local_page_and_only_update_membership_cta(self):
        window = self.window
        window.initialized = True
        window.screen = "files"
        window.search_query = "Local files"
        window.search_offset = 500
        window.search_category = "video"
        window.search_sort = "largest"
        window.previous_offset = 0
        window.next_offset = 1000
        card = media_card("local-file", "Local file", "file", "plugin://local-file")
        window._reset_rails([Rail("files", "Local files", (card,), status="content")])
        original_rails = window.controller.rails
        window._queue_membership = set()
        mutations = []
        self.providers.resolve_webshare_action = lambda operation, media_id, original_title=None: (
            mutations.append((operation, media_id, original_title)) or ("success", None)
        )
        calls_before = list(self.providers.calls)
        self.providers.runtime.notify = mock.Mock()

        for operation, queued in (("queue", True), ("dequeue", False)):
            with self.subTest(operation=operation):
                window.onClick(1008)
                self.assertEqual(self.providers.calls, calls_before)
                self.assertIs(window.controller.rails, original_rails)
                self.assertEqual(window.search_query, "Local files")
                self.assertEqual(window.search_offset, 500)
                self.assertEqual(window.search_category, "video")
                self.assertEqual(window.search_sort, "largest")
                self.assertEqual(window.previous_offset, 0)
                self.assertEqual(window.next_offset, 1000)
                self.assertEqual((str(card.media_id) in window._queue_membership), queued)
                self.assertEqual(
                    window.getControl(1008).label,
                    "Odebrat z fronty" if queued else "Přidat do fronty",
                )
                self.assertEqual(window.getFocusId(), 1008)
        self.assertEqual([item[0] for item in mutations], ["queue", "dequeue"])
        self.assertEqual(self.providers.runtime.notify.call_count, 2)

    def test_tv_primary_label_describes_opening_seasons(self):
        self.window.doModal()
        self.window.onClick(2003)
        self.window.onFocus(5002)
        self.window.onClick(5002)
        self.assertEqual(self.window.getControl(1005).label, "Zobrazit sezóny")
        self.assertEqual(self.window.getControl(1005).getWidth(), 143)
        self.window.onClick(1005)
        self.assertEqual(self.window.screen, "seasons")

    def test_watchlist_actions_are_ordered_from_left_to_right(self):
        self.window.doModal()
        self.window.onClick(2004)
        self.assertEqual(self.window._visible_actions, [1005, 1006, 1007, 1008, 1009])
        for control_id, expected_x in ((1005, 32), (1006, 197), (1007, 377), (1008, 557), (1009, 640)):
            self.assertEqual(self.window.getControl(control_id).position, (expected_x, 335))
        self.window.setFocusId(1005)
        for control_id in (1006, 1007, 1008, 1009):
            self.window.onAction(mock.Mock(getId=lambda: 2))
            self.assertEqual(self.window.getFocusId(), control_id)
        self.window.onAction(mock.Mock(getId=lambda: 1))
        self.assertEqual(self.window.getFocusId(), 1008)

    def test_empty_watchlist_refresh_is_actionable_without_card(self):
        self.providers.watchlist_values = []
        self.providers.show_values = []
        self.window.doModal()
        self.window.onClick(2004)

        self.assertIsNone(self.window.hero)
        self.assertTrue(self.window.getControl(1008).visible)
        self.assertEqual(self.window.getControl(1008).label, "Obnovit")
        self.assertEqual(self.window.getFocusId(), 1008)

        self.window._show_watchlist = mock.Mock()
        self.window._primary = mock.Mock()
        self.window.onClick(1008)

        self.window._show_watchlist.assert_called_once_with(manual_refresh=True)
        self.window._primary.assert_not_called()

    def test_movie_actions_keep_their_existing_primary_to_trailer_order(self):
        self.window.doModal()
        self.assertEqual(self.window._visible_actions, [1005, 1006, 1007, 1009])
        for control_id, expected_x in ((1005, 32), (1006, 197), (1007, 377), (1009, 557)):
            self.assertEqual(self.window.getControl(control_id).position, (expected_x, 335))

    def test_show_opens_seasons_then_canonical_episode_search(self):
        self.window.doModal()
        self.window.onClick(2003)
        self.window.onFocus(5002)
        self.window.onClick(5002)
        self.window.onClick(1005)
        self.assertIsNone(self.window.destination)
        self.window.onClick(5001)
        self.window.onClick(1005)
        self.assertIn(("webshare", "Season Original S01E04", 0, None, None), self.providers.calls)
        self.assertEqual(self.window.screen, "files")
        self.assertFalse(self.window.closed_by_kodi)

    def test_season_and_episode_heroes_update_without_native_focus_callback(self):
        self.window.doModal()
        self.window.onClick(2003)
        self.window.onFocus(5002)
        self.window.onClick(5002)
        self.window.onClick(1005)
        self.assertEqual(self.window.getControl(1002).label, "Season")
        self.window.onClick(5001)
        self.assertEqual(self.window.getControl(1002).label, "Pilot")

    def test_episode_metadata_uses_real_episode_number_and_runtime(self):
        self.window.doModal()
        self.window.onClick(2003)
        self.window.onFocus(5002)
        self.window.onClick(5002)
        self.window.onClick(1005)
        self.window.onClick(5001)
        self.assertEqual(self.window.getControl(1003).label, "S01E04  •  2024  •  8.4  •  24 min")

    def test_episode_runtime_rounding_and_missing_values(self):
        self.window.doModal()
        base = "S01E04  •  2024  •  8.4"
        for seconds, expected in ((0, base), (-50, base), (None, base), (90, base + "  •  2 min"), (1490, base + "  •  25 min"), ("1440", base)):
            with self.subTest(seconds=seconds):
                card = replace(media_card(3, "Pilot", "episode"), season=1, episode=4, duration=seconds, genres=())
                self.window._reset_rails([Rail("episodes", "Series", (card,))])
                self.assertEqual(self.window.getControl(1003).label, expected)

    def test_season_metadata_is_an_episode_count_not_an_episode_number(self):
        self.window.doModal()
        for count, expected in ((0, ""), (1, "1 epizoda"), (2, "2 epizody"), (5, "5 epizod")):
            with self.subTest(count=count):
                card = replace(media_card(3, "Sezóna 1", "season"), year=0, rating=0.0, genres=(), episode=count)
                self.window._reset_rails([Rail("seasons", "Series", (card,))])
                self.assertEqual(self.window.getControl(1003).label, expected)

    def test_native_click_followed_by_select_action_does_not_open_episode_detail(self):
        self.window.doModal()
        self.window.onClick(2003)
        self.window.onFocus(5002)
        self.window.onClick(5002)
        self.window.onClick(1005)
        self.window.onClick(5001)
        self.assertEqual(self.window.screen, "episodes")
        self.window.onAction(mock.Mock(getId=lambda: 7))
        self.assertEqual(self.window.screen, "episodes")
        self.assertEqual([entry[0] for entry in self.window.controller._history], ["shows", "detail", "seasons"])

    def test_back_from_episodes_restores_season_state(self):
        self.window.doModal()
        self.window.onClick(2003)
        self.window.onFocus(5002)
        self.window.onClick(5002)
        self.window.onClick(1005)
        self.window.onClick(5001)
        self.assertEqual(self.window.screen, "episodes")
        self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(self.window.screen, "seasons")
        self.assertEqual(self.window.controller.rails[0].key, "seasons")
        self.assertEqual(self.window.getControl(1002).label, "Season")

    def test_back_restores_the_original_second_rail_control(self):
        self.window.doModal()
        self.window.onClick(2003)
        self.window.setFocusId(5002)
        self.assertEqual(self.window.controller.hero.title, "Discovery tvshow")
        self.window.onClick(5002)
        self.assertEqual(self.window.screen, "detail")
        self.window.onClick(1005)
        self.window.onClick(5001)
        for _ in range(3):
            self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(self.window.screen, "shows")
        self.assertEqual(self.window.getFocusId(), self.window._active_rail_control)
        self.window.onClick(5002)
        self.assertEqual(self.window.detail_card.title, "Discovery tvshow")

    def test_back_preserves_an_available_original_cta_instead_of_forcing_the_first(self):
        self.providers.trailer_action = lambda card: BASE + "?action=trailer"
        self.providers.runtime = mock.Mock()
        self.providers.runtime.notifications = []
        self.providers.runtime.notify = self.providers.runtime.notifications.append
        self.window.doModal()
        self.window.onClick(2003)
        self.window.setFocusId(5002)
        self.window.onClick(5002)
        self.assertEqual(self.window.screen, "detail")
        self.window.setFocusId(1009)
        self.window.onClick(1009)
        self.window.onClick(1005)
        self.assertEqual(self.window.screen, "seasons")
        self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(self.window.screen, "detail")
        self.assertEqual(self.window.getFocusId(), 1009)

    def test_back_from_seasons_restores_the_same_tv_detail_and_focus(self):
        self.window.doModal()
        self.window.onClick(2003)
        self.window.onFocus(5002)
        self.window.onClick(5002)
        selected_show = self.window.detail_card
        self.window.setFocusId(1005)
        self.window.onClick(1005)
        self.window.onClick(5001)
        self.assertEqual(self.window.screen, "episodes")
        season_calls = self.providers.calls.count(("seasons", 3))
        self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(self.window.screen, "seasons")
        self.assertEqual(self.window.hero.media, "season")
        self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(self.window.screen, "detail")
        self.assertIs(self.window.detail_card, selected_show)
        self.assertEqual(self.window.detail_origin, "shows")
        self.assertEqual(self.window.getFocusId(), 1005)
        self.assertEqual(self.providers.calls.count(("seasons", 3)), season_calls)
        self.assertTrue(self.window.getControl(self.window.getFocusId()).visible)
        self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(self.window.screen, "shows")
        self.assertIsNone(self.window.detail_card)

    def test_back_restores_saved_source_key_through_watchlist_show_chain(self):
        for navigation, origin, section in ((2003, "shows", 0), (2004, "watchlist", 1)):
            with self.subTest(origin=origin):
                window = create_window(Addon(), providers=self.providers, gui=self.xbmcgui)
                self.addCleanup(window.close_resources)
                window.doModal()
                window.onClick(navigation)
                show = window.controller.rails[section].cards[0]
                window._open_detail(show)
                window.onClick(1005)
                window.onClick(5001)
                self.assertEqual(window.screen, "episodes")
                window.onAction(mock.Mock(getId=lambda: 92))
                self.assertEqual(window.screen, "seasons")
                window.onAction(mock.Mock(getId=lambda: 92))
                self.assertEqual(window.screen, "detail")
                self.assertEqual(window.detail_origin, origin)
                self.assertIsNone(window._detail_source_key)

                window._detail_source_key = "stale-unrelated-source"
                window.onAction(mock.Mock(getId=lambda: 92))
                self.assertEqual(window.screen, origin)
                self.assertIsNone(window._detail_source_key)
                self.assertEqual(window._active_navigation(), navigation)

    def test_back_from_movie_restores_absent_saved_source_without_inference(self):
        self.window.doModal()
        self.window.onClick(2002)
        self.window._open_detail(self.window.controller.rails[0].cards[0])
        self.assertEqual(self.window.screen, "detail")
        self.assertEqual(self.window.detail_origin, "movies")
        self.assertIsNone(self.window._detail_source_key)

        self.window._detail_source_key = "watchlist_shows"
        self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(self.window.screen, "movies")
        self.assertIsNone(self.window._detail_source_key)
        self.assertEqual(self.window._active_navigation(), 2002)

    def test_terminal_rail_keeps_unique_navigation_slots_and_actionable_cards(self):
        self.window.doModal()
        self.window.onClick(2002)
        self.window.setFocusId(5001)
        self.window.onAction(mock.Mock(getId=lambda: 4))
        self.assertEqual(self.window.controller.rails[0].key, "popular_movies")
        self.assertEqual(self.window.controller.hero.title, "Discovery movie")
        visible_slots = {
            control_id: index
            for control_id, index in legacy_grid_slots(self.window).items()
            if self.window.getControl(control_id).visible
        }
        self.assertEqual(len(set(visible_slots.values())), len(visible_slots))
        self.assertEqual(self.window._grid_renderer.slot_target(self.window.getFocusId()), (1, 0))
        self.window.onClick(self.window.getFocusId())
        self.assertEqual(self.window.screen, "files")
        self.assertEqual(self.window.search_query, "Discovery movie")

    def test_lazy_second_rail_preserves_its_physical_focus_and_card_after_loading(self):
        self.window.doModal()
        self.window.onClick(2003)
        self.window._synchronize_rail_slots(start=1)
        self.window._render_rail_controls()
        self.window.controller.section_index = 1
        target = self.window._grid_control_for_target(1, 0)
        self.assertIsNotNone(target)
        self.window.setFocusId(target)
        self.assertEqual(self.window.getFocusId(), self.window._active_rail_control)
        self.assertEqual(self.window._grid_renderer.slot_target(target), (1, 0))
        self.assertTrue(self.window.getControl(target).visible)
        self.assertEqual(self.window.controller.hero.title, "Discovery tvshow")
        self.window.onClick(target)
        self.assertEqual(self.window.screen, "detail")
        self.assertEqual(self.window.detail_card.title, "Discovery tvshow")

    def test_full_tv_back_chain_restores_actionable_second_rail(self):
        self.window.doModal()
        self.window.onClick(2003)
        self.window.onFocus(5002)
        self.window.onClick(5002)
        self.window.onClick(1005)
        self.window.onClick(5001)
        for _ in range(3):
            self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(self.window.screen, "shows")
        self.window.setFocusId(5002)
        self.window.onClick(5002)
        self.assertEqual(self.window.screen, "detail")
        self.assertEqual(self.window.detail_card.title, "Discovery tvshow")

    def test_season_primary_action_names_the_episode_destination(self):
        self.window.doModal()
        self.window.onClick(2003)
        self.window.onFocus(5002)
        self.window.onClick(5002)
        self.window.onClick(1005)
        self.assertEqual(self.window.getControl(1005).label, "Zobrazit epizody")
        self.window.onClick(1005)
        self.assertEqual(self.window.screen, "episodes")

    def test_hero_uses_available_thumb_and_poster_without_creating_artwork(self):
        self.window.doModal()
        for art, expected in (({"thumb": "still.jpg"}, "still.jpg"), ({"poster": "poster.jpg"}, "poster.jpg"), ({}, "")):
            with self.subTest(art=art):
                card = replace(media_card(42, "Episode", "episode"), art=art)
                self.window._reset_rails([Rail("episodes", "Show", (card,))])
                self.assertEqual(self.window.getControl(1001).image, expected)

    def test_all_native_font10_navigation_labels_flow_from_their_measured_widths(self):
        cases = (
            ("default", "NetflixHome.xml", ("Domů", "Filmy", "Seriály", "Můj seznam", "Hledat"),
             (60, 54, 64, 103, 63), (110, 174, 232, 300, 407), 22),
            ("default", "NetflixHome.xml", ("Home", "Movies", "TV shows", "My list", "Search"),
             (60, 66, 82, 62, 64), (110, 174, 244, 330, 396), 22),
            ("default", "NetflixHome.xml", ("Domov", "Filmy", "Seriály", "Môj zoznam", "Hľadať"),
             (68, 54, 64, 104, 65), (110, 182, 240, 308, 416), 22),
            ("nocturne", "NetflixFontsetHome.xml", ("Domů", "Filmy", "Seriály", "Můj seznam", "Hledat"),
             (47, 42, 49, 77, 49), (110, 161, 207, 260, 341), 21),
            ("nocturne", "NetflixFontsetHome.xml", ("Home", "Movies", "TV shows", "My list", "Search"),
             (46, 51, 63, 48, 50), (110, 160, 215, 282, 334), 21),
            ("nocturne", "NetflixFontsetHome.xml", ("Domov", "Filmy", "Seriály", "Môj zoznam", "Hľadať"),
             (53, 42, 49, 78, 52), (110, 167, 213, 266, 348), 21),
        )
        label_ids = (30450, 30421, 30422, 30459, 30463)
        for family, filename, localized, widths, origins, y in cases:
            with self.subTest(family=family, labels=localized):
                addon = Addon()
                original_label = addon.getLocalizedString
                values = dict(zip(label_ids, localized))
                addon.getLocalizedString = lambda string_id, values=values, original=original_label: values.get(string_id, original(string_id))
                window = create_window(
                    addon, providers=Providers(), gui=self.xbmcgui, layout_filename=filename,
                )
                window.doModal()
                self.assertEqual(
                    [window.getControl(control_id).getWidth() for control_id in range(2001, 2006)],
                    list(widths),
                )
                self.assertEqual(
                    [getattr(window.getControl(control_id), "position", None) for control_id in range(2001, 2006)],
                    list(zip(origins, (y,) * 5)),
                )

    def test_navigation_locale_change_reflows_same_window_and_active_card(self):
        addon = Addon()
        original_label = addon.getLocalizedString
        values = dict(zip((30450, 30421, 30422, 30459, 30463), ("Domů", "Filmy", "Seriály", "Můj seznam", "Hledat")))
        values.update({30503: "Chci si stáhnout", 30504: "Historie stahování", 30505: "Nastavení"})
        addon.getLocalizedString = lambda string_id: values.get(string_id, original_label(string_id))
        window = create_window(addon, providers=Providers(), gui=self.xbmcgui)
        window.doModal()
        card = window.controller.hero
        values.update(dict(zip((30450, 30421, 30422, 30459, 30463), ("Home", "Movies", "TV shows", "My list", "Search"))))
        values.update({30503: "Queue", 30504: "Download history", 30505: "Download settings"})
        window._update_navigation()
        self.assertIs(window.controller.hero, card)
        self.assertEqual(window.getControl(2004).label, "My list")
        self.assertEqual(window.getControl(2004).getWidth(), 62)
        self.assertEqual(getattr(window.getControl(2004), "position", None), (330, 22))
        self.assertEqual(getattr(window.getControl(2005), "position", None), (396, 22))
        self.assertEqual([64, 142, 132], [window.getControl(control_id).getWidth() for control_id in (2006, 2007, 2008)])
        self.assertEqual(
            [(902, 22), (970, 22), (1116, 22)],
            [getattr(window.getControl(control_id), "position", None) for control_id in (2006, 2007, 2008)],
        )

    def test_navigation_native_width_change_invalidates_signature_with_unchanged_labels(self):
        self.window.doModal()
        active = self.window._active_navigation()
        labels = tuple(self.window.getControl(control_id).label for control_id in range(2001, 2006))
        control = self.window.getControl(2004)
        control.setWidth(777)
        control.setPosition(269, 22)
        self.window._update_navigation()
        self.assertEqual(self.window._active_navigation(), active)
        self.assertEqual(labels, tuple(self.window.getControl(control_id).label for control_id in range(2001, 2006)))
        self.assertEqual(control.getWidth(), 103)
        self.assertEqual(getattr(control, "position", None), (300, 22))
        self.assertEqual(getattr(self.window.getControl(2005), "position", None), (407, 22))

    def test_unknown_navigation_labels_retain_current_native_widths_without_estimates(self):
        addon = Addon()
        original_label = addon.getLocalizedString
        unknown = ("Unhandled home", "Unhandled movies", "Unhandled shows", "Unhandled watchlist", "Unhandled search")
        values = dict(zip((30450, 30421, 30422, 30459, 30463), unknown))
        addon.getLocalizedString = lambda string_id: values.get(string_id, original_label(string_id))
        window = create_window(addon, providers=Providers(), gui=self.xbmcgui)
        window.doModal()
        native_widths = (60, 70, 49, 131, 50)
        for control_id, width in zip(range(2001, 2006), native_widths):
            window.getControl(control_id).setWidth(width)
        window._update_navigation()
        self.assertEqual([window.getControl(control_id).getWidth() for control_id in range(2001, 2006)], list(native_widths))
        self.assertEqual(
            [getattr(window.getControl(control_id), "position", None) for control_id in range(2001, 2006)],
            [(110, 22), (174, 22), (248, 22), (301, 22), (436, 22)],
        )

    def test_navigation_relayout_preserves_focus_cta_and_has_no_provider_side_effects(self):
        self.window.doModal()
        self.window.setFocusId(2001)
        calls = list(self.providers.calls)
        cta = self.window.getControl(1005)
        before = (cta.label, cta.getWidth(), cta.position, cta.visible)
        self.window._navigation_signature = None
        self.window._update_navigation()
        self.assertEqual(self.window.getFocusId(), 2001)
        self.assertEqual(self.providers.calls, calls)
        self.assertEqual((cta.label, cta.getWidth(), cta.position, cta.visible), before)
        self.assertEqual(self.window.getControl(2001).textcolor, "FFF6F6F7")
        self.assertEqual(self.window.getControl(2005).focusedcolor, "FF101014")
        self.window.onClick(2005)
        self.assertEqual(self.window.screen, "search")

    def test_navigation_does_not_rewrite_identical_state_on_every_hero_update(self):
        self.window.doModal()
        control = self.window.getControl(2002)
        original_set_label = control.setLabel
        control.setLabel = mock.Mock(wraps=original_set_label)
        control.setWidth = mock.Mock(wraps=control.setWidth)
        control.setPosition = mock.Mock(wraps=control.setPosition)
        self.window._update_navigation()
        control.setLabel.assert_not_called()
        control.setWidth.assert_not_called()
        control.setPosition.assert_not_called()
        self.window.onClick(2003)
        control.setLabel.assert_called_once()
        control.setLabel.reset_mock()
        control.setWidth.reset_mock()
        control.setPosition.reset_mock()
        self.window._update_navigation()
        control.setLabel.assert_not_called()
        control.setWidth.assert_not_called()
        control.setPosition.assert_not_called()

    def test_active_navigation_tracks_origin_and_keeps_utilities_accessible(self):
        self.window.doModal()
        self.assertEqual(self.window.getControl(2001).textcolor, "FFF6F6F7")
        self.assertEqual(self.window.getControl(2002).textcolor, "FF9D9D9D")
        self.assertEqual(self.window.getControl(2002).focusedcolor, "FF101014")
        for control_id, expected in ((2002, 2002), (2003, 2003), (2004, 2004), (2005, 2005), (2006, 2006), (2007, 2007)):
            with self.subTest(control_id=control_id):
                self.window.onClick(control_id)
                self.assertEqual(self.window.getControl(expected).textcolor, "FFF6F6F7")
                self.assertEqual(self.window.getControl(2001).textcolor, "FF9D9D9D")
        self.window.onClick(2001)
        self.window.onClick(5001)
        self.assertEqual(self.window.getControl(2005).textcolor, "FFF6F6F7")
        for control_id in (2006, 2007, 2008):
            self.assertTrue(self.window.getControl(control_id).isVisible())

    def test_primary_icon_and_new_search_label_follow_the_real_operation(self):
        self.window.doModal()
        self.window.onClick(2005)
        self.assertEqual(self.window.getControl(1005).label, "Nové hledání")
        self.assertFalse(self.window.getControl(1013).visible)
        self.window.onClick(2001)
        self.window.onClick(2003)
        self.window.setFocusId(5002)
        self.window.onClick(5002)
        self.assertFalse(self.window.getControl(1013).visible)
        self.window.onClick(1005)
        self.assertFalse(self.window.getControl(1013).visible)
        self.window.onClick(2001)
        self.assertFalse(self.window.getControl(1013).visible)

    def test_settings_retries_only_failed_rails_from_mixed_home_previews(self):
        for failed_category in ("shows", "movies"):
            with self.subTest(failed_category=failed_category):
                self.setUp()
                original_discovery = self.providers.load_discovery
                attempts = {}

                def count(key):
                    attempts[key] = attempts.get(key, 0) + 1
                    return attempts[key]

                def preview(category):
                    attempt = count(("preview", category))
                    if category == failed_category and attempt == 1:
                        raise TMDBError("initial mixed preview failure")
                    token = "recovered:" if category == failed_category else "stable:"
                    return Rail(
                        "watchlist_" + category, category,
                        (media_card(1 if category == "movies" else 3, token + category),),
                        status="cache",
                    )

                def discovery(source, retry_generation=0):
                    if source != "popular_movies":
                        return original_discovery(source, retry_generation)
                    count(("discovery", source))
                    return Rail(
                        source, source,
                        (media_card(10, "stable:popular_movies"),), status="content",
                    )

                self.providers.read_watchlist_preview = preview
                self.providers.load_discovery = discovery
                self.window.doModal()
                statuses = {
                    "movies": "error" if failed_category == "movies" else "cache",
                    "shows": "error" if failed_category == "shows" else "cache",
                }
                self.assertEqual(self.window.controller.rails[0].status, statuses["movies"])
                self.assertEqual(self.window.controller.rails[1].status, statuses["shows"])
                self.assertEqual(self.window.controller.rails[2].status, "content")
                before = self.window._nocturne_sequence

                self.window.onClick(2008)

                self.assertEqual(self.window._nocturne_sequence - before, 1)
                self.assertEqual(attempts[("preview", failed_category)], 2)
                successful_category = "movies" if failed_category == "shows" else "shows"
                self.assertEqual(attempts[("preview", successful_category)], 1)
                self.assertEqual(attempts[("discovery", "popular_movies")], 1)
                for category in ("movies", "shows"):
                    rail = self.window.controller.rails[0 if category == "movies" else 1]
                    prefix = "recovered:" if category == failed_category else "stable:"
                    self.assertEqual(rail.status, "cache")
                    self.assertEqual(rail.cards[0].title, prefix + category)
                self.assertEqual(
                    self.window.controller.rails[2].cards[0].title,
                    "stable:popular_movies",
                )

    def test_home_private_preview_failure_keeps_public_rail_and_bounded_reads(self):
        original_preview = self.providers.read_watchlist_preview
        preview_calls = []

        def preview(category):
            preview_calls.append(category)
            if category == "movies":
                raise TMDBError("private token and preview transport details")
            return original_preview(category)

        self.providers.read_watchlist_preview = preview
        self.window.doModal()

        self.assertEqual(self.window.screen, "home")
        self.assertEqual(len(self.window.controller.rails), 6)
        self.assertEqual(self.window.controller.rails[0].status, "error")
        self.assertEqual(self.window.controller.rails[0].error, "Chyba")
        self.assertEqual(self.window.controller.rails[2].status, "content")
        self.assertEqual(self.window.controller.rails[2].cards[0].title, "Discovery movie")
        self.assertEqual(preview_calls, ["movies", "shows"])
        self.assertEqual(self.providers.calls.count(("preview", "shows")), 1)
        self.assertEqual(self.providers.calls.count(("discover", "popular_movies")), 1)
        self.assertEqual(self.providers.calls.count(("discover", "popular_shows")), 1)
        self.assertEqual(self.providers.calls.count(("discover", "top_rated_movies")), 1)
        self.assertNotIn(("discover", "top_rated_shows"), self.providers.calls)
        displayed = " ".join(
            [self.window.controller.rails[0].error, self.window.getControl(1002).label]
            + [item.label for control_id in range(5001, 5007) for item in self.window.getControl(control_id).items]
        )
        self.assertNotIn("private token", displayed)

    def test_home_discovery_failure_observes_loading_before_provider_call(self):
        self.providers.read_watchlist_preview = lambda category: Rail(
            "watchlist_" + category, category, (), status="cache",
        )
        observations = []
        discovered_sources = []

        def discover(source, retry_generation=0):
            discovered_sources.append(source)
            observations.append((
                self.window.screen,
                tuple((rail.key, rail.status) for rail in self.window.controller.rails),
                legacy_grid_slots(self.window).get(5001),
                tuple(item.label for item in self.window.getControl(5001).items),
            ))
            raise OSError("private discovery transport details")

        self.providers.load_discovery = discover
        self.window.doModal()

        for source, observation in zip(discovered_sources, observations):
            with self.subTest(source=source):
                self.assertEqual(observation[0], "home")
                self.assertIn((source, "loading"), observation[1])
                self.assertNotIn(("top_rated_shows", "loading"), observation[1])
        self.assertEqual(len(observations), 3)
        self.assertEqual(set(discovered_sources), {"popular_movies", "popular_shows", "top_rated_movies"})
        self.assertEqual(self.window.controller.rails[2].status, "error")
        self.assertEqual(self.window.controller.rails[2].error, "Chyba")
        self.assertEqual(self.window.getControl(5001).items[0].label, "Zkusit znovu")

    def test_media_screen_never_reads_watchlist_and_loads_only_matching_discovery(self):
        self.window.doModal()
        self.providers.calls = []
        preview = mock.Mock(side_effect=AssertionError("media screen must not read watchlist"))
        self.providers.read_watchlist_preview = preview

        self.window.onClick(2002)

        self.assertEqual(self.window.screen, "movies")
        self.assertEqual(
            [rail.key for rail in self.window.controller.rails],
            ["popular_movies", "top_rated_movies"],
        )
        self.assertEqual([rail.status for rail in self.window.controller.rails], ["content", "content"])
        self.assertEqual(self.providers.calls.count(("discover", "popular_movies")), 1)
        self.assertEqual(self.providers.calls.count(("discover", "top_rated_movies")), 1)
        preview.assert_not_called()
        self.assertFalse(any(call[1] in ("popular_shows", "top_rated_shows") for call in self.providers.calls if call[0] == "discover"))

    def test_watchlist_reads_observe_independent_loading_state(self):
        self.window.doModal()
        original_open = self.providers.open_watchlist
        observations = []

        def open_watchlist(category, manual_refresh=False):
            observations.append((
                category,
                manual_refresh,
                tuple((rail.key, rail.status) for rail in self.window.controller.rails),
            ))
            return original_open(category, manual_refresh)

        self.providers.open_watchlist = open_watchlist
        self.providers.calls = []
        self.window._show_watchlist(manual_refresh=True)

        expected = [
            (
                "movies", True,
                (("watchlist_movies", "loading"), ("watchlist_shows", "loading")),
            ),
            (
                "shows", True,
                (("watchlist_movies", "loading"), ("watchlist_shows", "loading")),
            ),
        ]
        self.assertEqual(observations, expected)
        self.assertEqual(self.providers.calls, [("watchlist", "movies", True), ("watchlist", "shows", True)])
        self.assertEqual(self.window.screen, "watchlist")

    def test_watchlist_queue_epoch_change_stales_group_without_applying_cards(self):
        self.window.doModal()
        original_open = self.providers.open_watchlist

        def open_watchlist(category, manual_refresh=False):
            rail = original_open(category, manual_refresh)
            if category == "movies":
                self.window._queue_epoch += 1
            return rail

        self.providers.open_watchlist = open_watchlist
        self.providers.calls = []
        self.window._show_watchlist()

        self.assertEqual(self.providers.calls, [
            ("watchlist", "movies", False), ("watchlist", "shows", False),
        ])
        self.assertEqual(self.window.screen, "watchlist")
        self.assertEqual([rail.status for rail in self.window.controller.rails], ["loading", "loading"])
        self.assertFalse(any(rail.cards for rail in self.window.controller.rails))

    def test_season_and_episode_retries_install_loading_before_each_provider(self):
        self.window.doModal()
        self.window.onClick(2003)
        self.window.setFocusId(5002)
        self.window.onClick(5002)
        selected_show = self.window.detail_card
        original_seasons = self.providers.open_seasons
        season_observations = []
        season_attempts = []

        def open_seasons(show_id, category="shows"):
            season_attempts.append(show_id)
            season_observations.append((
                self.window.screen,
                tuple((rail.key, rail.status) for rail in self.window.controller.rails),
                tuple(item.label for item in self.window.getControl(5001).items),
            ))
            if len(season_attempts) == 1:
                raise TMDBError("private season failure")
            return original_seasons(show_id, category)

        self.providers.open_seasons = open_seasons
        self.window.onClick(1005)
        self.assertEqual(self.window.screen, "detail")
        self.assertEqual(self.window.getControl(1005).label, "Zkusit znovu")
        self.assertTrue(self.window._tmdb_matches(selected_show))
        self.window.onClick(1005)
        self.assertEqual(self.window.screen, "seasons")
        self.assertEqual(len(self.window.controller.rails[0].cards), 1)
        selected_season = self.window.controller.rails[0].cards[0]

        original_episodes = self.providers.open_episodes
        episode_observations = []
        episode_attempts = []

        def open_episodes(show_id, season, title):
            episode_attempts.append((show_id, season, title))
            episode_observations.append((
                self.window.screen,
                tuple((rail.key, rail.status) for rail in self.window.controller.rails),
                tuple(item.label for item in self.window.getControl(5001).items),
            ))
            if len(episode_attempts) == 1:
                raise TMDBError("private episode failure")
            return original_episodes(show_id, season, title)

        self.providers.open_episodes = open_episodes
        self.window.onClick(5001)
        self.assertEqual(self.window.screen, "seasons")
        self.assertEqual(self.window.getControl(1005).label, "Zkusit znovu")
        self.assertTrue(self.window._tmdb_matches(selected_season))
        self.window.onClick(1005)
        self.assertEqual(self.window.screen, "episodes")
        self.assertEqual(len(self.window.controller.rails[0].cards), 1)
        self.assertEqual(season_attempts, [selected_show.media_id] * 2)
        self.assertEqual(episode_attempts, [(selected_show.media_id, 1, "Season Original")] * 2)
        self.assertEqual(season_observations, [
            ("seasons", (("seasons", "loading"),), ("Načítám…",)),
            ("seasons", (("seasons", "loading"),), ("Načítám…",)),
        ])
        self.assertEqual(episode_observations, [
            ("episodes", (("episodes", "loading"),), ("Načítám…",)),
            ("episodes", (("episodes", "loading"),), ("Načítám…",)),
        ])

    def test_home_start_and_completion_use_only_start_and_final_render_transactions(self):
        renders = []
        original = self.window._render_rail_controls
        self.window._render_rail_controls = lambda: (renders.append(self.window.screen), original())
        self.window._grid_reads_enabled = False
        self.window.onFocus = lambda control_id: None

        self.window._window._show_home()
        for worker in self.window._operation_coordinator.workers:
            worker.join(10)
            self.assertFalse(worker.is_alive())
        self.window._drain_nocturne_operations()

        self.assertEqual(renders, ["home", "home"])
        self.assertTrue(all(rail.cards for rail in self.window.controller.rails[:3]))

    def test_focus_only_render_reuses_grid_geometry_until_structure_changes(self):
        self.window.doModal()
        builds = []
        original = self.window._new_grid_document
        self.window._new_grid_document = lambda: (builds.append(1), original())[1]

        self.window._render_rail_controls()
        self.window._render_rail_controls()
        self.assertEqual(builds, [])

        rail = self.window.controller.rails[0]
        self.window.controller.replace_rail(replace(rail, title=rail.title + " changed"))
        self.window._render_rail_controls()
        self.assertEqual(builds, [1])
        self.window._render_rail_controls()
        self.assertEqual(builds, [1])

    def test_native_action_and_click_open_seasons_only_once(self):
        self.window.doModal()
        self.window.onClick(2003)
        self.window.onFocus(5002)
        self.window.onClick(5002)
        show_id = self.window.detail_card.media_id
        self.window.setFocusId(1005)
        self.window.onClick(1005)
        self.window.onAction(mock.Mock(getId=lambda: 7))
        self.assertEqual(self.providers.calls.count(("seasons", show_id)), 1)
        self.assertFalse(any(call[0] == "episodes" for call in self.providers.calls))
        self.assertEqual(self.window.screen, "seasons")
        self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(self.window.screen, "detail")
        self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(self.window.screen, "shows")

    def test_failed_season_fetch_has_native_tmdb_retry_without_advancing_detail_history(self):
        self.window.doModal()
        self.window.onClick(2003)
        self.window.setFocusId(5002)
        self.window.onClick(5002)
        show_id = self.window.detail_card.media_id
        attempts = []
        original_open = self.providers.open_seasons
        def flaky(show_id, category="shows"):
            attempts.append(show_id)
            if len(attempts) == 1:
                raise TMDBError("private TMDB failure")
            return original_open(show_id, category)
        self.providers.open_seasons = flaky
        self.providers.runtime = mock.Mock()
        self.providers.runtime.notifications = []
        self.providers.runtime.notify = self.providers.runtime.notifications.append
        self.window.onClick(1005)
        self.assertEqual(self.window.screen, "detail")
        self.assertEqual(self.window.getControl(1005).label, "Zkusit znovu")
        self.assertEqual(self.window.getControl(1004).label, "Chyba při komunikaci s TMDB API")
        self.assertEqual(self.window.getControl(1002).label, "Discovery tvshow")
        self.assertEqual(self.providers.runtime.notifications, [])
        self.assertEqual([entry[0] for entry in self.window.controller._history], ["shows"])
        self.window.onClick(1005)
        self.assertEqual(self.window.screen, "seasons")
        self.assertEqual(self.window.getControl(1004).label, "Plot for Season")
        self.assertEqual(attempts, [show_id, show_id])
        self.assertFalse(self.providers.runtime.notifications)

    def test_tmdb_failure_is_scoped_to_original_season_not_newly_focused_one(self):
        self.providers.open_seasons = lambda show_id, category="shows": (
            replace(media_card(show_id, "Season 1", "season"), season=1, original_title="Discovery tvshow", plot="First season"),
            replace(media_card(show_id, "Season 2", "season"), season=2, original_title="Discovery tvshow", plot="Second season"),
        )
        original_open = self.providers.open_episodes
        attempts = []
        def flaky(show_id, season, title):
            attempts.append((show_id, season, title))
            if len(attempts) == 1:
                raise TMDBError("private episode failure")
            return original_open(show_id, season, title)
        self.providers.open_episodes = flaky
        self.providers.runtime = mock.Mock()
        self.providers.runtime.notifications = []
        self.providers.runtime.notify = self.providers.runtime.notifications.append
        self.window.doModal()
        self.window.onClick(2003)
        self.window.setFocusId(5002)
        self.window.onClick(5002)
        self.window.onClick(1005)
        self.window.onClick(5001)
        show_id = self.window.controller.hero.media_id
        self.assertEqual(self.window.getControl(1005).label, "Zkusit znovu")
        self.window.getControl(5001).selectItem(1)
        self.window.onFocus(5001)
        self.assertEqual(self.window.controller.hero.season, 2)
        self.assertEqual(self.window.getControl(1005).label, "Zobrazit epizody")
        self.assertEqual(self.window.getControl(1004).label, "Second season")
        self.window.setFocusId(1005)
        self.window.onClick(1005)
        self.assertEqual(self.window.screen, "episodes")
        self.assertEqual(attempts, [(show_id, 1, "Discovery tvshow"), (show_id, 2, "Discovery tvshow")])

    def test_failed_episode_fetch_preserves_season_and_its_history_before_retry(self):
        self.window.doModal()
        self.window.onClick(2003)
        self.window.setFocusId(5002)
        self.window.onClick(5002)
        self.window.onClick(1005)
        original_open = self.providers.open_episodes
        failed_once = [False]
        def flaky(show_id, season, title):
            if not failed_once[0]:
                failed_once[0] = True
                raise TMDBError("private episode failure")
            return original_open(show_id, season, title)
        self.providers.open_episodes = flaky
        self.providers.runtime = mock.Mock()
        self.providers.runtime.notifications = []
        self.providers.runtime.notify = self.providers.runtime.notifications.append
        self.window.onClick(5001)
        self.assertEqual(self.window.screen, "seasons")
        self.assertEqual(self.window.getControl(1002).label, "Season")
        self.assertEqual(self.window.getControl(1005).label, "Zkusit znovu")
        self.assertEqual(self.window.getControl(1004).label, "Chyba při komunikaci s TMDB API")
        self.assertEqual(self.window.getFocusId(), 1005)
        self.assertEqual(self.providers.runtime.notifications, [])
        self.assertEqual([entry[0] for entry in self.window.controller._history], ["shows", "detail"])
        self.window.onClick(1005)
        self.assertEqual(self.window.screen, "episodes")
        self.assertEqual(self.window.getControl(1002).label, "Pilot")

    def test_tmdb_failure_explicitly_focuses_retry_despite_rail_preservation(self):
        self.window.doModal()
        self.window.onClick(2003)
        self.window.setFocusId(5002)
        self.window.onClick(5002)
        self.window.onClick(1005)
        self.providers.open_episodes = mock.Mock(side_effect=TMDBError("private episode failure"))
        self.window._focus_after_actions = lambda previous_focus: None
        self.window.setFocusId(5001)
        self.window.onClick(5001)
        self.assertEqual(self.window.screen, "seasons")
        self.assertEqual(self.window.getControl(1005).label, "Zkusit znovu")
        self.assertEqual(self.window.getFocusId(), 1005)

    def test_non_scoped_tmdb_failure_does_not_create_dead_retry(self):
        attempts = []
        def fail_watched(media_id, category):
            attempts.append((media_id, category))
            raise TMDBError("private watched failure")
        self.providers.mark_watched = fail_watched
        self.providers.runtime = mock.Mock()
        self.window.doModal()
        plot = self.window.controller.hero.plot
        self.window.setFocusId(1007)
        self.window.onClick(1007)
        self.assertFalse(self.window._tmdb_operation_failed)
        self.assertEqual(self.window.getControl(1005).label, "Najít na Webshare")
        self.assertEqual(self.window.getControl(1004).label, plot)
        self.assertTrue(self.window.getControl(1007).visible)
        self.assertEqual(self.window.getFocusId(), 1007)
        self.window.onClick(1007)
        self.assertEqual(len(attempts), 2)

    def test_back_from_failed_tmdb_operation_clears_only_temporary_error(self):
        self.window.doModal()
        self.window.onClick(2003)
        self.window.setFocusId(5002)
        self.window.onClick(5002)
        self.window.onClick(1005)
        self.providers.open_episodes = mock.Mock(side_effect=TMDBError("private episode failure"))
        self.providers.runtime = mock.Mock()
        self.window.onClick(5001)
        self.assertTrue(self.window._tmdb_operation_failed)
        self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(self.window.screen, "detail")
        self.assertFalse(self.window._tmdb_operation_failed)
        self.assertEqual(self.window.getControl(1005).label, "Zobrazit sezóny")
        self.assertEqual(self.window.getControl(1004).label, self.window.detail_card.plot)

    def test_failed_season_fetch_does_not_insert_another_detail_history_entry(self):
        from yawsp_app.webshare import WebshareError

        self.window.doModal()
        self.window.onClick(2003)
        self.window.onFocus(5002)
        self.window.onClick(5002)
        original_plot = self.window.detail_card.plot
        self.providers.open_seasons = lambda show_id, category="shows": (_ for _ in ()).throw(WebshareError("offline private token"))
        self.providers.runtime = mock.Mock()
        self.providers.runtime.notifications = []
        self.providers.runtime.notify = self.providers.runtime.notifications.append
        self.window.onClick(1005)
        self.assertEqual(self.window.screen, "detail")
        self.assertFalse(self.window._tmdb_operation_failed)
        self.assertEqual(self.window.getControl(1005).label, "Zobrazit sezóny")
        self.assertEqual(self.window.getControl(1004).label, original_plot)
        self.assertEqual(self.providers.runtime.notifications, ["30107"])
        self.assertNotIn("private token", self.window.getControl(1004).label)
        self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(self.window.screen, "shows")

    def test_season_oserror_uses_generic_notification_not_tmdb_retry(self):
        self.window.doModal()
        self.window.onClick(2003)
        self.window.onFocus(5002)
        self.window.onClick(5002)
        self.providers.open_seasons = lambda show_id, category="shows": (_ for _ in ()).throw(OSError("private storage detail"))
        self.providers.runtime = mock.Mock()
        self.providers.runtime.notifications = []
        self.providers.runtime.notify = self.providers.runtime.notifications.append
        self.window.onClick(1005)

        self.assertEqual(self.window.screen, "detail")
        self.assertFalse(self.window._tmdb_operation_failed)
        self.assertEqual(self.window.getControl(1005).label, "Zobrazit sezóny")
        self.assertEqual(self.window.getControl(1004).label, self.window.detail_card.plot)
        self.assertEqual(self.providers.runtime.notifications, ["30107"])

    def test_visible_cold_grid_sources_are_requested_once_for_renders_and_wheel(self):
        self.window.initialized = True
        self.window.screen = "movies"
        cold = [Rail(source, source, status="cold") for source in (
            "top_rated_movies", "popular_shows", "top_rated_shows",
        )]
        self.window._reset_rails([Rail(
            "popular_movies", "Movies", (media_card(1, "Visible"),), status="content",
        )] + cold)
        self.assertEqual(self.providers.calls.count(("discover", "top_rated_movies")), 1)
        self.assertEqual(self.providers.calls.count(("discover", "popular_shows")), 1)
        for worker in self.window._operation_coordinator.workers:
            worker.join(2)
            self.assertFalse(worker.is_alive())
        self.window.onFocus(59999)
        self.assertEqual(self.window.controller.rails[3].status, "cold")
        baseline = list(self.providers.calls)
        primary = mock.Mock(wraps=self.window._primary)
        self.window._primary = primary
        self.window.setFocusId(self.window._grid_control_for_target(0, 0))

        for _ in range(3):
            self.window._render_rail_controls()
            self.window.onAction(mock.Mock(getId=lambda: 104))
        selected = self.window.hero
        self.assertEqual(baseline, self.providers.calls)
        self.window._scroll_grid(10000)
        for worker in self.window._operation_coordinator.workers:
            worker.join(2)
            self.assertFalse(worker.is_alive())
        self.window.onFocus(59999)
        for _ in range(3):
            self.window._scroll_grid(132)
        self.assertEqual(self.window.controller.rails[3].status, "content")
        self.assertEqual(self.providers.calls.count(("discover", "top_rated_shows")), 1)
        self.assertEqual(
            self.providers.calls.count(("discover", "top_rated_movies")), 1,
        )
        self.assertIs(self.window.hero, selected)
        primary.assert_not_called()
        self.assertEqual(self.window.screen, "movies")

    def test_native_position_reads_use_kodi_api_not_python_control_attributes(self):
        class KodiPositionControl(Control):
            def __getattribute__(self, name):
                if name == "position":
                    raise AttributeError("Kodi controls expose getY(), not Python position")
                return Control.__getattribute__(self, name)

            def setPosition(self, x, y):
                object.__setattr__(self, "native_y", y)

            def getY(self):
                return object.__getattribute__(self, "native_y")

        native = create_native_window(Addon(), providers=Providers(), gui=self.xbmcgui)
        self.addCleanup(native.close_resources)
        native.initialized = True
        original_get = native.getControl
        strict = {}

        def get_control(control_id):
            if control_id not in (1002, 1003, 1004):
                return original_get(control_id)
            if control_id not in strict:
                strict[control_id] = KodiPositionControl(control_id)
            return strict[control_id]

        native.getControl = get_control
        native._reset_rails([Rail(
            "popular_movies", "Movies", (media_card(1, "Native position"),), status="content",
        )])
        self.assertEqual(native.hero.title, "Native position")
        self.assertEqual(native._grid_offset, 0)

    def test_scrolled_hero_visibility_is_independent_for_each_control(self):
        for filename in ("NetflixHome.xml", "NetflixFontsetHome.xml"):
            with self.subTest(layout=filename):
                window = create_native_window(
                    Addon(), providers=Providers(), gui=self.xbmcgui, layout_filename=filename,
                )
                self.addCleanup(window.close_resources)
                window.initialized = True
                window._reset_rails([Rail(
                    "popular_movies", "Movies", (media_card(1, "Scrolled hero"),), status="content",
                )])
                window._grid_offset = 160
                window._position_grid_hero()

                self.assertEqual(window.getControl(1002).getY(), (170 if filename == "NetflixFontsetHome.xml" else 173) - 160)
                self.assertFalse(window.getControl(1002).visible)
                self.assertEqual(window.getControl(1003).getY(), (236 if filename == "NetflixFontsetHome.xml" else 237) - 160)
                self.assertTrue(window.getControl(1003).visible)
                self.assertEqual(window.getControl(1004).getY(), (261 if filename == "NetflixFontsetHome.xml" else 265) - 160)
                self.assertTrue(window.getControl(1004).visible)

    def test_reopening_current_screen_requests_each_visible_cold_source_once(self):
        self.window.doModal()
        for source in ("popular_movies", "popular_shows", "top_rated_movies"):
            self.assertEqual(self.providers.calls.count(("discover", source)), 1)
        self.window.onClick(2001)
        for source in ("popular_movies", "popular_shows", "top_rated_movies"):
            self.assertEqual(self.providers.calls.count(("discover", source)), 2, source)
        self.assertNotIn(("discover", "top_rated_shows"), self.providers.calls)
        self.assertTrue(self.window.controller.rails[3].cards)
        self.assertTrue(self.window.controller.rails[4].cards)

        self.window.onClick(2002)
        baseline = self.providers.calls.count(("discover", "top_rated_movies"))
        self.window.onClick(2002)
        self.assertEqual(self.providers.calls.count(("discover", "top_rated_movies")), baseline + 1)
        self.assertTrue(self.window.controller.rails[1].cards)

    def test_unrelated_late_result_does_not_restore_stale_slot_over_new_focus(self):
        self.window.initialized = True
        self.window.screen = "movies"
        self.window._reset_rails([
            Rail("popular_movies", "Movies", (media_card(1, "Changed"),), status="content"),
            Rail("top_rated_movies", "Other", (media_card(2, "A"), media_card(3, "B")), status="content"),
        ])
        first = self.window._grid_control_for_target(1, 0)
        second = self.window._grid_control_for_target(1, 1)
        self.assertIsNotNone(first)
        self.assertIsNotNone(second)
        self.assertNotEqual(first, second)
        self.window.setFocusId(first)
        self.window._begin_nocturne_read(
            "discovery", ("popular_movies", 0, "Popular"), (0,),
        )
        second = self.window._grid_control_for_target(1, 1)
        self.window.setFocusId(second)
        self.assertEqual(self.window.hero.title, "B")
        self.window.onFocus(59999)

        self.assertEqual(self.window._grid_renderer.slot_target(self.window.getFocusId()), (1, 1))
        self.assertEqual(self.window.hero.title, "B")

    def test_wheel_never_leaves_selected_card_partially_visible(self):
        self.window.initialized = True
        self.window._reset_rails([Rail(
            "popular_movies", "Movies",
            tuple(media_card(index, "Card {0}".format(index)) for index in range(36)), status="content",
        )])
        self.window.setFocusId(self.window._grid_control_for_target(0, 0))
        for _ in range(8):
            self.window.onAction(mock.Mock(getId=lambda: 105))
            focus = self.window.getFocusId()
            selected = (self.window.controller.section_index, self.window.controller.card_index)
            self.assertEqual(self.window._grid_renderer.slot_target(focus), selected)
            self.assertEqual(self.window.getControl(focus).getHeight(), 120)
            self.assertTrue(all(self.window.getControl(control_id).visible for control_id in range(5401, 5405)))

    def test_wheel_to_status_viewport_restores_an_actionable_retry(self):
        self.window.initialized = True
        self.window.screen = "movies"
        self.window._reset_rails([
            Rail("popular_movies", "Movies", tuple(
                media_card(index, "Card {0}".format(index)) for index in range(12)
            ), status="content"),
            Rail("popular_shows", "Failed shows", status="error"),
            Rail("top_rated_movies", "Failed top movies", status="error"),
            Rail("top_rated_shows", "Failed top shows", status="error"),
            Rail("broken_four", "Fourth failed collection", status="error"),
            Rail("broken_five", "Fifth failed collection", status="error"),
        ])
        self.window.setFocusId(self.window._grid_control_for_target(0, 0))
        self.window._scroll_grid(10000)

        focus = self.window.getFocusId()
        self.assertIn(focus, range(5650, 5656))
        target = self.window._grid_renderer.slot_target(focus)
        self.assertIsNotNone(target)
        self.assertEqual(self.window.getControl(focus).getHeight(), 120)
        self.assertEqual(self.window.controller.rails[target[0]].status, "error")
        retry_key = self.window.controller.rails[target[0]].key
        self.assertIn(retry_key, ("popular_shows", "top_rated_movies", "top_rated_shows"))
        self.assertEqual(self.providers.calls.count(("discover", retry_key)), 0)
        self.window.onClick(focus)
        self.assertEqual(self.providers.calls.count(("discover", retry_key)), 1)
        self.assertEqual(self.window.controller.rails[target[0]].status, "content")

    def test_native_navigation_enters_retry_from_top_navigation(self):
        self.window.initialized = True
        self.window.screen = "movies"
        self.window._reset_rails([Rail("popular_movies", "Failed", status="error")])
        self.window.setFocusId(2001)
        self.assertGreater(len(self.window.controller.rails), 0)

        self.window.onAction(mock.Mock(getId=lambda: 4))

        focus = self.window.getFocusId()
        self.assertIn(focus, range(5650, 5656))
        self.assertEqual(self.window._grid_renderer.slot_target(focus), (0, 0))
        self.assertEqual(self.window.getControl(focus).getHeight(), 120)
        self.assertEqual(self.window.getControl(1002).label, "Chyba")

    def test_show_more_up_uses_cta_or_reveals_grid_not_a_hidden_action(self):
        self.window.initialized = True
        self.window._reset_rails([Rail(
            "popular_movies", "Movies",
            tuple(media_card(index, "Card {0}".format(index)) for index in range(36)), status="content",
        )])
        self.window.setFocusId(self.window._grid_control_for_target(0, 6))
        self.window.setFocusId(5301)
        self.window._scroll_grid(396)
        self.window.setFocusId(5301)
        self.assertLess(self.window.getControl(1005).getY(), self.window._grid_renderer.viewport_top)

        self.window.onAction(mock.Mock(getId=lambda: 3))

        focus = self.window.getFocusId()
        self.assertNotEqual(focus, 1005)
        self.assertIn(focus, range(5600, 5636))
        self.assertEqual(self.window.getControl(focus).getHeight(), 120)
        self.assertEqual(
            self.window._grid_renderer.slot_target(focus),
            (self.window.controller.section_index, self.window.controller.card_index),
        )
        self.assertNotEqual(self.window.screen, "detail")

    def test_scrollbar_info_label_string_is_accepted_without_media_activation(self):
        self.window.initialized = True
        self.window._reset_rails([Rail(
            "popular_movies", "Movies",
            tuple(media_card(index, "Card {0}".format(index)) for index in range(36)), status="content",
        )])
        self.window.setFocusId(5600)
        xbmc = mock.Mock()
        xbmc.getInfoLabel.return_value = "381"
        primary = mock.Mock(wraps=self.window._primary)
        self.window._primary = primary
        with mock.patch.dict("sys.modules", {"xbmc": xbmc}):
            self.window.setFocusId(5703)
            self.window.onAction(mock.Mock(getId=lambda: 100))

        self.assertGreater(self.window._grid_offset, 0)
        self.assertLess(self.window._grid_offset, self.window._grid_renderer.max_offset)
        self.assertEqual(self.window.getControl(self.window.getFocusId()).getHeight(), 120)
        primary.assert_not_called()
        self.assertEqual(self.window.screen, "home")

    def test_amount2_render_y_scrolls_logical_grid_without_media_activation(self):
        self.window.initialized = True
        self.window._reset_rails([Rail(
            "popular_movies", "Movies",
            tuple(media_card(index, "Card {0}".format(index)) for index in range(36)), status="content",
        )])
        self.window.setFocusId(self.window._grid_control_for_target(0, 0))
        primary = mock.Mock(wraps=self.window._primary)
        self.window._primary = primary
        self.window.getHeight = mock.Mock(return_value=720)
        xbmc = mock.Mock()
        xbmc.getInfoLabel.side_effect = lambda label: "1080" if label == "System.ScreenHeight" else "unsupported"

        # Render-pixel conversion: 429/579/990 * 720/1080 = logical 286/386/660.
        cases = (
            (106, 429.0, 88, (0, 0)),
            (106, 579.0, 269, (0, 0)),
            (100, 990.0, 519, (0, 12)),
        )
        for action_id, amount2, expected_offset, expected_target in cases:
            with self.subTest(amount2=amount2):
                self.window.setFocusId(5703)
                action = mock.Mock(
                    spec=("getId", "getAmount1", "getAmount2"),
                    getId=lambda: action_id, getAmount1=lambda: 2835.0,
                    getAmount2=lambda: amount2,
                )
                with mock.patch.dict("sys.modules", {"xbmc": xbmc}):
                    self.window.onAction(action)

                self.assertEqual(self.window._grid_offset, expected_offset)
                self.assertEqual(
                    (self.window.controller.section_index, self.window.controller.card_index),
                    expected_target,
                )
                expected_card = self.window.controller.rails[expected_target[0]].cards[expected_target[1]]
                self.assertIs(self.window.hero, expected_card)
                self.assertEqual(self.window._grid_renderer.slot_target(self.window.getFocusId()), expected_target)
                self.assertEqual(self.window.screen, "home")
        primary.assert_not_called()

    def test_amount2_scroll_ignores_unusable_screen_height_and_restores_fallback(self):
        self.window.initialized = True
        self.window._reset_rails([Rail(
            "popular_movies", "Movies",
            tuple(media_card(index, "Card {0}".format(index)) for index in range(36)), status="content",
        )])
        self.window.setFocusId(5600)
        selected = self.window.hero
        primary = mock.Mock(wraps=self.window._primary)
        self.window._primary = primary
        self.window.getHeight = mock.Mock(return_value=720)
        for screen_height in ("0", "-1080", "not-a-number", "NaN", "Infinity"):
            with self.subTest(screen_height=screen_height):
                self.window.setFocusId(5703)
                action = mock.Mock(
                    spec=("getId", "getAmount1", "getAmount2"),
                    getId=lambda: 100, getAmount1=lambda: 2835.0,
                    getAmount2=lambda: 429.0,
                )
                xbmc = mock.Mock()
                xbmc.getInfoLabel.side_effect = (
                    lambda label: screen_height if label == "System.ScreenHeight" else "381"
                )
                with mock.patch.dict("sys.modules", {"xbmc": xbmc}):
                    self.window.onAction(action)

                self.assertEqual(self.window._grid_offset, 260)
                self.assertEqual(self.window._grid_renderer.slot_target(self.window.getFocusId()), (0, 0))
                self.assertIs(self.window.hero, selected)
                self.assertEqual(self.window.screen, "home")
        primary.assert_not_called()

    def _prepare_trough_receipt_test(self):
        self.window.initialized = True
        self.window._reset_rails([Rail(
            "popular_movies", "Movies",
            tuple(media_card(index, "Card {0}".format(index)) for index in range(36)), status="content",
        )])
        self.window.setFocusId(self.window._grid_control_for_target(0, 0))
        for unused_step in range(3):
            self.window.onAction(mock.Mock(getId=lambda: 4))
        self.assertEqual(
            (self.window.controller.section_index, self.window.controller.card_index),
            (0, 18),
        )
        primary = mock.Mock(wraps=self.window._primary)
        self.window._primary = primary
        self.window.getHeight = mock.Mock(return_value=720)
        xbmc = mock.Mock()
        xbmc.getInfoLabel.side_effect = (
            lambda label: "1080" if label == "System.ScreenHeight" else "unsupported"
        )
        patcher = mock.patch.dict("sys.modules", {"xbmc": xbmc})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.assertEqual(
            (
                self.window._grid_renderer.viewport_top,
                self.window._grid_renderer.viewport_height,
                self.window.getControl(5702).getHeight(),
                self.window._grid_renderer.max_offset,
            ),
            (60, 642, 355, 519),
        )
        # (386 - 60 - 355 / 2) / (642 - 355) * 519 = 268.55 -> 269.
        # (660 - 60 - 355 / 2) / (642 - 355) > 1, so Y=660 clamps to 519.
        return primary

    @staticmethod
    def _trough_pointer(action_id, amount2=None, pos_y=None):
        return mock.Mock(
            spec=("getId", "getAmount1", "getAmount2", "getPosY"),
            getId=lambda: action_id, getAmount1=lambda: 2835.0,
            getAmount2=lambda: amount2, getPosY=lambda: pos_y,
        )

    def _drag_trough_to_cached_386(self):
        self.window.setFocusId(5703)
        self.window.onAction(self._trough_pointer(106, 579.0))
        self.assertEqual(self.window._grid_pointer_y, 386.0)
        self.assertEqual(self.window._grid_offset, 269)
        self.assertIsNotNone(self.window._grid_renderer.slot_target(self.window.getFocusId()))

    def _assert_trough_card_identity(self, primary):
        target = (self.window.controller.section_index, self.window.controller.card_index)
        self.assertEqual(target, (0, 18))
        self.assertIs(self.window.hero, self.window.controller.rails[0].cards[18])
        self.assertEqual(self.window._grid_renderer.slot_target(self.window.getFocusId()), target)
        self.assertEqual(self.window.screen, "home")
        primary.assert_not_called()

    def _assert_trough_idle(self):
        self.assertIsNone(getattr(self.window, "_trough_receipt", None))
        self.assertIsNone(getattr(self.window, "_trough_scroll_identity", None))
        self.assertIsNone(getattr(self.window, "_trough_pointer_identity", None))

    def test_trough_receipt_click_before_action_uses_current_pointer_once(self):
        primary = self._prepare_trough_receipt_test()
        self._drag_trough_to_cached_386()

        self.window.onClick(5703)
        self.assertEqual(self.window._grid_offset, 269, "the click must not consume stale cached Y=386")
        self.window.onAction(self._trough_pointer(100, 990.0))

        self.assertEqual(self.window._grid_pointer_y, 660.0)
        self.assertEqual(self.window._grid_offset, 519)
        self.assertIsNone(getattr(self.window, "_trough_receipt", None))
        self._assert_trough_card_identity(primary)

    def test_trough_receipt_inverse_action_click_ack_does_not_scroll_twice(self):
        primary = self._prepare_trough_receipt_test()
        scroll = mock.Mock(wraps=self.window._scroll_grid_pointer)
        self.window._scroll_grid_pointer = scroll
        self.window.setFocusId(5703)

        self.window.onAction(self._trough_pointer(100, 990.0))
        self.assertEqual(self.window._grid_offset, 519)
        self.window.onClick(5703)

        self.assertEqual(scroll.call_count, 1, "the linked click must only acknowledge the action scroll")
        self.assertEqual(self.window._grid_offset, 519)
        self.assertIsNone(getattr(self.window, "_trough_receipt", None))
        self._assert_trough_card_identity(primary)

    def test_trough_receipt_two_cycles_do_not_replay_a_previous_interaction(self):
        primary = self._prepare_trough_receipt_test()
        scroll = mock.Mock(wraps=self.window._scroll_grid_pointer)
        self.window._scroll_grid_pointer = scroll

        for cycle in range(2):
            with self.subTest(cycle=cycle):
                self._drag_trough_to_cached_386()
                self.window.onClick(5703)
                self.assertEqual(self.window._grid_offset, 269)
                self.window.onAction(self._trough_pointer(100, 990.0))
                self.assertEqual(self.window._grid_offset, 519)
                self.assertIsNone(getattr(self.window, "_trough_receipt", None))

        self.assertEqual(scroll.call_count, 4, "each drag and current action owns exactly one scroll")
        self._assert_trough_card_identity(primary)

    def test_trough_receipt_unrelated_click_cancels_without_pointer_scroll(self):
        primary = self._prepare_trough_receipt_test()
        self._drag_trough_to_cached_386()
        self.window.onClick(5703)
        self.assertIsNotNone(getattr(self.window, "_trough_receipt", None))

        self.window.onClick(5702)
        self.assertIsNone(getattr(self.window, "_trough_receipt", None))
        self.window.onAction(self._trough_pointer(100, 990.0))

        self.assertEqual(self.window._grid_offset, 269)
        self.assertIsNone(getattr(self.window, "_trough_receipt", None))
        self._assert_trough_card_identity(primary)

    def test_trough_receipt_unrelated_action_cancels_without_pointer_scroll(self):
        primary = self._prepare_trough_receipt_test()
        self._drag_trough_to_cached_386()
        self.window.onClick(5703)
        self.assertIsNotNone(getattr(self.window, "_trough_receipt", None))

        self.window.onAction(self._trough_pointer(107, 429.0))
        self.assertIsNone(getattr(self.window, "_trough_receipt", None))
        self.window.onAction(self._trough_pointer(100, 990.0))

        self.assertEqual(self.window._grid_offset, 269)
        self.assertIsNone(getattr(self.window, "_trough_receipt", None))
        self._assert_trough_card_identity(primary)

    def test_trough_receipt_changed_focus_cancels_without_stale_scroll(self):
        primary = self._prepare_trough_receipt_test()
        self._drag_trough_to_cached_386()
        self.window.onClick(5703)
        self.assertIsNotNone(getattr(self.window, "_trough_receipt", None))

        changed_focus = next(
            control_id for control_id in range(5600, 5636)
            if control_id != self.window.getFocusId()
            and self.window._grid_renderer.slot_target(control_id) is not None
        )
        self.window.setFocusId(changed_focus)
        self.assertEqual(self.window._grid_offset, 269)
        self.window.onAction(self._trough_pointer(100, 990.0))

        self.assertEqual(self.window._grid_offset, 269)
        self.assertIsNone(getattr(self.window, "_trough_receipt", None))
        self.assertEqual(self.window.getFocusId(), changed_focus)
        primary.assert_not_called()

    def test_trough_receipt_changed_document_cancels_without_stale_scroll(self):
        primary = self._prepare_trough_receipt_test()
        self._drag_trough_to_cached_386()
        self.window.onClick(5703)
        self.assertIsNotNone(getattr(self.window, "_trough_receipt", None))

        self.window._reset_rails([Rail(
            "popular_movies", "Movies",
            tuple(media_card(index + 100, "Replacement {0}".format(index)) for index in range(36)),
            status="content",
        )])
        self.window.onAction(self._trough_pointer(100, 990.0))

        self.assertEqual(self.window._grid_offset, 269)
        self.assertIsNone(getattr(self.window, "_trough_receipt", None))
        primary.assert_not_called()

    def test_trough_receipt_changed_read_generation_cancels_without_stale_scroll(self):
        primary = self._prepare_trough_receipt_test()
        self._drag_trough_to_cached_386()
        self.window.onClick(5703)
        self.assertIsNotNone(getattr(self.window, "_trough_receipt", None))

        self.window._invalidate_nocturne_reads()
        self.window.onAction(self._trough_pointer(100, 990.0))

        self.assertEqual(self.window._grid_offset, 269)
        self.assertIsNone(getattr(self.window, "_trough_receipt", None))
        self._assert_trough_card_identity(primary)

    def test_trough_receipt_invalid_pointer_cancels_without_cached_scroll(self):
        primary = self._prepare_trough_receipt_test()
        self._drag_trough_to_cached_386()
        self.window.onClick(5703)
        self.assertIsNotNone(getattr(self.window, "_trough_receipt", None))

        self.window.onAction(self._trough_pointer(100, float("nan"), None))

        self.assertEqual(self.window._grid_offset, 269)
        self.assertIsNone(getattr(self.window, "_trough_receipt", None))
        self._assert_trough_card_identity(primary)

    def test_trough_receipt_keyboard_select_cancels_without_mouse_replay(self):
        primary = self._prepare_trough_receipt_test()
        scroll = mock.Mock(wraps=self.window._scroll_grid_pointer)
        self.window._scroll_grid_pointer = scroll
        self._drag_trough_to_cached_386()
        with mock.patch.object(self.window._remote_router, "_clock", side_effect=(0.0, 1.0)):
            self.window.onClick(5703)
            self.assertIsNotNone(getattr(self.window, "_trough_receipt", None))
            self.window.onAction(mock.Mock(getId=lambda: 7))

        self.assertIsNone(getattr(self.window, "_trough_receipt", None))
        self.assertEqual(scroll.call_count, 1)
        self.assertEqual(self.window.screen, "files")
        primary.assert_not_called()

    def test_trough_receipt_keyboard_scrollbar_activation_creates_no_mouse_receipt(self):
        primary = self._prepare_trough_receipt_test()
        self.window.setFocusId(5703)

        self.window.onAction(mock.Mock(getId=lambda: 7))

        self.assertIsNone(getattr(self.window, "_trough_receipt", None))
        primary.assert_not_called()

    def test_trough_receipt_close_action_cancels_without_stale_scroll(self):
        primary = self._prepare_trough_receipt_test()
        self._drag_trough_to_cached_386()
        self.window.onClick(5703)
        self.assertIsNotNone(getattr(self.window, "_trough_receipt", None))

        self.window.onAction(mock.Mock(getId=lambda: 92))

        self.assertTrue(self.window.closed)
        self.assertEqual(self.window._grid_offset, 269)
        self.assertIsNone(getattr(self.window, "_trough_receipt", None))
        primary.assert_not_called()

    def test_stale_inverse_scroll_focus_change_cancels_click_without_new_receipt(self):
        primary = self._prepare_trough_receipt_test()
        scroll = mock.Mock(wraps=self.window._scroll_grid_pointer)
        self.window._scroll_grid_pointer = scroll
        self.window.setFocusId(5703)
        self.window.onAction(self._trough_pointer(100, 990.0))
        self.assertEqual(self.window._grid_offset, 519)
        changed_focus = next(
            control_id for control_id in range(5600, 5636)
            if control_id != self.window.getFocusId()
            and self.window._grid_renderer.slot_target(control_id) is not None
        )
        self.window.setFocusId(changed_focus)

        self.window.onClick(5703)

        self._assert_trough_idle()
        self.window.onAction(self._trough_pointer(100, 990.0))
        self.assertEqual(scroll.call_count, 1, "the stale linked click and later action must not replay scrolling")
        self.assertIsNone(getattr(self.window, "_trough_receipt", None))
        primary.assert_not_called()

    def test_stale_inverse_scroll_read_change_cancels_click_without_new_receipt(self):
        primary = self._prepare_trough_receipt_test()
        scroll = mock.Mock(wraps=self.window._scroll_grid_pointer)
        self.window._scroll_grid_pointer = scroll
        self.window.setFocusId(5703)
        self.window.onAction(self._trough_pointer(100, 990.0))
        self.window._invalidate_nocturne_reads()

        self.window.onClick(5703)

        self._assert_trough_idle()
        self.window.onAction(self._trough_pointer(100, 990.0))
        self.assertEqual(scroll.call_count, 1)
        self.assertIsNone(getattr(self.window, "_trough_receipt", None))
        primary.assert_not_called()

    def test_stale_inverse_scroll_document_change_cancels_click_without_new_receipt(self):
        primary = self._prepare_trough_receipt_test()
        scroll = mock.Mock(wraps=self.window._scroll_grid_pointer)
        self.window._scroll_grid_pointer = scroll
        self.window.setFocusId(5703)
        self.window.onAction(self._trough_pointer(100, 990.0))
        self.window._reset_rails([Rail(
            "popular_movies", "Movies",
            tuple(media_card(index + 100, "Replacement {0}".format(index)) for index in range(36)),
            status="content",
        )])

        self.window.onClick(5703)

        self._assert_trough_idle()
        self.window.onAction(self._trough_pointer(100, 990.0))
        self.assertEqual(scroll.call_count, 1)
        self.assertIsNone(getattr(self.window, "_trough_receipt", None))
        primary.assert_not_called()

    def test_stale_inverse_current_pointer_focus_change_cancels_without_receipt(self):
        primary = self._prepare_trough_receipt_test()
        scroll = mock.Mock(wraps=self.window._scroll_grid_pointer)
        self.window._scroll_grid_pointer = scroll
        self.window.onAction(self._trough_pointer(100, 990.0))
        self.assertEqual(scroll.call_count, 0)
        changed_focus = next(
            control_id for control_id in range(5600, 5636)
            if control_id != self.window.getFocusId()
            and self.window._grid_renderer.slot_target(control_id) is not None
        )
        self.window.setFocusId(changed_focus)

        self.window.onClick(5703)

        self._assert_trough_idle()
        self.window.onAction(self._trough_pointer(100, 990.0))
        self.assertEqual(scroll.call_count, 0)
        self.assertIsNone(getattr(self.window, "_trough_receipt", None))
        primary.assert_not_called()

    def test_trough_receipt_direct_close_clears_pending_and_inverse_links(self):
        primary = self._prepare_trough_receipt_test()
        self._drag_trough_to_cached_386()
        self.window.onClick(5703)
        self.assertIsNotNone(getattr(self.window, "_trough_receipt", None))

        self.window.close()

        self.assertTrue(self.window.closed)
        self._assert_trough_idle()
        self.window.onClick(5703)
        self.window.onAction(self._trough_pointer(100, 990.0))
        self._assert_trough_idle()
        primary.assert_not_called()

    def test_trough_receipt_close_resources_is_idempotent_and_clears_interaction(self):
        primary = self._prepare_trough_receipt_test()
        self._drag_trough_to_cached_386()
        self.window.onClick(5703)
        self.assertIsNotNone(getattr(self.window, "_trough_receipt", None))
        released = []
        self.window._close_provider_resources = lambda: released.append("closed")

        self.window.close_resources()
        self.window.close_resources()

        self.assertTrue(self.window.closed)
        self.assertTrue(self.window._resources_closed)
        self.assertEqual(released, ["closed"])
        self._assert_trough_idle()
        self.window.onClick(5703)
        self.window.onAction(self._trough_pointer(100, 990.0))
        self._assert_trough_idle()
        primary.assert_not_called()

    def test_amount2_trough_click_refreshes_cache_after_drag_focus_reconciles(self):
        self.window.initialized = True
        self.window._reset_rails([Rail(
            "popular_movies", "Movies",
            tuple(media_card(index, "Card {0}".format(index)) for index in range(36)), status="content",
        )])
        self.window.setFocusId(self.window._grid_control_for_target(0, 0))
        for unused_step in range(3):
            self.window.onAction(mock.Mock(getId=lambda: 4))
        selected = self.window.hero
        self.assertEqual(
            (self.window.controller.section_index, self.window.controller.card_index),
            (0, 18),
        )
        primary = mock.Mock(wraps=self.window._primary)
        self.window._primary = primary
        self.window.getHeight = mock.Mock(return_value=720)
        xbmc = mock.Mock()
        xbmc.getInfoLabel.side_effect = lambda label: "1080" if label == "System.ScreenHeight" else "unsupported"

        def pointer(action_id, amount2):
            return mock.Mock(
                spec=("getId", "getAmount1", "getAmount2"),
                getId=lambda: action_id, getAmount1=lambda: 2835.0,
                getAmount2=lambda: amount2,
            )

        with mock.patch.dict("sys.modules", {"xbmc": xbmc}):
            self.window.setFocusId(5703)
            self.window.onAction(pointer(106, 579.0))
            self.assertEqual(self.window._grid_pointer_y, 386.0)
            self.assertEqual(self.window._grid_offset, 269)
            self.assertIsNotNone(self.window._grid_renderer.slot_target(self.window.getFocusId()))

            # A trough action refreshes coordinates only; its real click performs the scroll.
            drag_offset = self.window._grid_offset
            self.window.onAction(pointer(100, 990.0))
            self.assertEqual(self.window._grid_offset, drag_offset)
            self.window.onClick(5703)

        self.assertEqual(self.window._grid_offset, 519)
        self.assertEqual(self.window._grid_pointer_y, 660.0)
        self.assertEqual(
            (self.window.controller.section_index, self.window.controller.card_index),
            (0, 18),
        )
        self.assertIs(self.window.hero, selected)
        self.assertEqual(self.window._grid_renderer.slot_target(self.window.getFocusId()), (0, 18))
        primary.assert_not_called()
        self.assertEqual(self.window.screen, "home")

    def test_scrollbar_click_and_drag_clamp_offset_without_media_activation(self):
        self.window.initialized = True
        self.window._reset_rails([Rail(
            "popular_movies", "Movies",
            tuple(media_card(index, "Card {0}".format(index)) for index in range(36)), status="content",
        )])
        self.window.setFocusId(self.window._grid_control_for_target(0, 0))
        selected = self.window.hero
        primary = mock.Mock(wraps=self.window._primary)
        self.window._primary = primary
        maximum = self.window._grid_renderer.max_offset
        self.assertGreater(maximum, 0)

        def pointer(action_id, y):
            return mock.Mock(getId=lambda: action_id, getPosX=lambda: 1250, getPosY=lambda: y)

        for action_id, y, expected in ((100, -90, 0), (106, 381, maximum // 2), (106, 2000, maximum)):
            with self.subTest(pointer_y=y):
                self.window.setFocusId(5703)
                self.window.onAction(pointer(action_id, y))
                if expected == maximum // 2:
                    self.assertLess(abs(self.window._grid_offset - maximum / 2.0), 2)
                else:
                    self.assertEqual(self.window._grid_offset, expected)
                selected = self.window.hero
                self.assertIsNotNone(selected)
                selected_target = (self.window.controller.section_index, self.window.controller.card_index)
                self.assertEqual(self.window._grid_renderer.slot_target(self.window.getFocusId()), selected_target)
                self.assertIs(self.window.controller.rails[selected_target[0]].cards[selected_target[1]], selected)
                self.assertNotEqual(self.window.getFocusId(), 5703)
        primary.assert_not_called()
        self.assertEqual(self.window.screen, "home")

    def test_unrelated_grid_read_error_does_not_steal_selected_identity(self):
        self.window.initialized = True
        self.window.screen = "movies"
        selected = media_card(1, "Selected")
        self.window._reset_rails([
            Rail("popular_movies", "Movies", (selected,), status="content"),
            Rail("top_rated_movies", "Other", (media_card(2, "Other"),), status="content"),
        ])
        focus = self.window._grid_control_for_target(0, 0)
        self.window.setFocusId(focus)

        self.window._present_rail(
            1, Rail("top_rated_movies", "Other", status="error"), focus,
        )

        self.assertEqual((self.window.controller.section_index, self.window.controller.card_index), (0, 0))
        self.assertIs(self.window.hero, selected)
        self.assertEqual(self.window._grid_renderer.slot_target(self.window.getFocusId()), (0, 0))
        self.assertEqual(self.window.controller.rails[1].status, "error")

    def test_removed_selected_rail_restores_nearest_visible_target(self):
        self.window.initialized = True
        self.window.screen = "movies"
        self.window._reset_rails([
            Rail("popular_movies", "Movies", (media_card(1, "Nearest"),), status="content"),
            Rail(
                "top_rated_movies", "Changed",
                (media_card(2, "Removed"), media_card(3, "Second")), status="content",
            ),
        ])
        focus = self.window._grid_control_for_target(1, 1)
        self.assertIsNotNone(focus)
        self.window.setFocusId(focus)
        self.assertEqual(self.window.hero.media_id, 3)

        self.window._present_rail(
            1, Rail("top_rated_movies", "Changed", status="content"), focus,
        )

        self.assertEqual((self.window.controller.section_index, self.window.controller.card_index), (0, 0))
        self.assertEqual(self.window.hero.media_id, 1)
        visible_targets = [
            self.window._grid_renderer.slot_target(control_id)
            for control_id in range(5600, 5636)
        ]
        self.assertIn((0, 0), visible_targets)
        self.assertEqual(self.window._grid_renderer.slot_target(self.window.getFocusId()), (0, 0))
        self.assertEqual(self.window.screen, "movies")

    def test_replacement_rail_stable_identity_survives_repeated_redraw(self):
        self.window.initialized = True
        self.window.screen = "movies"
        original = media_card(2, "Original")
        replacement = replace(original, title="Replacement")
        self.window._reset_rails([Rail(
            "top_rated_movies", "Movies", (original,), status="content",
        )])
        focus = self.window._grid_control_for_target(0, 0)
        self.window.setFocusId(focus)

        self.window._present_rail(
            0, Rail("top_rated_movies", "Movies", (replacement,), status="loading"), focus,
        )
        self.window._render_rail_controls()

        self.assertIs(self.window.hero, replacement)
        self.assertEqual(self.window._grid_renderer.slot_target(self.window.getFocusId()), (0, 0))
        self.assertEqual(self.window.getControl(5600).label, "Replacement")

    def test_error_rail_can_be_retried_without_pretending_cached_success(self):
        original_load = self.providers.load_discovery
        failing = {"once": True}
        attempts = []

        def load(source, retry_generation=0):
            attempts.append(source)
            if source == "popular_movies" and failing.pop("once", False):
                return Rail(source, source, status="error", error="offline")
            return original_load(source)

        self.providers.load_discovery = load
        self.window.doModal()
        self.assertTrue(any(rail.status == "error" for rail in self.window.controller.rails))
        self.window._synchronize_rail_slots(start=2)
        self.window._render_rail_controls()
        self.window.setFocusId(5001)
        self.window.onClick(5001)
        self.assertEqual(attempts.count("popular_movies"), 2)
        self.window.onClick(5001)
        self.assertEqual(self.window.screen, "files")
        self.assertEqual(self.window.search_query, "Discovery movie")
        self.window.onAction(mock.Mock(getId=lambda: 92))
        retry_control = next((control_id for control_id, index in legacy_grid_slots(self.window).items() if self.window.controller.rails[index].key == "popular_movies"), None)
        self.assertIsNotNone(retry_control)
        self.assertEqual(self.window.getControl(retry_control).size(), 1)

    def test_retry_back_home_prefers_public_origin_over_duplicate_watchlist_identity(self):
        original_preview = self.providers.read_watchlist_preview

        def preview(category):
            if category == "movies":
                return Rail(
                    "watchlist_movies",
                    "movies",
                    (media_card(10, "Watchlist duplicate"),),
                    status="cache",
                )
            return original_preview(category)

        original_load = self.providers.load_discovery
        failing = {"once": True}

        def load(source, retry_generation=0):
            if source == "popular_movies" and failing.pop("once", False):
                return Rail(source, source, status="error", error="offline")
            return original_load(source, retry_generation)

        self.providers.read_watchlist_preview = preview
        self.providers.load_discovery = load
        self.window.doModal()
        self.window._synchronize_rail_slots(start=2)
        self.window._render_rail_controls()
        self.window.setFocusId(5001)
        self.assertEqual(self.window.controller.rails[2].status, "error")

        self.window.onClick(5001)
        self.window.onClick(5001)
        self.assertEqual(self.window.screen, "files")
        self.assertIsNone(self.window.detail_card)
        self.window.onAction(mock.Mock(getId=lambda: 92))

        self.assertEqual(self.window.screen, "home")
        selected = self.window.controller.rails[self.window.controller.section_index]
        self.assertEqual(selected.key, "popular_movies")
        self.assertEqual((self.window.hero.media, self.window.hero.media_id), ("movie", 10))
        self.assertEqual(self.window.hero.title, "Discovery movie")

    def test_error_rail_retry_and_back_have_single_close(self):
        self.window.doModal()
        for _ in range(2):
            self.window.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(self.window.closed_by_kodi, 1)
        self.assertTrue(self.window.closed)


class CloseCountingLease:
    def __init__(self):
        self.close_count = 0

    def close(self):
        self.close_count += 1


class OwnedPlaybackWindowTests(unittest.TestCase):
    def setUp(self):
        self.xbmcgui = mock.Mock(WindowXML=WindowXML, ListItem=ListItem)
        self.providers = Providers()
        self.providers.runtime.list_item = lambda label, path: ListItem(label=label, path=path)

    def prepare_file_window(
        self, playback_starter=None, lease=None, resolved_playback=None,
        before_resolve=None, notification_dispatcher=None,
    ):
        self.provider_closer = mock.Mock()
        with mock.patch(
            "yawsp_app.netflix_bootstrap.build_netflix_environment",
            return_value=(self.providers, self.provider_closer),
        ):
            options = {} if notification_dispatcher is None else {
                "notification_dispatcher": notification_dispatcher,
            }
            window = create_window(
                Addon(), gui=self.xbmcgui, playback_starter=playback_starter,
                **options,
            )
        self.addCleanup(window.close_resources)
        card = self.prepare_file_action(
            window, self.providers, lease=lease, resolved_playback=resolved_playback,
            before_resolve=before_resolve,
        )
        return window, card

    @staticmethod
    def prepare_file_action(
        window, providers, lease=None, resolved_playback=None, before_resolve=None,
    ):
        from yawsp_app.nocturne_actions import ResolvedPlayback

        providers.runtime.list_item = lambda label, path: ListItem(label=label, path=path)
        providers.resolution_threads = []
        window.initialized = True
        window.screen = "files"
        card = media_card(90, "Owned file", "file", BASE + "?action=play&ident=owned")
        window._reset_rails([Rail("files", "Files", (card,), status="content")])
        window.setFocusId(window._grid_control_for_target(0, 0))

        def resolve(operation, media_id, original_title):
            providers.resolution_threads.append(threading.current_thread())
            if before_resolve is not None:
                before_resolve()
            if resolved_playback is not None:
                return "success", resolved_playback
            path = "C:\\owned\\playback.mp4" if lease is not None else "https://media.invalid/owned.mkv"
            return "success", ResolvedPlayback(card.original_title, path, lease=lease)

        providers.resolve_webshare_action = mock.create_autospec(
            resolve, side_effect=resolve,
        )
        return card

    def assert_action_quiescent(self, window):
        coordinator = window._operation_coordinator
        self.assertEqual(coordinator.active_count, 0)
        self.assertEqual(coordinator.pending_count, 0)
        self.assertFalse(coordinator.has_inbound())
        self.assertEqual(coordinator.workers, ())
        self.assertIsNone(window._pending_action)
        self.assertEqual(self.window_handoff_values(window), {})

    def start_preparing_playback(self, dispatcher):
        from yawsp_app.nocturne_actions import ResolvedPlayback

        starter = mock.Mock()
        window, card = self.prepare_file_window(
            playback_starter=starter, notification_dispatcher=dispatcher.append,
        )
        window._controls_initialized = True
        started = threading.Event()
        release = threading.Event()
        self.addCleanup(release.set)
        published = []
        window.preparation_test_cancel = []

        def resolve(operation, media_id, name, *, cancel=None, progress=None):
            published.append(progress)
            window.preparation_test_cancel.append(cancel)
            started.set()
            if not release.wait(2):
                raise TimeoutError("playback preparation fixture did not finish")
            return "success", ResolvedPlayback(name, "https://media.invalid/preparing.mkv")

        self.providers.resolve_webshare_action = resolve
        original_focus = window.getFocusId()
        window._window.onClick(window._grid_control_for_target(0, 0))
        self.assertTrue(started.wait(2))
        return window, card, release, published, original_focus, starter

    def finish_preparation(self, window, release):
        release.set()
        for worker in window._operation_coordinator.workers:
            worker.join(2)
            self.assertFalse(worker.is_alive())
        window._window.setFocusId(59999)

    def test_unsupported_free_playback_shows_specific_message_without_playback(self):
        starter = mock.Mock()
        window, card = self.prepare_file_window(playback_starter=starter)
        self.providers.resolve_webshare_action = lambda operation, media_id, name: (
            "unsupported_free_playback", None,
        )
        notifications = []
        self.providers.runtime.notify = notifications.append

        window.onClick(window._grid_control_for_target(0, 0))

        self.assertEqual(notifications, ["30490"])
        starter.assert_not_called()
        self.assert_action_quiescent(window)

    def test_owned_playback_starts_once_on_gui_and_retains_initialized_owner(self):
        gui_thread = threading.current_thread()
        starter_calls = []

        def starter(destination):
            starter_calls.append((destination, threading.current_thread()))

        window, card = self.prepare_file_window(playback_starter=starter)
        original_context = (
            window._operation_coordinator, window.controller, window.controller.rails,
            window.controller.hero,
        )

        window.onClick(window._grid_control_for_target(0, 0))

        self.assertEqual((window.closed, window.destination), (False, None))
        self.assertTrue(window.initialized)
        self.assertEqual(window.closed_by_kodi, 0)
        self.assertEqual(len(starter_calls), 1)
        destination, starter_thread = starter_calls[0]
        self.assertTrue(destination.succeeded)
        self.assertEqual(destination.list_item.path, "https://media.invalid/owned.mkv")
        self.assertIs(starter_thread, gui_thread)
        self.assertEqual(
            (window._operation_coordinator, window.controller, window.controller.rails, window.controller.hero),
            original_context,
        )
        self.assertIs(window.controller.hero, card)
        self.providers.resolve_webshare_action.assert_called_once_with(
            "play", card.media_id, card.original_title,
        )
        self.assertEqual(len(self.providers.resolution_threads), 1)
        self.assertIsNot(self.providers.resolution_threads[0], gui_thread)
        self.provider_closer.assert_not_called()
        self.assert_action_quiescent(window)
        self.assertEqual(self.providers.calls, [])

        window._close_once()
        window.close_resources()
        window.close_resources()
        self.assertEqual(len(starter_calls), 1)
        self.assertIsNone(window.destination)
        self.provider_closer.assert_called_once_with()
        self.assertTrue(window._resources_closed)
        self.assertEqual(window._nocturne_lifecycle_state, "CLOSED")
        self.assertTrue(window._private_playbacks._closed)
        self.assert_action_quiescent(window)

    def test_owned_playback_start_failure_notifies_without_deferred_replay_or_query(self):
        starter = mock.Mock(side_effect=RuntimeError("private playback start detail"))
        window, card = self.prepare_file_window(playback_starter=starter)
        notifications = []
        self.providers.runtime.notify = notifications.append
        original_rails = window.controller.rails
        original_coordinator = window._operation_coordinator

        window.onClick(window._grid_control_for_target(0, 0))

        starter.assert_called_once()
        self.assertEqual(notifications, ["30107"])
        self.assertEqual((window.closed, window.destination), (False, None))
        self.assertTrue(window.initialized)
        self.assertEqual(window.closed_by_kodi, 0)
        self.assertIs(window.controller.rails, original_rails)
        self.assertIs(window.controller.hero, card)
        self.assertIs(window._operation_coordinator, original_coordinator)
        self.assertIsNone(window._playback_snapshot)
        self.assertEqual(self.window_handoff_values(window), {})
        self.providers.resolve_webshare_action.assert_called_once_with(
            "play", card.media_id, card.original_title,
        )
        self.provider_closer.assert_not_called()
        self.assert_action_quiescent(window)
        self.assertEqual(self.providers.calls, [])

        window._close_once()
        window.close_resources()
        window.close_resources()
        starter.assert_called_once()
        self.assertIsNone(window.destination)
        self.provider_closer.assert_called_once_with()
        self.assertEqual(window._nocturne_lifecycle_state, "CLOSED")
        self.assertTrue(window._private_playbacks._closed)
        self.assert_action_quiescent(window)

    def test_create_window_rebinds_current_playback_starter(self):
        gui_thread = threading.current_thread()
        old_starter = mock.Mock()
        window, unused_card = self.prepare_file_window(playback_starter=old_starter)
        first_providers = self.providers
        first_closer = self.provider_closer
        first_coordinator = window._operation_coordinator
        first_handoff = window._private_playbacks
        window.close_resources()
        first_closer.assert_called_once_with()
        self.assertEqual(first_coordinator.lifecycle_state, "CLOSED")
        self.assertEqual(first_coordinator.workers, ())
        self.assertTrue(first_handoff._closed)

        current_providers = Providers()
        current_closer = mock.Mock()
        current_calls = []

        def current_starter(destination):
            current_calls.append((destination, threading.current_thread()))

        with mock.patch(
            "yawsp_app.netflix_bootstrap.build_netflix_environment",
            return_value=(current_providers, current_closer),
        ):
            rebound = create_window(
                Addon(), gui=self.xbmcgui, retained_window=window._window,
                playback_starter=current_starter,
            )
        current_card = self.prepare_file_action(rebound, current_providers)
        current_coordinator = rebound._operation_coordinator
        self.assertIs(rebound._window, window._window)
        self.assertIs(rebound.providers, current_providers)
        self.assertIsNot(current_coordinator, first_coordinator)
        self.assertIs(current_coordinator.gui_thread, gui_thread)

        rebound.onClick(rebound._grid_control_for_target(0, 0))

        old_starter.assert_not_called()
        first_providers.resolve_webshare_action.assert_not_called()
        current_providers.resolve_webshare_action.assert_called_once_with(
            "play", current_card.media_id, current_card.original_title,
        )
        self.assertEqual(len(current_calls), 1)
        self.assertIs(current_calls[0][1], gui_thread)
        self.assertTrue(current_calls[0][0].succeeded)
        self.assertIsNot(current_providers.resolution_threads[0], gui_thread)
        self.assertEqual(len(current_providers.resolution_threads), 1)
        self.assertEqual((rebound.closed, rebound.destination), (False, None))
        self.assertTrue(rebound.initialized)
        self.assertIs(rebound._operation_coordinator, current_coordinator)
        current_closer.assert_not_called()
        first_closer.assert_called_once_with()
        self.assert_action_quiescent(rebound)
        self.assertEqual(current_providers.calls, [])

        current_handoff = rebound._private_playbacks
        rebound.close_resources()
        current_closer.assert_called_once_with()
        self.assertEqual(current_coordinator.lifecycle_state, "CLOSED")
        self.assertEqual(current_coordinator.workers, ())
        self.assertTrue(current_handoff._closed)
        legacy_providers = Providers()
        legacy_closer = mock.Mock()
        with mock.patch(
            "yawsp_app.netflix_bootstrap.build_netflix_environment",
            return_value=(legacy_providers, legacy_closer),
        ):
            legacy = create_window(
                Addon(), gui=self.xbmcgui, retained_window=window._window,
            )
        legacy_card = self.prepare_file_action(legacy, legacy_providers)

        legacy.onClick(legacy._grid_control_for_target(0, 0))

        old_starter.assert_not_called()
        self.assertEqual(len(current_calls), 1)
        legacy_providers.resolve_webshare_action.assert_called_once_with(
            "play", legacy_card.media_id, legacy_card.original_title,
        )
        self.assertTrue(legacy.closed)
        self.assertEqual(legacy.closed_by_kodi, 1)
        self.assertTrue(legacy.destination.succeeded)
        self.assertEqual(
            legacy.destination.list_item.path, "https://media.invalid/owned.mkv",
        )
        self.assertIsNotNone(legacy._playback_snapshot)
        self.assertIs(legacy.providers, legacy_providers)
        legacy_closer.assert_not_called()
        self.assert_action_quiescent(legacy)
        self.assertEqual(legacy_providers.calls, [])

        legacy.close_resources()
        legacy.close_resources()
        legacy_closer.assert_called_once_with()
        first_closer.assert_called_once_with()
        current_closer.assert_called_once_with()
        self.assertTrue(legacy._private_playbacks._closed)
        self.assert_action_quiescent(legacy)

    def test_absent_owned_playback_starter_preserves_legacy_close_destination(self):
        window, card = self.prepare_file_window()
        self.assertIsNone(getattr(window, "_playback_starter", None))
        invocation_snapshot = window.capture_presentation_snapshot()

        window.onClick(window._grid_control_for_target(0, 0))

        self.assertTrue(window.closed)
        self.assertEqual(window.closed_by_kodi, 1)
        self.assertTrue(window.destination.succeeded)
        self.assertEqual(
            window.destination.list_item.path, "https://media.invalid/owned.mkv",
        )
        self.assertEqual(window._playback_snapshot.current, invocation_snapshot.current)
        self.assertEqual(self.window_handoff_values(window), {})
        self.providers.resolve_webshare_action.assert_called_once_with(
            "play", card.media_id, card.original_title,
        )

    def test_accepted_buffered_playback_transfers_lease_through_window_close(self):
        lease = CloseCountingLease()
        window, unused_card = self.prepare_file_window(lease=lease)
        invocation_snapshot = window.capture_presentation_snapshot()

        window.onClick(window._grid_control_for_target(0, 0))

        self.assertTrue(window.closed)
        self.assertTrue(window.destination.succeeded)
        self.assertEqual(window.destination.list_item.path, "C:\\owned\\playback.mp4")
        self.assertIs(getattr(window, "destination_resource", None), lease)
        self.assertEqual(window._playback_snapshot.current, invocation_snapshot.current)
        self.assertEqual(lease.close_count, 0)
        self.assertEqual(self.window_handoff_values(window), {})

        window._close_once()
        window.close_resources()

        self.assertEqual(lease.close_count, 0)
        self.assertIs(window.destination_resource, lease)

    def test_buffered_playback_uses_destination_not_injected_legacy_starter(self):
        lease = CloseCountingLease()
        starter = mock.Mock()
        window, unused_card = self.prepare_file_window(
            playback_starter=starter, lease=lease,
        )
        invocation_snapshot = window.capture_presentation_snapshot()

        window.onClick(window._grid_control_for_target(0, 0))

        starter.assert_not_called()
        self.assertTrue(window.closed)
        self.assertEqual(window.closed_by_kodi, 1)
        self.assertEqual(window.destination.list_item.path, "C:\\owned\\playback.mp4")
        self.assertIs(getattr(window, "destination_resource", None), lease)
        self.assertEqual(window._playback_snapshot.current, invocation_snapshot.current)
        self.assertEqual(lease.close_count, 0)

    def test_stale_and_out_of_screen_buffered_outcomes_discard_lease(self):
        for fence in ("stale", "out-of-screen"):
            with self.subTest(fence=fence):
                self.setUp()
                lease = CloseCountingLease()

                def invalidate():
                    if fence == "stale":
                        window._nocturne_generation += 1
                    else:
                        window.screen = "home"

                window, unused_card = self.prepare_file_window(
                    lease=lease, before_resolve=invalidate,
                )

                window.onClick(window._grid_control_for_target(0, 0))

                self.assertIsNone(window.destination)
                self.assertIsNone(getattr(window, "destination_resource", None))
                self.assertEqual(lease.close_count, 1)
                self.assertEqual(self.window_handoff_values(window), {})

    def test_closing_window_wakes_cancellation_aware_play_and_discards_late_lease(self):
        from yawsp_app.nocturne_actions import ResolvedPlayback

        lease = CloseCountingLease()
        lease_closed = threading.Event()
        close_lease = lease.close

        def close_and_signal():
            close_lease()
            lease_closed.set()

        lease.close = close_and_signal
        starter = mock.Mock()
        window, card = self.prepare_file_window(playback_starter=starter)
        notifications = []
        self.providers.runtime.notify = notifications.append
        provider_waiting = threading.Event()
        cancellation_signalled = threading.Event()
        abandoned_wait = threading.Event()
        resolver_calls = []

        def cancellation_aware_resolve(operation, media_id, name, *, cancel=None):
            resolver_calls.append((operation, media_id, name, cancel))
            provider_waiting.set()
            if cancel is None:
                abandoned_wait.wait(2)
            elif cancel.wait(2):
                cancellation_signalled.set()
            return "success", ResolvedPlayback(
                card.original_title, "C:\\owned\\cancelled.mp4", lease=lease,
            )

        self.providers.resolve_webshare_action = cancellation_aware_resolve
        window._window.onClick(window._grid_control_for_target(0, 0))
        self.assertTrue(provider_waiting.wait(2))

        window._close_once()
        abandoned_wait.set()
        self.assertTrue(lease_closed.wait(2))

        self.assertEqual(len(resolver_calls), 1)
        self.assertIsNotNone(resolver_calls[0][3])
        self.assertTrue(cancellation_signalled.is_set())
        self.assertEqual(window._nocturne_lifecycle_state, "CLOSED")
        self.assertEqual(lease.close_count, 1)
        self.assertIsNone(window.destination)
        self.assertIsNone(window.destination_resource)
        self.assertEqual(self.window_handoff_values(window), {})
        starter.assert_not_called()
        self.assertEqual(notifications, [])

    def test_kwargs_capable_play_resolver_receives_cancel_once(self):
        from yawsp_app.nocturne_actions import ResolvedPlayback

        starter = mock.Mock()
        window, card = self.prepare_file_window(playback_starter=starter)
        resolver_calls = []

        def kwargs_resolve(operation, media_id, name, **kwargs):
            resolver_calls.append((operation, media_id, name, kwargs))
            return "success", ResolvedPlayback(
                card.original_title, "https://media.invalid/kwargs.mkv",
            )

        self.providers.resolve_webshare_action = kwargs_resolve
        window.onClick(window._grid_control_for_target(0, 0))

        self.assertEqual(len(resolver_calls), 1)
        operation, media_id, name, kwargs = resolver_calls[0]
        self.assertEqual((operation, media_id, name), ("play", card.media_id, card.original_title))
        self.assertIsNotNone(kwargs.get("cancel"))
        self.assertTrue(callable(kwargs.get("progress")))
        starter.assert_called_once()

    def test_playback_preparation_countdown_uses_gui_notification_and_clears_on_success(self):
        from yawsp_app.free_playback_progress import FreePlaybackProgress

        dispatcher = []
        window, card, release, published, original_focus, starter = self.start_preparing_playback(dispatcher)
        self.assertIsNotNone(published[-1])
        published[-1](FreePlaybackProgress("estimated", 500_000, 2_000_000, 900_000, 10.0))

        kicker = window.getControl(1012)
        self.assertEqual(kicker.label, "")
        self.assertEqual(dispatcher, ["Control.SetFocus(59999)"])
        window._window.setFocusId(59999)

        self.assertTrue(kicker.visible)
        self.assertEqual(kicker.label, "Příprava přehrávání · odhad spuštění za 0:10 · 25 %")
        self.assertEqual(window.getFocusId(), original_focus)
        self.assertEqual(len(window._operation_coordinator.workers), 1)

        published[-1](FreePlaybackProgress("estimated", 600_000, 2_000_000, 900_000, 7.5))
        window._window.setFocusId(59999)
        self.assertEqual(kicker.label, "Příprava přehrávání · odhad spuštění za 0:08 · 30 %")

        self.finish_preparation(window, release)

        self.assertFalse(kicker.visible)
        self.assertEqual(kicker.label, "")
        starter.assert_called_once()

    def test_playback_preparation_back_cancels_and_hides_countdown(self):
        from yawsp_app.free_playback_progress import FreePlaybackProgress

        dispatcher = []
        window, card, release, published, original_focus, starter = self.start_preparing_playback(dispatcher)
        published[-1](FreePlaybackProgress("measuring", 100, 1000, None, None))
        window._window.setFocusId(59999)
        self.assertEqual(window.getFocusId(), original_focus)
        self.assertTrue(window.getControl(1012).visible)

        window._window.onAction(mock.Mock(getId=lambda: 92))

        self.assertEqual(window.screen, "home")
        self.assertTrue(window.preparation_test_cancel[0].is_set())
        self.assertFalse(window.getControl(1012).visible)
        self.assertEqual(window.getControl(1012).label, "")
        self.assertIsNone(window._playback_preparation.snapshot())
        release.set()
        starter.assert_not_called()

    def test_presentation_failures_release_taken_lease_without_playback(self):
        for failure_point in ("list_item", "setProperty"):
            with self.subTest(failure_point=failure_point):
                self.setUp()
                lease = CloseCountingLease()
                starter = mock.Mock()
                window, unused_card = self.prepare_file_window(
                    playback_starter=starter, lease=lease,
                )
                notifications = []
                self.providers.runtime.notify = notifications.append
                if failure_point == "list_item":
                    def broken_list_item(label, path):
                        raise RuntimeError("list item presentation failed")

                    self.providers.runtime.list_item = broken_list_item
                else:
                    item = ListItem(label=unused_card.original_title, path="C:\\owned\\playback.mp4")
                    item.setProperty = mock.Mock(
                        side_effect=RuntimeError("item property presentation failed"),
                    )
                    self.providers.runtime.list_item = lambda label, path: item

                presentation_errors = []
                try:
                    window.onClick(window._grid_control_for_target(0, 0))
                except RuntimeError as error:
                    presentation_errors.append(error)

                self.assertEqual((len(presentation_errors), lease.close_count), (0, 1))
                self.assertEqual(notifications, ["30107"])
                self.assertIsNone(window.destination)
                self.assertIsNone(window.destination_resource)
                self.assertEqual(self.window_handoff_values(window), {})
                starter.assert_not_called()

    def test_invalid_private_playback_releases_lease_without_destination(self):
        lease = CloseCountingLease()
        invalid_playback = type("InvalidPlayback", (), {"lease": lease})()
        window, unused_card = self.prepare_file_window(
            resolved_playback=invalid_playback,
        )

        window.onClick(window._grid_control_for_target(0, 0))

        self.assertIsNone(window.destination)
        self.assertIsNone(getattr(window, "destination_resource", None))
        self.assertEqual(lease.close_count, 1)
        self.assertEqual(self.window_handoff_values(window), {})

    @staticmethod
    def window_handoff_values(window):
        return dict(window._private_playbacks._values)


class DelayedProviders(Providers):
    """Real provider call signatures with an explicit test-owned readiness gate."""

    def __init__(self):
        super().__init__()
        self.gui_thread = threading.current_thread()
        self.provider_threads = []
        self.release = threading.Event()
        self.provider_entered = threading.Event()

    def delayed(self):
        if threading.current_thread() is self.gui_thread:
            raise AssertionError("provider read executed synchronously on the GUI thread")
        self.provider_threads.append(threading.current_thread())
        self.provider_entered.set()
        if not self.release.wait(2):
            raise AssertionError("test did not release the delayed provider")

    def read_watchlist_preview(self, category):
        self.delayed()
        return super().read_watchlist_preview(category)

    def load_discovery(self, source, retry_generation=0):
        self.delayed()
        return super().load_discovery(source, retry_generation)

    def open_watchlist(self, category, manual_refresh=False):
        self.delayed()
        return super().open_watchlist(category, manual_refresh)

    def open_seasons(self, show_id, category="shows"):
        self.delayed()
        return super().open_seasons(show_id, category)

    def open_episodes(self, show_id, season, title):
        self.delayed()
        return super().open_episodes(show_id, season, title)

    def webshare_collection(self, kind):
        self.delayed()
        return super().webshare_collection(kind)

    def webshare_search(self, what, offset=0, category=None, sort=None):
        self.delayed()
        return super().webshare_search(what, offset, category, sort)

    def open_local_library(self, cancel=None):
        self.delayed()
        return super().open_local_library(cancel)

    def open_local_seasons(self, show_id, cancel=None):
        self.delayed()
        return super().open_local_seasons(show_id, cancel)


class DelayedReadWindowTests(unittest.TestCase):
    def setUp(self):
        self.providers = DelayedProviders()
        self.xbmcgui = mock.Mock(WindowXML=WindowXML, ListItem=ListItem)
        self.dispatch_calls = []
        self.dispatched = threading.Event()

    def dispatcher(self, command):
        self.dispatch_calls.append((command, threading.current_thread()))
        self.dispatched.set()

    def make_window(self, addon=None):
        self.window = create_native_window(
            addon or Addon(), providers=self.providers, gui=self.xbmcgui,
            notification_dispatcher=self.dispatcher,
        )
        self.window.drain_after_init = False
        self.addCleanup(self.finish)
        return self.window

    def finish(self):
        self.providers.release.set()
        if hasattr(self, "window"):
            self.window.close_resources()
            for worker in self.window._operation_coordinator.workers:
                worker.join(2)
                self.assertFalse(worker.is_alive())

    def drain(self):
        self.assertTrue(self.dispatched.wait(2), "worker did not post native notification focus")
        self.dispatched.clear()
        joined = set()
        while True:
            workers = tuple(
                worker for worker in self.window._operation_coordinator.workers
                if worker.ident not in joined
            )
            if not workers:
                break
            for worker in workers:
                worker.join(2)
                self.assertFalse(worker.is_alive())
                joined.add(worker.ident)
        self.window.onFocus(59999)

    def prepare_settings_read(self, screen, addon=None):
        """Build one real current-screen read with independently completed content."""
        window = self.make_window(addon=addon)
        window.initialized = True
        window.screen = screen
        window._grid_reads_enabled = False
        attempts = {}
        expected_titles = {}
        expected_calls = {}
        old_read_thread = [None]

        def token_card(token, media="movie"):
            return media_card(len(attempts) + 100, token, media, "plugin://token")

        readers = {}

        def install(method, key, payload, independent=False, selector="*"):
            readers.setdefault(method, {})[selector] = (key, payload, independent)
            if getattr(getattr(self.providers, method), "_settings_token_reader", False):
                pass
            else:
                def read(*args):
                    requested = args[0] if args else "*"
                    routes = readers[method]
                    route_key, route_payload, route_independent = routes.get(
                        requested, routes.get("*"),
                    )
                    attempts[route_key] = attempts.get(route_key, 0) + 1
                    if route_independent:
                        token = "independent:" + route_key
                    else:
                        if old_read_thread[0] is None:
                            old_read_thread[0] = threading.current_thread()
                        token = (
                            "old:" if threading.current_thread() is old_read_thread[0] else "new:"
                        ) + route_key
                    self.providers.delayed()
                    return route_payload(token)

                read._settings_token_reader = True
                setattr(self.providers, method, read)
            expected_calls[key] = 1 if independent else 2

        def discovery(key, source, independent=False):
            install(
                "load_discovery", key,
                lambda token: Rail(
                    source, source, (token_card(token, "tvshow" if source.endswith("shows") else "movie"),),
                    status="content",
                ),
                independent=independent, selector=source,
            )
            if not independent:
                expected_titles[source] = "new:" + key

        def preview(category, independent=False):
            key = "preview:" + category
            install(
                "read_watchlist_preview", key,
                lambda token: Rail(
                    "watchlist_" + category, category,
                    (token_card(token, "tvshow" if category == "shows" else "movie"),),
                    status="cache",
                ),
                independent=independent, selector=category,
            )
            if not independent:
                expected_titles["watchlist_" + category] = "new:" + key

        loading = lambda key: Rail(key, key, status="loading")
        if screen == "home":
            window._reset_rails([
                loading("watchlist_movies"), loading("watchlist_shows"),
                loading("popular_movies"), loading("popular_shows"),
            ], render=False)
            discovery("independent:popular_shows", "popular_shows", independent=True)
            self.providers.release.set()
            self.assertTrue(window._begin_nocturne_read(
                "discovery", ("popular_shows", 0, "Popular shows"), (3,),
            ))
            self.drain()
            self.providers.provider_entered.clear()
            self.providers.release.clear()
            for category in ("movies", "shows"):
                preview(category)
            discovery("popular_movies", "popular_movies")
            self.assertTrue(window._begin_nocturne_read(
                "previews",
                (
                    "home", "watchlist_movies", "watchlist_shows", "popular_movies",
                    "Moje filmy", "Moje seriály", "Populární filmy",
                ),
                (0, 1, 2),
            ))
        elif screen in ("movies", "shows"):
            category = screen
            source = "popular_" + category
            other = "top_rated_" + category
            window._reset_rails([loading(source), loading(other)], render=False)
            discovery("independent:" + other, other, independent=True)
            self.providers.release.set()
            self.assertTrue(window._begin_nocturne_read(
                "discovery", (other, 0, other), (1,),
            ))
            self.drain()
            self.providers.provider_entered.clear()
            self.providers.release.clear()
            discovery(source, source)
            self.assertTrue(window._begin_nocturne_read(
                "discovery", (source, 0, source), (0,),
            ))
        elif screen == "watchlist":
            window._reset_rails([
                loading("watchlist_movies"), loading("watchlist_shows"),
            ], render=False)
            for category in ("movies", "shows"):
                key = "watchlist:" + category
                install(
                    "open_watchlist", key,
                    lambda token, category=category: Rail(
                        "watchlist_" + category, category,
                        (token_card(token, "tvshow" if category == "shows" else "movie"),),
                        status="content",
                    ),
                    selector=category,
                )
                expected_titles["watchlist_" + category] = "new:" + key
            self.assertTrue(window._begin_nocturne_read(
                "watchlist_open",
                ("watchlist", window._queue_epoch, "Moje filmy", "Moje seriály"),
                (0, 1),
            ))
        elif screen == "search":
            window._reset_rails([loading("search")], render=False)
            install(
                "search_menu", "search",
                lambda token: Rail("search", "Hledat", (token_card(token, "query"),), status="content"),
            )
            expected_titles["search"] = "new:search"
            self.assertTrue(window._begin_nocturne_read(
                "webshare_search", ("search_menu", "Hledat"), (0,),
            ))
        elif screen == "files":
            window.search_query = "Duna"
            window.search_offset = 20
            window.search_category = "videos"
            window.search_sort = "recent"
            window._reset_rails([loading("files")], render=False)
            install(
                "webshare_search", "files",
                lambda token: SearchResult((token_card(token, "file"),), 1, 0, 500),
            )
            expected_titles["files"] = "new:files"
            self.assertTrue(window._begin_nocturne_read(
                "webshare_search", ("Duna", 20, "videos", "recent", "Duna"), (0,),
            ))
        elif screen in ("queue", "history"):
            window._reset_rails([loading(screen)], render=False)
            install(
                "webshare_collection", screen,
                lambda token: Rail(screen, screen, (token_card(token, "file"),), status="content"),
            )
            expected_titles[screen] = "new:" + screen
            self.assertTrue(window._begin_nocturne_read(
                "webshare_collection", (screen, window._queue_epoch, screen), (0,),
            ))
        elif screen in ("seasons", "episodes"):
            window._reset_rails([loading(screen)], render=False)
            media = "season" if screen == "seasons" else "episode"
            method = "open_" + screen
            install(
                method, screen,
                lambda token: (token_card(token, media),),
            )
            expected_titles[screen] = "new:" + screen
            source = (3, "Series") if screen == "seasons" else (3, 1, "Series")
            self.assertTrue(window._begin_nocturne_read(screen, source, (0,)))
        else:
            raise AssertionError("unhandled Settings screen " + screen)

        self.assertTrue(
            self.providers.provider_entered.wait(2),
            "current-screen provider did not enter its blocked read",
        )
        window.setFocusId(2001)
        old_intent = window._nocturne_active_intent
        applied = []
        apply_outcome = window._apply_nocturne_outcome

        def record_application(outcome):
            applied_result = apply_outcome(outcome)
            if applied_result:
                applied.append(outcome.intent)
            return applied_result

        window._apply_nocturne_outcome = record_application
        return old_intent, applied, attempts, expected_calls, expected_titles

    def finish_settings_read(self):
        restart = self.window._restart_invalidated_screen_reads
        self.settings_restart_counts = []

        def measured_restart():
            count = restart()
            self.settings_restart_counts.append(count)
            return count

        self.window._restart_invalidated_screen_reads = measured_restart
        before = self.window._nocturne_sequence
        self.window._open_settings()
        replacements = self.window._nocturne_sequence - before
        if replacements:
            self.providers.release.set()
            self.drain()
        return replacements

    def assert_settings_read_replaced(self, state, replacements):
        old_intent, applied, attempts, expected_calls, expected_titles = state
        self.assertEqual(replacements, 1)
        self.assertEqual(self.settings_restart_counts, [1])
        self.assertEqual(attempts, expected_calls)
        self.assertNotIn(old_intent, applied)
        self.assertEqual(self.window.getFocusId(), 2001)
        for key, title in expected_titles.items():
            rail = next(rail for rail in self.window.controller.rails if rail.key == key)
            self.assertNotEqual(rail.status, "loading")
            self.assertNotEqual(rail.status, "error")
            self.assertEqual(rail.cards[0].title, title)

    def test_settings_resume_restarts_each_current_screen_read(self):
        for screen in (
            "home", "movies", "shows", "watchlist", "search", "files",
            "queue", "history", "seasons", "episodes",
        ):
            with self.subTest(screen=screen):
                self.setUp()
                try:
                    state = self.prepare_settings_read(screen)
                    replacements = self.finish_settings_read()
                    self.assertEqual(self.window.screen, screen)
                    self.assert_settings_read_replaced(state, replacements)
                    if screen in ("home", "movies", "shows"):
                        independent = next(
                            key for key in state[3] if key.startswith("independent:")
                        )
                        self.assertEqual(state[2][independent], 1)
                finally:
                    self.finish()

    def test_settings_reentrant_callback_does_not_duplicate_restart(self):
        addon = Addon()
        state = self.prepare_settings_read("movies", addon=addon)
        native_open = addon.openSettings
        reentered = [False]

        def open_settings():
            native_open()
            if not reentered[0]:
                reentered[0] = True
                self.window._open_settings()

        addon.openSettings = open_settings
        replacements = self.finish_settings_read()

        self.assertTrue(reentered[0])
        self.assertEqual(self.window.screen, "movies")
        self.assert_settings_read_replaced(state, replacements)

    def test_home_returns_with_loading_and_renders_one_group_only_after_owner_drain(self):
        window = self.make_window()

        window.doModal()
        window.onInit()  # duplicate native delivery cannot register the same Home twice

        self.assertEqual([rail.status for rail in window.controller.rails[:3]], ["loading"] * 3)
        self.assertEqual(window.getControl(5001).items[0].label, "Načítám…")
        self.assertEqual(len(window._operation_coordinator._seen_keys), 3)
        self.assertEqual(self.dispatch_calls, [])

        self.providers.release.set()
        self.drain()

        self.assertEqual([rail.status for rail in window.controller.rails[:3]], ["cache", "cache", "content"])
        self.assertEqual(window.controller.rails[2].cards[0].title, "Discovery movie")
        self.assertTrue(self.providers.provider_threads)
        self.assertTrue(all(thread is not threading.current_thread() for thread in self.providers.provider_threads))
        self.assertEqual([command for command, thread in self.dispatch_calls], ["Control.SetFocus(59999)"])
        self.assertNotIn("Action(Select)", [command for command, thread in self.dispatch_calls])
        self.assertEqual(len(window._operation_coordinator._seen_keys), 3)
        first_outcomes = len(window._operation_coordinator.presented_history)
        window.onFocus(59999)
        self.assertEqual(len(window._operation_coordinator.presented_history), first_outcomes)

    def test_season_and_episode_callbacks_are_nonblocking_and_drained_on_owner(self):
        window = self.make_window()
        window.initialized = True
        show = media_card(3, "Series", "tvshow")
        window.screen = "shows"
        window._reset_rails([Rail("popular_shows", "Shows", (show,), status="content")])
        window._open_detail(show)

        window._show_seasons(show)
        self.assertEqual(window.screen, "seasons")
        self.assertEqual(window.controller.rails[0].status, "loading")
        self.assertEqual(window.controller.rails[0].cards, ())

        self.providers.release.set()
        self.drain()
        self.assertEqual(window.screen, "seasons")
        self.assertEqual(window.controller.rails[0].cards[0].media, "season")
        season = window.controller.rails[0].cards[0]

        self.providers.release.clear()
        window._open_detail(season)
        self.assertEqual(window.screen, "episodes")
        self.assertEqual(window.controller.rails[0].status, "loading")
        self.assertEqual(window.controller.rails[0].cards, ())
        self.providers.release.set()
        self.drain()
        self.assertEqual(window.controller.rails[0].cards[0].media, "episode")
        self.assertEqual(window.getControl(1002).label, "Pilot")

    def test_webshare_retry_is_a_new_worker_intent_and_new_query_supersedes_it(self):
        window = self.make_window()
        window.initialized = True
        window.screen = "search"
        original_search = self.providers.webshare_search
        attempts = []

        def fail_once(what, offset=0, category=None, sort=None):
            attempts.append((what, offset, category, sort))
            if len(attempts) == 1:
                from yawsp_app.webshare import WebshareError
                raise WebshareError("private delayed search failure")
            return original_search(what, offset, category, sort)

        self.providers.webshare_search = fail_once
        window._show_webshare_results("Duna")
        self.assertEqual(window.controller.rails[0].status, "loading")
        self.providers.release.set()
        self.drain()
        self.assertEqual(window.controller.rails[0].status, "error")
        first_registration = tuple(window._operation_coordinator._seen_keys)

        self.providers.release.clear()
        window.onClick(legacy_grid_control(window, 5001))
        self.assertEqual(window.controller.rails[0].status, "loading")
        self.assertEqual(len(window._operation_coordinator._seen_keys), 2)
        self.assertNotEqual(tuple(window._operation_coordinator._seen_keys), first_registration)
        self.assertEqual(window.search_offset, 0)
        window._show_webshare_results("Current query")
        self.assertEqual(len(window._operation_coordinator._seen_keys), 3)
        self.providers.release.set()
        for worker in window._operation_coordinator.workers:
            worker.join(2)
            self.assertFalse(worker.is_alive())
        window.onFocus(59999)

        self.assertEqual(window.search_query, "Current query")
        self.assertEqual(window.controller.rails[0].status, "content")
        self.assertEqual(window.controller.rails[0].cards[0].title, "Webshare result")
        self.assertEqual(attempts, [
            ("Duna", 0, None, None),
            ("Duna", 0, None, None),
            ("Current query", 0, None, None),
        ])
        self.assertTrue(self.providers.provider_threads)
        self.assertTrue(all(thread is not threading.current_thread() for thread in self.providers.provider_threads))

    def test_history_ui_mutations_use_existing_workers_without_waiting_for_real_lock(self):
        window = self.make_window()
        window.initialized = True
        window.screen = "search"
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "search_history")
            with open(path, "w", encoding="utf-8") as output:
                json.dump(["Remove"], output)
            store = SearchHistoryStore(path, lambda: 20, logging.getLogger("test"))
            self.providers.search_history = store
            self.providers.remember_query = store.remember
            self.providers.remove_query = store.remove
            self.providers.runtime.ask.return_value = "Added"
            self.providers.release.set()
            lease = _new_lock(path + ".lock")
            self.assertTrue(lease.acquire(blocking=False))
            self.addCleanup(lease.release)
            remembered = threading.Event()
            removed = threading.Event()
            search_intents = []
            removed_card = replace(
                media_card(51, "Remove", "query", ""),
                original_title="Remove", action="", original_action="",
            )

            def ui_actions():
                window._ask_search()
                search_intents.append(window._nocturne_active_intent)
                remembered.set()
                window.detail_card = removed_card
                window.onClick(1006)
                removed.set()

            caller = threading.Thread(target=ui_actions, daemon=True)
            caller.start()
            verified = False
            try:
                self.assertTrue(remembered.wait(0.2), "remember waited for the real sidecar lock")
                self.assertTrue(removed.wait(0.2), "remove waited for the real sidecar lock")
                self.assertEqual(["Remove"], store.load())
                self.assertEqual("webshare_search", search_intents[0].kind)
                self.assertEqual(("Added", 0, None, None, "Added"), search_intents[0].source_key)
                verified = True
            finally:
                lease.release()
                caller.join(5)
                if not verified:
                    window.close_resources()
            self.assertFalse(caller.is_alive())
            self.drain()
            deadline = time.monotonic() + 2
            while store.load() != ["Added"] and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertEqual(["Added"], store.load())
            self.assertEqual("files", window.screen)
            self.assertEqual("Added", window.search_query)
            self.assertEqual("content", window.controller.rails[0].status)

    def test_query_remove_refreshes_real_menu_once_after_committed_outcome(self):
        window = self.make_window()
        window.initialized = True
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "search_history")
            with open(path, "w", encoding="utf-8") as output:
                json.dump(["Remove", "Keep"], output)
            store = SearchHistoryStore(path, lambda: 20, logging.getLogger("test"))
            self.providers.search_history = store
            self.providers.remember_query = lambda value: NetflixProviders.remember_query(self.providers, value)
            self.providers.remove_query = lambda value: NetflixProviders.remove_query(self.providers, value)
            self.providers.runtime.localized.side_effect = lambda string_id: {
                30201: "Hledat", 30205: "Nový dotaz", 30208: "Nejnovější", 30209: "Největší",
            }.get(string_id, str(string_id))
            menu_reads = []

            def real_search_menu():
                menu_reads.append(store.load())
                return NetflixProviders.search_menu(self.providers)

            self.providers.search_menu = real_search_menu
            self.providers.release.set()
            reloads = []
            show_utility = window._show_utility

            def observe_reload(name, origin="navigation"):
                if name == "search":
                    reloads.append(store.load())
                return show_utility(name, origin=origin)

            window._show_utility = observe_reload
            window._show_utility("search")
            self.assertEqual("loading", window.controller.rails[0].status)
            self.drain()
            self.assertEqual(["Remove", "Keep"], [
                card.original_title for card in window.controller.rails[0].cards
                if card.media == "query"
            ])
            reloads.clear()
            history_outcomes = []
            window._nocturne_outcome_handler = history_outcomes.append
            removed_card = next(
                card for card in window.controller.rails[0].cards
                if card.media == "query" and card.original_title == "Remove"
            )
            window.detail_card = removed_card
            lease = _new_lock(path + ".lock")
            self.assertTrue(lease.acquire(blocking=False))
            self.addCleanup(lease.release)
            returned = threading.Event()

            def remove_from_ui():
                window.onClick(1006)
                returned.set()

            caller = threading.Thread(target=remove_from_ui, daemon=True)
            caller.start()
            verified = False
            try:
                self.assertTrue(returned.wait(0.2), "query removal blocked on real history lock")
                self.assertEqual("search", window.screen)
                self.assertEqual("content", window.controller.rails[0].status)
                self.assertEqual([], reloads)
                self.assertEqual(["Remove", "Keep"], store.load())
                verified = True
            finally:
                lease.release()
                caller.join(5)
                if not verified:
                    self.finish()
            self.assertFalse(caller.is_alive())
            for worker in tuple(window._operation_coordinator.workers):
                if worker.name.startswith("Nocturne-webshare_history_mutate-"):
                    worker.join(2)
                    self.assertFalse(worker.is_alive())
            self.assertEqual(["Keep"], store.load())
            self.assertEqual([], reloads)
            self.assertEqual(["Remove", "Keep"], [
                card.original_title for card in window.controller.rails[0].cards
                if card.media == "query"
            ])

            self.drain()
            # The committed receipt schedules a fresh read; drain its native notification too.
            self.drain()

            self.assertEqual([["Keep"]], reloads)
            self.assertEqual(2, len(menu_reads))
            self.assertEqual("search", window.screen)
            self.assertEqual(["Keep"], [
                card.original_title for card in window.controller.rails[0].cards
                if card.media == "query"
            ])
            self.assertEqual(["success"], [
                outcome.payload_or_symbolic_failure.status
                for outcome in history_outcomes
                if outcome.intent.kind == "webshare_history_mutate"
            ])
            window.detail_card = next(
                card for card in window.controller.rails[0].cards
                if card.media == "query" and card.original_title == "Keep"
            )
            window.onClick(1006)
            self.drain()
            self.drain()
            self.assertEqual([["Keep"], []], reloads)
            self.assertEqual(3, len(menu_reads))
            self.assertEqual([], [
                card.original_title for card in window.controller.rails[0].cards
                if card.media == "query"
            ])
            added = Intent(9001, 1, "webshare_history_mutate", ("remember", "Added"))
            window._apply_nocturne_outcome(Outcome(
                added, ActionReceipt(9001, added.kind, "success"), (),
            ))
            self.assertEqual(2, len(reloads))
            window.screen = "home"
            removed_elsewhere = Intent(9002, 1, "webshare_history_mutate", ("remove", "Keep"))
            window._apply_nocturne_outcome(Outcome(
                removed_elsewhere, ActionReceipt(9002, removed_elsewhere.kind, "success"), (),
            ))
            self.assertEqual("home", window.screen)
            self.assertEqual(2, len(reloads))

    def test_history_write_failures_preserve_disk_and_do_not_report_success_or_refresh(self):
        window = self.make_window()
        window.initialized = True
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "search_history")
            with open(path, "w", encoding="utf-8") as output:
                json.dump(["Remove", "Keep"], output)
            store = SearchHistoryStore(path, lambda: 20, logging.getLogger("test"))
            self.providers.search_history = store
            self.providers.remember_query = lambda value: NetflixProviders.remember_query(self.providers, value)
            self.providers.remove_query = lambda value: NetflixProviders.remove_query(self.providers, value)
            self.providers.runtime.localized.side_effect = lambda string_id: {
                30201: "Hledat", 30205: "Nový dotaz", 30208: "Nejnovější", 30209: "Největší",
            }.get(string_id, str(string_id))
            self.providers.search_menu = lambda: NetflixProviders.search_menu(self.providers)
            self.providers.release.set()
            reloads = []
            show_utility = window._show_utility

            def observe_reload(name, origin="navigation"):
                if name == "search":
                    reloads.append(store.load())
                return show_utility(name, origin=origin)

            window._show_utility = observe_reload
            window._show_utility("search")
            self.drain()
            reloads.clear()
            with open(path, "rb") as source:
                original = source.read()
            outcomes = []
            window._nocturne_outcome_handler = outcomes.append
            window.detail_card = next(
                card for card in window.controller.rails[0].cards
                if card.media == "query" and card.original_title == "Remove"
            )
            store._save = mock.Mock(return_value=False)

            window.onClick(1006)
            self.drain()
            window._mutate_search_history("remember", "Added")
            self.drain()

            statuses = [
                outcome.payload_or_symbolic_failure.status
                for outcome in outcomes
                if outcome.intent.kind == "webshare_history_mutate"
            ]
            self.assertEqual((["service_error", "service_error"], []), (statuses, reloads))
            self.assertEqual("search", window.screen)
            self.assertEqual("content", window.controller.rails[0].status)
            self.assertEqual(["Remove", "Keep"], store.load())
            with open(path, "rb") as source:
                self.assertEqual(original, source.read())
            self.assertEqual(2, store._save.call_count)

    def test_query_remove_admission_failure_keeps_visible_menu_and_notifies(self):
        window = self.make_window()
        window.initialized = True
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "search_history")
            with open(path, "w", encoding="utf-8") as output:
                json.dump(["Remove", "Keep"], output)
            store = SearchHistoryStore(path, lambda: 20, logging.getLogger("test"))
            self.providers.search_history = store
            self.providers.remove_query = store.remove
            self.providers.runtime.localized.side_effect = lambda string_id: {
                30201: "Hledat", 30205: "Nový dotaz", 30208: "Nejnovější", 30209: "Největší",
            }.get(string_id, str(string_id))
            self.providers.search_menu = lambda: NetflixProviders.search_menu(self.providers)
            self.providers.release.set()
            window._show_utility("search")
            self.drain()
            removed_card = next(
                card for card in window.controller.rails[0].cards
                if card.media == "query" and card.original_title == "Remove"
            )
            window.detail_card = removed_card
            window._operation_coordinator.start = mock.Mock(return_value=False)

            window.onClick(1006)

            self.providers.runtime.notify.assert_called()
            self.assertEqual("search", window.screen)
            self.assertEqual("content", window.controller.rails[0].status)
            self.assertEqual(["Remove", "Keep"], [
                card.original_title for card in window.controller.rails[0].cards
                if card.media == "query"
            ])

    def test_saved_query_menu_reads_off_gui_and_mutations_reload_current_menu(self):
        window = self.make_window()
        window.initialized = True
        query = replace(
            media_card(51, "Saved", "query", ""),
            original_title="Saved", action="", original_action="",
        )
        removed = []

        def search_menu():
            if threading.current_thread() is self.providers.gui_thread:
                raise AssertionError("saved-query history loaded on the GUI thread")
            self.providers.provider_threads.append(threading.current_thread())
            if not self.providers.release.wait(2):
                raise AssertionError("saved-query menu was not released")
            return Rail("search", "Search", tuple(
                replace(card, action="", original_action="") for card in (
                    media_card(0, "New search", "new_query", ""), query,
                    media_card(60, "Recent", "browse_recent", ""),
                    media_card(61, "Largest", "browse_largest", ""),
                )
            ))

        def remove_query(value):
            removed.append((value, threading.current_thread()))
            self.assertIsNot(threading.current_thread(), threading.main_thread())
            return True

        self.providers.search_menu = search_menu
        self.providers.remove_query = remove_query
        window._show_utility("search")
        self.assertEqual(window.controller.rails[0].status, "loading")
        self.assertEqual(window.controller.rails[0].cards, ())
        self.providers.release.set()
        self.drain()

        rail = window.controller.rails[0]
        self.assertEqual(rail.title, "Hledat")
        self.assertEqual([card.media for card in rail.cards], [
            "new_query", "query", "browse_recent", "browse_largest",
            "queue", "history", "settings",
        ])
        self.assertEqual(window.getControl(5660).label, "Hledat")
        self.assertEqual(window.getControl(5001).items[1].label, "Saved")
        self.assertTrue(all(card.action == "" for card in rail.cards))
        self.assertEqual(window._operation_coordinator.presented_history[-1].terminal_identity, ())
        self.assertTrue(all(thread is not threading.current_thread() for thread in self.providers.provider_threads))

        window.getControl(5001).selectItem(1)
        window.onFocus(5001)
        real_show_results = window._show_webshare_results
        window._show_webshare_results = mock.Mock()
        window._handle_click(1005)
        window._show_webshare_results.assert_called_once_with("Saved")
        window._show_webshare_results = real_show_results
        window._open_detail(query)
        window.screen = "search"
        prior_active_intent = window._nocturne_active_intent

        window.onClick(1006)
        self.assertIs(window._nocturne_active_intent, prior_active_intent)
        self.assertEqual(window.controller.rails[0].status, "content")
        self.drain()
        self.drain()
        self.assertEqual(len(removed), 1)
        self.assertEqual(removed[0][0], "Saved")
        self.assertIsNot(removed[0][1], threading.main_thread())
        self.assertEqual(window.screen, "search")
        self.assertEqual(window.controller.rails[0].cards[1].original_title, "Saved")

    def test_close_and_replacement_fence_grid_results_and_reads(self):
        window = self.make_window()
        window.initialized = True
        window.screen = "movies"
        window._reset_rails([
            Rail("popular_movies", "Movies", (media_card(1, "Retained"),), status="content"),
            Rail("top_rated_movies", "Discovery", status="cold"),
        ])
        for _ in range(3):
            window._render_rail_controls()
        self.assertIsNotNone(window.controller.hero)
        retained = window.controller.hero
        reads = len(window._operation_coordinator._seen_keys)
        self.assertEqual(reads, 1)
        self.assertEqual(window.controller.rails[1].status, "loading")

        window.close_resources()

        self.assertFalse(window._begin_nocturne_read(
            "discovery", ("top_rated_movies", 0, "Discovery"), (1,),
        ))
        self.providers.release.set()
        for worker in window._operation_coordinator.workers:
            worker.join(2)
            self.assertFalse(worker.is_alive())
        window.onFocus(59999)
        self.assertIs(window.controller.hero, retained)
        self.assertEqual(window.controller.rails[1].status, "loading")
        self.assertEqual(window._operation_coordinator.presented_history, ())
        self.assertEqual(len(window._operation_coordinator._seen_keys), reads)

    def test_discovery_retry_generation_keeps_newest_grid_identity_without_activation(self):
        window = self.make_window()
        window.initialized = True
        window.screen = "movies"
        original = media_card(1, "Retained")
        replacement = media_card(2, "Original")
        window._reset_rails([
            Rail("popular_movies", "Movies", (original,), status="content"),
            Rail("top_rated_movies", "Discovery", status="error"),
        ])
        focus = window._grid_control_for_target(0, 0)
        window.setFocusId(focus)
        primary = mock.Mock(wraps=window._primary)
        window._primary = primary

        def read(source, retry_generation=0):
            self.providers.delayed()
            return Rail(
                source, source,
                (replacement if retry_generation == 1 else media_card(3, "Stale"),),
                status="content",
            )

        self.providers.load_discovery = read
        self.assertTrue(window._begin_nocturne_read(
            "discovery", ("top_rated_movies", 0, "Discovery"), (1,),
        ))
        self.assertTrue(window._begin_nocturne_read(
            "discovery", ("top_rated_movies", 1, "Discovery"), (1,),
        ))
        self.providers.release.set()
        workers = list(window._operation_coordinator.workers)
        for worker in workers:
            worker.join(2)
            self.assertFalse(worker.is_alive())
        self.drain()

        self.assertEqual(window.controller.rails[1].cards[0].title, "Original")
        self.assertIs(window.hero, original)
        self.assertEqual(window._grid_renderer.slot_target(window.getFocusId()), (0, 0))
        self.assertEqual(window.hero.media_id, 1)
        primary.assert_not_called()
        self.assertEqual(window.screen, "movies")
        self.assertNotEqual(window.controller.rails[1].cards[0].title, "Stale")

    def test_discovery_retry_uses_new_generation_and_completion_does_not_open_media(self):
        window = self.make_window()
        attempts = []

        def flaky(source, retry_generation=0):
            self.providers.delayed()
            attempts.append((source, retry_generation))
            if source == "popular_movies" and retry_generation == 0:
                return Rail(source, source, status="error")
            return Rail(source, source, (media_card(10, "Retry result"),), status="content")

        self.providers.load_discovery = flaky
        window.doModal()
        self.providers.release.set()
        self.drain()
        self.assertEqual(window.controller.rails[2].status, "error")
        primary = mock.Mock(wraps=window._primary)
        window._primary = primary
        window._synchronize_rail_slots(start=2)
        window._render_rail_controls()
        window.setFocusId(legacy_grid_control(window, 5001))

        self.providers.release.clear()
        window.onClick(legacy_grid_control(window, 5001))
        self.assertEqual(window.controller.rails[2].status, "loading")
        self.assertEqual(window._nocturne_active_intent.kind, "discovery")
        self.assertEqual(window._nocturne_active_intent.source_key[:2], ("popular_movies", 1))
        self.providers.release.set()
        self.drain()

        self.assertEqual(attempts.count(("popular_movies", 0)), 1)
        self.assertEqual(attempts.count(("popular_movies", 1)), 1)
        for source in ("popular_shows", "top_rated_movies"):
            self.assertEqual(attempts.count((source, 0)), 1)
        self.assertEqual(window.controller.rails[2].cards[0].title, "Retry result")
        primary.assert_not_called()
        self.assertEqual(window.screen, "home")

    def test_old_read_lifetime_cannot_mutate_restored_window(self):
        source = self.make_window()
        source.initialized = True
        source.screen = "movies"
        source._reset_rails([
            Rail("popular_movies", "Movies", (media_card(1, "Retained"),), status="content"),
            Rail("top_rated_movies", "Top", status="cold"),
        ])
        retained = source.hero
        snapshot = source.capture_presentation_snapshot()
        source.close_resources()

        restored = create_native_window(
            Addon(), providers=Providers(), gui=self.xbmcgui,
            presentation_snapshot=snapshot,
        )
        self.addCleanup(restored.close_resources)
        restored._show_home = mock.Mock(wraps=restored._show_home)
        restored.doModal()
        self.assertIsNot(restored._operation_coordinator, source._operation_coordinator)
        self.assertNotEqual(restored._nocturne_generation, source._nocturne_generation)
        self.assertIs(restored.detail_card, None)
        self.assertIs(restored.hero, retained)

        self.providers.release.set()
        for worker in source._operation_coordinator.workers:
            worker.join(2)
            self.assertFalse(worker.is_alive())
        source.onFocus(59999)
        restored.onFocus(59999)

        self.assertIs(restored.hero, retained)
        self.assertEqual(restored.controller.rails, snapshot.current.rails)
        restored._show_home.assert_not_called()

    def test_webshare_window_delivery_preserves_358_and_500_card_payloads(self):
        for count in (358, 500):
            with self.subTest(count=count):
                self.setUp()
                window = self.make_window()
                cards = tuple(
                    replace(
                        media_card("file-{0}".format(index), "File {0}".format(index), media="file"),
                        art={"thumb": "thumb-{0}".format(index)},
                    ) for index in range(count)
                )

                def search(what, offset=0, category=None, sort=None):
                    if threading.current_thread() is self.providers.gui_thread:
                        raise AssertionError("Webshare payload was read on the GUI thread")
                    self.providers.provider_threads.append(threading.current_thread())
                    if not self.providers.release.wait(2):
                        raise AssertionError("Webshare payload was not released")
                    return SearchResult(cards, count, 0 if offset else None, 500)

                self.providers.webshare_search = search
                window.initialized = True
                window.screen = "search"
                window._show_webshare_results("Large page")
                self.assertEqual(window.controller.rails[0].status, "loading")
                self.providers.release.set()
                self.drain()
                self.assertEqual(len(window.controller.rails[0].cards), count)
                self.assertEqual(window.getControl(5001).size(), count)
                self.assertEqual(window.controller.rails[0].cards[-1].media_id, "file-{0}".format(count - 1))
                self.assertTrue(all(thread is not threading.current_thread() for thread in self.providers.provider_threads))
                window.close_resources()
                del self.window


class RestoredSnapshotWindowTests(unittest.TestCase):
    def setUp(self):
        self.providers = Providers()
        self.xbmcgui = mock.Mock(WindowXML=WindowXML, ListItem=ListItem)
        self.addon = Addon()

    def make_window(self, snapshot=None, providers=None):
        window = create_native_window(
            self.addon, providers=self.providers if providers is None else providers,
            gui=self.xbmcgui,
        ) if snapshot is None else create_native_window(
            self.addon, providers=self.providers if providers is None else providers,
            gui=self.xbmcgui, presentation_snapshot=snapshot,
        )
        self.addCleanup(window.close_resources)
        return window

    def detailed_snapshot(self):
        source = self.make_window()
        source.initialized = True
        source.screen = "movies"
        source._reset_rails([
            Rail("popular_movies", "Movies", tuple(
                media_card(index, "Movie {0}".format(index)) for index in range(1, 13)
            ), status="content"),
            Rail("top_rated_movies", "Top", tuple(
                media_card(20 + index, "Top {0}".format(index)) for index in range(12)
            ), status="content"),
        ])
        source._scroll_grid(132)
        selected = source.controller.rails[1].cards[1]
        focus = source._grid_control_for_target(1, 1)
        source.setFocusId(focus)
        original_offset = source._grid_offset
        source._open_detail(selected)
        source.setFocusId(1009)
        source._grid_offset = original_offset
        source._render_rail_controls()
        self.assertEqual(source.detail_origin, "movies")
        self.assertTrue(source.getControl(1009).visible)
        return source, selected, original_offset

    def test_restored_detail_card_action_grid_offset_and_back_avoid_home_initialization(self):
        source, selected, original_offset = self.detailed_snapshot()
        snapshot = source.capture_presentation_snapshot()
        source.close_resources()

        restored = self.make_window(snapshot)
        restored._show_home = mock.Mock(wraps=restored._show_home)
        restored._primary = mock.Mock(wraps=restored._primary)
        restored.doModal()

        self.assertEqual(restored.screen, "detail")
        self.assertIs(restored.detail_card, selected)
        self.assertEqual(restored.hero, selected)
        self.assertEqual(restored.detail_origin, "movies")
        self.assertEqual(restored._grid_offset, original_offset)
        self.assertGreater(original_offset, 0)
        self.assertEqual(restored.getFocusId(), 1009)
        self.assertTrue(restored.getControl(1009).visible)
        self.assertEqual((restored.controller.section_index, restored.controller.card_index), (1, 1))
        self.assertEqual(restored._grid_renderer.slot_target(restored._active_rail_control), (1, 1))
        self.assertFalse(any(restored.getControl(part).visible for part in range(5401, 5405)))
        restored._show_home.assert_not_called()
        restored._primary.assert_not_called()
        self.assertEqual(self.providers.calls, [])

        restored.onAction(mock.Mock(getId=lambda: 92))
        self.assertEqual(restored.screen, "movies")
        self.assertIs(restored.hero, selected)
        self.assertEqual(restored._grid_offset, original_offset)
        self.assertEqual(
            (restored.controller.section_index, restored.controller.card_index),
            (1, 1),
        )
        restored._primary.assert_not_called()

    def test_missing_snapshot_media_uses_nearest_grid_target_without_activation(self):
        source, selected, original_offset = self.detailed_snapshot()
        snapshot = source.capture_presentation_snapshot()
        replacement = source.controller.rails[1].cards[0]
        current = replace(
            snapshot.current,
            screen="movies",
            rails=(source.controller.rails[0], Rail(
                "top_rated_movies", "Top", (replacement,), status="content",
            )),
            detail_card=None,
            detail_source_key=None,
            season_show_card=None,
        )
        source.close_resources()
        restored = self.make_window(replace(snapshot, current=current))
        primary = mock.Mock(wraps=restored._primary)
        restored._primary = primary
        restored.doModal()

        self.assertEqual(restored.screen, "movies")
        self.assertIs(restored.hero, replacement)
        self.assertIsNot(restored.hero, selected)
        self.assertIsNone(restored.detail_card)
        self.assertEqual(restored._grid_offset, original_offset)
        self.assertEqual(restored._grid_renderer.slot_target(restored.getFocusId()), (1, 0))
        self.assertTrue(all(restored.getControl(control_id).visible for control_id in range(5401, 5405)))
        primary.assert_not_called()
        self.assertIsNone(restored.destination)

    def test_deep_deleted_category_reveals_nearest_controller_and_focus(self):
        source = self.make_window()
        source.initialized = True
        source.screen = "movies"
        source._reset_rails([
            Rail("popular_movies", "Movies", tuple(
                media_card(index, "Movie {0}".format(index)) for index in range(60)
            ), status="content"),
            Rail("top_rated_movies", "Played category", tuple(
                media_card(100 + index, "Played {0}".format(index)) for index in range(6)
            ), status="content"),
        ])
        selected = source.controller.rails[1].cards[2]
        source._grid_offset = 1211
        source._render_rail_controls()
        source.setFocusId(source._grid_control_for_target(1, 2))
        original_offset = source._grid_offset
        source.setFocusId(source._active_rail_control)
        snapshot = source.capture_presentation_snapshot()
        self.assertGreater(original_offset, 900)
        self.assertIsNotNone(snapshot.current.focus_id)
        self.assertIn(snapshot.current.focus_id, range(5600, 5636))
        current = replace(
            snapshot.current,
            rails=(source.controller.rails[0],),
            detail_card=None,
            detail_source_key=None,
            season_show_card=None,
        )
        source.close_resources()

        restored = self.make_window(replace(snapshot, current=current))
        primary = mock.Mock(wraps=restored._primary)
        restored._primary = primary
        restored.doModal()

        focus = restored.getFocusId()
        selected_target = (restored.controller.section_index, restored.controller.card_index)
        self.assertEqual(restored._grid_renderer.slot_target(focus), selected_target)
        self.assertIs(restored.hero, restored.controller.rails[selected_target[0]].cards[selected_target[1]])
        self.assertEqual(restored.getControl(focus).getHeight(), 120)
        self.assertGreaterEqual(restored.getControl(focus).getY(), restored._grid_renderer.viewport_top)
        self.assertLessEqual(
            restored.getControl(focus).getY() + restored.getControl(focus).getHeight(),
            restored._grid_renderer.viewport_bottom,
        )
        self.assertTrue(all(restored.getControl(control_id).visible for control_id in range(5401, 5405)))
        primary.assert_not_called()
        self.assertIsNone(restored.destination)

    def test_file_restore_and_late_result_use_generation_and_nearest_visible_fallback(self):
        source = self.make_window()
        source.initialized = True
        source.screen = "files"
        cards = tuple(
            replace(
                media_card(index, "File {0} 😀 ".format(index) + "x" * 140, "file", BASE + "?action=play&ident=file-{0}".format(index)),
                original_title="File {0} 😀 ".format(index) + "x" * 140,
                size_label="1.00GB",
            ) for index in range(40)
        )
        source._reset_rails([Rail("files", "Files", cards, status="content")])
        source._grid_offset = scroll_to_target(
            source._grid_document, 0, 24, 0,
            source._grid_renderer.viewport_top, source._grid_renderer.viewport_bottom,
            source._grid_renderer.bottom_margin,
        )
        source._render_rail_controls()
        source.setFocusId(source._grid_control_for_target(0, 24))
        selected = source.controller.hero
        self.assertEqual(selected.media_id, 24)
        self.assertGreater(source._grid_offset, 0)
        snapshot = source.capture_presentation_snapshot()
        source_coordinator = source._operation_coordinator
        current = replace(
            snapshot.current,
            rails=(Rail("files", "Files", tuple(card for card in cards if card.media_id != 24), status="content"),),
            detail_card=None,
            detail_source_key=None,
            season_show_card=None,
        )
        source.close_resources()

        restored = self.make_window(replace(snapshot, current=current))
        primary = mock.Mock(wraps=restored._primary)
        restored._primary = primary
        restored.doModal()
        self.assertIsNot(restored._operation_coordinator, source_coordinator)

        from yawsp_app.nocturne_operation_coordinator import Intent, Outcome
        source_coordinator.submit(Outcome(
            Intent(999, 1, "webshare_search", ("stale", 0, None, None, "Stale")),
            (Rail("files", "Stale", status="content"), None, None), (),
        ))

        focus = restored.getFocusId()
        self.assertIn(focus, range(5800, 5812))
        self.assertEqual(restored.controller.rails, current.rails)
        self.assertNotEqual(restored.controller.hero.media_id, 24)
        self.assertEqual(restored.getControl(focus).getHeight(), 56)
        self.assertGreaterEqual(restored.getControl(focus).getY(), restored._grid_renderer.viewport_top)
        self.assertLessEqual(restored.getControl(focus).getY() + 56, restored._grid_renderer.viewport_bottom)
        self.assertTrue(all(restored.getControl(control_id).visible for control_id in range(5401, 5405)))
        self.assertEqual(restored.controller.rails, current.rails)
        primary.assert_not_called()
        self.assertIsNone(restored.destination)

    def test_restored_empty_and_error_collections_choose_bounded_safe_focus(self):
        source = self.make_window()
        source.initialized = True
        source.screen = "queue"
        source._reset_rails([Rail("queue", "Queue", status="content")])
        source.setFocusId(2005)
        snapshot = source.capture_presentation_snapshot()
        source.close_resources()

        cases = (
            ("empty", (), 2001),
            ("error", (Rail("queue", "Queue", status="error"),), (5650, 5656)),
        )
        for label, rails, expected_focus in cases:
            with self.subTest(case=label):
                restored_snapshot = replace(snapshot, current=replace(snapshot.current, rails=rails))
                restored = self.make_window(restored_snapshot)
                primary = mock.Mock(wraps=restored._primary)
                restored._primary = primary
                restored.doModal()
                if isinstance(expected_focus, tuple):
                    self.assertIn(restored.getFocusId(), range(*expected_focus))
                    self.assertEqual(restored.getControl(restored.getFocusId()).label, "Zkusit znovu")
                else:
                    self.assertEqual(restored.getFocusId(), expected_focus)
                self.assertEqual(restored.controller.rails, rails)
                primary.assert_not_called()
                self.assertIsNone(restored.destination)


class RetainedWindowLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.addon = Addon()
        self.xbmcgui = mock.Mock(WindowXML=WindowXML, ListItem=ListItem)
        self.first_providers = Providers()
        self.second_providers = Providers()
        self.first_close = mock.Mock()
        self.second_close = mock.Mock()
        self.environments = mock.patch(
            "yawsp_app.netflix_bootstrap.build_netflix_environment",
            side_effect=[
                (self.first_providers, self.first_close),
                (self.second_providers, self.second_close),
            ],
        )

    def assert_both_environments_closed_once(self, original):
        self.first_close.assert_called_once_with()
        self.second_close.assert_called_once_with()
        self.assertTrue(original.closed)
        self.assertIs(original.providers, self.first_providers)
        self.assertIs(original._close_provider_resources, self.first_close)

    def test_successful_retained_binding_uses_current_labels_and_dispatcher(self):
        current_addon = Addon()
        original_label = current_addon.getLocalizedString
        current_addon.getLocalizedString = lambda string_id: (
            "Current search" if string_id == 30205 else original_label(string_id)
        )
        first_dispatcher = mock.Mock()
        current_dispatcher = mock.Mock()
        snapshot = object()
        with self.environments:
            original = create_native_window(
                self.addon, gui=self.xbmcgui, notification_dispatcher=first_dispatcher,
            )
            first_coordinator = original._operation_coordinator
            original.close_resources()
            restored = create_native_window(
                current_addon, gui=self.xbmcgui,
                notification_dispatcher=current_dispatcher,
                presentation_snapshot=snapshot, retained_window=original,
            )

        self.assertIs(restored, original)
        self.assertIsNot(restored._operation_coordinator, first_coordinator)
        self.assertIs(restored._presentation_snapshot, snapshot)
        self.assertEqual(restored._placeholder_for_rail(
            Rail("files", "Files", status="content"),
        ), "Current search")
        with mock.patch.object(restored._operation_coordinator, "has_inbound", return_value=True):
            restored._operation_coordinator._wakeup()
        current_dispatcher.assert_called_once_with("Control.SetFocus(59999)")
        first_dispatcher.assert_not_called()

        restored.close_resources()
        self.first_close.assert_called_once_with()
        self.second_close.assert_called_once_with()

    def test_retained_window_requires_exact_original_layout(self):
        with self.environments:
            original = create_native_window(self.addon, gui=self.xbmcgui)
            original.close_resources()
            with self.assertRaisesRegex(ValueError, "layout"):
                create_native_window(
                    self.addon, gui=self.xbmcgui,
                    layout_filename="NetflixFontsetHome.xml", retained_window=original,
                )
        self.assert_both_environments_closed_once(original)

    def test_retained_window_requires_same_native_base(self):
        class OtherWindowXML(WindowXML):
            pass

        other_gui = mock.Mock(WindowXML=OtherWindowXML, ListItem=ListItem)
        with self.environments:
            original = create_native_window(self.addon, gui=self.xbmcgui)
            original.close_resources()
            with self.assertRaisesRegex(TypeError, "base"):
                create_native_window(
                    self.addon, gui=other_gui, retained_window=original,
                )
        self.assert_both_environments_closed_once(original)

    def test_failed_retained_binding_closes_only_the_current_new_environment(self):
        with self.environments:
            original = create_native_window(self.addon, gui=self.xbmcgui)
            original.close_resources()
            with mock.patch.object(
                original, "_bind_window_context", side_effect=RuntimeError("bind failed"),
            ), self.assertRaisesRegex(RuntimeError, "bind failed"):
                create_native_window(
                    self.addon, gui=self.xbmcgui, retained_window=original,
                )
        self.assert_both_environments_closed_once(original)

    def assert_failed_owner_stays_fenced(self, original, partial_coordinator=None):
        original._show_home = mock.Mock()
        original._remote_router = mock.Mock()
        original._remote_router.route_action.return_value.kind = "other"
        original.onInit()
        original.onAction(mock.Mock(getId=lambda: 7))
        self.assertTrue(original.closed)
        self.assertFalse(original.initialized)
        original._show_home.assert_not_called()
        original._remote_router.route_action.assert_not_called()
        original.close_resources()
        self.first_close.assert_called_once_with()
        self.second_close.assert_called_once_with()
        if partial_coordinator is not None:
            partial_coordinator.close.assert_called_once_with()
            partial_coordinator._lifecycle.close.assert_called_once_with()

    def test_label_failure_after_reopen_leaves_retained_owner_fenced(self):
        current_addon = Addon()

        def fail_current_label(string_id):
            if string_id == 30440:
                raise RuntimeError("current label failed")
            return self.addon.getLocalizedString(string_id)

        current_addon.getLocalizedString = fail_current_label
        with self.environments:
            original = create_native_window(self.addon, gui=self.xbmcgui)
            original.close_resources()
            with self.assertRaisesRegex(RuntimeError, "current label failed"):
                create_native_window(
                    current_addon, gui=self.xbmcgui, retained_window=original,
                )
        self.assert_failed_owner_stays_fenced(original)

    def test_coordinator_constructor_failure_closes_partial_read_lifecycle(self):
        lifecycle = mock.Mock()
        with self.environments:
            original = create_native_window(self.addon, gui=self.xbmcgui)
            original.close_resources()
            with mock.patch(
                "yawsp_app.netflix_window._WindowReadLifecycle", return_value=lifecycle,
            ), mock.patch(
                "yawsp_app.netflix_window.NocturneOperationCoordinator",
                side_effect=RuntimeError("coordinator init failed"),
            ), self.assertRaisesRegex(RuntimeError, "coordinator init failed"):
                create_native_window(
                    self.addon, gui=self.xbmcgui, retained_window=original,
                )
        self.assert_failed_owner_stays_fenced(original)
        lifecycle.close.assert_called_once_with()

    def test_partial_coordinator_close_failure_preserves_bind_error_and_fences_owner(self):
        from yawsp_app.nocturne_operation_coordinator import NocturneOperationCoordinator

        with self.environments:
            original = create_native_window(self.addon, gui=self.xbmcgui)
            original.close_resources()
            partial = NocturneOperationCoordinator(owner=object(), lifecycle=mock.Mock())
            real_close = partial.close

            def close_then_fail():
                real_close()
                raise RuntimeError("coordinator close failed")

            partial.close = mock.Mock(side_effect=close_then_fail)
            partial.set_wakeup = mock.Mock(side_effect=ValueError("wakeup binding failed"))
            with self.assertRaisesRegex(ValueError, "wakeup binding failed"):
                create_native_window(
                    self.addon, gui=self.xbmcgui,
                    operation_coordinator=partial, retained_window=original,
                )
        self.assert_failed_owner_stays_fenced(original, partial)


class PresentationInvalidationTests(unittest.TestCase):
    def setUp(self):
        self.xbmcgui = mock.Mock(WindowXML=WindowXML, ListItem=ListItem)
        self.providers = Providers()
        self.addon = Addon()
        self.window = create_window(self.addon, providers=self.providers, gui=self.xbmcgui)

    def spy(self, control_id, method):
        control = self.window.getControl(control_id)
        wrapped = mock.Mock(wraps=getattr(control, method))
        setattr(control, method, wrapped)
        return wrapped

    def install_rail(self, rail):
        self.window._reset_rails([rail])
        return self.window.getControl(5001)

    def test_same_grid_preserves_card_identities_without_kodi_list_items(self):
        rail = Rail(
            "watchlist_movies", "Movies",
            (media_card(1, "One"), media_card(2, "Two"), media_card(3, "Three")),
            status="content",
        )
        self.install_rail(rail)
        original_cards = self.window.controller.rails[0].cards
        self.xbmcgui.ListItem = mock.Mock(wraps=ListItem)
        self.window.initialized = True
        self.window._rail_positions[rail.key] = 2
        self.window.controller.focus(0, 2)
        self.window.setFocusId(self.window._grid_control_for_target(0, 2))

        self.window._render_rail_controls()

        self.assertEqual(self.xbmcgui.ListItem.call_count, 0)
        self.assertIs(self.window.controller.rails[0].cards[2], original_cards[2])
        self.assertEqual(self.window._grid_renderer.slot_target(5602), (0, 2))
        self.assertEqual(self.window.getControl(5401).position, (443, 423))

        self.window._render_rail_controls()
        self.assertEqual(self.xbmcgui.ListItem.call_count, 0)
        for index, card in enumerate(original_cards):
            self.assertIs(self.window.controller.rails[0].cards[index], card)

    def test_grid_slot_swap_rebinds_every_slot_without_kodi_list_items(self):
        first = Rail("watchlist_movies", "First", (media_card(1, "Old"),), status="content")
        second = Rail("popular_movies", "Second", (media_card(2, "Public"),), status="content")
        self.window._reset_rails([first, second])
        self.xbmcgui.ListItem = mock.Mock(wraps=ListItem)

        replacement = Rail("watchlist_movies", "First", (media_card(3, "New generation"),), status="content")
        self.window.controller.rails = (replacement, second)
        self.window._render_rail_controls()
        self.assertEqual(self.window._grid_renderer.slot_target(5600), (0, 0))
        self.assertEqual(self.window.getControl(5600).label, "New generation")
        self.assertEqual(self.window._grid_renderer.slot_target(5601), (1, 0))

        self.window.controller.rails = (second, replacement)
        self.window._render_rail_controls()
        self.assertEqual(self.window._grid_renderer.slot_target(5600), (0, 0))
        self.assertEqual(self.window.getControl(5600).label, "Public")
        self.assertEqual(self.window._grid_renderer.slot_target(5601), (1, 0))
        self.assertEqual(self.window.getControl(5601).label, "New generation")
        self.assertIs(self.window.controller.rails[1].cards[0], replacement.cards[0])
        self.assertEqual(self.xbmcgui.ListItem.call_count, 0)

        self.window.controller.rails = ()
        self.window._active_rail_control = None
        self.window._render_rail_controls()
        for control_id in range(5600, 5636):
            self.assertIsNone(self.window._grid_renderer.slot_target(control_id))
            self.assertFalse(self.window.getControl(control_id).visible)
            self.assertEqual(self.window.getControl(control_id).label, "")

    def test_placeholder_transitions_rebuild_current_localized_labels(self):
        original_label = self.addon.getLocalizedString
        localized = {"loading": "Loading one", "empty": "Search one"}
        self.addon.getLocalizedString = lambda string_id: (
            localized["loading"] if string_id == 30466
            else localized["empty"] if string_id == 30205
            else original_label(string_id)
        )
        self.install_rail(Rail("files", "Query", (media_card(1, "Result"),), status="content"))
        control = self.window.getControl(5650)
        self.xbmcgui.ListItem = mock.Mock(wraps=ListItem)

        self.window.controller.rails = (Rail("files", "Query", status="loading"),)
        self.window._render_rail_controls()
        self.assertEqual(control.label, "Loading one")
        localized["loading"] = "Loading two"
        self.window._render_rail_controls()
        self.assertEqual(control.label, "Loading two")
        self.window.controller.rails = (Rail("files", "Query", status="content"),)
        self.window._render_rail_controls()
        self.assertEqual(control.label, "Search one")
        self.window.controller.rails = (Rail("files", "Query", status="error", error="Error"),)
        self.window._render_rail_controls()
        self.assertEqual(control.label, "Zkusit znovu")
        self.window.controller.rails = (Rail("queue", "Queue", status="content"),)
        self.window._render_rail_controls()
        self.assertEqual(control.label, "Fronta je prázdná")
        self.assertEqual(self.xbmcgui.ListItem.call_count, 0)

    def test_close_resources_drops_rail_and_hero_reuse_state(self):
        rail = Rail("watchlist_movies", "Movies", (media_card(1, "One"),), status="content")
        self.install_rail(rail)
        visible = self.spy(5600, "setVisible")
        title = self.spy(1002, "setLabel")
        self.window.close_resources()
        self.assertEqual(self.window._rendered_rails, {})

        self.window._render_rail_controls()
        self.window._update_hero()

        self.assertTrue(any(call == mock.call(True) for call in visible.call_args_list))
        title.assert_called_once_with("One")

    def test_scrolled_click_and_hover_use_current_slot_identity(self):
        rail = Rail(
            "watchlist_movies", "Movies",
            tuple(media_card(index, "Movie {0}".format(index)) for index in range(20)),
            status="content",
        )
        self.install_rail(rail)
        self.window.initialized = True
        self.window.onAction(mock.Mock(getId=lambda: 105))

        self.assertEqual(self.window._grid_offset, 132)
        selected_control = next(
            control_id for control_id in range(5600, 5636)
            if self.window._grid_renderer.slot_target(control_id) == (0, 7)
        )
        self.window.setFocusId(selected_control)

        self.assertEqual((self.window.controller.section_index, self.window.controller.card_index), (0, 7))
        selected_card = self.window.hero
        self.assertIs(selected_card, rail.cards[7])
        self.assertEqual(self.window.getControl(5401).position, (238, 423))
        self.assertEqual(self.window.getControl(1002).position[1], 41)
        self.assertEqual(self.window.getControl(1005).position[1], 203)
        self.window.onClick(selected_control)
        self.assertIsNone(self.window.detail_card)
        self.assertEqual(self.window.screen, "files")
        self.assertEqual(self.window.search_query, "Movie 7")

        self.window.onAction(mock.Mock(getId=lambda: 9))
        self.assertIs(self.window.controller.hero, selected_card)
        self.assertEqual(self.window._grid_offset, 132)
        self.assertEqual(self.window.getFocusId(), selected_control)
        self.assertEqual(self.window.getControl(5401).position, (238, 423))

    def test_focus_frame_uses_second_grid_row(self):
        rail = Rail(
            "watchlist_movies", "Movies",
            tuple(media_card(index, "Movie {0}".format(index)) for index in range(8)),
            status="content",
        )
        self.install_rail(rail)
        self.window.initialized = True
        self.window.getControl(5001).selectItem(6)
        self.window._sync_focus(5001)

        self.assertEqual((self.window.controller.section_index, self.window.controller.card_index), (0, 6))
        self.assertEqual(self.window.getControl(5401).position, (34, 555))
        self.assertEqual(self.window.getControl(5402).position, (34, 673))

    def test_grid_identity_does_not_read_stale_container_info_labels(self):
        for native_value in ("-7", "not-an-index"):
            with self.subTest(native_value=native_value):
                rail = Rail(
                    "watchlist_movies", "Movies",
                    tuple(media_card(index, "Movie {0}".format(index)) for index in range(8)),
                    status="content",
                )
                self.install_rail(rail)
                self.window.initialized = True
                self.window.getControl(5001).selectItem(6)
                info = mock.Mock()
                info.getInfoLabel.return_value = native_value
                with mock.patch.dict("sys.modules", {"xbmc": info}):
                    self.window._sync_focus(5001)

                self.assertEqual(self.window.getControl(5401).position, (34, 555))
                info.getInfoLabel.assert_not_called()

    def test_three_row_hero_reserve_reflows_all_content_without_layout_timer(self):
        for layout_filename, offset in (("NetflixHome.xml", 6), ("NetflixFontsetHome.xml", 4)):
            with self.subTest(layout=layout_filename), mock.patch("yawsp_app.netflix_window.threading.Timer") as timer:
                window = create_window(
                    self.addon, providers=Providers(), gui=self.xbmcgui,
                    layout_filename=layout_filename,
                )
                self.addCleanup(window.close_resources)
                window.initialized = True
                window._reset_rails([
                    Rail("watchlist_movies", "Movies", (media_card(1, "One"),), status="content"),
                    Rail("watchlist_shows", "Shows", (media_card(2, "Two", "tvshow"),), status="content"),
                ])
                window._active_rail_control = 5001
                window.setFocusId(5001)

                for control_id in window._visible_actions:
                    self.assertEqual(window.getControl(control_id).position[1], 329 + offset)
                self.assertFalse(window.getControl(1013).visible)
                for control_id, baseline in (
                    (5660, 385), (5301, 385), (5500, 417), (5600, 417),
                    (5661, 549), (5302, 549), (5501, 581), (5601, 581),
                ):
                    self.assertEqual(window.getControl(control_id).position[1], baseline + offset)
                for control_id, baseline in ((5401, 417), (5402, 535), (5403, 417), (5404, 417)):
                    self.assertEqual(window.getControl(control_id).position[1], baseline + offset)
                self.assertEqual(window.getFocusId(), window._active_rail_control)
                timer.assert_not_called()

    def test_unchanged_hero_layout_skips_writes_but_offset_change_repositions(self):
        self.window.doModal()
        spies = []
        for control_id in range(1002, 1014):
            for method in ("setPosition", "setVisible"):
                spies.append(self.spy(control_id, method))

        self.window._render_rail_controls()

        self.assertEqual(sum(spy.call_count for spy in spies), 0)
        for spy in spies:
            spy.reset_mock()
        previous_y = self.window.getControl(1003).position[1]
        self.window._grid_offset = 132

        self.window._position_grid_hero()

        self.assertGreater(sum(spy.call_count for spy in spies), 0)
        self.assertEqual(self.window.getControl(1003).position[1], previous_y - 132)

    def test_unchanged_navigation_skips_visibility_but_screen_change_relayouts(self):
        self.window.doModal()
        spies = [self.spy(control_id, "setVisible") for control_id in range(2001, 2009)]

        self.window._update_navigation()

        self.assertEqual(sum(spy.call_count for spy in spies), 0)
        self.window.screen = "shows"
        self.window._update_navigation()

        self.assertGreater(sum(spy.call_count for spy in spies), 0)
        self.assertEqual(self.window._active_navigation(), 2003)

    def test_title_change_reasserts_offscreen_layout_without_changing_geometry(self):
        self.window.doModal()
        self.window._grid_offset = 132
        self.window._position_grid_hero()
        self.assertFalse(self.window.getControl(1002).visible)
        rail = self.window.controller.rails[0]
        changed = replace(rail.cards[0], title="Changed title")
        self.window.controller.rails = (
            Rail(rail.key, rail.title, (changed,) + rail.cards[1:], status=rail.status),
        )
        self.window._update_hero()
        self.assertTrue(self.window.getControl(1002).visible)

        self.window._position_grid_hero()

        self.assertFalse(self.window.getControl(1002).visible)

    def test_action_label_change_reasserts_scrolled_position_with_same_geometry(self):
        self.window.doModal()
        original_label = self.addon.getLocalizedString
        label = ["A"]
        self.addon.getLocalizedString = lambda string_id: (
            label[0] if string_id == 30452 else original_label(string_id)
        )
        self.window._grid_offset = 132
        self.window._position_grid_hero()
        previous_y = self.window.getControl(1005).position[1]
        label[0] = "B"
        self.window._update_action_buttons()
        self.assertNotEqual(self.window.getControl(1005).position[1], previous_y)

        self.window._position_grid_hero()

        self.assertEqual(self.window.getControl(1005).label, "B")
        self.assertEqual(self.window.getControl(1005).position[1], previous_y)

    def test_navigation_compacts_right_controls_without_moving_left(self):
        self.window.doModal()
        left_positions = {
            control_id: self.window.getControl(control_id).position
            for control_id in (2001, 2002, 2003, 2004, 2005, 2009)
        }
        self.window._update_navigation()

        self.assertEqual(left_positions, {
            control_id: self.window.getControl(control_id).position
            for control_id in left_positions
        })
        self.assertEqual((881, 128), (self.window.getControl(2006).position[0], self.window.getControl(2006).width))
        self.assertEqual((1013, 145), (self.window.getControl(2007).position[0], self.window.getControl(2007).width))
        self.assertEqual((1162, 86), (self.window.getControl(2008).position[0], self.window.getControl(2008).width))

    def test_invalidate_discards_cancelled_read_contexts_but_retains_actions(self):
        self.window.doModal()
        coordinator = mock.Mock()
        coordinator.start.return_value = True
        self.window._operation_coordinator = coordinator
        self.window._begin_nocturne_read("discovery", ("popular_movies", 0, "en-US"), (0,))
        self.window._begin_nocturne_read("webshare_action_play", ("synthetic-file",), (0,))
        self.assertEqual(len(self.window._nocturne_read_contexts), 2)

        self.window._invalidate_nocturne_reads()

        self.assertEqual(len(self.window._nocturne_read_contexts), 1)
        context = next(iter(self.window._nocturne_read_contexts.values()))
        self.assertEqual(context["intent"].kind, "webshare_action_play")

    def test_recreated_navigation_control_is_initialized_then_deduplicated(self):
        self.window.doModal()
        self.window.controls[2006] = Control(2006)
        spies = [
            self.spy(2006, method)
            for method in ("setLabel", "setWidth", "setPosition", "setVisible")
        ]

        self.window._update_navigation()

        self.assertEqual(self.window.getControl(2006).label, "Chci si stáhnout")
        self.assertTrue(self.window.getControl(2006).visible)
        for spy in spies:
            spy.reset_mock()
        self.window._update_navigation()

        self.assertEqual(sum(spy.call_count for spy in spies), 0)

    def test_identical_hero_document_skips_all_hero_writes(self):
        self.window.doModal()
        spies = [
            self.spy(1001, "setImage"), self.spy(1002, "setLabel"),
            self.spy(1002, "setVisible"), self.spy(1003, "setLabel"),
            self.spy(1004, "setText"),
        ]

        self.window._update_hero()

        self.assertEqual([spy.call_count for spy in spies], [0] * len(spies))

    def test_hero_artwork_reuses_kodi_cache_for_a_b_a_focus_changes(self):
        first = media_card(1, "One")
        second = media_card(2, "Two")
        image = self.spy(1001, "setImage")

        for card in (first, second, first):
            self.window.controller.rails = (
                Rail("watchlist_movies", "Movies", (card,), status="content"),
            )
            self.window._update_hero()

        self.assertEqual(
            image.call_args_list,
            [
                mock.call("backdrop-1", True),
                mock.call("backdrop-2", True),
                mock.call("backdrop-1", True),
            ],
        )
        self.assertEqual(self.window.getControl(1001).image, "backdrop-1")
        self.assertIs(self.window.controller.hero, first)

    def test_identical_action_document_still_recomputes_state_without_native_writes(self):
        self.window.doModal()
        spies = []
        for control_id in range(1005, 1012):
            for method in ("setLabel", "setVisible", "setWidth", "setPosition"):
                spies.append(self.spy(control_id, method))
        spies.append(self.spy(1013, "setVisible"))

        self.window._update_hero()

        self.assertEqual(self.window._visible_actions, [1005, 1006, 1007, 1009])
        self.assertEqual([spy.call_count for spy in spies], [0] * len(spies))

    def test_hero_output_invalidates_for_locale_media_fields_operation_and_none(self):
        self.providers.language = lambda: "en-US"
        card = media_card(1, "One")
        rail = Rail("watchlist_movies", "Movies", (card,), status="content")
        self.install_rail(rail)

        def assert_update(control_id, method, expected, expected_value=None):
            spy = self.spy(control_id, method)
            self.window._update_hero()
            spy.assert_called_once()
            if expected_value is not None:
                self.assertEqual(getattr(self.window.getControl(control_id), expected), expected_value)

        self.providers.language = lambda: "cs-CZ"
        assert_update(1003, "setLabel", "label", "2024  •  8,4  •  Drama")
        self.providers.language = lambda: "en-US"
        assert_update(1003, "setLabel", "label", "2024  •  8.4  •  Drama")

        for changed, control_id, method, attribute, expected in (
            (replace(card, plot="Replacement plot"), 1004, "setText", "label", "Replacement plot"),
            (replace(card, rating=9.1), 1003, "setLabel", "label", "2024  •  9.1  •  Drama"),
            (replace(card, duration=90), 1003, "setLabel", "label", "2024  •  8.4  •  2 min  •  Drama"),
            (replace(card, art={"fanart": "new-fanart"}), 1001, "setImage", "image", "new-fanart"),
        ):
            with self.subTest(attribute=attribute, expected=expected):
                self.window.controller.rails = (Rail(rail.key, rail.title, (changed,), status=rail.status),)
                card = changed
                assert_update(control_id, method, attribute, expected)

        self.window.controller.rails = (Rail(rail.key, rail.title, status="content"),)
        title = self.spy(1002, "setLabel")
        metadata = self.spy(1003, "setLabel")
        plot = self.spy(1004, "setText")
        image = self.spy(1001, "setImage")
        self.window._update_hero()
        self.assertEqual([spy.call_count for spy in (title, metadata, plot, image)], [1, 1, 1, 1])
        self.assertEqual(self.window.getControl(1003).label, "")
        self.assertEqual(self.window.getControl(1004).label, "")
        self.assertEqual(self.window.getControl(1001).image, "")

        season = media_card(1, "Season", "season")
        self.window.controller.rails = (Rail("seasons", "Show", (season,), status="content"),)
        self.window._update_hero()
        primary = self.spy(1005, "setLabel")
        plot = self.spy(1004, "setText")
        self.window._tmdb_operation = ("episodes", season.media_id, season.season, season.original_title)
        self.window._tmdb_operation_failed = True
        self.window._update_hero()
        primary.assert_called_with("Zkusit znovu")
        plot.assert_called_once_with("Chyba při komunikaci s TMDB API")

    def test_every_visible_action_uses_native_text_geometry_and_complete_output(self):
        self.window.doModal()

        result = self.window._action_presentation()
        self.assertEqual(len(result), 8)
        signature, labels, visibility, actions, widths, text_widths, offsets, positions = result
        self.assertEqual(actions, [1005, 1006, 1007, 1009])
        self.assertEqual(widths, {1005: 159, 1006: 174, 1007: 174, 1008: 77, 1009: 69, 1010: 150, 1011: 140})
        self.assertEqual(text_widths, {1005: 113, 1006: 146, 1007: 146, 1008: 49, 1009: 41, 1010: 122, 1011: 112})
        self.assertEqual(offsets, {1005: 22, 1006: 0, 1007: 0, 1008: 0, 1009: 0, 1010: 0, 1011: 0})
        self.assertEqual(positions, {1005: (32, 335), 1006: (197, 335), 1007: (377, 335), 1009: (557, 335)})
        self.assertEqual(labels[1005], "Najít na Webshare")
        self.assertFalse(visibility[1013])
        for control_id in actions:
            control = self.window.getControl(control_id)
            self.assertEqual(control.getWidth(), widths[control_id])
            self.assertGreaterEqual(control.getWidth(), text_widths[control_id])
            self.assertEqual(control.position, positions[control_id])
        self.assertIn((1005, 159, 113, 22, (32, 335)), signature[2])
        self.assertIn((1009, 69, 41, 0, (557, 335)), signature[2])

    def test_metric_change_invalidates_complete_action_signature_before_writes(self):
        from yawsp_app import nocturne_action_layout

        self.window.doModal()
        first = self.window._action_presentation()
        replacement = dict(nocturne_action_layout.NATIVE_TEXT_EXTENTS["default"])
        replacement["Najít na Webshare"] = 120
        with mock.patch.object(nocturne_action_layout, "NATIVE_TEXT_EXTENTS", {"default": replacement, "nocturne": {}}):
            second = self.window._action_presentation()
        self.assertNotEqual(first[0], second[0])
        self.assertEqual(second[4][1005], 166)
        self.assertEqual(second[5][1005], 120)
        self.assertEqual(second[7][1006], (204, 335))

    def test_action_output_invalidates_for_queue_origin_and_paging(self):
        from tests.test_netflix_webshare import file_card

        card = file_card()
        self.window.screen = "detail"
        self.window.detail_origin = "files"
        self.window._queue_membership = set()
        self.install_rail(Rail("files", "Files", (card,), status="content"))
        self.window.detail_card = card
        self.window._update_hero()
        queue = self.spy(1008, "setLabel")
        self.window._queue_membership.add(card.media_id)
        self.window._update_hero()
        queue.assert_called_once_with("Odebrat z fronty")

        queue.reset_mock()
        self.window._queue_membership.discard(card.media_id)
        self.window._update_hero()
        queue.assert_called_once_with("Přidat do fronty")

        remove = self.spy(1009, "setLabel")
        width = self.spy(1009, "setWidth")
        self.window.detail_origin = "history"
        self.window._update_hero()
        remove.assert_called_once_with("Odebrat z historie")
        width.assert_called_once_with(150)

        self.window.screen = "files"
        self.window.detail_card = None
        self.window.previous_offset = None
        self.window.next_offset = None
        self.window._update_hero()
        next_visible = self.spy(1010, "setVisible")
        previous_visible = self.spy(1011, "setVisible")
        self.window.next_offset = 500
        self.window.previous_offset = 0
        self.window._update_hero()
        next_visible.assert_called_once_with(True)
        previous_visible.assert_called_once_with(True)


class ResourceShapeTests(unittest.TestCase):
    def test_cards_have_readable_titles_fallback_art_and_visible_grid(self):
        from pathlib import Path
        resources = Path(__file__).resolve().parents[1] / "resources/skins/default"
        root = ET.parse(str(resources / "720p/NetflixHome.xml")).getroot()
        self.assertTrue((resources / "media/poster-empty.png").is_file())
        self.assertTrue((resources / "media/card-shade.png").is_file())
        self.assertTrue((resources / "media/hero-shade.png").is_file())
        backdrop = root.find(".//control[@id='1001']")
        self.assertEqual(backdrop.findtext("width"), "1280")
        self.assertEqual(backdrop.findtext("height"), "720")
        for control_id in range(5001, 5007):
            self.assertIsNone(root.find(".//control[@id='{0}']".format(control_id)))
        for slot in range(36):
            poster = root.find(".//control[@id='{0}']".format(5500 + slot))
            shade = root.find(".//control[@id='{0}']".format(5550 + slot))
            button = root.find(".//control[@id='{0}']".format(5600 + slot))
            for control in (poster, button):
                self.assertEqual(control.findtext("width"), "194")
                self.assertEqual(control.findtext("height"), "120")
                self.assertIsNone(control.find("visible"))
            self.assertTrue(poster.findtext("texture").endswith("/poster-empty.png"))
            self.assertTrue(shade.findtext("texture").endswith("/card-shade.png"))
            self.assertEqual(shade.findtext("posy"), "80")
            self.assertEqual(shade.findtext("width"), "194")
            self.assertEqual(shade.findtext("height"), "40")
            self.assertIsNone(shade.find("visible"))
            self.assertEqual(button.get("type"), "button")
            self.assertEqual(button.findtext("font"), "font_flag")
            self.assertEqual(button.findtext("textcolor"), "FFF6F6F7")
            self.assertEqual(button.findtext("textoffsetx"), "9")
            self.assertEqual(button.findtext("aligny"), "bottom")
        for control_id in range(5660, 5666):
            self.assertEqual(root.find(".//control[@id='{0}']".format(control_id)).get("type"), "label")
        for control_id in range(5650, 5656):
            self.assertEqual(root.find(".//control[@id='{0}']".format(control_id)).get("type"), "button")

    def test_empty_art_placeholder_is_an_opaque_card_surface(self):
        from pathlib import Path
        import zlib
        data = (Path(__file__).resolve().parents[1] / "resources/skins/default/media/poster-empty.png").read_bytes()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(int.from_bytes(data[16:20], "big"), 1)
        self.assertEqual(int.from_bytes(data[20:24], "big"), 1)
        marker = data.index(b"IDAT")
        length = int.from_bytes(data[marker - 4:marker], "big")
        compressed = data[marker + 4:marker + 4 + length]
        self.assertEqual(zlib.decompress(compressed), bytes((0, 23, 23, 26, 255)))

    def test_reference_typography_and_grid_spacing(self):
        from pathlib import Path
        root = ET.parse(str(Path(__file__).resolve().parents[1] / "resources/skins/default/720p/NetflixHome.xml")).getroot()
        self.assertEqual(root.find(".//control[@id='1002']").findtext("font"), "font52_title")
        self.assertEqual(root.find(".//control[@id='1002']").findtext("posy"), "173")
        kicker = root.find(".//control[@id='1012']")
        self.assertIsNotNone(kicker)
        self.assertEqual(kicker.findtext("posy"), "152")
        self.assertEqual(kicker.get("id"), "1012")
        self.assertIsNone(kicker.find("visible"), "Static visibility overrides setVisible(True) in Kodi")
        self.assertEqual(kicker.findtext("font"), "font_flag")
        self.assertEqual(kicker.findtext("textcolor"), "FFB5B5B5")
        self.assertEqual(root.find(".//control[@id='1003']").findtext("font"), "font_flag")
        self.assertEqual(root.find(".//control[@id='1003']").findtext("textcolor"), "FFCDCDCD")
        self.assertEqual(root.find(".//control[@id='1003']").findtext("posy"), "237")
        self.assertEqual(root.find(".//control[@id='1004']").findtext("font"), "font_flag")
        self.assertEqual(root.find(".//control[@id='1004']").findtext("textcolor"), "FFA7A7A7")
        self.assertEqual(root.find(".//control[@id='1004']").findtext("posy"), "265")
        self.assertEqual(root.find(".//control[@id='1004']").findtext("width"), "535")
        navigation = []
        for control_id in range(2001, 2006):
            control = root.find(".//control[@id='{0}']".format(control_id))
            self.assertEqual(control.findtext("font"), "font10")
            self.assertEqual(control.findtext("width"), "auto")
            navigation.append(int(control.findtext("posx")))
        self.assertEqual(navigation, [110, 164, 214, 269, 351])
        brand = next((control for control in root.findall(".//control") if control.findtext("label") == "YAWSP"), None)
        self.assertIsNotNone(brand)
        self.assertEqual(brand.findtext("font"), "font30_title")
        self.assertEqual(root.find(".//control[@id='5660']").findtext("posy"), "391")
        self.assertEqual(root.find(".//control[@id='5500']/posx").text, "32")
        self.assertEqual(root.find(".//control[@id='5500']/posy").text, "422")
        self.assertEqual(root.find(".//control[@id='1005']").findtext("posy"), "335")
        self.assertEqual(root.find(".//control[@id='1005']").findtext("width"), "175")
        self.assertEqual(root.find(".//control[@id='1005']").findtext("height"), "36")
        self.assertEqual(root.find(".//control[@id='1005']/texturenofocus").get("border"), "4")
        self.assertEqual(root.find(".//control[@id='1009']").findtext("posx"), "654")
        self.assertEqual(root.find(".//control[@id='1009']").findtext("width"), "69")
        self.assertEqual(root.find(".//control[@id='1009']").findtext("height"), "36")
        self.assertEqual(root.find(".//control[@id='1009']/texturenofocus").get("border"), "4")
        self.assertEqual(root.find(".//control[@id='1005']").findtext("align"), "center")
        self.assertIsNone(root.find(".//control[@id='1005']").find("textoffsetx"))
        self.assertIsNone(root.find(".//control[@id='1005']").find("textwidth"))
        self.assertEqual(root.find(".//control[@id='1005']").findtext("label"), "$ADDON[plugin.video.yawspreloaded 30452]")
        self.assertEqual(root.find(".//control[@id='2005']").findtext("label"), "$ADDON[plugin.video.yawspreloaded 30463]")
        play_icon = next((control for control in root.findall(".//control") if (control.findtext("texture") or "").endswith("/play-dark.png")), None)
        self.assertIsNotNone(play_icon)
        self.assertEqual(play_icon.findtext("visible"), "false")
        resources = Path(__file__).resolve().parents[1] / "resources/skins/default"
        self.assertTrue((resources / "media/play-dark.png").is_file())

    def test_focus_is_four_translucent_strips_inside_card_without_custom_bitmap(self):
        from pathlib import Path
        resources = Path(__file__).resolve().parents[1] / "resources/skins/default"
        geometry = {
            5401: ("34", "422", "190", "2"),
            5402: ("34", "540", "190", "2"),
            5403: ("32", "422", "2", "120"),
            5404: ("224", "422", "2", "120"),
        }
        for filename in ("NetflixHome.xml", "NetflixFontsetHome.xml"):
            with self.subTest(layout=filename):
                offset = 21 if filename == "NetflixFontsetHome.xml" else 23
                root = ET.parse(str(resources / "720p" / filename)).getroot()
                for control_id, (x, y, width, height) in geometry.items():
                    dimensions = (x, str(int(y) - 23 + offset), width, height)
                    frame = root.find(".//control[@id='{0}']".format(control_id))
                    self.assertIsNotNone(frame)
                    self.assertEqual([frame.findtext(name) for name in ("posx", "posy", "width", "height")], list(dimensions))
                    self.assertEqual(frame.findtext("texture"), "colors/white.png")
                    self.assertEqual(frame.findtext("colordiffuse"), "B8F6F6F7")
                    self.assertAlmostEqual(int(frame.findtext("colordiffuse")[:2], 16) / 255, 0.72, delta=0.01)
                    self.assertEqual(frame.findtext("aspectratio"), "stretch")
        self.assertFalse((resources / "media/card-focus.png").exists())

    def test_vertical_grid_uses_no_horizontal_list_controls(self):
        from pathlib import Path
        root = ET.parse(str(Path(__file__).resolve().parents[1] / "resources/skins/default/720p/NetflixHome.xml")).getroot()
        identifiers = [control.get("id") for control in root.findall(".//control") if control.get("id")]
        self.assertEqual(len(identifiers), len(set(identifiers)))
        self.assertIsNone(root.find(".//control[@id='59998']"))
        self.assertEqual(len(root.findall(".//control[@id='59999']")), 1)
        for control in root.findall(".//control"):
            self.assertNotEqual(control.findtext("orientation"), "horizontal")
            self.assertNotIn(control.get("type"), ("list", "panel", "wraplist", "fixedlist"))
        for slot in range(36):
            self.assertEqual(len(root.findall(".//control[@id='{0}']".format(5600 + slot))), 1)
        for control_id, namespace in ((5701, "image"), (5702, "image"), (5703, "button")):
            self.assertEqual(root.find(".//control[@id='{0}']".format(control_id)).get("type"), namespace)


class LocalLibraryWindowTests(unittest.TestCase):
    def setUp(self):
        self.providers = Providers()
        self.xbmcgui = mock.Mock(WindowXML=WindowXML, ListItem=ListItem)
        self.window = create_window(Addon(), providers=self.providers, gui=self.xbmcgui)
        self.addCleanup(self.window.close_resources)

    def click_card(self, section, index=0):
        self.window.controller.focus(section, index)
        self.window._render_rail_controls()
        self.window.onClick(self.window._grid_control_for_target(section, index))

    def test_local_navigation_loads_movies_and_shows_without_tmdb_account(self):
        addon = Addon()
        addon.settings.update(tmdb_access_token="", tmdb_account_id="")
        window = create_window(addon, providers=self.providers, gui=self.xbmcgui)
        self.addCleanup(window.close_resources)
        window.onClick(2009)
        self.assertEqual("local_library", window.screen)
        self.assertEqual(["local_movies", "local_shows"], [rail.key for rail in window.controller.rails])
        self.assertEqual("Filmy", window.controller.rails[0].title)
        self.assertEqual("Seriály", window.controller.rails[1].title)
        self.assertIn(("local_library",), self.providers.calls)
        self.assertNotIn(("seasons", "local-show"), self.providers.calls)
        self.assertEqual(1, len(self.providers.local_cancels))
        self.assertFalse(self.providers.local_cancels[0].is_set())

    def test_local_movie_and_episode_play_directly_and_play_secret_free_ctas(self):
        self.window.onClick(2009)
        self.click_card(0)
        self.assertEqual("detail", self.window.screen)
        self.assertEqual([1005, 1009], self.window._visible_actions)
        self.assertEqual("Přehrát", self.window.getControl(1005).label)
        self.assertFalse(self.window.getControl(1013).visible)
        movie = self.window.detail_card
        self.window._primary(movie)
        self.assertTrue(self.window.destination.succeeded)
        self.assertEqual("local-file", self.providers.calls[-1][1])
        self.assertNotIn("plugin", self.window.destination.list_item.getPath())
        self.providers.local_playback_result = None
        cards = self.providers.open_local_episodes("local-show", 1).cards
        self.window.screen = "local_episodes"
        self.window.detail_origin = "local_episodes"
        self.window._reset_rails([self.providers.open_local_episodes("local-show", 1)])
        self.window._open_detail(cards[0])
        self.assertEqual([1005], self.window._visible_actions)
        self.window._primary(cards[0])
        self.assertTrue(self.window.destination.succeeded)

    def test_local_movie_and_show_use_existing_trailer_route(self):
        action = BASE + "?action=tmdb_trailer&media=movie&id=42"
        self.providers.local_trailer_action = mock.Mock(return_value=action)
        for section in (0, 1):
            with self.subTest(section=section):
                self.window.onClick(2009)
                self.click_card(section)
                self.assertEqual([1005, 1009], self.window._visible_actions)
                self.assertEqual("Trailer", self.window.getControl(1009).label)
                card = self.window.detail_card
                self.window.onClick(1009)
                self.providers.local_trailer_action.assert_called_with(card)
                self.providers.runtime.execute_builtin.assert_called_with("RunPlugin({0})".format(action))

    def test_local_trailer_without_metadata_uses_missing_notification(self):
        notifications = []
        self.providers.runtime.notify = notifications.append
        self.providers.local_trailer_action = mock.Mock(return_value=None)
        self.window.onClick(2009)
        self.click_card(0)
        self.window.onClick(1009)
        self.providers.local_trailer_action.assert_called_once_with(self.window.detail_card)
        self.assertEqual(["30423"], notifications)
        self.window.onClick(1005)
        self.assertEqual(("local_playback", "local-file"), self.providers.calls[-1])

    def test_nested_local_detail_keeps_direct_playback(self):
        self.window.onClick(2009)
        movies = self.window.controller.rails[0]
        other = media_card("other-local", "Other local movie", "movie", "other-local")
        self.window.controller.rails = (Rail(
            movies.key, movies.title, movies.cards + (other,), status="content",
        ),) + self.window.controller.rails[1:]
        self.click_card(0)
        self.click_card(0, 1)
        self.assertEqual("local_library", self.window.detail_origin)
        self.assertEqual([1005, 1009], self.window._visible_actions)
        self.window.onClick(1005)
        self.assertEqual(("local_playback", "other-local"), self.providers.calls[-1])

    def test_local_show_season_episode_and_back_flow(self):
        self.window.onClick(2009)
        self.click_card(1)
        show = self.window.detail_card
        self.window.onClick(1005)
        self.assertEqual("local_seasons", self.window.screen)
        self.assertIn(("local_seasons", "local-show"), self.providers.calls)
        season = self.window.controller.hero
        self.window.onClick(1005)
        self.assertEqual("local_episodes", self.window.screen)
        self.assertIn(("local_episodes", "local-show", 1), self.providers.calls)
        episode = self.window.controller.hero
        self.window._open_detail(episode)
        self.window.onAction(type("Action", (), {"getId": lambda self: 10})())
        self.assertEqual("local_episodes", self.window.screen)
        self.assertNotIn(("seasons", "local-show"), self.providers.calls)
        self.assertIsNotNone(season)

    def test_local_states_and_retry(self):
        cases = (
            (Rail("local_movies", "Filmy", status="configuration", error="Nastavte lokální knihovnu"), "configuration"),
            (Rail("local_movies", "Filmy", status="empty", error="Žádná lokální videa"), "empty"),
            (Rail("local_movies", "Filmy", status="error", error="Lokální knihovna není dostupná"), "error"),
        )
        for rail, status in cases:
            with self.subTest(status=status):
                self.providers.local_rails = (rail,)
                self.window.onClick(2009)
                self.assertEqual(status, self.window.controller.rails[0].status)
                self.assertEqual(1, len(self.window.controller.rails))

        self.providers.local_rails = (
            Rail("local_movies", "Filmy", (media_card("local-file", "Available", action="local-file"),), status="content", error="Neúplný scan"),
        )
        self.window.onClick(2009)
        self.assertEqual("Neúplný scan", self.window.controller.rails[0].error)
        self.providers.local_rails = (
            Rail("local_movies", "Filmy", status="error", error="Lokální knihovna není dostupná"),
        )
        self.window.onClick(2009)
        self.providers.local_rails = None
        status_control = self.window._grid_control_for_target(0, 0)
        self.window.onClick(status_control)
        self.assertEqual("content", self.window.controller.rails[0].status)
        self.assertEqual("local-file", self.window.controller.hero.media_id)

    def test_new_local_source_is_loaded_immediately_after_settings(self):
        configuration = Rail(
            "local_movies", "Filmy", status="configuration",
            error="Nastavte lokální knihovnu",
        )
        self.providers.local_rails = (configuration,)
        self.window.onClick(2009)
        self.assertEqual("configuration", self.window.controller.rails[0].status)
        self.assertEqual(1, self.providers.calls.count(("local_library",)))
        self.providers.local_rails = None
        self.window._open_settings()
        OwnerDrainedWindow.drain(self.window)
        self.assertEqual("content", self.window.controller.rails[0].status)
        self.assertEqual(2, self.providers.calls.count(("local_library",)))

    def test_changed_local_source_refreshes_existing_content_after_settings(self):
        self.window.onClick(2009)
        self.assertEqual(1, self.providers.calls.count(("local_library",)))
        movie = media_card("new-local-movie", "New local movie", "movie", "new-local-movie")
        show = media_card("new-local-show", "New local show", "tvshow", "new-local-show")
        self.providers.local_rails = (
            Rail("local_movies", "Filmy", (movie,), status="content"),
            Rail("local_shows", "Seriály", (show,), status="content"),
        )
        self.window._open_settings()
        OwnerDrainedWindow.drain(self.window)
        self.assertEqual(2, self.providers.calls.count(("local_library",)))
        self.assertEqual("new-local-movie", self.window.controller.rails[0].cards[0].media_id)
        self.assertEqual("new-local-show", self.window.controller.rails[1].cards[0].media_id)

    def test_repeated_settings_close_uses_one_local_reload(self):
        self.providers.local_rails = (
            Rail("local_movies", "Filmy", status="configuration", error="Nastavte lokální knihovnu"),
        )
        self.window.onClick(2009)
        self.providers.local_rails = None
        self.window._open_settings()
        OwnerDrainedWindow.drain(self.window)
        self.assertEqual(2, self.providers.calls.count(("local_library",)))
        movie = media_card("single-reload-movie", "Single reload movie", "movie", "single-reload-movie")
        show = media_card("single-reload-show", "Single reload show", "tvshow", "single-reload-show")
        self.providers.local_rails = (
            Rail("local_movies", "Filmy", (movie,), status="content"),
            Rail("local_shows", "Seriály", (show,), status="content"),
        )
        self.window._open_settings()
        OwnerDrainedWindow.drain(self.window)
        self.assertEqual(3, self.providers.calls.count(("local_library",)))
        self.assertEqual("single-reload-movie", self.window.controller.rails[0].cards[0].media_id)
        self.assertEqual("single-reload-show", self.window.controller.rails[1].cards[0].media_id)

    def test_restored_local_content_reloads_after_settings(self):
        self.window.onClick(2009)
        snapshot = self.window.capture_presentation_snapshot()
        restored = create_native_window(
            Addon(), providers=self.providers, gui=self.xbmcgui,
            presentation_snapshot=snapshot,
        )
        self.addCleanup(restored.close_resources)
        restored.doModal()
        self.assertEqual("local_library", restored.screen)
        self.assertFalse(restored._screen_read_descriptors)
        movie = media_card("restored-new-movie", "Restored new movie", "movie", "restored-new-movie")
        show = media_card("restored-new-show", "Restored new show", "tvshow", "restored-new-show")
        self.providers.local_rails = (
            Rail("local_movies", "Filmy", (movie,), status="content"),
            Rail("local_shows", "Seriály", (show,), status="content"),
        )
        calls = self.providers.calls.count(("local_library",))
        restored._open_settings()
        OwnerDrainedWindow.drain(restored)
        self.assertEqual(calls + 1, self.providers.calls.count(("local_library",)))
        self.assertEqual("restored-new-movie", restored.controller.rails[0].cards[0].media_id)
        self.assertEqual("restored-new-show", restored.controller.rails[1].cards[0].media_id)

    def test_navigation_focus_follows_visual_order_around_local_library(self):
        self.window.onClick(2009)
        state = self.window._presentation_route_state(2009)
        self.assertEqual(
            (2001, 2002, 2003, 2004, 2005, 2009, 2006, 2007, 2008),
            state.navigation_targets.visible,
        )
        self.assertEqual(2006, self.window._remote_router.route_direction("right", state).target)
        self.window.setFocusId(2006)
        state = self.window._presentation_route_state(2006)
        self.assertEqual(2009, self.window._remote_router.route_direction("left", state).target)
        for current, direction, expected in (
            (2006, "right", 2007), (2007, "right", 2008),
            (2008, "right", 2001), (2001, "left", 2008),
            (2008, "left", 2007), (2007, "left", 2006),
        ):
            with self.subTest(current=current, direction=direction):
                self.window.setFocusId(current)
                state = self.window._presentation_route_state(current)
                self.assertEqual(expected, self.window._remote_router.route_direction(direction, state).target)

    def test_local_playback_snapshot_restores_without_secrets(self):
        self.window.onClick(2009)
        self.click_card(0)
        snapshot = self.window.capture_presentation_snapshot()
        serialized = repr(snapshot)
        self.assertNotIn("fake-password", serialized)
        self.assertNotIn("smb://fake-user", serialized)
        restored = create_native_window(
            Addon(), providers=self.providers, gui=self.xbmcgui,
            presentation_snapshot=snapshot,
        )
        self.addCleanup(restored.close_resources)
        restored.doModal()
        self.assertEqual("detail", restored.screen)
        self.assertEqual("local_library", restored.detail_origin)
        self.assertEqual("local-file", restored.detail_card.media_id)


class LocalDelayedReadWindowTests(DelayedReadWindowTests):
    def test_stale_local_read_is_ignored_after_navigation_and_settings(self):
        for scenario in ("navigation", "settings"):
            with self.subTest(scenario=scenario):
                self.setUp()
                try:
                    window = self.make_window()
                    window.initialized = True
                    window.onClick(2009)
                    self.assertTrue(self.providers.provider_entered.wait(2))
                    old_intent = window._nocturne_active_intent
                    applied = []
                    apply_outcome = window._apply_nocturne_outcome

                    def record(outcome):
                        if apply_outcome(outcome):
                            applied.append(outcome.intent)

                    window._apply_nocturne_outcome = record
                    if scenario == "navigation":
                        window._show_home()
                    else:
                        window._open_settings()
                    self.providers.release.set()
                    self.drain()
                    self.assertNotIn(old_intent, applied)
                    if scenario == "navigation":
                        self.assertEqual("home", window.screen)
                        self.assertFalse(any(rail.key.startswith("local_") for rail in window.controller.rails))
                    else:
                        self.assertEqual("local_library", window.screen)
                        self.assertGreaterEqual(self.window._nocturne_sequence, old_intent.sequence + 1)
                finally:
                    self.finish()


if __name__ == "__main__":
    unittest.main()
