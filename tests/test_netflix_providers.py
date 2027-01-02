from datetime import date
from types import SimpleNamespace
import unittest
from unittest import mock

from yawsp_app import tmdb_service_protocol as protocol
from yawsp_app.netflix_providers import NetflixProviders
from yawsp_app.tmdb import TMDBError
from yawsp_app.watchlist_snapshot import Snapshot, SnapshotScope


BASE = "plugin://plugin.video.yawspreloaded/"


def result(media_id, title=None, media="movie", rating=7.0, release="2024-01-02"):
    value = {
        "id": media_id, "overview": "Plot", "vote_average": rating,
        "poster_path": "/poster.jpg", "backdrop_path": "/backdrop.jpg",
        "genre_ids": [18],
    }
    if media == "movie":
        value.update(title=title or "Film {0}".format(media_id), original_title="Origin {0}".format(media_id), release_date=release)
    else:
        value.update(name=title or "Show {0}".format(media_id), original_name="Origin {0}".format(media_id), first_air_date=release)
    return value


def snapshot(results, scope, revision=1, generation=0):
    return Snapshot(scope=scope, results=list(results), created_at=90.0, revision=revision, generation=generation)


class Runtime:
    base_url = BASE
    profile = "unused"

    def __init__(self):
        self.settings = {
            "tmdb_api_key": "key", "tmdb_access_token": "session",
            "tmdb_account_id": "42", "tmdb_sort": "0",
            "tmdb_hide_unreleased": "false",
        }
        self.language = "en-US"

    def get_setting(self, key):
        return self.settings.get(key, "")

    def localized(self, string_id):
        return {
            30400: "API missing", 30408: "Unknown", 30419: "Connect",
            30421: "Movies", 30422: "Shows", 30439: "Local cache",
            30410: "Season {0}", 30409: "Season {0} ({1} episodes)",
            30402: "Loading error", 30441: "Discover",
            30442: "Popular", 30443: "Top rated",
            30464: "Popular movies", 30480: "Top-rated movies", 30481: "Popular shows", 30482: "Top-rated shows",
            30456: "zobrazit vše ›",
            30476: "Try again", 30477: "TMDB communication failed", 30478: "Added to queue", 30479: "Removed from queue",
            30485: "My movies", 30486: "My TV shows",
        }[string_id]

    def addon_info(self, key):
        return "YAWsP" if key == "name" else "C:\\addon"

    def clock(self):
        return 100.0

    def today(self):
        return date(2024, 1, 3)


class SnapshotStore:
    def __init__(self):
        self.values = {}
        self.generations = {}
        self.refresh_due = {}

    def key(self, scope):
        return scope.account_id, scope.media, scope.language

    def refresh_state(self, scope, now):
        generation = self.generations.get(self.key(scope), 0)
        return SimpleNamespace(snapshot=self.values.get(self.key(scope)), generation=generation, refresh_due=self.refresh_due.get(self.key(scope), False))

    def load(self, scope):
        if isinstance(scope, dict):
            scope = SnapshotScope(**scope)
        return self.values.get(self.key(scope))


class Genres:
    def __init__(self):
        self.calls = []

    def get_cached(self, media, language):
        self.calls.append((media, language))
        return {18: "Drama"}


class Background:
    def __init__(self, store):
        self.store = store
        self.operations = []
        self.watchlist_ops = []
        self.watchlist_submissions = []
        self.metadata_submissions = []
        self.catalog_errors = {}
        self.watchlist_error = None
        self.after_watchlist = None
        self.watchlist_results = {"movies": [result(1)], "tv": [result(2, media="tv")]}
        self.revision = 2
        self.next_shows = {2: {"season": 2, "episode": 4, "air_date": "2024-04-01"}}

    def run_operation(self, request):
        self.operations.append(request)
        operation = request["operation"]
        params = request["params"]
        if operation == "discovery.catalog":
            source = params["source"]
            error = self.catalog_errors.get(source)
            if error is not None:
                self.catalog_errors.pop(source)
                raise error
            value = result(10, "Origin", "tv" if "shows" in source else "movie")
            value.update(
                original_title="Origin", original_name="Origin",
                genres=["Drama"], year=2024,
                media="tv" if "shows" in source else "movie",
                media_id=value.pop("id"),
            )
            return {"rows": [value]}
        if operation == "details.seasons":
            return {
                "title": "Serialization", "original_title": "Original Series",
                "seasons": [
                    {"season_number": 2, "episode_count": 3, "poster_path": "/s2.jpg"},
                    {"season_number": 1, "episode_count": 5, "poster_path": "/s1.jpg"},
                ],
            }
        if operation == "details.episodes":
            return {"episodes": [{
                "episode_number": 7, "name": "Pilot", "air_date": "2024-03-02",
                "overview": "Episode plot", "vote_average": 8.5,
                "runtime": 24, "still_path": "/still.jpg",
            }]}
        if operation == "watchlist.watched":
            watched_id = int(params["media_id"])
            scope = SnapshotScope(**params["scope"])
            key = self.store.key(scope)
            existing = self.store.values[key]
            results = [value for value in existing.results if value["id"] != watched_id]
            generation = existing.generation + 1
            self.store.generations[key] = generation
            updated = snapshot(results, scope, existing.revision + 1, generation)
            self.store.values[key] = updated
            return {"scope": dict(scope.__dict__), "revision": updated.revision}
        raise AssertionError("unexpected typed operation " + operation)

    def run_watchlist(self, request):
        self.watchlist_ops.append(request)
        if self.watchlist_error is not None:
            raise self.watchlist_error
        params = request["params"]
        if self.after_watchlist is not None:
            self.after_watchlist()
        raw_scope = dict(params["scope"])
        raw_scope["account_id"] = raw_scope.get("account_id") or "42"
        scope = SnapshotScope(**raw_scope)
        key = self.store.key(scope)
        previous = self.store.values.get(key)
        results = list(self.watchlist_results[scope.media])
        revision = self.revision if previous is None else previous.revision + 1
        generation = self.store.generations.get(key, 0)
        value = snapshot(results, scope, revision, generation)
        self.store.values[key] = value
        return {"scope": dict(scope.__dict__), "revision": revision}

    def submit_watchlist(self, scope, **kwargs):
        self.watchlist_submissions.append((scope, kwargs))

    def submit_metadata(self, media, missing_trailers, missing_shows, **kwargs):
        self.metadata_submissions.append((media, list(missing_trailers), list(missing_shows), kwargs))


