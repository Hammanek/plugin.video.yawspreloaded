import contextlib
import datetime
import os
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import requests

from tests.support.http_stubs import FakeResponse, FakeSession
from tests.support.kodi_stubs import AddonRecorder, KodiRecorder
from tests.support.legacy_service_adapter import LegacyServiceAdapter
from tests.test_metadata import RecordingInfoTag
from tests.test_runtime import RecordingLogger
from yawsp_app.json_cache import AtomicJsonCache
from yawsp_app.runtime import ActionRunner, KodiRuntime
from yawsp_app.watchlist_snapshot import SnapshotPersistenceError, SnapshotScope
from tests.support.background_prefetch import BackgroundPrefetch
from yawsp_app.tmdb import (
    ShowRepository,
    TMDBClient,
    TMDBError,
    TrailerLookup,
    TrailerRepository,
    WATCHLIST_PREFETCH_LIMIT,
)
from yawsp_app.tmdb_ui import _next_episode_suffix, build_tmdb_handlers, kodi_language


class KodiLanguageTests(unittest.TestCase):
    def test_resource_locale_ids_map_to_service_languages(self):
        self.assertEqual(kodi_language("resource.language.cs_cz"), "cs-CZ")
        self.assertEqual(kodi_language("resource.language.sk_sk"), "sk-SK")
        self.assertEqual(kodi_language("resource.language.en_gb"), "en-US")


class ListItem:
    def __init__(self, label="", path=""):
        self.label = label
        self.path = path
        self.art = {}
        self.info = []
        self.commands = []
        self.properties = {}

    def setArt(self, art):
        self.art.update(art)

    def setInfo(self, kind, info):
        self.info.append((kind, info))

    def addContextMenuItems(self, commands):
        self.commands.extend(commands)

    def setProperty(self, key, value):
        self.properties[key] = value


class NativeListItem(ListItem):
    def __init__(self, label="", path=""):
        super().__init__(label, path)
        self.video_tag = RecordingInfoTag()
        self.get_video_info_tag_calls = 0

    def getVideoInfoTag(self):
        self.get_video_info_tag_calls += 1
        return self.video_tag

    def setInfo(self, kind, info):
        raise AssertionError("native rows must not use ListItem.setInfo")


class Addon(AddonRecorder):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.open_settings_calls = 0

    def openSettings(self):
        self.open_settings_calls += 1


class Plugin(KodiRecorder):
    def __init__(self, events):
        super().__init__()
        self.events = events

    def addDirectoryItem(self, *args, **kwargs):
        self.events.append("add")
        return super().addDirectoryItem(*args, **kwargs)

    def endOfDirectory(self, *args, **kwargs):
        self.events.append("end")
        return super().endOfDirectory(*args, **kwargs)

    def setResolvedUrl(self, *args, **kwargs):
        self.events.append("resolve")
        return super().setResolvedUrl(*args, **kwargs)

    def executeBuiltin(self, command):
        self.events.append(command)
        return super().executeBuiltin(command)


class Response(FakeResponse):
    def __init__(self, data, status_code=200):
        super().__init__(json_data=data, status_code=status_code)
        self.data = data

    def json(self):
        if isinstance(self.data, BaseException):
            raise self.data
        return self.data

    def close(self):
        self.closed = True


class Client:
    def __init__(self, settings):
        self.settings = settings
        self.calls = []
        self.responses = {}
        self.post_results = []
        self.account_id = "account-1"
        self.account_calls = 0
        self.language = "en-US"

    def queue_get(self, path, *responses):
        self.responses.setdefault(path, []).extend(responses)

    def get(self, path, params=None):
        self.calls.append(("GET", path, params))
        responses = self.responses.get(path)
        if not responses:
            raise AssertionError("unexpected TMDB GET " + path)
        response = responses.pop(0)
        if callable(response):
            response = response()
        if isinstance(response, BaseException):
            raise response
        return response

    def get_account_id(self):
        self.account_calls += 1
        return self.account_id

    def locale_mapper(self):
        return self.language

    def request(
        self, method, path, params=None, json_data=None, invalidate_on_unauthorized=True
    ):
        self.calls.append((method, path, params, json_data))
        if not self.post_results:
            raise AssertionError("unexpected TMDB request " + path)
        result = self.post_results.pop(0)
        if isinstance(result, BaseException):
            raise result
        if result.status_code >= 400:
            http_error = requests.HTTPError("pending", response=result)
            raise TMDBError("authentication is pending") from http_error
        return result

    def invalidate_identity(self):
        self.settings.setSetting("tmdb_account_id", "")


class ServiceSettings:
    def __init__(self, addon):
        self.addon = addon

    def get(self, key):
        return self.addon.getSetting(key)

    def set(self, key, value):
        self.addon.setSetting(key, value)


class DeferredWorker:
    def __init__(self):
        self.jobs = []

    def submit(self, function, *args):
        self.jobs.append((function, args))


class ManualWorker(DeferredWorker):
    def drain(self):
        jobs, self.jobs = self.jobs, []
        for function, args in jobs:
            function(*args)


class Background:
    def __init__(self, events):
        self.events = events
        self.trailers = []
        self.shows = []
        self.trailer_missing_known = []
        self.show_missing_known = []

    def submit_trailers(self, media, media_ids, missing_known=False):
        ids = list(media_ids)
        self.events.append("trailers")
        self.trailers.append((media, ids))
        self.trailer_missing_known.append(missing_known)
        return len(ids)

    def submit_shows(self, show_ids, missing_known=False):
        ids = list(show_ids)
        self.events.append("shows")
        self.shows.append(ids)
        self.show_missing_known.append(missing_known)
        return len(ids)

    def submit_metadata(
        self, media, trailer_ids=(), show_ids=(), missing_known=False
    ):
        trailer_ids = list(trailer_ids)
        show_ids = list(show_ids)
        accepted = []
        if trailer_ids:
            accepted.append(
                self.submit_trailers(
                    media, trailer_ids, missing_known=missing_known
                )
            )
        if show_ids:
            accepted.append(self.submit_shows(show_ids, missing_known=missing_known))
        return accepted


class SnapshotBackground(Background):
    def __init__(self, events, snapshot_store, genre_repository):
        super().__init__(events)
        self.snapshot_store = snapshot_store
        self.genre_repository = genre_repository
        self.watchlists = []
        self.watchlist_missing_accounts = []
        self.watchlist_states = []

    def submit_watchlist(
        self,
        scope,
        force=False,
        allow_missing_account=False,
        refresh_due=None,
        generation=None,
    ):
        if (
            not force
            and refresh_due is None
            and not self.snapshot_store.refresh_due(scope, self.clock())
        ):
            return 0
        if refresh_due is False and not force:
            return 0
        self.events.append("watchlist")
        self.watchlists.append((scope, force))
        self.watchlist_missing_accounts.append(allow_missing_account)
        self.watchlist_states.append((refresh_due, generation))
        return 1


class UILogger(RecordingLogger):
    def info(self, *args, **kwargs):
        pass


class Clock:
    def __init__(self):
        self.value = 1_700_000_000.0

    def __call__(self):
        return self.value


class Monitor:
    def __init__(self, clock, abort=False):
        self.clock = clock
        self.abort = abort
        self.waits = []

    def waitForAbort(self, seconds):
        self.waits.append(seconds)
        self.clock.value += seconds
        return self.abort

    def abortRequested(self):
        return self.abort


def query(url):
    return {key: values[-1] for key, values in parse_qs(urlsplit(url).query).items()}


def command_url(command, prefix):
    assert command.startswith(prefix) and command.endswith(")")
    return command[len(prefix) : -1]


