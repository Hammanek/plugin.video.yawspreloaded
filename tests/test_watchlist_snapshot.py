import importlib
import inspect
import json
import math
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from yawsp_app.json_cache import AtomicJsonCache


MOVIE = {
    "id": 1,
    "title": "Film",
    "original_title": "Film",
    "release_date": "2026-01-02",
    "overview": "Plot",
    "poster_path": "/poster.jpg",
    "backdrop_path": "/backdrop.jpg",
    "genre_ids": [12, 18],
    "vote_average": 7.5,
}


class WatchlistSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.cache = AtomicJsonCache(
            os.path.join(self.temporary_directory.name, "watchlist.json")
        )
        try:
            self.module = importlib.import_module("yawsp_app.watchlist_snapshot")
        except ModuleNotFoundError:
            self.module = None

    def require_module(self):
        if self.module is None:
            self.fail("watchlist snapshot service is not implemented")
        return self.module

    def store(self, **kwargs):
        return self.require_module().WatchlistSnapshotStore(self.cache, **kwargs)

    def scope(self, account_id="account-1", media="movies", language="cs-CZ"):
        return self.require_module().SnapshotScope(account_id, media, language)

    def raw_disk(self):
        with open(self.cache.path, encoding="utf-8") as stream:
            return json.load(stream)

    def test_complete_round_trip_is_scoped_and_persists_no_auth_secrets(self):
        scope = self.scope()
        store = self.store()

        snapshot = store.save_complete(scope, [MOVIE], 1_700_000_000)

        self.assertEqual(snapshot.results, [MOVIE])
        self.assertEqual(snapshot.revision, 1)
        self.assertEqual(store.load(scope).results, [MOVIE])
        self.assertIsNone(store.load(self.scope(account_id="account-2")))
        self.assertIsNone(store.load(self.scope(language="en-US")))
        self.assertIsNone(store.load(self.scope(media="tv")))
        raw = json.dumps(self.raw_disk())
        self.assertIn("account-1", raw)
        self.assertIn("cs-CZ", raw)
        self.assertIn("movies", raw)
        self.assertNotIn("api-key", raw)
        self.assertNotIn("session-token", raw)
        self.assertNotIn("access_token", raw)

    def test_empty_complete_snapshot_is_valid_and_subject_to_the_same_throttle(self):
        scope = self.scope()
        store = self.store()

        snapshot = store.save_complete(scope, [], 100.0)

        self.assertEqual(snapshot.results, [])
        self.assertEqual(store.load(scope).results, [])
        self.assertFalse(store.refresh_due(scope, 399.999))
        self.assertTrue(store.refresh_due(scope, 400.0))

    def test_refresh_due_defaults_to_five_minutes_and_missing_is_due(self):
        scope = self.scope()
        store = self.store()
        store.save_complete(scope, [MOVIE], 1_000.0)

        self.assertFalse(store.refresh_due(scope, 1_299.999))
        self.assertTrue(store.refresh_due(scope, 1_300.0))
        self.assertTrue(store.refresh_due(self.scope(account_id="other"), 1_000.0))

    def test_refresh_state_uses_one_load_for_snapshot_generation_and_threshold(self):
        scope = self.scope()
        store = self.store()
        original = store.save_complete(scope, [MOVIE], 1_000.0)

        for now, refresh_due in ((1_299.999, False), (1_300.0, True)):
            with self.subTest(now=now, refresh_due=refresh_due):
                with patch.object(self.cache, "load", wraps=self.cache.load) as load:
                    state = store.refresh_state(scope, now)

                self.assertEqual(load.call_count, 1)
                self.assertIsInstance(state, self.module.SnapshotRefreshState)
                self.assertEqual(state.snapshot, original)
                self.assertEqual(state.generation, 0)
                self.assertEqual(state.refresh_due, refresh_due)
                state.snapshot.results[0]["title"] = "local mutation"
                self.assertEqual(store.load(scope).results, [MOVIE])

        with patch.object(self.cache, "load", wraps=self.cache.load) as load:
            missing = store.refresh_state(self.scope(account_id="other"), 1_000.0)
        self.assertEqual(load.call_count, 1)
        self.assertEqual(missing.snapshot, None)
        self.assertEqual(missing.generation, 0)
        self.assertTrue(missing.refresh_due)

    def test_invocation_refresh_states_share_one_document_and_detach_every_view(self):
        movie_scope = self.scope(media="movies", language="en-US")
        show_scope = self.scope(media="tv", language="en-US")
        store = self.store()
        movie = store.save_complete(
            movie_scope, [MOVIE], 90.0, increment_generation=True
        )
        show = store.save_complete(
            show_scope, [dict(MOVIE, id=2, title="Show")], -200.0
        )

        with patch.object(self.cache, "load", wraps=self.cache.load) as load:
            states = store.refresh_states((movie_scope, show_scope), 100.0)
            repeated = store.refresh_states((movie_scope, movie_scope), 100.0)

        self.assertEqual(load.call_count, 2)
        self.assertEqual(states[0].snapshot, movie)
        self.assertEqual(states[1].snapshot, show)
        self.assertEqual(states[0].generation, 1)
        self.assertEqual(states[1].generation, 0)
        self.assertFalse(states[0].refresh_due)
        self.assertTrue(states[1].refresh_due)
        states[0].snapshot.results[0]["title"] = "Changed movie"
        repeated[0].snapshot.results.append(dict(MOVIE, id=3))
        self.assertEqual(states[1].snapshot.results, show.results)
        self.assertEqual(repeated[1].snapshot.results, movie.results)
        self.assertEqual(store.load(movie_scope), movie)
        self.assertEqual(store.load(show_scope), show)

    def test_deadline_clock_follows_validation_when_first_scope_crosses_threshold(self):
        movie_scope = self.scope(media="movies", language="en-US")
        show_scope = self.scope(media="tv", language="en-US")
        store = self.store()
        movie = store.save_complete(movie_scope, [MOVIE], 0.0)
        show = store.save_complete(show_scope, [dict(MOVIE, id=2)], 0.0)
        current_time = [299.0]
        events = []
        original_load = self.cache.load
        original_snapshot = store._snapshot

        def checked_load():
            events.append("document")
            return original_load()

        def advancing_snapshot(scope, record):
            events.append("validate:" + scope.media)
            value = original_snapshot(scope, record)
            if scope.media == "movies":
                current_time[0] = 300.0
                events.append("advance:300")
            return value

        def clock():
            events.append("clock:{0:.0f}".format(current_time[0]))
            return current_time[0]

        with patch.object(self.cache, "load", side_effect=checked_load) as load, patch.object(
            store, "_snapshot", side_effect=advancing_snapshot
        ):
            states = store.refresh_states((movie_scope, show_scope), clock)

        self.assertEqual(load.call_count, 1)
        self.assertEqual(
            events,
            [
                "document",
                "validate:movies",
                "advance:300",
                "clock:300",
                "validate:tv",
                "clock:300",
            ],
        )
        self.assertEqual([state.refresh_due for state in states], [True, True])
        self.assertEqual(states[0].snapshot, movie)
        self.assertEqual(states[1].snapshot, show)
        states[0].snapshot.results[0]["title"] = "Detached mutation"
        self.assertEqual(store.load(movie_scope), movie)
        self.assertEqual(store.load(show_scope), show)

    def test_invocation_refresh_states_keep_independent_scope_validation(self):
        movie_scope = self.scope(media="movies", language="en-US")
        show_scope = self.scope(media="tv", language="en-US")
        other_language = self.scope(media="tv", language="cs-CZ")
        store = self.store()
        movie = store.save_complete(movie_scope, [MOVIE], 90.0)
        store.save_complete(other_language, [dict(MOVIE, id=2)], 90.0)

        states = store.refresh_states((movie_scope, show_scope, other_language), 100.0)

        self.assertEqual(states[0].snapshot, movie)
        self.assertIsNone(states[1].snapshot)
        self.assertTrue(states[1].refresh_due)
        self.assertEqual(states[2].generation, 0)
        self.assertEqual(states[2].snapshot.results[0]["id"], 2)

    def test_accepted_save_uses_one_transactional_load_and_preserves_peer_and_copies(self):
        scope = self.scope()
        peer_scope = self.scope(account_id="account-2")
        peer_results = [dict(MOVIE, id=2, title="Peer")]
        store = self.store()
        store.save_complete(scope, [MOVIE], 100.0)
        store.save_complete(peer_scope, peer_results, 100.0)
        results = [dict(MOVIE, id=3, title="Committed")]

        with patch.object(self.cache, "load", wraps=self.cache.load) as load, patch.object(
            self.cache, "save", wraps=self.cache.save
        ) as save:
            saved = store.save_complete(
                scope, results, 200.0, expected_generation=0
            )

        self.assertEqual(load.call_count, 1)
        self.assertEqual(save.call_count, 1)
        self.assertEqual(saved.revision, 2)
        self.assertEqual(saved.generation, 0)
        results[0]["title"] = "input changed"
        saved.results[0]["title"] = "return changed"
        self.assertEqual(store.load(scope).results[0]["title"], "Committed")
        self.assertEqual(store.load(peer_scope).results, peer_results)

    def test_rejected_generation_uses_one_load_and_never_writes(self):
        scope = self.scope()
        store = self.store()
        original = store.save_complete(
            scope, [MOVIE, dict(MOVIE, id=2)], 100.0, increment_generation=True
        )
        previous_bytes = Path(self.cache.path).read_bytes()

        with patch.object(self.cache, "load", wraps=self.cache.load) as load, patch.object(
            self.cache, "save", wraps=self.cache.save
        ) as save, patch.object(
            self.cache, "save_merged", wraps=self.cache.save_merged
        ) as save_merged:
            rejected = store.save_complete(
                scope,
                [dict(MOVIE, id=3)],
                200.0,
                expected_generation=0,
            )

        self.assertIsNone(rejected)
        self.assertEqual(load.call_count, 1)
        self.assertEqual(save.call_count, 0)
        self.assertEqual(save_merged.call_count, 0)
        self.assertEqual(Path(self.cache.path).read_bytes(), previous_bytes)
        self.assertEqual(store.load(scope), original)

    def test_revisions_are_monotonic_and_remove_does_not_reset_refresh_age(self):
        scope = self.scope()
        store = self.store()
        first = store.save_complete(scope, [MOVIE, dict(MOVIE, id=2)], 100.0)
        second = store.save_complete(
            scope, [MOVIE, dict(MOVIE, id=2)], 200.0
        )
        removed = store.remove(scope, 1)

        self.assertEqual((first.revision, second.revision, removed.revision), (1, 2, 3))
        self.assertEqual(removed.results, [dict(MOVIE, id=2)])
        self.assertEqual(removed.created_at, 200.0)
        self.assertTrue(store.refresh_due(scope, 500.0))
        self.assertIsNone(store.remove(scope, 999))

    def test_competing_scope_updates_invalidate_and_remove_preserve_each_other(self):
        first = self.scope(account_id="account-1")
        second = self.scope(account_id="account-2")
        store = self.store()
        store.save_complete(first, [MOVIE], 100.0)
        store.save_complete(second, [dict(MOVIE, id=2)], 100.0)

        store.remove(first, 1)
        self.assertEqual(store.load(second).results, [dict(MOVIE, id=2)])
        store.invalidate(first)

        self.assertIsNone(store.load(first))
        self.assertEqual(store.load(second).results, [dict(MOVIE, id=2)])
        persisted = self.raw_disk()
        self.assertEqual(len(persisted), 2)
        self.assertEqual(
            sorted(record["account_id"] for record in persisted.values()),
            ["account-1", "account-2"],
        )

    def test_malformed_incompatible_or_incomplete_records_are_never_loaded(self):
        scope = self.scope()
        store = self.store()
        store.save_complete(scope, [MOVIE], 100.0)
        key = next(iter(self.raw_disk()))
        mutations = (
            lambda record: record.update(complete=False),
            lambda record: record.update(schema=999),
            lambda record: record.update(created_at="now"),
            lambda record: record.update(revision=True),
            lambda record: record.update(results={}),
            lambda record: record.update(results=[dict(MOVIE, id="1")]),
            lambda record: record.update(results=[dict(MOVIE, vote_average="high")]),
            lambda record: record.update(results=[dict(MOVIE, genre_ids=[18, "12"])]),
            lambda record: record.update(results=[dict(MOVIE, release_date=2026)]),
            lambda record: record.update(results=[dict(MOVIE, vote_average=math.inf)]),
        )
        for mutate in mutations:
            with self.subTest(mutate=mutate):
                data = self.raw_disk()
                mutate(data[key])
                with open(self.cache.path, "w", encoding="utf-8") as stream:
                    json.dump(data, stream)
                self.assertIsNone(store.load(scope))

    def test_identity_invalidation_covers_media_and_language_without_touching_peers(self):
        store = self.store()
        scopes = [
            self.scope(media="movies", language="en-US"),
            self.scope(media="movies", language="cs-CZ"),
            self.scope(media="tv", language="en-US"),
        ]
        peer = self.scope(account_id="account-2")
        for scope in scopes + [peer]:
            store.save_complete(scope, [MOVIE], 100.0)
        self.assertTrue(
            hasattr(store, "invalidate_identity"),
            "scoped identity invalidation is not implemented",
        )

        store.invalidate_identity("account-1")

        self.assertTrue(all(store.load(scope) is None for scope in scopes))
        self.assertEqual(store.load(peer).results, [MOVIE])
        restored = store.save_complete(scopes[0], [dict(MOVIE, id=2)], 200.0)
        self.assertGreater(restored.revision, 1)

    def test_two_interleaved_removals_apply_to_the_latest_locked_results(self):
        store = self.store()
        scope = self.scope()
        store.save_complete(
            scope,
            [dict(MOVIE, id=1), dict(MOVIE, id=2), dict(MOVIE, id=3)],
            100.0,
        )
        original_save = store.save_complete
        interleaved = False

        def remove_second_during_first_save(scope_arg, results, created_at, **kwargs):
            nonlocal interleaved
            if not interleaved:
                interleaved = True
                store.remove(scope_arg, 2)
            return original_save(scope_arg, results, created_at, **kwargs)

        with patch.object(store, "save_complete", side_effect=remove_second_during_first_save):
            store.remove(scope, 1)

        self.assertTrue(interleaved)
        self.assertEqual(
            [value["id"] for value in store.load(scope).results], [3]
        )

    def test_conditional_refresh_cannot_overwrite_a_newer_local_generation(self):
        store = self.store()
        scope = self.scope()
        store.save_complete(scope, [dict(MOVIE, id=1), dict(MOVIE, id=2)], 100.0)
        self.assertIn(
            "expected_generation",
            inspect.signature(store.save_complete).parameters,
            "refresh commits have no conditional generation",
        )
        self.assertTrue(hasattr(store, "generation"))
        started_generation = store.generation(scope)

        store.remove(scope, 1)
        after_remove = store.load(scope)
        stale = store.save_complete(
            scope,
            [dict(MOVIE, id=1, title="Old refresh"), dict(MOVIE, id=2)],
            200.0,
            expected_generation=started_generation,
        )

        self.assertIsNone(stale)
        current = store.load(scope)
        self.assertEqual(current.results, after_remove.results)
        self.assertEqual(current.created_at, 100.0)
        fresh = store.save_complete(
            scope,
            [dict(MOVIE, id=2, title="Fresh follow-up")],
            300.0,
            expected_generation=store.generation(scope),
        )
        self.assertEqual(fresh.results[0]["title"], "Fresh follow-up")

    def test_persistence_failure_does_not_replace_the_previous_complete_snapshot(self):
        scope = self.scope()
        store = self.store()
        original = store.save_complete(scope, [MOVIE], 100.0)
        previous_bytes = Path(self.cache.path).read_bytes()

        with patch.object(self.cache, "save", return_value=False):
            with self.assertRaises(RuntimeError):
                store.save_complete(scope, [dict(MOVIE, id=2)], 200.0)

        self.assertEqual(Path(self.cache.path).read_bytes(), previous_bytes)
        self.assertEqual(store.load(scope).results, original.results)
        self.assertEqual(store.load(scope).revision, original.revision)

    def test_snapshot_inputs_cannot_contain_secret_scope_fields(self):
        with self.assertRaises(ValueError):
            self.scope(account_id="")
        with self.assertRaises(ValueError):
            self.scope(media="movie")
        with self.assertRaises(ValueError):
            self.scope(language="")


if __name__ == "__main__":
    unittest.main()