class ProvidersFixture(unittest.TestCase):
    def build(self, local_library=None):
        self.runtime = Runtime()
        self.store = SnapshotStore()
        self.background = Background(self.store)
        self.genres = Genres()
        self.metadata_reads = []

        def metadata_reader(media, ids):
            self.metadata_reads.append((media, list(ids)))
            visible = list(ids)[:50]
            return ({}, visible, self.background.next_shows if media == "tv" else {}, visible if media == "tv" else [])

        self.provider = NetflixProviders(
            self.runtime, self.background, self.genres,
            snapshot_store=self.store, language=lambda: self.runtime.language,
            metadata_reader=metadata_reader,
            local_library=local_library,
        )
        return self.provider


class NetflixProviderTests(ProvidersFixture):
    def setUp(self):
        self.build()

    def test_local_service_delegates_preserve_arguments_and_results(self):
        local = mock.Mock()
        provider = self.build(local_library=local)
        self.assertIs(local.open_library.return_value, provider.open_local_library())
        self.assertIs(local.open_seasons.return_value, provider.open_local_seasons("show-id"))
        self.assertIs(local.open_episodes.return_value, provider.open_local_episodes("show-id", 2))
        self.assertIs(local.playback.return_value, provider.local_playback("file-id"))
        local.open_seasons.assert_called_once_with("show-id")
        local.open_episodes.assert_called_once_with("show-id", 2)
        local.playback.assert_called_once_with("file-id")

    def test_local_trailer_action_uses_public_tmdb_identity(self):
        local = mock.Mock()
        provider = self.build(local_library=local)
        movie = SimpleNamespace(media_id="local-file", action="local-file")
        show = SimpleNamespace(media_id="local-show", action="local-show")
        local.trailer_identity.side_effect = lambda identity: (
            ("movie", 3) if identity == "local-file" else ("tv", 10)
        )
        self.assertEqual(
            BASE + "?action=tmdb_trailer&media=movie&id=3",
            provider.local_trailer_action(movie),
        )
        self.assertEqual(
            BASE + "?action=tmdb_trailer&media=tv&id=10",
            provider.local_trailer_action(show),
        )
        local.trailer_identity.side_effect = None
        local.trailer_identity.return_value = None
        self.assertIsNone(provider.local_trailer_action(movie))

    def test_local_reads_forward_worker_cancellation(self):
        local = mock.Mock()
        provider = self.build(local_library=local)
        cancel = object()
        provider.open_local_library(cancel)
        provider.open_local_seasons("show-id", cancel)
        provider.open_local_episodes("show-id", 2, cancel)
        local.open_library.assert_called_once_with(cancel)
        local.open_seasons.assert_called_once_with("show-id", cancel)
        local.open_episodes.assert_called_once_with("show-id", 2, cancel)

    def test_discovery_titles_share_one_canonical_source_mapping(self):
        from yawsp_app.netflix_data import CATALOG_LABEL_IDS

        for source, label_id in CATALOG_LABEL_IDS.items():
            with self.subTest(source=source):
                self.assertEqual(self.provider._discovery_label(source), self.runtime.localized(label_id))

    def test_all_four_discovery_sources_are_one_typed_page_and_cached_per_session(self):
        for source in ("popular_movies", "popular_shows", "top_rated_movies", "top_rated_shows"):
            with self.subTest(source=source):
                first = self.provider.load_discovery(source)
                second = self.provider.load_discovery(source)
                self.assertEqual(first.status, "content")
                self.assertEqual(len(first.cards), 1)
                self.assertTrue(first.cards[0].action.endswith("sort=largest"))
                self.assertEqual(first.cards, second.cards)
        self.assertEqual(len(self.background.operations), 4)
        self.assertEqual(
            {request["params"]["source"] for request in self.background.operations},
            {"popular_movies", "popular_shows", "top_rated_movies", "top_rated_shows"},
        )
        self.assertTrue(all(request["operation"] == "discovery.catalog" for request in self.background.operations))

    def test_discovery_errors_are_independent_and_not_cached_as_success(self):
        self.background.catalog_errors["popular_movies"] = TMDBError("offline")
        failed = self.provider.load_discovery("popular_movies")
        self.assertEqual(failed.status, "error")
        self.assertEqual(failed.cards, ())
        recovered = self.provider.load_discovery("popular_movies")
        self.assertEqual(recovered.status, "content")
        self.assertEqual(len(self.background.operations), 2)
        self.assertEqual(self.provider.load_discovery("popular_shows").status, "content")

    def test_watchlist_preview_uses_local_snapshot_and_four_rows_without_full_refresh(self):
        scope = SnapshotScope("42", "movies", "en-US")
        values = [result(index) for index in range(1, 52)]
        self.store.values[(scope.account_id, scope.media, scope.language)] = snapshot(values, scope)

        rail = self.provider.read_watchlist_preview("movies")

        self.assertEqual(rail.status, "cache")
        self.assertEqual(rail.key, "watchlist_movies")
        self.assertEqual(rail.title, "My movies")
        self.assertEqual(len(rail.cards), 24)
        self.assertEqual([card.title for card in rail.cards[:3]], ["Film 1", "Film 2", "Film 3"])
        self.assertEqual(rail.cards[22].title, "Film 23")
        self.assertEqual(rail.cards[-1].media, "show_all")
        self.assertEqual(rail.cards[-1].media_id, "movies")
        self.assertEqual(rail.cards[-1].title, "zobrazit vše ›")
        self.assertTrue(all(card.media != "show_all" for card in rail.cards[:-1]))
        self.assertEqual(self.metadata_reads, [("movie", list(range(1, 24)))])

        shows_scope = SnapshotScope("42", "tv", "en-US")
        self.store.values[self.store.key(shows_scope)] = snapshot([result(1, media="tv")], shows_scope)
        shows = self.provider.read_watchlist_preview("shows")
        self.assertEqual(shows.key, "watchlist_shows")
        self.assertEqual(shows.title, "My TV shows")
        self.assertEqual([card.title for card in shows.cards], ["Show 1", "zobrazit vše ›"])
        self.assertEqual(shows.cards[-1].media_id, "shows")
        self.assertEqual(self.background.watchlist_ops, [])
        self.assertEqual(
            [scope.media for scope, unused_kwargs in self.background.watchlist_submissions],
            ["movies", "tv"],
        )
        self.assertEqual(self.genres.calls, [("movie", "en-US"), ("tv", "en-US")])
        self.assertEqual(self.metadata_reads[-1], ("tv", [1]))

    def test_bounded_pair_helpers_keep_legacy_store_and_manual_refresh_sequential(self):
        self.assertIsNone(self.provider.read_watchlist_previews())
        self.assertIsNone(self.provider.open_watchlists())

        self.store.refresh_states = mock.Mock(
            side_effect=AssertionError("manual refresh used an early document")
        )
        self.assertIsNone(self.provider.open_watchlists(manual_refresh=True))
        self.store.refresh_states.assert_not_called()
        self.assertEqual(self.background.watchlist_ops, [])

    def test_missing_account_does_not_eagerly_resolve_or_read_the_second_scope(self):
        self.runtime.settings["tmdb_account_id"] = ""

        self.assertIsNone(self.provider.open_watchlists())

        self.assertEqual(self.background.watchlist_ops, [])
        self.assertEqual(self.background.operations, [])
        self.assertEqual(self.metadata_reads, [])

    def test_missing_configuration_never_resolves_personal_account_or_network(self):
        self.runtime.settings["tmdb_access_token"] = ""
        rail = self.provider.read_watchlist_preview("movies")
        self.assertEqual(rail.status, "configuration")
        self.assertEqual(rail.cards, ())
        self.assertEqual(self.background.watchlist_ops, [])
        self.assertEqual(self.background.operations, [])
        self.runtime.settings["tmdb_api_key"] = ""
        self.assertEqual(self.provider.load_discovery("popular_movies").status, "configuration")
        self.assertEqual(self.background.operations, [])

    def test_home_preview_keeps_newest_first_order_while_full_view_uses_global_sort(self):
        scope = SnapshotScope("42", "movies", "en-US")
        # This input is already in upstream created_at.desc order. Its increasing
        # ratings intentionally discriminate that order from the user's rating sort.
        values = [result(index, rating=index) for index in range(1, 52)]
        self.store.values[self.store.key(scope)] = snapshot(values, scope)
        self.runtime.settings["tmdb_sort"] = "2"

        preview = self.provider.read_watchlist_preview("movies")
        full = self.provider.open_watchlist("movies")

        self.assertEqual(len(preview.cards), 24)
        self.assertEqual(preview.cards[0].title, "Film 1")
        self.assertEqual(preview.cards[-2].title, "Film 23")
        self.assertEqual(preview.cards[-1].media, "show_all")
        self.assertEqual(len(full.cards), 51)
        self.assertEqual(full.cards[0].title, "Film 51")
        self.assertEqual(full.cards[-1].title, "Film 1")
        self.assertNotIn("show_all", {card.media for card in full.cards})

    def test_paired_watchlist_previews_cap_each_section_at_four_rows(self):
        movies_scope = SnapshotScope("42", "movies", "en-US")
        shows_scope = SnapshotScope("42", "tv", "en-US")
        self.store.values[self.store.key(movies_scope)] = snapshot(
            [result(index) for index in range(1, 52)], movies_scope,
        )
        self.store.values[self.store.key(shows_scope)] = snapshot(
            [result(index, media="tv") for index in range(1, 52)], shows_scope,
        )
        self.store.refresh_states = lambda scopes, clock: tuple(
            self.store.refresh_state(scope, clock()) for scope in scopes
        )

        rails = tuple(self.provider.read_watchlist_previews())

        self.assertEqual([rail.key for rail in rails], ["watchlist_movies", "watchlist_shows"])
        self.assertEqual([len(rail.cards) for rail in rails], [24, 24])
        self.assertEqual([rail.cards[0].title for rail in rails], ["Film 1", "Show 1"])
        self.assertEqual([rail.cards[-2].title for rail in rails], ["Film 23", "Show 23"])
        self.assertEqual([rail.cards[-1].media for rail in rails], ["show_all", "show_all"])
        self.assertEqual([rail.cards[-1].media_id for rail in rails], ["movies", "shows"])
        self.assertEqual([rail.cards[-1].title for rail in rails], ["zobrazit vše ›", "zobrazit vše ›"])
        self.assertTrue(all(card.media != "show_all" for rail in rails for card in rail.cards[:-1]))
        self.assertEqual(
            self.metadata_reads,
            [("movie", list(range(1, 24))), ("tv", list(range(1, 24)))],
        )

        full = tuple(self.provider.open_watchlists())
        self.assertTrue(all(len(rail.cards) == 51 for rail in full))
        self.assertTrue(all(card.media != "show_all" for rail in full for card in rail.cards))

    def test_watchlist_preview_fills_four_rows_only_with_valid_media_and_matching_metadata(self):
        scope = SnapshotScope("42", "movies", "en-US")
        invalid = [result(0, "Invalid") for unused in range(3)]
        values = invalid + [result(index) for index in range(1, 27)]
        self.store.values[self.store.key(scope)] = snapshot(values, scope)

        preview = self.provider.read_watchlist_preview("movies")

        self.assertEqual(len(preview.cards), 24)
        self.assertEqual([card.media_id for card in preview.cards[:-1]], list(range(1, 24)))
        self.assertEqual(preview.cards[-1].media, "show_all")
        self.assertEqual(self.metadata_reads, [("movie", list(range(1, 24)))])
        full = self.provider.open_watchlist("movies")
        self.assertEqual(len(full.cards), 26)
        self.assertNotIn("show_all", {card.media for card in full.cards})

    def test_paired_watchlist_previews_do_not_let_invalid_prefixes_hide_valid_media(self):
        movies_scope = SnapshotScope("42", "movies", "en-US")
        shows_scope = SnapshotScope("42", "tv", "en-US")
        self.store.values[self.store.key(movies_scope)] = snapshot(
            [result(0, "Invalid") for unused in range(3)]
            + [result(index) for index in range(1, 27)],
            movies_scope,
        )
        self.store.values[self.store.key(shows_scope)] = snapshot(
            [result(None, "Invalid", media="tv") for unused in range(23)]
            + [result(1, media="tv")],
            shows_scope,
        )
        self.store.refresh_states = lambda scopes, clock: tuple(
            self.store.refresh_state(scope, clock()) for scope in scopes
        )

        rails = tuple(self.provider.read_watchlist_previews())

        self.assertEqual([len(rail.cards) for rail in rails], [24, 2])
        self.assertEqual([card.media_id for card in rails[0].cards[:-1]], list(range(1, 24)))
        self.assertEqual([card.title for card in rails[1].cards], ["Show 1", "zobrazit vše ›"])
        self.assertEqual([rail.cards[-1].media for rail in rails], ["show_all", "show_all"])
        self.assertEqual(
            self.metadata_reads,
            [("movie", list(range(1, 24))), ("tv", [1])],
        )

    def test_empty_watchlist_preview_does_not_create_a_show_all_action(self):
        scope = SnapshotScope("42", "movies", "en-US")
        self.store.values[self.store.key(scope)] = snapshot([], scope)

        rail = self.provider.read_watchlist_preview("movies")

        self.assertEqual(rail.cards, ())
        self.assertEqual(self.metadata_reads, [("movie", [])])

    def test_details_and_watched_require_personal_configuration_before_service(self):
        self.runtime.settings["tmdb_access_token"] = ""
        for name, operation in (
            ("seasons", lambda: self.provider.open_seasons(88)),
            ("episodes", lambda: self.provider.open_episodes(88, 1, "Show")),
            ("watched", lambda: self.provider.mark_watched(1, "movies")),
        ):
            with self.subTest(operation=name):
                with self.assertRaises(TMDBError):
                    operation()
        self.assertEqual(self.background.operations, [])

    def test_cold_open_keeps_all_cards_but_limits_metadata_to_the_initial_viewport(self):
        for media, category in (("movie", "movies"), ("tv", "shows")):
            with self.subTest(media=media):
                self.setUp()
                source = "movies" if category == "movies" else "tv"
                self.background.watchlist_results[source] = [
                    result(index, media=media) for index in range(1, 61)
                ]
                self.runtime.settings["tmdb_sort"] = "1"

                rail = self.provider.open_watchlist(category)

                self.assertEqual(rail.status, "content")
                self.assertEqual(len(rail.cards), 60)
                self.assertEqual([rail.cards[0].media_id, rail.cards[-1].media_id], [1, 60])
                self.assertEqual(len(self.background.watchlist_ops), 1)
                self.assertEqual(self.metadata_reads, [(media, list(range(1, 25)))])
                trailers, shows, _ = self.background.metadata_submissions[0][1:]
                self.assertEqual(trailers, list(range(1, 25)))
                self.assertEqual(shows, list(range(1, 25)) if media == "tv" else [])
                self.assertEqual(self.background.watchlist_submissions, [])

    def test_sort_hide_unreleased_and_episode_metadata_follow_current_settings(self):
        scope = SnapshotScope("42", "movies", "en-US")
        values = [
            result(1, "Zulu", rating=5.0), result(2, "Alpha", rating=9.0),
            result(3, "Future", release="2099-01-01"),
        ]
        self.store.values[self.store.key(scope)] = snapshot(values, scope)
        self.runtime.settings["tmdb_hide_unreleased"] = "true"
        self.runtime.settings["tmdb_sort"] = "2"
        rail = self.provider.read_watchlist_preview("movies")
        self.assertEqual([card.title for card in rail.cards], ["Zulu", "Alpha", "zobrazit vše ›"])

        tv_scope = SnapshotScope("42", "tv", "en-US")
        self.store.values[self.store.key(tv_scope)] = snapshot([result(2, media="tv")], tv_scope)
        metadata = self.provider.last_metadata
        self.provider.read_watchlist_preview("shows")
        self.assertIn(2, self.provider.last_metadata["shows"])

    def test_manual_success_has_no_duplicate_warm_refresh_and_failed_manual_keeps_complete_cache(self):
        scope = SnapshotScope("42", "movies", "en-US")
        self.store.values[self.store.key(scope)] = snapshot([result(1, "Old")], scope)
        self.background.watchlist_results["movies"] = [result(2, "New")]

        manual = self.provider.open_watchlist("movies", manual_refresh=True)
        self.assertEqual([card.title for card in manual.cards], ["New"])
        self.assertEqual(self.background.watchlist_submissions, [])
        self.assertEqual(len(self.background.watchlist_ops), 1)

        self.background.watchlist_error = TMDBError("second page failed")
        fallback = self.provider.open_watchlist("movies", manual_refresh=True)
        self.assertEqual(fallback.status, "cache")
        self.assertEqual([card.title for card in fallback.cards], ["New"])
        self.assertEqual(fallback.error, "Loading error")
        self.assertEqual(len(self.background.watchlist_ops), 2)

    def test_identity_language_change_rejects_completed_operation(self):
        self.background.after_watchlist = lambda: setattr(self.runtime, "language", "cs-CZ")
        with self.assertRaises(TMDBError):
            self.provider.open_watchlist("movies")

        self.store.values.clear()  # force the token-change case through the service too
        self.runtime.language = "en-US"
        self.background.after_watchlist = lambda: self.runtime.settings.update(tmdb_access_token="different")
        with self.assertRaises(TMDBError):
            self.provider.open_watchlist("movies")

    def test_watched_mutation_removes_snapshot_item_and_refreshes_from_authoritative_revision(self):
        scope = SnapshotScope("42", "movies", "en-US")
        self.store.values[self.store.key(scope)] = snapshot([result(1), result(2)], scope)
        rail = self.provider.mark_watched(1, "movies")
        self.assertEqual([card.media_id for card in rail.cards], [2])
        self.assertEqual(self.background.operations[-1]["operation"], "watchlist.watched")
        self.assertEqual(self.store.values[self.store.key(scope)].generation, 1)

    def test_watched_accepts_authoritative_newer_continuation_revision(self):
        scope = SnapshotScope("42", "movies", "en-US")
        self.store.values[self.store.key(scope)] = snapshot([result(1), result(2)], scope)
        original = self.background.run_operation

        def advanced(request):
            value = original(request)
            current = self.store.values[self.store.key(scope)]
            self.store.values[self.store.key(scope)] = snapshot(current.results, scope, current.revision + 1, current.generation)
            return value

        self.background.run_operation = advanced
        rail = self.provider.mark_watched(1, "movies")
        self.assertEqual([card.media_id for card in rail.cards], [2])

    def test_explicit_discovery_retry_uses_new_service_generation_without_new_path(self):
        self.background.catalog_errors["popular_movies"] = TMDBError("offline")
        failed = self.provider.load_discovery("popular_movies")
        self.assertEqual(failed.status, "error")
        recovered = self.provider.load_discovery("popular_movies", retry_generation=1)
        self.assertEqual(recovered.status, "content")
        requests = self.background.operations
        self.assertEqual(requests[0]["params"].get("retry_generation", 0), 0)
        self.assertEqual(requests[1]["params"]["retry_generation"], 1)
        self.assertEqual(requests[0]["params"]["source"], requests[1]["params"]["source"])

    def test_seasons_are_sorted_and_episode_action_is_canonical(self):
        seasons = self.provider.open_seasons(88)
        self.assertEqual([season.season for season in seasons], [1, 2])
        self.assertEqual(seasons[0].episode, 5)
        self.assertIn("show_id=88", seasons[0].action)
        self.assertIn("season=1", seasons[0].action)
        self.assertIn("series_title=Original+Series", seasons[0].action)

        episodes = self.provider.open_episodes(88, 2, "Original Series")
        self.assertEqual(len(episodes), 1)
        self.assertEqual(episodes[0].title, "Pilot")
        self.assertEqual(episodes[0].season, 2)
        self.assertEqual(episodes[0].episode, 7)
        self.assertEqual(episodes[0].duration, 1440)
        self.assertTrue(episodes[0].action.endswith("what=Original+Series+S02E07"))

    def test_webshare_playback_resolves_one_stream_item_without_a_second_plugin_hop(self):
        from yawsp_app.runtime import PlaybackResult

        class Item:
            def __init__(self, label, path=""):
                self.label = label
                self.path = path
                self.properties = {}

            def setProperty(self, key, value):
                self.properties[key] = value

        class Client:
            def __init__(self):
                self.links = []

            def revalidate(self):
                return "synthetic-token"

            def get_link(self, ident, token):
                self.links.append((ident, token))
                return "https://cdn.invalid/video.mkv"

        client = Client()
        self.provider.webshare = SimpleNamespace(client=client)
        self.runtime.session = SimpleNamespace(headers={"User-Agent": "test-agent"})
        self.runtime.list_item = lambda label="", path="": Item(label, path)
        self.assertTrue(callable(getattr(self.provider, "webshare_playback", None)))

        result = self.provider.webshare_playback("file-1", "Video.mkv")

        self.assertIsInstance(result, PlaybackResult)
        self.assertTrue(result.succeeded)
        self.assertEqual(client.links, [("file-1", "synthetic-token")])
        self.assertEqual(result.list_item.label, "Video.mkv")
        self.assertEqual(
            result.list_item.path,
            "https://cdn.invalid/video.mkv|User-Agent=test-agent&Cookie=wst%3Dsynthetic-token",
        )
        self.assertEqual(result.list_item.properties["mimetype"], "application/octet-stream")