class TMDBUITests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.events = []
        self.plugin = Plugin(self.events)
        self.addon = Addon(
            settings={
                "tmdb_api_key": "api-key",
                "tmdb_access_token": "session-token",
                "tmdb_account_id": "account-1",
                "tmdb_sort": "0",
                "tmdb_hide_unreleased": "false",
            },
            strings={
                30401: "Invalid TMDB session",
                30402: "Error loading",
                30417: "Watchlist is empty",
                30418: "TMDB Watchlist",
                30438: "Refresh",
                30439: "Local cache",
            },
            addon_info={"name": "YAWsP", "id": "plugin.video.yawspreloaded"},
        )
        self.ui_logger = UILogger()
        self.runtime = KodiRuntime(
            plugin=self.plugin,
            addon=self.addon,
            session=object(),
            profile=self.temporary_directory.name,
            base_url="plugin://plugin.video.yawspreloaded/",
            handle=9,
            listitem_factory=ListItem,
            keyboard_factory=lambda *args: None,
            textviewer=lambda *args: None,
            logger=self.ui_logger,
        )
        self.runtime.today = lambda: datetime.date(2026, 11, 25)
        self.runtime.addon_available = lambda addon_id: True
        self.clock = Clock()
        self.runtime.clock = self.clock
        self.window_ids = [12007]
        self.runtime.current_window_id = lambda: self.window_ids[-1]
        self.monitor = Monitor(self.clock)
        self.runtime.monitor_factory = lambda: self.monitor
        self.runtime.qr_generator = lambda url: os.path.join(
            self.temporary_directory.name, "qr.png"
        )
        self.client = Client(self.addon)
        self.trailer_cache = AtomicJsonCache(
            os.path.join(self.temporary_directory.name, "trailers.json")
        )
        self.show_cache = AtomicJsonCache(
            os.path.join(self.temporary_directory.name, "shows.json")
        )
        self.background = Background(self.events)
        self.handlers = self.build_handlers()
        self.runner = ActionRunner(
            self.plugin, 9, ListItem, logger=RecordingLogger()
        )

    def build_handlers(self):
        if not isinstance(self.background, LegacyServiceAdapter):
            from yawsp_app.tmdb import GenreRepository
            from yawsp_app.watchlist_snapshot import WatchlistSnapshotStore

            legacy = self.background
            if getattr(legacy, "snapshot_store", None) is None:
                legacy.snapshot_store = WatchlistSnapshotStore(
                    AtomicJsonCache(
                        os.path.join(self.temporary_directory.name, "watchlist.json")
                    )
                )
            if not hasattr(legacy, "genre_repository"):
                legacy.genre_repository = GenreRepository()
            self.background = LegacyServiceAdapter(
                settings=ServiceSettings(self.addon),
                session=getattr(self.client, "session", None),
                trailer_cache=self.trailer_cache,
                show_cache=self.show_cache,
                snapshot_store=legacy.snapshot_store,
                genre_repository=legacy.genre_repository,
                locale_mapper=lambda: self.client.language,
                clock=self.clock,
                legacy=legacy,
            )
        self.background.client = self.client
        repositories = {
            "trailers": TrailerRepository(
                self.client, self.trailer_cache, clock=self.clock
            ),
            "shows": ShowRepository(self.client, self.show_cache, clock=self.clock),
        }
        return build_tmdb_handlers(
            self.runtime, lambda: self.client, repositories, self.background
        )

    def enable_snapshots(self):
        from yawsp_app.tmdb import GenreRepository
        from yawsp_app.watchlist_snapshot import WatchlistSnapshotStore

        store = WatchlistSnapshotStore(
            AtomicJsonCache(
                os.path.join(self.temporary_directory.name, "watchlist.json")
            )
        )
        self.background = SnapshotBackground(self.events, store, GenreRepository())
        self.background.clock = self.clock
        self.handlers = self.build_handlers()
        return store

    def enable_real_snapshots(self, sessions):
        store = self.enable_snapshots()
        worker = ManualWorker()
        session_iter = iter(sessions)
        created = []

        def session_factory():
            session = next(session_iter)
            created.append(session)
            return session

        self.background = BackgroundPrefetch(
            settings=ServiceSettings(self.addon),
            trailer_cache=self.trailer_cache,
            show_cache=self.show_cache,
            locale_mapper=lambda: "en-US",
            session_factory=session_factory,
            worker=worker,
            clock=self.clock,
            snapshot_store=store,
        )
        self.handlers = self.build_handlers()
        return store, worker, created

    def use_real_client(self, *responses):
        session = FakeSession(responses)
        self.client = TMDBClient(
            session,
            ServiceSettings(self.addon),
            locale_mapper=lambda: "en-US",
            clock=self.clock,
            sleeper=lambda seconds: None,
            logger=self.ui_logger,
        )
        self.handlers = self.build_handlers()
        return session

    @staticmethod
    def non_refresh_items(items):
        return [item for item in items if query(item["url"]).get("refresh") != "1"]

    def queue_watchlist(self, results, total_pages=1):
        self.client.queue_get(
            "/3/account/account-1/watchlist/movies",
            {"results": results, "total_pages": total_pages},
        )
        self.client.queue_get("/3/genre/movie/list", {"genres": []})

    def test_watchlist_uses_cached_values_and_never_waits_for_item_lookups(self):
        now = self.clock()
        self.trailer_cache.save(
            {"movie:1": {"ts": now, "youtube_id": "cachevideo0"}}
        )
        self.queue_watchlist(
            [{"id": 1, "title": "Film", "release_date": "2026-01-02"}]
        )
        self.handlers = self.build_handlers()

        result = self.handlers["tmdb_watchlist"](
            {"action": "tmdb_watchlist", "category": "movies"}
        )

        self.assertTrue(result.succeeded)
        self.assertEqual(
            [call[1] for call in self.client.calls],
            ["/3/account/account-1/watchlist/movies", "/3/genre/movie/list"],
        )
        self.assertEqual(self.background.trailers, [])
        commands = self.plugin.items[0]["listitem"].commands
        trailer_action = next(
            command for _, command in commands if "action=tmdb_trailer" in command
        )
        self.assertTrue(trailer_action.startswith("RunPlugin("))
        self.assertEqual(query(command_url(trailer_action, "RunPlugin("))["id"], "1")
        self.assertFalse(any("PlayMedia" in command for _, command in commands))
        self.assertLess(self.events.index("add"), self.events.index("trailers") if "trailers" in self.events else len(self.events))
        self.assertEqual(self.plugin.builtin_commands, [])

    def test_native_watchlist_movies_and_shows_preserve_all_display_metadata(self):
        self.runtime.listitem_factory = NativeListItem
        self.client.queue_get(
            "/3/account/account-1/watchlist/movies",
            {
                "total_pages": 1,
                "results": [
                    {
                        "id": 11,
                        "title": "Film",
                        "release_date": "2026-01-02",
                        "overview": "Filmový popis",
                        "genre_ids": [18, 35],
                        "vote_average": 7.25,
                        "poster_path": "/movie.jpg",
                    }
                ],
            },
        )
        self.client.queue_get(
            "/3/genre/movie/list",
            {"genres": [{"id": 18, "name": "Drama"}, {"id": 35, "name": "Comedy"}]},
        )

        result = self.handlers["tmdb_watchlist"]({"category": "movies"})

        self.assertTrue(result.succeeded)
        movie = self.plugin.items[0]["listitem"]
        self.assertEqual(movie.label, "Film (2026)")
        self.assertEqual(
            movie.video_tag.calls,
            [
                ("setTitle", "Film"),
                ("setMediaType", "movie"),
                ("setPlot", "Filmový popis"),
                ("setYear", 2026),
                ("setGenres", ["Drama", "Comedy"]),
                ("setRating", 7.25),
            ],
        )
        self.assertEqual(movie.art["thumb"], "https://image.tmdb.org/t/p/w500/movie.jpg")
        self.assertEqual(query(self.plugin.items[0]["url"])["action"], "search")

        self.plugin.items.clear()
        self.client.queue_get(
            "/3/account/account-1/watchlist/tv",
            {
                "total_pages": 1,
                "results": [
                    {
                        "id": 12,
                        "name": "Seriál",
                        "first_air_date": "2025-03-04",
                        "overview": "Seriálový popis",
                        "genre_ids": [18],
                        "vote_average": 8.5,
                    }
                ],
            },
        )
        self.client.queue_get(
            "/3/genre/tv/list", {"genres": [{"id": 18, "name": "Drama"}]}
        )

        result = self.handlers["tmdb_watchlist"]({"category": "shows"})

        self.assertTrue(result.succeeded)
        show = self.plugin.items[0]["listitem"]
        self.assertEqual(show.label, "Seriál (2025)")
        self.assertEqual(
            show.video_tag.calls,
            [
                ("setTitle", "Seriál"),
                ("setMediaType", "tvshow"),
                ("setPlot", "Seriálový popis"),
                ("setYear", 2025),
                ("setGenres", ["Drama"]),
                ("setRating", 8.5),
            ],
        )
        self.assertEqual(query(self.plugin.items[0]["url"])["action"], "tmdb_watchlist")

    def test_cached_watchlist_trailer_checks_youtube_without_direct_playmedia(self):
        self.trailer_cache.save(
            {"movie:42": {"ts": self.clock(), "youtube_id": "cachevideo0"}}
        )
        movie = {"id": 42, "title": "Film", "release_date": "2026-01-02"}
        self.queue_watchlist([movie])
        self.handlers = self.build_handlers()
        self.handlers["tmdb_watchlist"](
            {"action": "tmdb_watchlist", "category": "movies"}
        )
        trailer_action = next(
            command
            for _, command in self.plugin.items[0]["listitem"].commands
            if "action=tmdb_trailer" in command
        )
        params = query(command_url(trailer_action, "RunPlugin("))
        calls_before = list(self.client.calls)
        self.events.clear()
        self.plugin.builtin_commands.clear()

        self.runtime.addon_available = lambda addon_id: False
        result = self.runner.run_action(
            lambda: self.handlers["tmdb_trailer"](params)
        )

        self.assertFalse(result.handled)
        self.assertEqual(self.client.calls, calls_before)
        self.assertEqual(self.events, ["resolve"])
        self.assertEqual(self.plugin.builtin_commands, [])
        self.assertFalse(any("PlayMedia" in command for command in self.plugin.builtin_commands))

    def test_uncached_trailer_is_actionable_and_background_data_appears_on_later_open(self):
        movie = {"id": 2, "title": "Film", "release_date": "2026-01-02"}
        self.queue_watchlist([movie])

        self.runner.run_directory(
            lambda: self.handlers["tmdb_watchlist"](
                {"action": "tmdb_watchlist", "category": "movies"}
            )
        )

        self.assertEqual(self.background.trailers, [("movie", [2])])
        action = next(
            command
            for _, command in self.plugin.items[0]["listitem"].commands
            if "action=tmdb_trailer" in command
        )
        self.assertEqual(query(command_url(action, "RunPlugin("))["id"], "2")
        self.assertLess(self.events.index("add"), self.events.index("trailers"))
        self.assertEqual(self.plugin.builtin_commands, [])

        self.trailer_cache.save(
            {"movie:2": {"ts": self.clock(), "youtube_id": "later-video"}}
        )
        self.plugin.items.clear()
        self.queue_watchlist([movie])
        self.handlers = self.build_handlers()
        self.handlers["tmdb_watchlist"](
            {"action": "tmdb_watchlist", "category": "movies"}
        )
        later_action = next(
            command
            for _, command in self.plugin.items[0]["listitem"].commands
            if "action=tmdb_trailer" in command
        )
        self.assertEqual(query(command_url(later_action, "RunPlugin("))["id"], "2")

    def test_uncached_show_data_is_not_fetched_inline_and_later_cache_changes_label(self):
        show = {"id": 3, "name": "Seriál", "first_air_date": "2025-01-01"}
        self.client.queue_get(
            "/3/account/account-1/watchlist/tv",
            {"results": [show], "total_pages": 1},
        )
        self.client.queue_get("/3/genre/tv/list", {"genres": []})

        self.runner.run_directory(
            lambda: self.handlers["tmdb_watchlist"](
                {"action": "tmdb_watchlist", "category": "shows"}
            )
        )

        self.assertEqual(self.background.shows, [[3]])
        self.assertNotIn("S02E04", self.plugin.items[0]["listitem"].label)
        self.show_cache.save(
            {
                "3": {
                    "ts": self.clock(),
                    "next": {"season": 2, "episode": 4, "air_date": "2026-12-01"},
                }
            }
        )
        self.plugin.items.clear()
        self.client.queue_get(
            "/3/account/account-1/watchlist/tv",
            {"results": [show], "total_pages": 1},
        )
        self.client.queue_get("/3/genre/tv/list", {"genres": []})
        self.handlers = self.build_handlers()

        self.handlers["tmdb_watchlist"](
            {"action": "tmdb_watchlist", "category": "shows"}
        )
        self.assertIn("S02E04 (1. 12. 2026)", self.plugin.items[0]["listitem"].label)

    def test_malformed_air_date_does_not_break_next_episode_presentation(self):
        for air_date in (20261201, {"year": 2026}):
            with self.subTest(air_date=air_date):
                self.assertEqual(
                    _next_episode_suffix(
                        {"season": 2, "episode": 4, "air_date": air_date}
                    ),
                    " [COLOR gray]→ S02E04[/COLOR]",
                )

    def test_submissions_and_view_hook_share_one_post_completion_callback(self):
        self.runtime.skin_dir = lambda: "skin.estuary"
        show = {"id": 3, "name": "Seriál", "first_air_date": "2025-01-01"}
        self.client.queue_get(
            "/3/account/account-1/watchlist/tv",
            {"results": [show], "total_pages": 1},
        )
        self.client.queue_get("/3/genre/tv/list", {"genres": []})

        result = self.runner.run_directory(
            lambda: self.handlers["tmdb_watchlist"](
                {"action": "tmdb_watchlist", "category": "shows"}
            )
        )

        self.assertTrue(result.succeeded)
        self.assertEqual(
            self.events,
            [
                "add",
                "add",
                "end",
                "Container.SetViewMode(54)",
                "trailers",
                "shows",
            ],
        )
        self.assertEqual(self.events.count("end"), 1)
        self.assertEqual(self.background.trailers, [("tv", [3])])
        self.assertEqual(self.background.shows, [[3]])
        self.assertEqual(self.background.trailer_missing_known, [True])
        self.assertEqual(self.background.show_missing_known, [True])

    def test_throwing_view_hook_does_not_block_warm_refresh_or_metadata_submission(self):
        self.runtime.skin_dir = lambda: "skin.estuary"
        store = self.enable_snapshots()
        scope = SnapshotScope("account-1", "movies", "en-US")
        store.save_complete(
            scope,
            [{"id": 1, "title": "Film", "release_date": "2026-01-01"}],
            0.0,
        )
        self.client.queue_get("/3/genre/movie/list", {"genres": []})

        def broken_builtin(command):
            self.events.append(command)
            raise RuntimeError("synthetic view failure")

        self.runtime.execute_builtin = broken_builtin
        result = self.runner.run_directory(
            lambda: self.handlers["tmdb_watchlist"](
                {"action": "tmdb_watchlist", "category": "movies"}
            )
        )

        self.assertTrue(result.succeeded)
        self.assertEqual(self.background.trailers, [("movie", [1])])
        self.assertEqual(self.background.watchlists, [(scope, False)])
        self.assertEqual(self.background.watchlist_missing_accounts, [False])
        self.assertEqual(
            self.events,
            ["add", "add", "end", "Container.SetViewMode(54)", "watchlist", "trailers"],
        )
        self.assertTrue(
            any(
                call[0][0] == "Unable to set TMDB default view"
                for call in self.ui_logger.calls
            )
        )

    def test_watchlist_reuses_single_discovery_read_per_cache_for_submission(self):
        show = {"id": 3, "name": "Seriál", "first_air_date": "2025-01-01"}
        self.client.queue_get(
            "/3/account/account-1/watchlist/tv",
            {"results": [show], "total_pages": 1},
        )
        self.client.queue_get("/3/genre/tv/list", {"genres": []})

        self.background = BackgroundPrefetch(
            settings=ServiceSettings(self.addon),
            trailer_cache=self.trailer_cache,
            show_cache=self.show_cache,
            locale_mapper=lambda: "en-US",
            session_factory=lambda: self.fail("worker must not start during submission"),
            worker=DeferredWorker(),
            clock=self.clock,
        )
        self.handlers = self.build_handlers()

        with patch.object(
            self.trailer_cache, "load", wraps=self.trailer_cache.load
        ) as trailer_load, patch.object(
            self.show_cache, "load", wraps=self.show_cache.load
        ) as show_load:
            self.runner.run_directory(
                lambda: self.handlers["tmdb_watchlist"](
                    {"action": "tmdb_watchlist", "category": "shows"}
                )
            )

        self.assertEqual(trailer_load.call_count, 1)
        self.assertEqual(show_load.call_count, 1)

    def test_only_first_fifty_visible_rows_schedule_metadata_but_all_rows_render(self):
        shows = [
            {"id": show_id, "name": "Show {0:03d}".format(show_id)}
            for show_id in range(1, 101)
        ]
        self.client.queue_get(
            "/3/account/account-1/watchlist/tv",
            {"results": shows, "total_pages": 1},
        )
        self.client.queue_get("/3/genre/tv/list", {"genres": []})

        result = self.runner.run_directory(
            lambda: self.handlers["tmdb_watchlist"](
                {"action": "tmdb_watchlist", "category": "shows"}
            )
        )

        self.assertTrue(result.succeeded)
        self.assertEqual(len(self.plugin.items), 101)
        self.assertEqual(self.background.trailers, [("tv", list(range(1, 51)))])
        self.assertEqual(self.background.shows, [list(range(1, 51))])
        self.assertEqual(WATCHLIST_PREFETCH_LIMIT, 50)

    def test_stale_show_value_is_displayed_while_still_scheduled_for_refresh(self):
        stale = {"season": 1, "episode": 2, "air_date": "2026-01-01"}
        self.show_cache.save(
            {
                "3": {
                    "ts": self.clock() - 24 * 60 * 60 - 1,
                    "next": stale,
                }
            }
        )
        show = {"id": 3, "name": "Seriál", "first_air_date": "2025-01-01"}
        self.client.queue_get(
            "/3/account/account-1/watchlist/tv",
            {"results": [show], "total_pages": 1},
        )
        self.client.queue_get("/3/genre/tv/list", {"genres": []})

        self.runner.run_directory(
            lambda: self.handlers["tmdb_watchlist"](
                {"action": "tmdb_watchlist", "category": "shows"}
            )
        )

        self.assertIn("S01E02", self.plugin.items[0]["listitem"].label)
        self.assertEqual(self.background.shows, [[3]])

    def test_estuary_infowall_default_runs_once_after_directory_completion(self):
        self.runtime.skin_dir = lambda: "skin.estuary"
        for _ in range(2):
            self.queue_watchlist([])
            result = self.runner.run_directory(
                lambda: self.handlers["tmdb_watchlist"](
                    {"action": "tmdb_watchlist", "category": "movies"}
                )
            )
            self.assertTrue(result.succeeded)

        view_commands = [
            command
            for command in self.plugin.builtin_commands
            if command == "Container.SetViewMode(54)"
        ]
        self.assertEqual(view_commands, ["Container.SetViewMode(54)"])
        self.assertEqual(self.addon.getSetting("tmdb_view_defaulted"), "true")
        self.assertLess(self.events.index("end"), self.events.index(view_commands[0]))

    def test_warm_snapshot_has_zero_account_or_watchlist_calls_and_refreshes_after_end(self):
        store = self.enable_snapshots()
        scope = SnapshotScope("account-1", "movies", "en-US")
        movies = [
            {"id": 1, "title": "Chata", "release_date": "2026-01-01"},
            {
                "id": 2,
                "title": "Hora",
                "release_date": "2025-01-01",
                "poster_path": "/poster.jpg",
                "backdrop_path": "/backdrop.jpg",
            },
            {"id": 3, "title": "Áčko", "release_date": "2024-01-01"},
        ]
        original = store.save_complete(scope, movies, 0.0)
        self.client.queue_get(
            "/3/account/account-1/watchlist/movies",
            {"total_pages": 1, "results": movies},
        )
        self.client.queue_get(
            "/3/genre/movie/list",
            {"genres": [{"id": 12, "name": "Adventure"}]},
        )

        result = self.runner.run_directory(
            lambda: self.handlers["tmdb_watchlist"](
                {"action": "tmdb_watchlist", "category": "movies"}
            )
        )

        self.assertTrue(result.succeeded)
        self.assertEqual(self.client.account_calls, 0)
        self.assertEqual(
            [call for call in self.client.calls if "/watchlist/" in call[1]], []
        )
        self.assertEqual(
            [
                item["listitem"].label.split(" (")[0]
                for item in self.non_refresh_items(self.plugin.items)
            ],
            ["Áčko", "Hora", "Chata"],
        )
        self.assertEqual(store.load(scope).revision, original.revision)
        self.assertEqual(len(self.background.watchlists), 1)
        self.assertEqual(self.background.watchlists[0], (scope, False))
        self.assertLess(self.events.index("end"), self.events.index("watchlist"))
        self.assertNotIn("Container.Refresh", self.plugin.builtin_commands)
        artwork_item = next(
            item["listitem"]
            for item in self.plugin.items
            if item["listitem"].label.startswith("Hora")
        )
        self.assertEqual(
            artwork_item.art["poster"],
            "https://image.tmdb.org/t/p/w500/poster.jpg",
        )
        self.assertIn("fanart", artwork_item.art)
        self.assertEqual(len(artwork_item.commands), 3)

        # A worker's replacement is not drawn until a later open. That open also
        # reuses the same process-wide genre mapping without another request.
        store.save_complete(scope, [movies[0]], self.clock())
        self.plugin.items.clear()
        self.handlers = self.build_handlers()
        calls_before = list(self.client.calls)
        self.handlers["tmdb_watchlist"](
            {"action": "tmdb_watchlist", "category": "movies"}
        )
        self.assertEqual(len(self.plugin.items), 2)
        self.assertEqual(self.plugin.items[0]["listitem"].label.split(" (")[0], "Chata")
        self.assertEqual(self.plugin.items[-1]["listitem"].label, "Refresh")
        self.assertEqual(self.client.calls, calls_before)

    def test_fresh_warm_snapshot_reuses_one_store_load_and_queues_no_worker(self):
        store, worker, created = self.enable_real_snapshots([])
        scope = SnapshotScope("account-1", "movies", "en-US")
        original = store.save_complete(scope, [], self.clock())

        with patch.object(store.cache, "load", wraps=store.cache.load) as load:
            result = self.runner.run_directory(
                lambda: self.handlers["tmdb_watchlist"](
                    {"action": "tmdb_watchlist", "category": "movies"}
                )
            )

        self.assertTrue(result.succeeded)
        self.assertEqual(load.call_count, 1)
        self.assertEqual(worker.jobs, [])
        self.assertEqual(created, [])
        self.assertEqual(self.client.account_calls, 0)
        self.assertEqual(self.client.calls, [])
        self.assertEqual(self.addon.getSetting("tmdb_access_token"), "session-token")
        self.assertEqual(store.load(scope), original)

    def test_stale_warm_snapshot_and_worker_save_use_two_store_loads(self):
        movie = {"id": 1, "title": "Film", "release_date": "2026-01-01"}
        session = FakeSession(
            [FakeResponse(json_data={"total_pages": 1, "results": [movie]})]
        )
        store, worker, created = self.enable_real_snapshots([session])
        scope = SnapshotScope("account-1", "movies", "en-US")
        store.save_complete(scope, [], 0.0)

        with patch.object(store.cache, "load", wraps=store.cache.load) as load:
            result = self.runner.run_directory(
                lambda: self.handlers["tmdb_watchlist"](
                    {"action": "tmdb_watchlist", "category": "movies"}
                )
            )
            self.assertEqual(len(worker.jobs), 1)
            worker.drain()

        self.assertTrue(result.succeeded)
        self.assertEqual(load.call_count, 2)
        self.assertEqual(worker.jobs, [])
        self.assertEqual(created, [session])
        self.assertEqual(self.client.account_calls, 0)
        self.assertEqual(self.client.calls, [])
        self.assertEqual(len(session.calls), 1)
        self.assertEqual(
            session.calls[0]["kwargs"]["params"]["session_id"], "session-token"
        )
        self.assertEqual(self.addon.getSetting("tmdb_access_token"), "session-token")
        self.assertTrue(session.closed)
        self.assertEqual(store.load(scope).results, [movie])

    def test_warm_rating_year_sort_and_listitem_actions_match_cold_behavior(self):
        for sort_mode, expected in ((2, ["High", "Low"]), (3, ["New", "Old"])):
            with self.subTest(sort_mode=sort_mode):
                self.setUp()
                self.addon.setSetting("tmdb_sort", str(sort_mode))
                store = self.enable_snapshots()
                scope = SnapshotScope("account-1", "movies", "en-US")
                store.save_complete(
                    scope,
                    [
                        {
                            "id": 1,
                            "title": "Old" if sort_mode == 3 else "Low",
                            "release_date": "2020-01-01",
                            "vote_average": 2.0,
                        },
                        {
                            "id": 2,
                            "title": "New" if sort_mode == 3 else "High",
                            "release_date": "2026-01-01",
                            "vote_average": 9.0,
                        },
                    ],
                    self.clock(),
                )
                self.client.queue_get(
                    "/3/account/account-1/watchlist/movies",
                    {
                        "total_pages": 1,
                        "results": store.load(scope).results,
                    },
                )
                self.client.queue_get("/3/genre/movie/list", {"genres": []})

                self.handlers["tmdb_watchlist"](
                    {"action": "tmdb_watchlist", "category": "movies"}
                )

                self.assertEqual(
                    [
                        item["listitem"].label.split(" (")[0]
                        for item in self.non_refresh_items(self.plugin.items)
                    ],
                    expected,
                )
                self.assertEqual(self.client.account_calls, 0)
                first_commands = self.plugin.items[0]["listitem"].commands
                self.assertTrue(any("action=tmdb_trailer" in command for _, command in first_commands))
                self.assertTrue(any("watched=" in command for _, command in first_commands))
                self.assertTrue(any("action=search" in command for _, command in first_commands))

    def test_cold_complete_pages_are_saved_once_without_immediate_refresh(self):
        store = self.enable_snapshots()
        scope = SnapshotScope("account-1", "movies", "en-US")
        path = "/3/account/account-1/watchlist/movies"
        self.client.queue_get(
            path,
            {
                "page": 1,
                "total_pages": 2,
                "results": [{"id": 1, "title": "Chata", "release_date": "2026-01-01"}],
            },
            {
                "page": 2,
                "total_pages": 2,
                "results": [{"id": 2, "title": "Áčko", "release_date": "2025-01-01"}],
            },
        )
        self.client.queue_get("/3/genre/movie/list", {"genres": []})

        self.runner.run_directory(
            lambda: self.handlers["tmdb_watchlist"](
                {"action": "tmdb_watchlist", "category": "movies"}
            )
        )

        self.assertEqual(self.client.account_calls, 0)
        watchlist_calls = [call for call in self.client.calls if call[1] == path]
        self.assertEqual(len(watchlist_calls), 2)
        self.assertEqual([call[2]["page"] for call in watchlist_calls], [1, 2])
        self.assertEqual(
            [
                item["listitem"].label.split(" (")[0]
                for item in self.non_refresh_items(self.plugin.items)
            ],
            ["Áčko", "Chata"],
        )
        snapshot = store.load(scope)
        self.assertEqual([value["id"] for value in snapshot.results], [1, 2])
        self.assertEqual(snapshot.revision, 1)
        self.assertEqual(self.background.watchlists, [])

    def test_failed_cold_page_never_saves_a_partial_snapshot(self):
        store = self.enable_snapshots()
        scope = SnapshotScope("account-1", "movies", "en-US")
        path = "/3/account/account-1/watchlist/movies"
        self.client.queue_get(
            path,
            {
                "page": 1,
                "total_pages": 2,
                "results": [{"id": 1, "title": "Partial"}],
            },
            TMDBError("second page failed"),
        )

        result = self.handlers["tmdb_watchlist"](
            {"action": "tmdb_watchlist", "category": "movies"}
        )

        self.assertFalse(result.succeeded)
        self.assertIsNone(store.load(scope))
        self.assertEqual(len([call for call in self.client.calls if call[1] == path]), 2)

    def test_manual_refresh_uses_real_full_client_saves_then_skips_watchlist_worker(self):
        store, _, created = self.enable_real_snapshots([])
        scope = SnapshotScope("account-1", "movies", "en-US")
        peer_scope = SnapshotScope("account-1", "tv", "en-US")
        original = store.save_complete(
            scope, [{"id": 1, "title": "Old local movie"}], 0.0
        )
        peer = store.save_complete(peer_scope, [{"id": 8, "name": "Peer show"}], 0.0)
        new_movie = {
            "id": 2,
            "title": "New TMDB movie",
            "original_title": "New TMDB movie",
            "release_date": "2026-11-20",
            "overview": "Fresh from TMDB",
            "genre_ids": [18],
            "vote_average": 8.25,
            "poster_path": "/new.jpg",
            "backdrop_path": "/new-backdrop.jpg",
        }
        session = self.use_real_client(
            FakeResponse(
                json_data={
                    "page": 1,
                    "total_pages": 1,
                    "total_results": 1,
                    "results": [new_movie],
                }
            ),
            FakeResponse(json_data={"genres": [{"id": 18, "name": "Drama"}]}),
        )

        with patch.object(
            self.background, "submit_watchlist", wraps=self.background.submit_watchlist
        ) as submit_watchlist:
            result = self.runner.run_directory(
                lambda: self.handlers["tmdb_watchlist"](
                    {
                        "action": "tmdb_watchlist",
                        "category": "movies",
                        "refresh": "1",
                    }
                )
            )

        self.assertTrue(result.succeeded)
        submit_watchlist.assert_not_called()
        self.assertEqual(
            [item["listitem"].label for item in self.plugin.items],
            ["New TMDB movie (2026)", "Refresh"],
        )
        self.assertEqual(query(self.plugin.items[-1]["url"]), {
            "action": "tmdb_watchlist", "category": "movies", "refresh": "1"
        })
        self.assertNotIn("session-token", self.plugin.items[-1]["url"])
        self.assertNotIn("api-key", self.plugin.items[-1]["url"])
        current = store.load(scope)
        self.assertEqual(current.results, [new_movie])
        self.assertEqual(current.generation, original.generation)
        self.assertEqual(current.revision, original.revision + 1)
        self.assertEqual(store.load(peer_scope), peer)
        self.assertEqual(self.addon.getSetting("tmdb_account_id"), "account-1")
        self.assertEqual(self.addon.getSetting("tmdb_access_token"), "session-token")
        self.assertEqual(
            [call["url"].split("api.themoviedb.org")[-1] for call in session.calls],
            ["/3/account/account-1/watchlist/movies", "/3/genre/movie/list"],
        )
        self.assertEqual(session.calls[0]["kwargs"]["params"]["page"], 1)
        self.assertEqual(session.calls[0]["kwargs"]["params"]["sort_by"], "created_at.desc")
        self.assertEqual(session.calls[0]["kwargs"]["params"]["session_id"], "session-token")
        self.assertEqual(session.calls[1]["kwargs"]["params"]["language"], "en-US")
        self.assertEqual(created, [])
        self.assertNotIn("Container.Refresh", self.plugin.builtin_commands)

    def test_failed_manual_later_page_preserves_bytes_and_renders_scoped_fallback(self):
        store, _, _ = self.enable_real_snapshots([])
        scope = SnapshotScope("account-1", "movies", "en-US")
        original = store.save_complete(
            scope, [{"id": 1, "title": "Durable local movie"}], 0.0
        )
        with open(store.cache.path, "rb") as source:
            original_bytes = source.read()
        session = self.use_real_client(
            FakeResponse(json_data={
                "page": 1,
                "total_pages": 2,
                "total_results": 2,
                "results": [{"id": 2, "title": "Partial new movie"}],
            }),
            FakeResponse(
                json_data={"status_code": 7, "status_message": "Synthetic failure"},
                status_code=503,
            ),
            FakeResponse(json_data={"genres": []}),
        )

        with patch.object(
            self.background, "submit_watchlist", wraps=self.background.submit_watchlist
        ) as submit_watchlist:
            result = self.runner.run_directory(
                lambda: self.handlers["tmdb_watchlist"](
                    {"action": "tmdb_watchlist", "category": "movies", "refresh": "1"}
                )
            )

        self.assertTrue(result.succeeded)
        submit_watchlist.assert_not_called()
        self.assertEqual(
            [item["listitem"].label for item in self.plugin.items],
            ["Durable local movie", "Refresh"],
        )
        with open(store.cache.path, "rb") as source:
            self.assertEqual(source.read(), original_bytes)
        self.assertEqual(store.load(scope), original)
        self.assertEqual(self.addon.getSetting("tmdb_account_id"), "account-1")
        self.assertEqual(self.addon.getSetting("tmdb_access_token"), "session-token")
        self.assertEqual(len([call for call in session.calls if "watchlist" in call["url"]]), 2)
        self.assertEqual(self.plugin.notifications[-1]["message"], "Error loading")
        self.assertTrue(any(
            call[0][0] == "TMDB listing failed: %s" for call in self.ui_logger.calls
        ))
        self.assertFalse(any("Partial new movie" in repr(call) for call in self.ui_logger.calls))
        self.assertNotIn("session-token", repr(self.ui_logger.calls))
        self.assertNotIn("api-key", repr(self.ui_logger.calls))

    def test_manual_unauthorized_page_keeps_snapshot_visible_without_extra_error_flow(self):
        store, _, _ = self.enable_real_snapshots([])
        scope = SnapshotScope("account-1", "movies", "en-US")
        original = store.save_complete(
            scope, [{"id": 1, "title": "Cached before authorization loss"}], 0.0
        )
        with open(store.cache.path, "rb") as source:
            original_bytes = source.read()
        session = self.use_real_client(
            FakeResponse(json_data={
                "page": 1,
                "total_pages": 2,
                "results": [{"id": 2, "title": "Never promoted"}],
            }),
            FakeResponse(
                json_data={"status_code": 7, "status_message": "Invalid API key"},
                status_code=401,
            ),
            FakeResponse(json_data={"genres": []}),
        )

        with patch.object(
            self.background, "submit_watchlist", wraps=self.background.submit_watchlist
        ) as submit_watchlist:
            result = self.runner.run_directory(
                lambda: self.handlers["tmdb_watchlist"](
                    {"action": "tmdb_watchlist", "category": "movies", "refresh": "1"}
                )
            )

        self.assertTrue(result.succeeded)
        submit_watchlist.assert_not_called()
        self.assertEqual(
            [item["listitem"].label for item in self.plugin.items],
            ["Cached before authorization loss", "Refresh"],
        )
        with open(store.cache.path, "rb") as source:
            self.assertEqual(source.read(), original_bytes)
        self.assertEqual(store.load(scope), original)
        self.assertEqual(self.plugin.notifications[-1]["message"], "Invalid TMDB session")
        self.assertEqual(self.addon.open_settings_calls, 1)
        self.assertEqual(sum(
            call[0][0] == "TMDB listing failed: %s" for call in self.ui_logger.calls
        ), 1)
        self.assertNotIn("Never promoted", repr(self.ui_logger.calls))
        self.assertNotIn("session-token", repr(self.ui_logger.calls))

    def test_manual_generation_conflict_promotes_neither_stale_nor_new_rows(self):
        store = self.enable_snapshots()
        scope = SnapshotScope("account-1", "movies", "en-US")
        peer_scope = SnapshotScope("account-1", "tv", "en-US")
        original = store.save_complete(
            scope,
            [{"id": 1, "title": "Removed meanwhile"}, {"id": 2, "title": "Keep"}],
            0.0,
        )
        peer = store.save_complete(peer_scope, [{"id": 3, "name": "Peer"}], 0.0)
        path = "/3/account/account-1/watchlist/movies"
        self.client.queue_get(
            path,
            {"page": 1, "total_pages": 1, "results": [{"id": 9, "title": "Stale remote"}]},
        )
        self.client.queue_get("/3/genre/movie/list", {"genres": []})
        real_save = store.save_complete

        def mutate_then_conflict(scope_arg, results, created_at, expected_generation=None):
            self.assertEqual(scope_arg, scope)
            self.assertEqual(expected_generation, original.generation)
            real_save(
                scope,
                [{"id": 2, "title": "Keep"}],
                original.created_at,
                expected_generation=original.generation,
                increment_generation=True,
            )
            return real_save(
                scope_arg, results, created_at, expected_generation=expected_generation
            )

        with patch.object(store, "save_complete", side_effect=mutate_then_conflict):
            result = self.runner.run_directory(
                lambda: self.handlers["tmdb_watchlist"](
                    {"action": "tmdb_watchlist", "category": "movies", "refresh": "1"}
                )
            )

        self.assertTrue(result.succeeded)
        self.assertEqual(
            [item["listitem"].label for item in self.plugin.items], ["Keep", "Refresh"]
        )
        current = store.load(scope)
        self.assertEqual(current.results, [{"id": 2, "title": "Keep"}])
        self.assertEqual(current.generation, original.generation + 1)
        self.assertEqual(current.revision, original.revision + 1)
        self.assertEqual(store.load(peer_scope), peer)
        self.assertEqual(self.background.watchlists, [])
        self.assertEqual(self.plugin.notifications[-1]["message"], "Error loading")

    def test_manual_save_exception_reports_failure_and_preserves_cached_fallback(self):
        store = self.enable_snapshots()
        scope = SnapshotScope("account-1", "movies", "en-US")
        original = store.save_complete(scope, [{"id": 1, "title": "Still cached"}], 0.0)
        with open(store.cache.path, "rb") as source:
            original_bytes = source.read()
        self.client.queue_get(
            "/3/account/account-1/watchlist/movies",
            {"page": 1, "total_pages": 1, "results": [{"id": 2, "title": "Not saved"}]},
        )
        self.client.queue_get("/3/genre/movie/list", {"genres": []})

        with patch.object(
            store, "save_complete", side_effect=SnapshotPersistenceError("generation conflict")
        ):
            result = self.runner.run_directory(
                lambda: self.handlers["tmdb_watchlist"](
                    {"action": "tmdb_watchlist", "category": "movies", "refresh": "1"}
                )
            )

        self.assertTrue(result.succeeded)
        self.assertEqual(store.load(scope), original)
        with open(store.cache.path, "rb") as source:
            self.assertEqual(source.read(), original_bytes)
        self.assertEqual(
            [item["listitem"].label for item in self.plugin.items], ["Still cached", "Refresh"]
        )
        self.assertEqual(self.background.watchlists, [])
        self.assertTrue(any(
            call[0][0] == "TMDB listing failed: %s" for call in self.ui_logger.calls
        ))
        self.assertEqual(self.plugin.notifications[-1]["message"], "Error loading")

    def test_refresh_button_is_last_even_for_complete_empty_results(self):
        store = self.enable_snapshots()
        scope = SnapshotScope("account-1", "movies", "en-US")
        self.client.queue_get(
            "/3/account/account-1/watchlist/movies",
            {"page": 1, "total_pages": 1, "results": []},
        )

        result = self.handlers["tmdb_watchlist"](
            {"action": "tmdb_watchlist", "category": "movies", "refresh": "1"}
        )

        self.assertTrue(result.succeeded)
        self.assertEqual(store.load(scope).results, [])
        self.assertEqual(
            [item["listitem"].label for item in self.plugin.items],
            ["Watchlist is empty", "Refresh"],
        )
        self.assertEqual(query(self.plugin.items[-1]["url"]), {
            "action": "tmdb_watchlist", "category": "movies", "refresh": "1"
        })
        self.assertFalse(any("/genre/" in call[1] for call in self.client.calls))

    def test_unexpected_refresh_values_keep_warm_snapshot_and_single_background_post(self):
        for value in ("0", "true", "01", 1, None):
            with self.subTest(value=value):
                self.setUp()
                store = self.enable_snapshots()
                scope = SnapshotScope("account-1", "movies", "en-US")
                original = store.save_complete(scope, [], self.clock())

                with patch.object(
                    self.background,
                    "submit_watchlist",
                    wraps=self.background.submit_watchlist,
                ) as submit_watchlist:
                    result = self.runner.run_directory(
                        lambda: self.handlers["tmdb_watchlist"](
                            {
                                "action": "tmdb_watchlist",
                                "category": "movies",
                                "refresh": value,
                            }
                        )
                    )

                self.assertTrue(result.succeeded)
                self.assertEqual(self.client.account_calls, 0)
                self.assertEqual(self.client.calls, [])
                self.assertEqual(store.load(scope), original)
                submit_watchlist.assert_called_once_with(
                    scope,
                    allow_missing_account=False,
                    refresh_due=False,
                    generation=original.generation,
                )
                category_calls = [
                    call for call in self.plugin.calls if call["method"] == "setPluginCategory"
                ]
                self.assertIn("Local cache", category_calls[-1]["args"][1])

    def test_only_other_account_snapshot_is_not_a_warm_fallback(self):
        store = self.enable_snapshots()
        other_scope = SnapshotScope("account-2", "movies", "en-US")
        current_scope = SnapshotScope("account-1", "movies", "en-US")
        store.save_complete(other_scope, [{"id": 99, "title": "Wrong account"}], 0.0)
        self.client.queue_get(
            "/3/account/account-1/watchlist/movies",
            {"total_pages": 1, "results": [{"id": 1, "title": "Current account"}]},
        )
        self.client.queue_get("/3/genre/movie/list", {"genres": []})

        self.handlers["tmdb_watchlist"](
            {"action": "tmdb_watchlist", "category": "movies"}
        )

        self.assertEqual(self.client.account_calls, 0)
        self.assertEqual(len(self.plugin.items), 2)
        self.assertEqual(self.plugin.items[-1]["listitem"].label, "Refresh")
        self.assertTrue(self.plugin.items[0]["listitem"].label.startswith("Current account"))
        self.assertEqual(store.load(other_scope).results[0]["title"], "Wrong account")
        self.assertEqual(store.load(current_scope).results[0]["title"], "Current account")

    def test_language_change_is_cold_and_does_not_reuse_old_language_rows(self):
        store = self.enable_snapshots()
        english_scope = SnapshotScope("account-1", "movies", "en-US")
        czech_scope = SnapshotScope("account-1", "movies", "cs-CZ")
        store.save_complete(english_scope, [{"id": 1, "title": "English"}], 0.0)
        self.client.language = "cs-CZ"
        self.client.queue_get(
            "/3/account/account-1/watchlist/movies",
            {"total_pages": 1, "results": [{"id": 1, "title": "Česky"}]},
        )
        self.client.queue_get("/3/genre/movie/list", {"genres": []})

        self.handlers["tmdb_watchlist"](
            {"action": "tmdb_watchlist", "category": "movies"}
        )

        self.assertEqual(self.client.account_calls, 0)
        self.assertEqual(len(self.plugin.items), 2)
        self.assertEqual(self.plugin.items[-1]["listitem"].label, "Refresh")
        self.assertTrue(self.plugin.items[0]["listitem"].label.startswith("Česky"))
        self.assertEqual(store.load(english_scope).results[0]["title"], "English")
        self.assertEqual(store.load(czech_scope).results[0]["title"], "Česky")

    def test_complete_empty_cold_and_warm_results_skip_genre_requests(self):
        store = self.enable_snapshots()
        scope = SnapshotScope("account-1", "movies", "en-US")
        self.client.queue_get(
            "/3/account/account-1/watchlist/movies",
            {"total_pages": 1, "results": []},
        )

        self.runner.run_directory(
            lambda: self.handlers["tmdb_watchlist"](
                {"action": "tmdb_watchlist", "category": "movies"}
            )
        )

        self.assertEqual(self.client.account_calls, 0)
        self.assertFalse(any("/genre/" in call[1] for call in self.client.calls))
        self.assertEqual(store.load(scope).results, [])
        self.plugin.items.clear()
        self.handlers = self.build_handlers()
        calls_before = list(self.client.calls)
        account_calls_before = self.client.account_calls
        self.handlers["tmdb_watchlist"](
            {"action": "tmdb_watchlist", "category": "movies"}
        )
        self.assertEqual(self.client.calls, calls_before)
        self.assertEqual(self.client.account_calls, account_calls_before)
        self.assertEqual(len(self.plugin.items), 2)
        self.assertEqual(self.plugin.items[-1]["listitem"].label, "Refresh")

    def test_watched_success_removes_snapshot_row_and_failed_removal_preserves_it(self):
        for success in (True, False):
            with self.subTest(success=success):
                self.setUp()
                store = self.enable_snapshots()
                scope = SnapshotScope("account-1", "movies", "en-US")
                original = store.save_complete(
                    scope,
                    [{"id": 42, "title": "Remove"}, {"id": 2, "title": "Keep"}],
                    0.0,
                )
                self.client.post_results = [Response({"success": success})]

                result = self.runner.run_action(
                    lambda: self.handlers["tmdb_watchlist"](
                        {
                            "action": "tmdb_watchlist",
                            "category": "movies",
                            "watched": "42",
                        }
                    )
                )

                self.assertEqual(result.handled, success)
                if success:
                    self.assertEqual(store.load(scope).results, [{"id": 2, "title": "Keep"}])
                    self.assertEqual(self.background.watchlists, [(scope, True)])
                    self.assertEqual(self.background.watchlist_missing_accounts, [False])
                    self.assertEqual(self.plugin.builtin_commands, ["Container.Refresh"])
                else:
                    current = store.load(scope)
                    self.assertEqual(current.results, original.results)
                    self.assertEqual(current.revision, original.revision)
                    self.assertEqual(self.background.watchlists, [])
                    self.assertEqual(self.plugin.builtin_commands, [])

    def test_invalid_session_recovers_to_connection_entry_without_reusing_account(self):
        path = "/3/account/account-1/watchlist/movies"

        def invalidate():
            self.addon.setSetting("tmdb_access_token", "")
            self.addon.setSetting("tmdb_account_id", "")
            raise TMDBError("session expired")

        self.client.queue_get(path, invalidate)
        self.client.queue_get("/3/genre/movie/list", {"genres": []})

        result = self.handlers["tmdb_watchlist"](
            {"action": "tmdb_watchlist", "category": "movies"}
        )

        self.assertFalse(result.succeeded)
        self.assertEqual(self.addon.getSetting("tmdb_access_token"), "")
        self.assertEqual(self.addon.getSetting("tmdb_account_id"), "")
        self.assertEqual(self.addon.open_settings_calls, 1)
        self.handlers["tmdb_watchlist"]({"action": "tmdb_watchlist", "category": "movies"})
        self.assertEqual(self.addon.open_settings_calls, 2)
        self.assertEqual(len(self.client.calls), 1)

    def test_failed_http_list_preserves_old_complete_snapshot_bytes(self):
        store = self.enable_snapshots()
        old_scope = SnapshotScope("account-1", "movies", "en-US")
        store.save_complete(old_scope, [{"id": 1, "title": "Old identity"}], 0.0)
        self.client.language = "cs-CZ"

        def invalidate():
            self.addon.setSetting("tmdb_access_token", "")
            self.addon.setSetting("tmdb_account_id", "")
            raise TMDBError("session expired")

        self.client.queue_get(
            "/3/account/account-1/watchlist/movies", invalidate
        )
        result = self.handlers["tmdb_watchlist"](
            {"action": "tmdb_watchlist", "category": "movies"}
        )

        self.assertFalse(result.succeeded)
        self.assertEqual(store.load(old_scope).results, [{"id": 1, "title": "Old identity"}])

    def test_successful_reauthentication_invalidates_the_previous_identity_snapshots(self):
        store = self.enable_snapshots()
        old_scope = SnapshotScope("account-1", "movies", "en-US")
        store.save_complete(old_scope, [{"id": 1, "title": "Old identity"}], 0.0)
        self.client.post_results = [Response({"session_id": "new-session"})]

        result = self.authenticate()

        self.assertTrue(result.handled)
        self.assertIsNone(store.load(old_scope))

    def test_successful_watched_post_closes_response_then_resolves_before_refresh(self):
        store = self.enable_snapshots()
        store.save_complete(
            SnapshotScope("account-1", "movies", "en-US"),
            [{"id": 42, "title": "Remove"}, {"id": 2, "title": "Keep"}],
            0.0,
        )
        response = Response({"success": True}, 201)
        self.client.post_results = [response]

        result = self.runner.run_action(
            lambda: self.handlers["tmdb_watchlist"](
                {"action": "tmdb_watchlist", "category": "movies", "watched": "42"}
            )
        )

        self.assertTrue(result.handled)
        self.assertTrue(result.refresh)
        self.assertTrue(response.closed)
        method, path, _, payload = self.client.calls[0]
        self.assertEqual(method, "POST")
        self.assertEqual(path, "/3/account/account-1/watchlist")
        self.assertEqual(
            payload, {"media_type": "movie", "media_id": 42, "watchlist": False}
        )
        self.assertEqual(
            self.events, ["watchlist", "resolve", "Container.Refresh"]
        )

    def test_false_watched_result_and_api_error_resolve_without_refresh(self):
        for result_value in (Response({"success": False}), TMDBError("write failed")):
            with self.subTest(result=result_value):
                self.client.post_results = [result_value]
                self.events.clear()
                self.plugin.builtin_commands.clear()

                result = self.runner.run_action(
                    lambda: self.handlers["tmdb_watchlist"](
                        {"action": "tmdb_watchlist", "category": "shows", "watched": "7"}
                    )
                )

                self.assertFalse(result.handled)
                self.assertEqual(self.events, ["resolve"])
                self.assertEqual(self.plugin.builtin_commands, [])
                if isinstance(result_value, Response):
                    self.assertTrue(result_value.closed)

    def test_zero_watched_id_remains_an_action_not_a_directory_result(self):
        self.client.post_results = [Response({"success": False})]

        result = self.runner.run_action(
            lambda: self.handlers["tmdb_watchlist"](
                {"action": "tmdb_watchlist", "category": "movies", "watched": "0"}
            )
        )

        self.assertFalse(result.handled)
        self.assertEqual(self.client.calls, [])
        self.assertEqual(self.events, ["resolve"])

    def test_czech_collation_and_unreleased_movie_filter_are_deterministic(self):
        self.addon.setSetting("tmdb_hide_unreleased", "true")
        movies = [
            {"id": 1, "title": "Chata", "release_date": "2026-01-01"},
            {"id": 2, "title": "Hora", "release_date": "2026-01-01"},
            {"id": 3, "title": "Budoucí", "release_date": "2026-12-01"},
            {"id": 4, "title": "Neurčené", "release_date": ""},
        ]
        self.queue_watchlist(movies)

        self.handlers["tmdb_watchlist"](
            {"action": "tmdb_watchlist", "category": "movies"}
        )

        self.assertEqual(
            [
                item["listitem"].label.split(" (")[0]
                for item in self.non_refresh_items(self.plugin.items)
            ],
            ["Hora", "Chata", "Neurčené"],
        )

    def test_season_and_episode_directories_set_exact_content_and_episode_queries(self):
        self.client.queue_get(
            "/3/tv/8",
            {
                "name": "Seriál",
                "original_name": "Original",
                "seasons": [
                    {"season_number": 2, "episode_count": 3, "poster_path": "/s.jpg"}
                ],
            },
        )
        result = self.handlers["tmdb_watchlist"](
            {"action": "tmdb_watchlist", "category": "shows", "show_id": "8"}
        )
        self.assertTrue(result.succeeded)
        self.assertIn(
            ("setContent", (9, "seasons")),
            [(call["method"], call["args"]) for call in self.plugin.calls],
        )
        season_query = query(self.plugin.items[-1]["url"])
        self.assertEqual(season_query["season"], "2")
        self.assertEqual(season_query["series_title"], "Original")

        self.client.queue_get(
            "/3/tv/8/season/2",
            {
                "episodes": [
                    {
                        "episode_number": 4,
                        "name": "Díl",
                        "air_date": "2026-11-20",
                        "overview": "Plot",
                        "vote_average": 8.5,
                        "runtime": 50,
                    }
                ]
            },
        )
        params = query(self.plugin.items[-1]["url"])
        result = self.handlers["tmdb_watchlist"](params)
        self.assertTrue(result.succeeded)
        self.assertIn(
            ("setContent", (9, "episodes")),
            [(call["method"], call["args"]) for call in self.plugin.calls],
        )
        episode_query = query(self.plugin.items[-1]["url"])
        self.assertEqual(episode_query["action"], "search")
        self.assertEqual(episode_query["what"], "Original S02E04")
        info = self.plugin.items[-1]["listitem"].info[0][1]
        self.assertEqual(info["duration"], 3000)
        self.assertEqual(info["aired"], "2026-11-20")

    def test_native_season_and_episode_rows_keep_counts_dates_runtime_and_labels(self):
        self.runtime.listitem_factory = NativeListItem
        self.addon.strings.update({30408: "Unknown", 30410: "Season {0}"})
        self.client.queue_get(
            "/3/tv/8",
            {
                "name": "Seriál",
                "original_name": "Original",
                "seasons": [
                    {"season_number": 2, "episode_count": 3, "poster_path": "/s.jpg"}
                ],
            },
        )

        self.handlers["tmdb_watchlist"]({"category": "shows", "show_id": "8"})

        season = self.plugin.items[-1]["listitem"]
        self.assertEqual(
            season.video_tag.calls,
            [
                ("setTitle", "Season 2"),
                ("setMediaType", "season"),
                ("setSeason", 2),
                ("setEpisode", 3),
            ],
        )
        self.assertEqual(season.art["poster"], "https://image.tmdb.org/t/p/w500/s.jpg")

        self.client.queue_get(
            "/3/tv/8/season/2",
            {
                "episodes": [
                    {
                        "episode_number": 4,
                        "name": "Díl",
                        "air_date": "2026-11-20",
                        "overview": "Děj dílu",
                        "vote_average": 8.5,
                        "runtime": 50,
                        "still_path": "/episode.jpg",
                    }
                ]
            },
        )

        self.handlers["tmdb_watchlist"](query(self.plugin.items[-1]["url"]))

        episode = self.plugin.items[-1]["listitem"]
        expected_label = "Díl [COLOR gray] (20.11.2026)[/COLOR]"
        self.assertEqual(episode.label, expected_label)
        self.assertEqual(
            episode.video_tag.calls,
            [
                ("setTitle", "Díl"),
                ("setMediaType", "episode"),
                ("setPlot", "Děj dílu"),
                ("setRating", 8.5),
                ("setSeason", 2),
                ("setEpisode", 4),
                ("setDuration", 3000),
                ("setFirstAired", "2026-11-20"),
            ],
        )
        self.assertEqual(
            episode.art["thumb"], "https://image.tmdb.org/t/p/w300/episode.jpg"
        )
        self.assertEqual(
            query(self.plugin.items[-1]["url"])["what"], "Original S02E04"
        )

    def authenticate_with_real_client(self, *responses):
        token_response = FakeResponse(json_data={"request_token": "request-token"})
        self.http_session = FakeSession([token_response] + list(responses))
        self.client = TMDBClient(
            self.http_session,
            ServiceSettings(self.addon),
            locale_mapper=lambda: "en-US",
            clock=self.clock,
            sleeper=lambda seconds: None,
            logger=self.ui_logger,
        )
        self.handlers = self.build_handlers()
        return self.runner.run_action(
            lambda: self.handlers["tmdb_auth"]({"action": "tmdb_auth"})
        )

    def authenticate(self, **params):
        self.client.queue_get(
            "/3/authentication/token/new", {"request_token": "request-token"}
        )
        return self.runner.run_action(
            lambda: self.handlers["tmdb_auth"]({"action": "tmdb_auth", **params})
        )

    def test_qr_success_resets_account_before_saving_session_and_closes_active_viewer(self):
        self.client.post_results = [Response({"session_id": "new-session"})]
        self.addon.setSetting("tmdb_account_id", "old-account")

        result = self.authenticate()

        self.assertTrue(result.handled)
        self.assertEqual(self.addon.getSetting("tmdb_access_token"), "new-session")
        self.assertEqual(self.addon.getSetting("tmdb_account_id"), "")
        account_reset = self.addon.calls.index(("setSetting", "tmdb_account_id", ""))
        session_save = self.addon.calls.index(("setSetting", "tmdb_access_token", "new-session"))
        self.assertLess(account_reset, session_save)
        self.assertIn("Action(Back)", self.plugin.builtin_commands)
        self.assertNotIn("Container.Update", self.plugin.builtin_commands)
        self.assertTrue(self.client.post_results == [])
        self.assertEqual(self.events.count("resolve"), 1)
        self.assertLess(self.events.index("Action(Back)"), self.events.index("resolve"))

    def test_qr_timeout_and_abort_close_viewer_once_in_finally(self):
        for abort in (False, True):
            with self.subTest(abort=abort):
                self.setUp()
                self.monitor.abort = abort
                self.client.post_results = [Response({"success": False}, 401)] * 100

                result = self.authenticate()

                self.assertFalse(result.handled)
                self.assertEqual(self.plugin.builtin_commands.count("Action(Back)"), 1)
                self.assertNotIn("Container.Refresh", self.plugin.builtin_commands)

    def test_qr_user_close_does_not_navigate_the_underlying_container(self):
        self.client.post_results = [Response({"success": False}, 401)]
        calls = []

        def window():
            calls.append(1)
            if len(calls) == 1:
                return 12007
            self.window_ids[-1] = 10000
            return 10000

        self.runtime.current_window_id = window

        result = self.authenticate()

        self.assertFalse(result.handled)
        self.assertNotIn("Action(Back)", self.plugin.builtin_commands)
        self.assertNotIn("Action(Back)", [event for event in self.events])
        self.assertEqual(len(self.plugin.notifications), 1)
        self.assertEqual(self.ui_logger.calls, [])

    def test_real_client_pending_401_then_abort_preserves_existing_identity(self):
        pending = FakeResponse(json_data={"success": False}, status_code=401)
        self.monitor.abort = True

        result = self.authenticate_with_real_client(pending)

        self.assertFalse(result.handled)
        self.assertTrue(pending.closed)
        self.assertEqual(self.addon.getSetting("tmdb_access_token"), "session-token")
        self.assertEqual(self.addon.getSetting("tmdb_account_id"), "account-1")

    def test_real_client_pending_401_then_user_close_preserves_existing_identity(self):
        pending = FakeResponse(json_data={"success": False}, status_code=401)
        window_calls = []

        def window():
            window_calls.append(1)
            return 12007 if len(window_calls) == 1 else 10000

        self.runtime.current_window_id = window
        result = self.authenticate_with_real_client(pending)

        self.assertFalse(result.handled)
        self.assertTrue(pending.closed)
        self.assertEqual(self.addon.getSetting("tmdb_access_token"), "session-token")
        self.assertEqual(self.addon.getSetting("tmdb_account_id"), "account-1")

    def test_real_client_pending_401_then_success_replaces_identity_only_on_success(self):
        pending = FakeResponse(json_data={"success": False}, status_code=401)
        success = FakeResponse(json_data={"session_id": "new-session"})

        result = self.authenticate_with_real_client(pending, success)

        self.assertTrue(result.handled)
        self.assertTrue(pending.closed)
        self.assertTrue(success.closed)
        self.assertEqual(self.addon.getSetting("tmdb_access_token"), "new-session")
        self.assertEqual(self.addon.getSetting("tmdb_account_id"), "")
        setting_writes = [call for call in self.addon.calls if call[0] == "setSetting"]
        self.assertEqual(
            setting_writes,
            [
                ("setSetting", "tmdb_account_id", ""),
                ("setSetting", "tmdb_access_token", "new-session"),
            ],
        )

    def test_qr_polling_exception_is_handled_and_still_closes_active_viewer(self):
        self.client.post_results = [RuntimeError("poll failed")]

        result = self.authenticate()

        self.assertFalse(result.handled)
        self.assertEqual(self.plugin.builtin_commands.count("Action(Back)"), 1)
        self.assertEqual(self.events[-2:], ["Action(Back)", "resolve"])
        self.assertEqual(len(self.plugin.notifications), 2)

    def test_malicious_hit_never_reaches_actual_playmedia_builtin(self):
        class InvalidRepository:
            def __init__(self, video_id):
                self.video_id = video_id

            def lookup(self, _media, _media_id):
                return TrailerLookup("hit", self.video_id)

        for video_id in ("short", "Abcdef_123-)"):
            with self.subTest(video_id=video_id):
                handlers = build_tmdb_handlers(
                    self.runtime,
                    lambda: self.client,
                    {"trailers": InvalidRepository(video_id), "shows": object()},
                    self.background,
                )
                result = handlers["tmdb_trailer"](
                    {"action": "tmdb_trailer", "media": "movie", "id": "42"}
                )
                self.assertFalse(result.handled)
                self.assertFalse(
                    any("PlayMedia" in command for command in self.plugin.builtin_commands)
                )

    def trailer(self, available=True):
        self.runtime.addon_available = lambda addon_id: available
        return self.runner.run_action(
            lambda: self.handlers["tmdb_trailer"](
                {"action": "tmdb_trailer", "media": "movie", "id": "42"}
            )
        )

    def test_on_demand_trailer_hit_resolves_false_before_youtube_playmedia(self):
        self.client.queue_get(
            "/3/movie/42/videos",
            {"results": [{"site": "YouTube", "type": "Trailer", "key": "videohit001"}]},
        )

        result = self.trailer()

        self.assertTrue(result.handled)
        self.assertEqual(
            self.events,
            ["resolve", "PlayMedia(plugin://plugin.video.youtube/play/?video_id=videohit001)"],
        )
        self.assertEqual(len(self.plugin.resolved_url_calls), 1)
        self.assertFalse(self.plugin.resolved_url_calls[0]["succeeded"])

    def test_on_demand_trailer_missing_and_error_never_play_media(self):
        for videos, expected in (({"results": []}, "missing"), (TMDBError("offline"), "error")):
            with self.subTest(expected=expected):
                self.setUp()
                self.client.queue_get("/3/movie/42/videos", videos)
                self.handlers = self.build_handlers()

                log_context = (
                    self.assertLogs("yawsp_app.tmdb", level="ERROR")
                    if expected == "error"
                    else contextlib.nullcontext()
                )
                with log_context:
                    result = self.trailer()

                self.assertFalse(result.handled)
                self.assertEqual(self.events, ["resolve"])
                self.assertEqual(self.plugin.builtin_commands, [])

    def test_youtube_unavailable_never_issues_playmedia(self):
        self.trailer_cache.save(
            {"movie:42": {"ts": self.clock(), "youtube_id": "videohit001"}}
        )
        self.handlers = self.build_handlers()

        result = self.trailer(available=False)

        self.assertFalse(result.handled)
        self.assertEqual(self.events, ["resolve"])
        self.assertEqual(self.plugin.builtin_commands, [])


if __name__ == "__main__":
    unittest.main()
