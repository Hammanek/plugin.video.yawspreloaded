import copy
from datetime import date
import os
import tempfile
import unittest

from yawsp_app.json_cache import AtomicJsonCache
from yawsp_app.local_media import ParsedMedia
from yawsp_app.local_scanner import LocalFile, LocalSource, ScanResult
from yawsp_app.local_library import LocalLibraryService
from yawsp_app.tmdb import TMDBError


ROOT = "smb://MINIPC/Elements/Filmy"


class ListItem:
    def __init__(self, label="", path=""):
        self.label = label
        self.path = path

    def getPath(self):
        return self.path


class Runtime:
    def __init__(self, api_key="fake-api-key"):
        self.api_key = api_key
        self.notifications = []

    def get_setting(self, key):
        return self.api_key if key == "tmdb_api_key" else ""

    def localized(self, string_id):
        return {
            30408: "Unknown title",
            30410: "Season {0}",
            30467: "S{0:02d}E{1:02d}",
            30495: "Local movies",
            30496: "Local TV shows",
            30497: "Set up local library",
            30498: "No local videos",
            30499: "Local library unavailable",
            30500: "Some folders could not be read",
            30501: "Unrecognized",
            30502: "Local file cannot be played",
        }.get(string_id, str(string_id))

    def today(self):
        return date(2026, 12, 30)

    def list_item(self, label="", path=""):
        return ListItem(label, path)

    def notify(self, message):
        self.notifications.append(message)


class Genres:
    def get_cached(self, media, language):
        return {28: "Action", 18: "Drama"}


class FakeTMDB:
    def __init__(self, responses=None):
        self.responses = responses or {}
        self.calls = []

    def get(self, path, params=None):
        self.calls.append((path, dict(params or {})))
        response = self.responses[path]
        if callable(response):
            response = response(params or {})
        if isinstance(response, Exception):
            raise response
        return copy.deepcopy(response)


def movie(tmdb_id=3, title="Oppenheimer", year=2023):
    return {
        "id": tmdb_id,
        "title": title,
        "original_title": title,
        "release_date": str(year) + "-07-21",
        "overview": title + " plot",
        "vote_average": 8.5,
        "poster_path": "/movie.jpg",
        "backdrop_path": "/movie-bg.jpg",
        "genre_ids": [28],
    }


def show(tmdb_id=10, name="Show", year=2024):
    return {
        "id": tmdb_id,
        "name": name,
        "original_name": name,
        "first_air_date": str(year) + "-01-01",
        "overview": name + " plot",
        "vote_average": 8.0,
        "poster_path": "/show.jpg",
        "backdrop_path": "/show-bg.jpg",
        "genre_ids": [18],
    }


def local(path, parsed=None):
    return LocalFile(path, parsed or ParsedMedia("movie", os.path.splitext(path)[0]))


def scan(files, complete=("",), incomplete=False):
    return ScanResult(tuple(files), tuple(complete), incomplete)


class LocalLibraryTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.cache = AtomicJsonCache(os.path.join(self.tempdir.name, "local.json"))
        self.source = LocalSource(ROOT, "fake-user", "fake-password")
        self.language = ["en-US"]

    def tearDown(self):
        self.tempdir.cleanup()

    def service(self, files, tmdb=None, api_key="fake-api-key", result=None, cache=None):
        value = result if result is not None else scan(files)
        return LocalLibraryService(
            Runtime(api_key),
            tmdb or FakeTMDB(),
            cache or self.cache,
            lambda: self.source,
            lambda: self.language[0],
            lambda source, current_year: value,
            genre_repository=Genres(),
        )

    def mixed_files(self):
        return [
            local("Oppenheimer.2023.mkv", ParsedMedia("movie", "Oppenheimer", 2023)),
            local("Unknown.2020.mkv", ParsedMedia("movie", "Unknown", 2020)),
            local("Show/Show.S01E02.mkv", ParsedMedia("episode", "Show", 0, 1, 2)),
            local("Show/Show.S01E02.1080p.mkv", ParsedMedia("episode", "Show", 0, 1, 2)),
            local("Show/Show.S00E01.mkv", ParsedMedia("episode", "Show", 0, 0, 1)),
        ]

    def matched_tmdb(self):
        detail = show()
        detail["seasons"] = [{"season_number": 0}, {"season_number": 1}, {"season_number": 8}]
        season = {
            "episodes": [
                {"episode_number": 2, "name": "Second", "overview": "Episode plot", "air_date": "2024-01-02", "still_path": "/episode.jpg", "runtime": 50},
                {"episode_number": 9, "name": "Remote only"},
            ]
        }
        return FakeTMDB({
            "/3/search/movie": lambda params: {"results": [movie()] if params["query"] == "Oppenheimer" else []},
            "/3/search/tv": {"results": [show()]},
            "/3/tv/10": detail,
            "/3/tv/10/season/0": {"episodes": [{"episode_number": 1, "name": "Special"}]},
            "/3/tv/10/season/1": season,
        })

    def test_movie_and_show_search_use_exact_normalized_candidates(self):
        tmdb = FakeTMDB({
            "/3/search/movie": lambda params: {"results": [movie()] if params["query"] == "Oppenheimer" else []},
            "/3/search/tv": {"results": [show()]},
        })
        service = self.service(self.mixed_files(), tmdb)
        movies, shows = service.open_library()
        self.assertEqual(2023, movies.cards[0].year)
        self.assertEqual(2020, movies.cards[1].year)
        self.assertEqual("Unknown", movies.cards[1].title)
        self.assertEqual("Show", shows.cards[0].title)
        self.assertEqual(1, sum(path == "/3/search/tv" for path, params in tmdb.calls))

    def test_without_api_key_all_content_remains_browsable(self):
        tmdb = FakeTMDB()
        service = self.service(self.mixed_files(), tmdb, api_key="")
        movies, shows = service.open_library()
        seasons = service.open_seasons(shows.cards[0].media_id)
        episodes = service.open_episodes(shows.cards[0].media_id, 1)
        self.assertEqual(2, len(movies.cards))
        self.assertEqual(1, len(shows.cards))
        self.assertEqual([0, 1], [card.season for card in seasons.cards])
        self.assertEqual(2, len(episodes.cards))
        self.assertEqual({}, dict(movies.cards[0].art))
        self.assertEqual([], tmdb.calls)

    def test_mixed_catalog_groups_local_hierarchy(self):
        service = self.service(self.mixed_files(), self.matched_tmdb())
        movies, shows = service.open_library()
        seasons = service.open_seasons(shows.cards[0].media_id)
        special = service.open_episodes(shows.cards[0].media_id, 0)
        episodes = service.open_episodes(shows.cards[0].media_id, 1)
        self.assertEqual(2, len(movies.cards))
        self.assertEqual(1, len(shows.cards))
        self.assertEqual([0, 1], [card.season for card in seasons.cards])
        self.assertEqual(1, len(special.cards))
        self.assertEqual(2, len(episodes.cards))
        identities = [card.media_id for card in movies.cards + shows.cards + seasons.cards + special.cards + episodes.cards]
        self.assertEqual(len(identities), len(set(identities)))
        self.assertTrue(all("fake-user" not in str(identity) and "fake-password" not in str(identity) for identity in identities))

    def test_season_detail_never_adds_remote_only_episode(self):
        tmdb = self.matched_tmdb()
        service = self.service(self.mixed_files(), tmdb)
        unused_movies, shows = service.open_library()
        seasons = service.open_seasons(shows.cards[0].media_id)
        episodes = service.open_episodes(shows.cards[0].media_id, 1)
        self.assertEqual([0, 1], [card.season for card in seasons.cards])
        self.assertEqual([2, 2], [card.episode for card in episodes.cards])
        self.assertEqual({"Second"}, {card.title for card in episodes.cards})
        self.assertIn(("/3/tv/10", {}), tmdb.calls)
        self.assertIn(("/3/tv/10/season/1", {}), tmdb.calls)
        self.assertNotIn(8, [card.season for card in seasons.cards])
        self.assertTrue(all(card.media_id != 10 for card in shows.cards + seasons.cards + episodes.cards))

    def test_cache_reuse_and_language_invalidation(self):
        tmdb = self.matched_tmdb()
        first = self.service(self.mixed_files(), tmdb)
        unused_movies, shows = first.open_library()
        first.open_seasons(shows.cards[0].media_id)
        first_count = len(tmdb.calls)
        second = self.service(self.mixed_files(), tmdb)
        unused_movies, second_shows = second.open_library()
        second.open_seasons(second_shows.cards[0].media_id)
        self.assertEqual(first_count, len(tmdb.calls))
        self.language[0] = "cs-CZ"
        third = self.service(self.mixed_files(), tmdb)
        third.open_library()
        self.assertEqual(first_count + 3, len(tmdb.calls))

    def test_tmdb_failure_is_not_negative_cache(self):
        calls = [0]

        def movie_response(params):
            if params["query"] != "Oppenheimer":
                return {"results": []}
            calls[0] += 1
            if calls[0] == 1:
                raise TMDBError("temporary")
            return {"results": []}

        tmdb = FakeTMDB({"/3/search/movie": movie_response, "/3/search/tv": {"results": []}})
        files = self.mixed_files()
        service = self.service(files, tmdb)
        service.open_library()
        service.open_library()
        self.assertEqual(2, calls[0])
        service.open_library()
        self.assertEqual(2, calls[0])

    def test_partial_scan_preserves_unread_branch_cache(self):
        old_files = [
            local("Root Old.mkv"),
            local("Root Removed.mkv"),
            local("Unreadable/Keep.mkv"),
        ]
        self.service(old_files, self.matched_tmdb()).open_library()
        current = scan([local("Root New.mkv")], complete=("", "Readable"), incomplete=True)
        service = self.service([], self.matched_tmdb(), result=current)
        rails = service.open_library()
        document = self.cache.load()
        source_state = document["sources"][self.source.source_id]
        self.assertIn("Unreadable/Keep.mkv", source_state["files"])
        self.assertNotIn("Root Removed.mkv", source_state["files"])
        self.assertIn("Root New.mkv", source_state["files"])
        self.assertNotIn("Root Old.mkv", source_state["files"])
        self.assertTrue(all(rail.error for rail in rails))

    def test_invalid_cache_falls_back_without_blocking_cards(self):
        self.cache.save({"version": "old", "sources": "broken"})
        service = self.service(self.mixed_files(), self.matched_tmdb())
        rails = service.open_library()
        self.assertEqual(2, len(rails[0].cards))
        self.assertEqual(1, self.cache.load()["version"])

    def test_invalid_source_cache_record_falls_back(self):
        self.cache.save({"version": 1, "sources": {self.source.source_id: "broken"}})
        service = self.service(self.mixed_files(), self.matched_tmdb())
        rails = service.open_library()
        self.assertEqual(2, len(rails[0].cards))
        self.assertIsInstance(self.cache.load()["sources"][self.source.source_id], dict)

    def test_playback_uses_current_credentials_and_original_relative_path(self):
        service = self.service(self.mixed_files(), self.matched_tmdb())
        movies, unused_shows = service.open_library()
        file_id = movies.cards[0].action
        self.source = LocalSource(ROOT, "n@me", "new:pass")
        result = service.playback(file_id)
        self.assertTrue(result.succeeded)
        self.assertEqual(
            "smb://n%40me:new%3Apass@MINIPC/Elements/Filmy/Oppenheimer.2023.mkv",
            result.list_item.getPath(),
        )

    def test_foreign_and_traversal_file_ids_are_rejected(self):
        service = self.service(self.mixed_files(), self.matched_tmdb())
        service.open_library()
        source = self.source
        foreign = LocalSource("smb://OTHER/Share", "other-user", "other-password")
        invalid_ids = [
            foreign.file_id("Movie.mkv"),
            "malformed",
            source.source_id + ":%2Fabsolute.mkv",
            source.source_id + ":..%2Fsecret.mkv",
            source.source_id + ":bad%00name.mkv",
            source.file_id("Never Scanned.mkv"),
        ]
        for file_id in invalid_ids:
            with self.subTest(file_id=file_id):
                result = service.playback(file_id)
                self.assertFalse(result.succeeded)
                self.assertEqual("Local file cannot be played", result.list_item.label)
                self.assertNotIn("fake-user", result.list_item.getPath())
                self.assertNotIn("fake-password", result.list_item.getPath())

    def test_invalid_file_after_source_change_is_rejected(self):
        service = self.service(self.mixed_files(), self.matched_tmdb())
        movies, unused_shows = service.open_library()
        self.source = LocalSource("smb://OTHER/Share")
        result = service.playback(movies.cards[0].action)
        self.assertFalse(result.succeeded)


if __name__ == "__main__":
    unittest.main()