class RecordingProducerSession:
    instances = []
    next_responses = []

    def __init__(self):
        self.headers = {}
        self.calls = []
        self.response = SimpleNamespace(headers={}, status_code=200)
        self.responses = list(type(self).next_responses)
        type(self).next_responses = []
        self.close_calls = 0
        type(self).instances.append(self)

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.responses.pop(0) if self.responses else self.response

    def close(self):
        self.close_calls += 1


class FakeBuffer:
    def __init__(self, response_factory, error=None):
        self.response_factory = response_factory
        self.error = error
        self.cancel = None
        self.start_calls = 0
        self.release_calls = 0

    def start(self):
        self.start_calls += 1
        return self

    def wait_ready(self, cancel=None, progress=None):
        self.cancel = cancel
        self.progress = progress
        self.response_factory()
        if self.error is not None:
            raise self.error
        return "C:\\owned\\playback.mp4"

    def release(self):
        self.release_calls += 1


class FakeBufferCache:
    def __init__(self, error=None):
        self.error = error
        self.calls = []
        self.buffers = []

    def create(self, media_type, response_factory, bitrate_bps=None):
        self.calls.append(media_type)
        buffer = FakeBuffer(response_factory, self.error)
        buffer.bitrate_bps = bitrate_bps
        self.buffers.append(buffer)
        return buffer


