import copy
from collections import Counter
from datetime import date
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from yawsp_app.genre_file_cache import GenreFileCache
from yawsp_app.json_cache import AtomicJsonCache
from yawsp_app.local_media import ParsedMedia
from yawsp_app.local_scanner import LocalFile, LocalScanAborted, LocalSource, ScanResult
from yawsp_app.local_library import LocalLibraryService
from yawsp_app.netflix_data import Card
from yawsp_app.tmdb import GenreRepository, TMDBError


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
            30495: "Movies",
            30496: "TV shows",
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

    def test_trailer_identity_uses_public_tmdb_ids_without_exposing_local_sources(self):
        service = self.service(self.mixed_files(), self.matched_tmdb())
        movie_rails, show_rails = service.open_library()
        movie_card = movie_rails.cards[0]
        unknown_card = movie_rails.cards[1]
        show_card = show_rails.cards[0]
        self.assertEqual(("movie", 3), service.trailer_identity(movie_card.media_id))
        self.assertEqual(("tv", 10), service.trailer_identity(show_card.media_id))
        self.assertIsNone(service.trailer_identity(unknown_card.media_id))
        self.assertIsNone(service.trailer_identity("another-source:unknown-file"))
        self.assertIsNone(service.trailer_identity(None))
        self.assertNotEqual(movie_card.media_id, "3")
        self.assertNotEqual(show_card.media_id, "10")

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

    def test_null_artwork_preserves_committed_matches_and_reopened_cards(self):
        matched_movie = movie()
        matched_movie["poster_path"] = None
        matched_movie["backdrop_path"] = None
        matched_show = show()
        matched_show["poster_path"] = None
        matched_show["backdrop_path"] = None
        tmdb = FakeTMDB({
            "/3/search/movie": lambda params: {"results": [matched_movie] if params["query"] == "Oppenheimer" else []},
            "/3/search/tv": {"results": [matched_show]},
        })
        files = self.mixed_files()
        service = self.service(files, tmdb)

        failure = None
        try:
            first_rails = service.open_library()
        except TypeError as error:
            failure = error

        document = self.cache.load()
        matches = document["sources"][self.source.source_id]["matches"]
        self.assertIsNone(matches["en-US|movie|oppenheimer|2023"]["metadata"]["poster_path"])
        self.assertIsNone(matches["en-US|movie|oppenheimer|2023"]["metadata"]["backdrop_path"])
        self.assertIsNone(matches["en-US|tv|show|0"]["metadata"]["poster_path"])
        self.assertIsNone(matches["en-US|tv|show|0"]["metadata"]["backdrop_path"])
        if failure is not None:
            self.fail("Committed null artwork prevented local cards: {0}".format(failure))

        reload_tmdb = FakeTMDB()
        reopened = self.service(files, reload_tmdb, cache=AtomicJsonCache(self.cache.path))
        second_rails = reopened.open_library()
        self.assertEqual(first_rails, second_rails)
        self.assertEqual([], reload_tmdb.calls)
        for movies, shows in (first_rails, second_rails):
            movie_card, unmatched_card = movies.cards
            show_card, = shows.cards
            self.assertEqual({}, dict(movie_card.art))
            self.assertEqual({}, dict(show_card.art))
            self.assertEqual({}, dict(unmatched_card.art))
            self.assertEqual("Oppenheimer", movie_card.title)
            self.assertEqual("Show", show_card.title)
            self.assertEqual(self.source.file_id("Oppenheimer.2023.mkv"), movie_card.media_id)
            self.assertEqual(movie_card.media_id, movie_card.action)
            self.assertEqual(show_card.media_id, show_card.action)
            self.assertEqual(("Action",), movie_card.genres)
            self.assertEqual(("Drama",), show_card.genres)
            self.assertEqual(8.5, movie_card.rating)
            self.assertEqual(8.0, show_card.rating)
            self.assertEqual("Unknown", unmatched_card.title)
            self.assertEqual((), unmatched_card.genres)
            self.assertEqual(0.0, unmatched_card.rating)

    def test_local_art_requires_nonempty_string_paths(self):
        cases = [
            ({"poster_path": None, "backdrop_path": None}, {}),
            ({}, {}),
            ({"poster_path": "", "backdrop_path": ""}, {}),
            ({"poster_path": 42, "backdrop_path": ["/background.jpg"]}, {}),
            ({"poster_path": "/poster.jpg", "backdrop_path": None}, {
                "poster": "https://image.tmdb.org/t/p/w500/poster.jpg",
                "thumb": "https://image.tmdb.org/t/p/w500/poster.jpg",
            }),
            ({"poster_path": None, "backdrop_path": "/background.jpg"}, {
                "fanart": "https://image.tmdb.org/t/p/w780/background.jpg",
            }),
            ({"poster_path": "/poster.jpg", "backdrop_path": "/background.jpg"}, {
                "poster": "https://image.tmdb.org/t/p/w500/poster.jpg",
                "thumb": "https://image.tmdb.org/t/p/w500/poster.jpg",
                "fanart": "https://image.tmdb.org/t/p/w780/background.jpg",
            }),
        ]
        for metadata, expected in cases:
            with self.subTest(metadata=metadata):
                self.assertEqual(expected, LocalLibraryService._art(metadata))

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

    def test_genre_file_is_read_once_per_needed_kind_for_each_open(self):
        files = []
        matches = {}
        for index in range(250):
            movie_title = "Movie {0:03d}".format(index)
            show_title = "Show {0:03d}".format(index)
            files.append(local(
                "Movies/{0}.2023.mkv".format(movie_title),
                ParsedMedia("movie", movie_title, 2023),
            ))
            files.append(local(
                "{0}/{0}.S01E01.mkv".format(show_title),
                ParsedMedia("episode", show_title, 2024, 1, 1),
            ))
            matches["en-US|movie|{0}|2023".format(movie_title.casefold())] = {
                "metadata": movie(1000 + index, movie_title),
            }
            matches["en-US|tv|{0}|2024".format(show_title.casefold())] = {
                "metadata": show(2000 + index, show_title),
            }
        self.cache.save({"version": 1, "sources": {self.source.source_id: {
            "files": {}, "matches": matches, "details": {},
        }}})
        genre_path = os.path.join(self.tempdir.name, "genres.json")
        file_cache = GenreFileCache(genre_path)
        file_cache.store("movie", "en-US", {"28": "Action"})
        file_cache.store("tv", "en-US", {"18": "Drama"})
        tmdb = FakeTMDB()
        service = LocalLibraryService(
            Runtime(), tmdb, self.cache, lambda: self.source,
            lambda: self.language[0], lambda source, current_year: scan(files),
            genre_repository=GenreRepository(file_cache),
        )

        with mock.patch.object(file_cache, "get", wraps=file_cache.get) as actual_get:
            movies, shows = service.open_library()
            reads = Counter(call.args for call in actual_get.call_args_list)
            self.assertEqual({
                ("movie", "en-US"): 1,
                ("tv", "en-US"): 1,
            }, dict(reads))

            self.assertEqual(["Movie {0:03d}".format(index) for index in range(250)], [card.title for card in movies.cards])
            self.assertEqual(["Show {0:03d}".format(index) for index in range(250)], [card.title for card in shows.cards])
            self.assertTrue(all(type(card) is Card for card in movies.cards + shows.cards))
            self.assertTrue(all(type(card.genres) is tuple for card in movies.cards + shows.cards))
            self.assertTrue(all(type(card.rating) is float for card in movies.cards + shows.cards))
            self.assertTrue(all(isinstance(card.media_id, str) and isinstance(card.action, str) for card in movies.cards + shows.cards))
            self.assertEqual([("Action",)] * 250, [card.genres for card in movies.cards])
            self.assertEqual([("Drama",)] * 250, [card.genres for card in shows.cards])
            self.assertEqual([], tmdb.calls)

            file_cache.store("movie", "en-US", {"28": "Updated action"})
            actual_get.reset_mock()
            updated_movies, unused_shows = service.open_library()
            reads = Counter(call.args for call in actual_get.call_args_list)
            self.assertEqual({
                ("movie", "en-US"): 1,
                ("tv", "en-US"): 1,
            }, dict(reads))
            self.assertEqual([("Updated action",)] * 250, [card.genres for card in updated_movies.cards])

    def test_genre_cards_keep_literal_fallback_and_language_values(self):
        cases = {
            "en-US": (("Action",), ("Drama",)),
            "cs-CZ": (("Akční",), ("České drama",)),
            "missing": ((), ()),
            "corrupt": ((), ()),
            "none": ((), ()),
        }
        for case, (movie_genres, show_genres) in cases.items():
            with self.subTest(case=case):
                language = case if case in ("en-US", "cs-CZ") else "en-US"
                genre_path = os.path.join(self.tempdir.name, "genres-" + case + ".json")
                repository = None
                if case != "none":
                    file_cache = GenreFileCache(genre_path)
                    repository = GenreRepository(file_cache)
                    if language in ("en-US", "cs-CZ") and case == language:
                        file_cache.store("movie", language, {"28": movie_genres[0]})
                        file_cache.store("tv", language, {"18": show_genres[0]})
                    elif case == "corrupt":
                        with open(genre_path, "wb") as output:
                            output.write(b"{broken")
                service = LocalLibraryService(
                    Runtime(), self.matched_tmdb(),
                    AtomicJsonCache(os.path.join(self.tempdir.name, "local-" + case + ".json")),
                    lambda: self.source, lambda: language,
                    lambda source, current_year: scan(self.mixed_files()),
                    genre_repository=repository,
                )
                movies, shows = service.open_library()
                self.assertEqual((
                    Card(
                        media="movie",
                        media_id="ec9fea456777ae46164075b7e142706befd13662266050d2133c53c835c27615:Oppenheimer.2023.mkv",
                        title="Oppenheimer", original_title="Oppenheimer", year=2023,
                        genres=movie_genres, rating=8.5, plot="Oppenheimer plot",
                        art={
                            "poster": "https://image.tmdb.org/t/p/w500/movie.jpg",
                            "thumb": "https://image.tmdb.org/t/p/w500/movie.jpg",
                            "fanart": "https://image.tmdb.org/t/p/w780/movie-bg.jpg",
                        },
                        action="ec9fea456777ae46164075b7e142706befd13662266050d2133c53c835c27615:Oppenheimer.2023.mkv",
                    ),
                    Card(
                        media="movie",
                        media_id="ec9fea456777ae46164075b7e142706befd13662266050d2133c53c835c27615:Unknown.2020.mkv",
                        title="Unknown", original_title="Unknown", year=2020,
                        genres=(), rating=0.0, plot="Unrecognized", art={},
                        action="ec9fea456777ae46164075b7e142706befd13662266050d2133c53c835c27615:Unknown.2020.mkv",
                    ),
                ), movies.cards)
                self.assertEqual((Card(
                    media="tvshow", media_id="cc91b2a692b3f4e72e13c2311247b0bf7750b8c1e900b09a54a5d7080aa8c147",
                    title="Show", original_title="Show", year=2024,
                    genres=show_genres, rating=8.0, plot="Show plot",
                    art={
                        "poster": "https://image.tmdb.org/t/p/w500/show.jpg",
                        "thumb": "https://image.tmdb.org/t/p/w500/show.jpg",
                        "fanart": "https://image.tmdb.org/t/p/w780/show-bg.jpg",
                    }, action="cc91b2a692b3f4e72e13c2311247b0bf7750b8c1e900b09a54a5d7080aa8c147",
                ),), shows.cards)

    def test_empty_library_does_not_read_genre_file(self):
        file_cache = GenreFileCache(os.path.join(self.tempdir.name, "empty-genres.json"))
        service = LocalLibraryService(
            Runtime(""), FakeTMDB(), self.cache, lambda: self.source,
            lambda: self.language[0], lambda source, current_year: scan([]),
            genre_repository=GenreRepository(file_cache),
        )
        with mock.patch.object(file_cache, "get", wraps=file_cache.get) as actual_get:
            movies, = service.open_library()
        self.assertEqual((), movies.cards)
        self.assertEqual([], actual_get.call_args_list)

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

    def test_complete_scan_removes_deleted_parent_and_its_playback(self):
        initial = [local("Removed/Movie.mkv"), local("Root Old.mkv")]
        service = self.service(initial, self.matched_tmdb())
        movie_id = service.open_library()[0].cards[0].action

        removed = scan([local("Root New.mkv")], complete=(""), incomplete=False)
        service = self.service([], self.matched_tmdb(), result=removed)
        service.open_library()
        document = self.cache.load()
        state = document["sources"][self.source.source_id]
        self.assertNotIn("Removed/Movie.mkv", state["files"])
        self.assertFalse(service.playback(movie_id).succeeded)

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

    def test_non_latin_shows_remain_distinct_and_match_exactly(self):
        tmdb = FakeTMDB({
            "/3/search/tv": lambda params: {
                "怪獣": {"results": [show(71, "怪獣")]},
                "오징어 게임": {"results": [show(72, "오징어 게임")]},
            }.get(params["query"], {"results": []}),
        })
        files = [
            local("Kaiju/怪獣.S01E01.mkv", ParsedMedia("episode", "怪獣", 0, 1, 1)),
            local("Squid/오징어 게임.S01E01.mkv", ParsedMedia("episode", "오징어 게임", 0, 1, 1)),
        ]
        service = self.service(files, tmdb)
        unused_movies, shows = service.open_library()
        self.assertEqual(2, len(shows.cards))
        self.assertEqual({"怪獣", "오징어 게임"}, {card.title for card in shows.cards})
        self.assertEqual(2, len({card.media_id for card in shows.cards}))
        self.assertEqual({"怪獣", "오징어 게임"}, {params["query"] for path, params in tmdb.calls})

    def test_aliases_resolving_to_one_tmdb_id_keep_every_episode(self):
        original = show(10, "Yellowjackets")
        alias = show(10, "Yellow Jackets")
        alias["original_name"] = "Yellowjackets"
        tmdb = FakeTMDB({
            "/3/search/tv": lambda params: {
                "results": [original if params["query"] == "Yellowjackets" else alias],
            },
            "/3/tv/10/season/1": {"episodes": []},
        })
        files = [
            local("A/Yellowjackets.S01E01.mkv", ParsedMedia("episode", "Yellowjackets", 0, 1, 1)),
            local("B/Yellow Jackets.S01E02.mkv", ParsedMedia("episode", "Yellow Jackets", 0, 1, 2)),
        ]
        service = self.service(files, tmdb)
        unused_movies, shows = service.open_library()
        self.assertEqual(1, len(shows.cards))
        episodes = service.open_episodes(shows.cards[0].media_id, 1)
        self.assertEqual(2, len(episodes.cards))
        self.assertEqual({1, 2}, {card.episode for card in episodes.cards})

    def test_incomplete_scan_without_cards_is_retryable_error_not_empty(self):
        result = scan([], complete=("",), incomplete=True)
        service = self.service([], self.matched_tmdb(), result=result)
        movies, = service.open_library()
        self.assertEqual("error", movies.status)
        self.assertEqual("Some folders could not be read", movies.error)

    def test_failed_cache_save_does_not_publish_uncommitted_playback(self):
        cache = AtomicJsonCache(os.path.join(self.tempdir.name, "unwritable.json"))
        cache.save = lambda mapping: False
        service = self.service(self.mixed_files(), self.matched_tmdb(), cache=cache)
        movies = service.open_library()[0]
        self.assertEqual("error", movies.status)
        self.assertEqual("Local library unavailable", movies.error)
        self.assertIsNone(service._catalog)
        self.assertFalse(service.playback(self.source.file_id("Oppenheimer.2023.mkv")).succeeded)

    def test_independent_owner_cannot_replace_newer_or_unrelated_source_state(self):
        foreign = LocalSource("smb://foreign/share")
        self.cache.save({"version": 1, "sources": {foreign.source_id: {
            "files": {"Keep.mkv": {"media": "movie"}}, "matches": {}, "details": {},
        }}})
        first_cache = AtomicJsonCache(self.cache.path)
        second_cache = AtomicJsonCache(self.cache.path)
        first = self.service([local("Old.2020.mkv")], api_key="", cache=first_cache)
        second = self.service([local("New.2024.mkv")], api_key="", cache=second_cache)
        loaded = threading.Event()
        release = threading.Event()
        original_load = first_cache.load
        gated = [True]

        def gated_load():
            value = original_load()
            if gated.pop() if gated else False:
                loaded.set()
                self.assertTrue(release.wait(5))
            return value

        first_cache.load = gated_load
        second_saving = threading.Event()
        second_saved = threading.Event()
        original_save = second_cache.save

        def observed_save(document):
            second_saving.set()
            result = original_save(document)
            second_saved.set()
            return result

        second_cache.save = observed_save
        errors = []

        def open_service(service):
            try:
                service.open_library()
            except Exception as error:
                errors.append(error)

        old_worker = threading.Thread(target=open_service, args=(first,))
        new_worker = threading.Thread(target=open_service, args=(second,))
        old_worker.start()
        self.assertTrue(loaded.wait(2))
        new_worker.start()
        if second_saving.wait(0.2):
            self.assertTrue(second_saved.wait(2))
        release.set()
        old_worker.join(5)
        new_worker.join(5)
        self.assertFalse(old_worker.is_alive())
        self.assertFalse(new_worker.is_alive())
        self.assertEqual([], errors)
        document = second_cache.load()
        self.assertEqual({"New.2024.mkv"}, set(document["sources"][self.source.source_id]["files"]))
        self.assertEqual({"Keep.mkv"}, set(document["sources"][foreign.source_id]["files"]))

    def test_child_process_owners_cannot_restore_stale_or_drop_unrelated_state(self):
        script = r'''
import os
import sys
import time
from datetime import date
from yawsp_app.json_cache import AtomicJsonCache
from yawsp_app.local_library import LocalLibraryService
from yawsp_app.local_media import ParsedMedia
from yawsp_app.local_scanner import LocalFile, LocalSource, ScanResult
class Runtime:
    def get_setting(self, key):
        return ""
    def localized(self, string_id):
        return str(string_id)
    def today(self):
        return date(2027, 1, 2)
source = LocalSource(sys.argv[2])
item = LocalFile(sys.argv[3], ParsedMedia("movie", os.path.splitext(sys.argv[3])[0]))
cache = AtomicJsonCache(sys.argv[1])
original_load = cache.load
first = [True]
def gated_load():
    value = original_load()
    if sys.argv[4] != "-" and first.pop() if first else False:
        with open(sys.argv[4], "w") as output:
            output.write("ready")
        deadline = time.monotonic() + 20
        while not os.path.exists(sys.argv[5]) and time.monotonic() < deadline:
            time.sleep(0.01)
        if not os.path.exists(sys.argv[5]):
            raise RuntimeError("parent release missing")
    return value
cache.load = gated_load
service = LocalLibraryService(
    Runtime(), None, cache, lambda: source, lambda: "en-US",
    lambda source, current_year: ScanResult((item,), ("",), False),
)
rails = service.open_library()
if rails[0].status != "content":
    raise RuntimeError("library did not commit")
'''
        foreign = LocalSource("smb://foreign/share")
        self.cache.save({"version": 1, "sources": {foreign.source_id: {
            "files": {"Keep.mkv": {"media": "movie"}}, "matches": {}, "details": {},
        }}})
        ready = os.path.join(self.tempdir.name, "library-ready")
        release = os.path.join(self.tempdir.name, "library-release")
        children = [
            subprocess.Popen(
                [sys.executable, "-c", script, self.cache.path, self.source.root, "Old.2020.mkv", ready, release],
                cwd=os.getcwd(), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
            ),
            None,
        ]
        try:
            deadline = time.monotonic() + 10
            while not os.path.exists(ready) and children[0].poll() is None and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertTrue(os.path.exists(ready), children[0].stderr.read().decode("utf-8", "replace") if children[0].poll() is not None else "")
            children[1] = subprocess.Popen(
                [sys.executable, "-c", script, self.cache.path, self.source.root, "New.2024.mkv", "-", "-"],
                cwd=os.getcwd(), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
            )
            try:
                children[1].wait(0.2)
            except subprocess.TimeoutExpired:
                pass
            with open(release, "w") as output:
                output.write("go")
            for child in children:
                result = child.wait(15)
                error = child.stderr.read().decode("utf-8", "replace") if result else ""
                self.assertEqual(0, result, error)
            document = self.cache.load()
            self.assertEqual({"New.2024.mkv"}, set(document["sources"][self.source.source_id]["files"]))
            self.assertEqual({"Keep.mkv"}, set(document["sources"][foreign.source_id]["files"]))
        finally:
            if not os.path.exists(release):
                with open(release, "w") as output:
                    output.write("go")
            for child in children:
                if child is not None:
                    if child.poll() is None:
                        child.kill()
                    child.wait()
                    child.stderr.close()

    def test_operation_lock_wait_honors_cancellation_without_leaking_ownership(self):
        first_entered = threading.Event()
        release_first = threading.Event()
        second_started = threading.Event()
        cancel = threading.Event()
        scans = []

        def scanner(source, current_year, cancellation=None):
            scans.append(cancellation)
            first_entered.set()
            if not release_first.wait(2):
                raise AssertionError("first library owner was not released")
            return scan([])

        service = LocalLibraryService(
            Runtime(""), FakeTMDB(), self.cache, lambda: self.source,
            lambda: self.language[0], scanner,
        )
        first_errors = []
        second_errors = []
        first = threading.Thread(target=self._capture_open, args=(service, None, first_errors))

        def waiting_open():
            second_started.set()
            self._capture_open(service, cancel, second_errors)

        second = threading.Thread(target=waiting_open)
        first.start()
        try:
            self.assertTrue(first_entered.wait(2))
            second.start()
            self.assertTrue(second_started.wait(2))
            cancel.set()
            second.join(2)
            self.assertFalse(second.is_alive(), "cancelled worker remained blocked on operation lock")
        finally:
            release_first.set()
            first.join(2)
            second.join(2)
        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        self.assertEqual([], first_errors)
        self.assertEqual(1, len(second_errors))
        self.assertIsInstance(second_errors[0], LocalScanAborted)
        self.assertEqual([None], scans)
        self.assertTrue(service._operation_lock.acquire(blocking=False))
        service._operation_lock.release()
        from yawsp_app.tmdb_service_store import _new_lock

        lease = _new_lock(self.cache.path + ".lock")
        self.assertTrue(lease.acquire(blocking=False))
        lease.release()

    def test_process_storage_lock_wait_honors_cancellation_without_os_lease(self):
        from yawsp_app.tmdb_service_store import _process_lock

        process_lock = _process_lock(self.cache.path + ".lock")
        first_acquired = threading.Event()
        release_first = threading.Event()
        second_started = threading.Event()
        cancel = threading.Event()

        def hold_process_lock():
            with process_lock:
                first_acquired.set()
                if not release_first.wait(2):
                    raise AssertionError("first process-lock owner was not released")

        service = self.service([], api_key="")
        errors = []
        first = threading.Thread(target=hold_process_lock)

        def waiting_open():
            second_started.set()
            self._capture_open(service, cancel, errors)

        second = threading.Thread(target=waiting_open)
        first.start()
        try:
            self.assertTrue(first_acquired.wait(2))
            second.start()
            self.assertTrue(second_started.wait(2))
            cancel.set()
            second.join(2)
            self.assertFalse(second.is_alive(), "cancelled worker remained blocked on process lock")
        finally:
            release_first.set()
            first.join(2)
            second.join(2)
        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        self.assertEqual(1, len(errors))
        self.assertIsInstance(errors[0], LocalScanAborted)
        self.assertTrue(process_lock.acquire(blocking=False))
        process_lock.release()
        self.assertFalse(os.path.exists(self.cache.path + ".lock"))

    def test_storage_lock_wait_honors_cancellation(self):
        from yawsp_app.tmdb_service_store import _new_lock

        lease = _new_lock(self.cache.path + ".lock")
        self.assertTrue(lease.acquire(blocking=False))
        cancel = threading.Event()
        service = self.service([], api_key="")
        errors = []
        worker = threading.Thread(target=lambda: self._capture_open(service, cancel, errors))
        worker.start()
        time.sleep(0.05)
        cancel.set()
        worker.join(5)
        lease.release()
        self.assertFalse(worker.is_alive())
        self.assertEqual(1, len(errors))
        self.assertIsInstance(errors[0], LocalScanAborted)

    @staticmethod
    def _capture_open(service, cancel, errors):
        try:
            service.open_library(cancel)
        except Exception as error:
            errors.append(error)

    def test_unavailable_storage_lock_fails_without_scanning(self):
        calls = []
        service = LocalLibraryService(
            Runtime(""), FakeTMDB(), self.cache, lambda: self.source,
            lambda: self.language[0], lambda *args: calls.append(args),
        )
        with mock.patch("yawsp_app.tmdb_service_store._new_lock", side_effect=OSError("unavailable")):
            movies = service.open_library()[0]
        self.assertEqual("error", movies.status)
        self.assertEqual("Local library unavailable", movies.error)
        self.assertEqual([], calls)
        self.assertIsNone(service._catalog)

    def test_unlock_failure_still_releases_process_lock_for_independent_owner(self):
        from yawsp_app.tmdb_service_store import _new_lock, _process_lock

        original_factory = _new_lock

        def failing_unlock(path):
            lock = original_factory(path)
            release = lock.release

            def release_then_fail():
                release()
                raise OSError("synthetic unlock failure")

            lock.release = release_then_fail
            return lock

        service = self.service([], api_key="")
        with mock.patch("yawsp_app.tmdb_service_store._new_lock", side_effect=failing_unlock):
            with self.assertRaisesRegex(OSError, "synthetic unlock failure"):
                service.open_library()
        process_lock = _process_lock(self.cache.path + ".lock")
        acquired = []

        def acquire_independently():
            owned = process_lock.acquire(blocking=False)
            acquired.append(owned)
            if owned:
                process_lock.release()

        worker = threading.Thread(target=acquire_independently)
        worker.start()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual([True], acquired)

    def test_cancelled_rescan_cannot_extend_memory_playback_authorization(self):
        cache = AtomicJsonCache(os.path.join(self.tempdir.name, "cancelled-rescan.json"))
        files = [local("Committed.2020.mkv", ParsedMedia("movie", "Committed", 2020))]
        cancel = threading.Event()
        calls = []

        def search(params):
            calls.append(params["query"])
            if len(calls) > 1:
                cancel.set()
            return {"results": []}

        def scanner(source, current_year, cancellation=None):
            return scan(files)

        service = LocalLibraryService(
            Runtime(), FakeTMDB({"/3/search/movie": search}), cache,
            lambda: self.source, lambda: self.language[0], scanner,
            genre_repository=Genres(),
        )
        movies, = service.open_library()
        self.assertTrue(service.playback(movies.cards[0].action).succeeded)
        files[:] = [local("Partial.2024.mkv", ParsedMedia("movie", "Partial", 2024))]
        with self.assertRaises(LocalScanAborted):
            service.open_library(cancel)
        partial = service.playback(self.source.file_id("Partial.2024.mkv"))
        committed = service.playback(movies.cards[0].action)
        self.assertFalse(partial.succeeded)
        self.assertTrue(committed.succeeded)

    def test_older_scan_cannot_replace_newer_catalog(self):
        first_entered = threading.Event()
        release_first = threading.Event()
        calls = []
        results = {}

        def scanner(source, current_year):
            calls.append(source.root)
            if len(calls) == 1:
                first_entered.set()
                self.assertTrue(release_first.wait(2))
                return scan([local("Old/Show.S01E01.mkv", ParsedMedia("episode", "Old", 0, 1, 1))])
            return scan([local("New/Show.S01E01.mkv", ParsedMedia("episode", "New", 0, 1, 1))])

        service = LocalLibraryService(
            Runtime(""), FakeTMDB(), self.cache, lambda: self.source,
            lambda: self.language[0], scanner, genre_repository=Genres(),
        )

        def read(name):
            results[name] = service.open_library()

        first = threading.Thread(target=read, args=("old",))
        second = threading.Thread(target=read, args=("new",))
        first.start()
        self.assertTrue(first_entered.wait(2))
        second.start()
        second.join(0.2)
        release_first.set()
        first.join(2)
        second.join(2)
        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        episodes = service.open_episodes(results["new"][1].cards[0].media_id, 1)
        self.assertEqual(1, len(episodes.cards))

    def test_cancelled_detail_read_does_not_start(self):
        service = self.service(self.mixed_files(), self.matched_tmdb())
        unused_movies, shows = service.open_library()
        show_id = shows.cards[0].media_id
        cancel = threading.Event()
        cancel.set()
        with self.assertRaises(LocalScanAborted):
            service.open_seasons(show_id, cancel)
        with self.assertRaises(LocalScanAborted):
            service.open_episodes(show_id, 1, cancel)

    def test_cancelled_rescan_cannot_be_persisted_by_a_later_detail_read(self):
        files = [local(
            "Old/Old Show.S01E01.mkv", ParsedMedia("episode", "Old Show", 0, 1, 1)
        )]
        cancel = threading.Event()
        searches = []
        detail = show()
        detail["seasons"] = [{"season_number": 1}]

        def search(params):
            searches.append(params["query"])
            if len(searches) > 1:
                cancel.set()
            return {"results": [show(name=params["query"])]}

        tmdb = FakeTMDB({"/3/search/tv": search, "/3/tv/10": detail})
        service = LocalLibraryService(
            Runtime(), tmdb, self.cache, lambda: self.source,
            lambda: self.language[0],
            lambda source, current_year, cancellation=None: scan(files),
            genre_repository=Genres(),
        )
        unused_movies, shows = service.open_library()
        old_show_id = shows.cards[0].media_id
        old_file_id = self.source.file_id(files[0].relative_path)
        files[:] = [local(
            "New/New Show.S01E01.mkv", ParsedMedia("episode", "New Show", 0, 1, 1)
        )]
        new_file_id = self.source.file_id(files[0].relative_path)

        with self.assertRaises(LocalScanAborted):
            service.open_library(cancel)
        self.assertEqual(set(service._source_state["files"]), {"Old/Old Show.S01E01.mkv"})
        service.open_seasons(old_show_id)

        self.assertIn("en-US|/3/tv/10", service._source_state["details"])
        state = self.cache.load()["sources"][self.source.source_id]
        self.assertEqual(set(state["files"]), {"Old/Old Show.S01E01.mkv"})
        self.assertTrue(service.playback(old_file_id).succeeded)
        self.assertFalse(service.playback(new_file_id).succeeded)

    def test_cancellation_during_save_cannot_split_committed_catalog_and_disk(self):
        files = [local("Old.2020.mkv", ParsedMedia("movie", "Old", 2020))]
        cancel = threading.Event()
        cache = AtomicJsonCache(os.path.join(self.tempdir.name, "commit-cache.json"))
        save = cache.save
        saves = []

        def save_and_cancel(value):
            result = save(value)
            saves.append(result)
            if len(saves) == 2:
                cancel.set()
            return result

        cache.save = save_and_cancel
        service = LocalLibraryService(
            Runtime(""), FakeTMDB(), cache, lambda: self.source,
            lambda: self.language[0],
            lambda source, current_year, cancellation=None: scan(files),
            genre_repository=Genres(),
        )
        old_movies, = service.open_library()
        old_id = old_movies.cards[0].action
        files[:] = [local("New.2024.mkv", ParsedMedia("movie", "New", 2024))]

        new_movies, = service.open_library(cancel)

        new_id = new_movies.cards[0].action
        state = cache.load()["sources"][self.source.source_id]
        self.assertEqual(set(state["files"]), {"New.2024.mkv"})
        self.assertEqual(service._catalog.movies[0][0].relative_path, "New.2024.mkv")
        self.assertTrue(service.playback(new_id).succeeded)
        self.assertFalse(service.playback(old_id).succeeded)

    def test_cancelled_scan_is_forwarded_and_does_not_commit(self):
        cancel = threading.Event()

        def scanner(source, current_year, cancellation):
            self.assertIs(cancel, cancellation)
            cancel.set()
            return scan([local("Old.2020.mkv")])

        service = LocalLibraryService(
            Runtime(""), FakeTMDB(), self.cache, lambda: self.source,
            lambda: self.language[0], scanner, genre_repository=Genres(),
        )
        with self.assertRaises(LocalScanAborted):
            service.open_library(cancel)
        self.assertIsNone(service._catalog)
        self.assertEqual({}, dict(self.cache.load().get("sources", {})))


if __name__ == "__main__":
    unittest.main()