class FakeFreeClient:
    def __init__(self, is_vip=False, bitrate="400000"):
        self.is_vip = is_vip
        self.bitrate = bitrate
        self.link = "https://cdn.invalid/private.mp4?token=private-token"
        self.calls = []

    def revalidate(self):
        self.calls.append("revalidate")
        return "synthetic-token"

    def get_info(self, ident, token):
        self.calls.append(("info", ident, token))
        from xml.etree.ElementTree import fromstring

        bitrate = "" if self.bitrate is None else "<bitrate>{0}</bitrate>".format(self.bitrate)
        return fromstring(
            "<file><name>Trusted Video.mp4</name><size>1744845</size>{0}</file>".format(bitrate)
        )

    def get_link(self, ident, token, dtype="video_stream"):
        self.calls.append(("link", ident, token, dtype))
        return self.link


class FreeWebsharePlaybackTests(ProvidersFixture):
    def test_free_buffer_cache_is_a_keyword_only_tail_dependency(self):
        self.build()
        with self.assertRaises(TypeError):
            NetflixProviders(
                self.runtime, self.background, self.genres,
                None, self.store, lambda: self.runtime.language,
                self.provider.metadata_reader, None, None, FakeBufferCache(),
            )

    def prepare(self, is_vip=False, cache=None, include_cache=True):
        from unittest import mock

        self.build()
        self.client = FakeFreeClient(is_vip)
        self.provider.webshare = SimpleNamespace(client=self.client)
        self.runtime.session = SimpleNamespace(headers={
            "User-Agent": "test-agent",
            "Range": "bytes=0-99",
            "Cookie": "parent-cookie",
        })
        RecordingProducerSession.instances = []
        RecordingProducerSession.next_responses = []
        self.session_patch = mock.patch(
            "requests.Session", RecordingProducerSession,
        )
        self.session_patch.start()
        self.addCleanup(self.session_patch.stop)
        kwargs = {"free_buffer_cache": cache} if include_cache else {}
        self.provider = NetflixProviders(
            self.runtime, self.background, self.genres,
            snapshot_store=self.store, language=lambda: self.runtime.language,
            metadata_reader=self.provider.metadata_reader,
            webshare=self.provider.webshare,
            **kwargs
        )

    def test_free_playback_uses_validated_info_local_path_and_private_lease(self):
        cache = FakeBufferCache()
        self.prepare(cache=cache)
        cancel = object()
        progress = object()

        status, playback = self.provider.resolve_webshare_action(
            "play", "file-1", "Untrusted input", cancel=cancel, progress=progress,
        )

        self.assertEqual(status, "success")
        self.assertEqual(playback.name, "Trusted Video.mp4")
        self.assertEqual(playback.path, "C:\\owned\\playback.mp4")
        self.assertEqual(cache.calls, ["mp4"])
        self.assertEqual(len(cache.buffers), 1)
        buffer = cache.buffers[0]
        self.assertEqual(buffer.start_calls, 1)
        self.assertIs(buffer.cancel, cancel)
        self.assertIs(buffer.progress, progress)
        self.assertEqual(buffer.bitrate_bps, 400000)
        self.assertEqual(self.client.calls, [
            "revalidate",
            ("info", "file-1", "synthetic-token"),
            ("link", "file-1", "synthetic-token", "file_download"),
        ])
        self.assertEqual(len(RecordingProducerSession.instances), 1)
        producer = RecordingProducerSession.instances[0]
        self.assertIsNot(producer, self.runtime.session)
        self.assertEqual(producer.headers, {"User-Agent": "test-agent"})
        self.assertEqual(len(producer.calls), 1)
        url, request = producer.calls[0]
        self.assertEqual(url, "https://cdn.invalid/private.mp4?token=private-token")
        self.assertEqual(request["headers"], {"wst": "synthetic-token"})
        self.assertNotIn("Range", request["headers"])
        self.assertNotIn("Range", producer.headers)
        self.assertEqual(request["stream"], True)
        self.assertEqual(request["timeout"], (10, 60))
        self.assertIs(producer.response.session, producer)
        playback.lease.close()
        playback.lease.close()
        self.assertEqual(buffer.release_calls, 1)
        self.assertNotIn("private-token", repr(playback))
        self.assertNotIn("released", repr(playback).lower())

    def test_free_playback_rejects_error_query_keys_before_buffer_or_session(self):
        for link in (
            "https://cdn.invalid/video?error=denied",
            "https://cdn.invalid/video?token=abc&error=denied",
            "https://cdn.invalid/video?token=abc&error",
            "https://cdn.invalid/video?token=abc&%65rror=denied",
            "https://[invalid/video?token=abc",
        ):
            with self.subTest(link=link):
                cache = FakeBufferCache()
                self.prepare(cache=cache)
                self.client.link = link

                status, playback = self.provider.resolve_webshare_action(
                    "play", "file-1", "Video.mp4"
                )

                self.assertEqual(status, "link_failure")
                self.assertIsNone(playback)
                self.assertEqual(cache.calls, [])
                self.assertEqual(RecordingProducerSession.instances, [])

    def test_direct_playback_rejects_error_query_keys_before_player_handoff(self):
        for link in (
            "https://cdn.invalid/video?error=denied",
            "https://cdn.invalid/video?token=abc&error=denied",
            "https://cdn.invalid/video?token=abc&error",
            "https://cdn.invalid/video?token=abc&%65rror=denied",
            "https://[invalid/video?token=abc",
        ):
            with self.subTest(link=link):
                cache = FakeBufferCache()
                self.prepare(is_vip=True, cache=cache)
                self.client.link = link

                status, playback = self.provider.resolve_webshare_action(
                    "play", "file-1", "Video.mp4"
                )

                self.assertEqual(status, "link_failure")
                self.assertIsNone(playback)
                self.assertEqual(cache.calls, [])
                self.assertEqual(RecordingProducerSession.instances, [])

    def test_free_response_forwards_wst_only_across_same_origin_https_redirects(self):
        from tests.support.http_stubs import FakeResponse

        self.prepare(cache=FakeBufferCache())
        redirect = FakeResponse(
            status_code=302,
            headers={"Location": "https://cdn.invalid:443/video.mp4"},
            url="https://cdn.invalid/start",
        )
        final = FakeResponse(url="https://cdn.invalid:443/video.mp4")
        RecordingProducerSession.next_responses = [redirect, final]

        response = self.provider._free_playback_response(
            "https://cdn.invalid/start", "synthetic-token"
        )

        self.assertIs(response, final)
        producer = RecordingProducerSession.instances[0]
        self.assertEqual(
            [url for url, _ in producer.calls],
            ["https://cdn.invalid/start", "https://cdn.invalid:443/video.mp4"],
        )
        self.assertTrue(
            all(call["headers"] == {"wst": "synthetic-token"} for _, call in producer.calls)
        )
        self.assertTrue(all(call["allow_redirects"] is False for _, call in producer.calls))
        self.assertTrue(redirect.closed)
        self.assertFalse(final.closed)

    def test_free_response_rejects_cross_origin_redirect_without_leaking_target(self):
        from tests.support.http_stubs import FakeResponse
        from yawsp_app.webshare import WebshareError

        for location in (
            "http://cdn.invalid/video.mp4",
            "https://other.invalid/video.mp4?credential=target-secret",
            "https://cdn.invalid:444/video.mp4",
        ):
            with self.subTest(location=location):
                self.prepare(cache=FakeBufferCache())
                redirect = FakeResponse(
                    status_code=302,
                    headers={"Location": location},
                    url="https://cdn.invalid/start",
                )
                RecordingProducerSession.next_responses = [redirect]

                with self.assertRaises(WebshareError) as caught:
                    self.provider._free_playback_response(
                        "https://cdn.invalid/start", "synthetic-token"
                    )

                self.assertNotIn("target-secret", str(caught.exception))
                producer = RecordingProducerSession.instances[0]
                self.assertEqual(len(producer.calls), 1)
                self.assertTrue(redirect.closed)
                self.assertEqual(producer.close_calls, 1)

    def test_malformed_redirect_host_closes_response_and_producer_session(self):
        from tests.support.http_stubs import FakeResponse

        self.prepare(cache=FakeBufferCache())
        redirect = FakeResponse(
            status_code=302,
            headers={"Location": "https://[invalid"},
            url="https://cdn.invalid/start",
        )
        RecordingProducerSession.next_responses = [redirect]

        with self.assertRaises(ValueError):
            self.provider._free_playback_response(
                "https://cdn.invalid/start", "synthetic-token"
            )

        producer = RecordingProducerSession.instances[0]
        self.assertTrue(redirect.closed)
        self.assertEqual(producer.close_calls, 1)

    def test_free_response_redirects_are_bounded_and_closed(self):
        import requests
        from tests.support.http_stubs import FakeResponse
        from yawsp_app.webshare import WebshareError

        self.prepare(cache=FakeBufferCache())
        responses = [
            FakeResponse(
                status_code=302,
                headers={"Location": "/redirect-{0}".format(index)},
                url="https://cdn.invalid/redirect-{0}".format(index),
            )
            for index in range(requests.models.DEFAULT_REDIRECT_LIMIT + 1)
        ]
        RecordingProducerSession.next_responses = responses

        with self.assertRaisesRegex(WebshareError, "redirect limit"):
            self.provider._free_playback_response(
                "https://cdn.invalid/start", "synthetic-token"
            )

        producer = RecordingProducerSession.instances[0]
        self.assertEqual(len(producer.calls), requests.models.DEFAULT_REDIRECT_LIMIT + 1)
        self.assertTrue(all(response.closed for response in responses))
        self.assertEqual(producer.close_calls, 1)

    def test_missing_or_invalid_bitrate_selects_complete_download_fallback(self):
        for bitrate in (None, "", "invalid", "0", "-1", "NaN", "inf", "-inf"):
            with self.subTest(bitrate=bitrate):
                cache = FakeBufferCache()
                self.prepare(cache=cache)
                self.client.bitrate = bitrate

                status, playback = self.provider.resolve_webshare_action(
                    "play", "file-1", "Video.mp4",
                )

                self.assertEqual(status, "success")
                self.assertIsNotNone(playback)
                self.assertIsNone(cache.buffers[0].bitrate_bps)

    def test_vip_and_absent_cache_keep_direct_path_headers_byte_identical(self):
        for is_vip, include_cache in ((True, True), (False, False)):
            with self.subTest(is_vip=is_vip, include_cache=include_cache):
                cache = FakeBufferCache()
                self.prepare(is_vip=is_vip, cache=cache, include_cache=include_cache)
                self.runtime.session.headers = {"User-Agent": "test-agent"}

                status, playback = self.provider.resolve_webshare_action(
                    "play", "file-1", "Video.mp4",
                )

                self.assertEqual(status, "success")
                self.assertEqual(playback.name, "Video.mp4")
                self.assertEqual(
                    playback.path,
                    "https://cdn.invalid/private.mp4?token=private-token|User-Agent=test-agent&Cookie=wst%3Dsynthetic-token",
                )
                self.assertIsNone(playback.lease)
                self.assertEqual(cache.calls, [])
                self.assertEqual(RecordingProducerSession.instances, [])
                self.assertEqual(self.client.calls, [
                    "revalidate",
                    ("link", "file-1", "synthetic-token", "video_stream"),
                ])

    def test_real_client_fresh_free_token_selects_buffered_file_download(self):
        from tests.support.http_stubs import FakeResponse, FakeSession
        from tests.test_webshare import MemorySettings
        from yawsp_app.webshare import WebshareClient

        cache = FakeBufferCache()
        self.prepare(cache=cache)
        api_session = FakeSession()
        responses = {
            "salt": "<response><status>OK</status><salt>salt1234</salt></response>",
            "login": "<response><status>OK</status><token>new-free-token</token></response>",
            "user_data": "<response><status>OK</status><vip>0</vip></response>",
            "file_info": "<response><status>OK</status><name>Trusted Video.mp4</name></response>",
            "file_link": "<response><status>OK</status><link>https://cdn.invalid/private.mp4?token=private-token</link></response>",
        }

        def request(method, url, **kwargs):
            api_session.calls.append({"method": method, "url": url, "kwargs": kwargs})
            endpoint = url.rsplit("/", 2)[-2]
            return FakeResponse(content=responses[endpoint])

        api_session.request = request
        client = WebshareClient(api_session, MemorySettings(token=""))
        self.provider.webshare = SimpleNamespace(client=client)

        status, playback = self.provider.resolve_webshare_action(
            "play", "file-1", "Untrusted input",
        )

        self.assertEqual(status, "success")
        self.assertIs(client.is_vip, False)
        self.assertEqual(playback.name, "Trusted Video.mp4")
        self.assertEqual(playback.path, "C:\\owned\\playback.mp4")
        self.assertIsNotNone(playback.lease)
        self.assertEqual(cache.calls, ["mp4"])
        self.assertEqual(
            [call["url"].rsplit("/", 2)[-2] for call in api_session.calls],
            ["salt", "login", "user_data", "file_info", "file_link"],
        )
        self.assertEqual(
            api_session.calls[-1]["kwargs"]["data"]["download_type"], "file_download",
        )
        self.assertNotIn(
            "video_stream",
            [call["kwargs"]["data"].get("download_type") for call in api_session.calls],
        )
        playback.lease.close()

    def test_failed_and_cancelled_preparation_release_unclaimed_buffer(self):
        from yawsp_app.free_playback import (
            FreePlaybackCancelled, FreePlaybackError, FreePlaybackUnsupported,
        )

        outcomes = (
            (FreePlaybackUnsupported("whole file required"), "unsupported_free_playback"),
            (FreePlaybackError("invalid media"), "link_failure"),
            (FreePlaybackCancelled("cancelled"), "cancelled"),
        )
        for error, expected in outcomes:
            with self.subTest(expected=expected):
                cache = FakeBufferCache(error)
                self.prepare(cache=cache)

                status, playback = self.provider.resolve_webshare_action(
                    "play", "file-1", "Video.mp4",
                )

                self.assertEqual(status, expected)
                self.assertIsNone(playback)
                self.assertEqual(cache.buffers[0].release_calls, 1)


if __name__ == "__main__":
    unittest.main()
