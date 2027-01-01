from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType
import threading
import time
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

from tests.test_netflix_window import Addon, ListItem, Providers, WindowXML, media_card, legacy_grid_control, legacy_grid_slots
from tests.test_netflix_providers import Genres, Runtime, SnapshotStore
from tests.test_tmdb_service_client import Settings, ScriptedStore
from yawsp_app import tmdb_service_protocol as protocol
from yawsp_app.netflix_data import Rail
from yawsp_app.netflix_providers import NetflixProviders
from yawsp_app.netflix_window import create_window
from yawsp_app.nocturne_operation_coordinator import (
    CLOSE_DRAIN_BUDGET_MS,
    MAX_ACTIVE_WORKERS,
    MAX_PENDING_REGISTRATIONS,
    NOTIFICATION_CONTROL_ID,
    WORKER_LIFECYCLE_TIMEOUT,
    coalesce_rail_chunks,
    Intent,
    NocturneOperationCoordinator,
    Outcome,
    TMDBPendingReadLifecycle,
)
from yawsp_app.tmdb_service_client import PendingRead, TMDBServiceClient


ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class FrozenReadRecord:
    primary: object
    metadata: object
    history: object


def frozen_file_cards(count):
    return tuple(
        replace(
            media_card("file-{0}".format(index), "Frozen file {0}".format(index), media="file"),
            original_title="Original frozen file {0}".format(index),
            rating=index / 10.0,
            plot="Authenticated fixture plot {0}".format(index),
            art={
                "poster": "poster-{0}".format(index),
                "thumb": "thumb-{0}".format(index),
                "fanart": "fanart-{0}".format(index),
            },
            action="plugin://play/file-{0}".format(index),
            original_action="plugin://original/file-{0}".format(index),
        )
        for index in range(count)
    )


class RecordingLifecycle:
    def __init__(self):
        self.consumed = []
        self.acknowledged = []
        self.acknowledged_threads = []
        self.close_calls = 0
        self.ack_result = True
        self.consume_error = None
        self.closed = threading.Event()

    def consume_terminal(self, terminal_identity):
        self.consumed.append(terminal_identity)
        if self.consume_error is not None:
            raise self.consume_error
        return terminal_identity

    def acknowledge_terminal(self, terminal_identity):
        self.acknowledged.append(terminal_identity)
        self.acknowledged_threads.append(threading.current_thread())
        return self.ack_result

    def close(self):
        self.close_calls += 1
        self.closed.set()


class CoordinatorTests(unittest.TestCase):
    def setUp(self):
        self.lifecycle = RecordingLifecycle()
        self.wakeups = []
        self.wakeup = threading.Event()
        self.releases = []
        self.coordinators = []

    def tearDown(self):
        for release in self.releases:
            release.set()
        for coordinator in self.coordinators:
            coordinator.close()
        for coordinator in self.coordinators:
            for worker in coordinator.workers:
                self.assertFalse(worker.is_alive())

    def coordinator(self, operations, wakeup=None):
        if wakeup is None:
            def wakeup():
                self.wakeups.append(threading.current_thread())
                self.wakeup.set()
        value = NocturneOperationCoordinator(
            owner=object(), operations=operations,
            lifecycle=self.lifecycle, wakeup=wakeup,
        )
        self.coordinators.append(value)
        return value

    @staticmethod
    def intent(sequence=1, generation=1, kind="discovery", source="movies"):
        return Intent(sequence, generation, kind, source)

    def test_thousand_cards_are_fragmented_and_reassembled_without_loss(self):
        cards = frozen_file_cards(1000)
        intent = self.intent(kind="local_library", source="public-fixture")
        coordinator = self.coordinator({
            "local_library": lambda value, cancel: Outcome(
                value,
                (Rail("local_movies", "Filmy", cards), Rail("local_shows", "Seriály", cards[:2])),
                (),
            )
        })

        self.assertTrue(coordinator.start(intent))
        self.assertTrue(self.wakeup.wait(2))
        outcomes = coalesce_rail_chunks(coordinator.drain())

        self.assertEqual(len(outcomes), 1)
        rails = outcomes[0].payload_or_symbolic_failure
        self.assertEqual([len(rail.cards) for rail in rails], [1000, 2])
        self.assertEqual([card.media_id for card in rails[0].cards[:2]], ["file-0", "file-1"])
        self.assertEqual(rails[0].cards[-1].media_id, "file-999")
        self.assertNotEqual(rails, "unsupported")

    def test_direct_rail_and_empty_siblings_survive_fragmentation(self):
        cards = frozen_file_cards(1000)
        direct = self.coordinator({
            "local_episodes": lambda value, cancel: Outcome(
                value, Rail("episodes", "Episodes", cards), (),
            )
        })
        direct_intent = self.intent(kind="local_episodes", source=(10, 1))
        self.assertTrue(direct.start(direct_intent))
        self.assertTrue(self.wakeup.wait(2))
        direct_outcomes = coalesce_rail_chunks(direct.drain())
        self.assertEqual(len(direct_outcomes), 1)
        direct_rail = direct_outcomes[0].payload_or_symbolic_failure
        self.assertIsInstance(direct_rail, Rail)
        self.assertEqual(len(direct_rail.cards), 1000)
        self.assertEqual(direct_rail.cards[-1].media_id, "file-999")

        mixed = self.coordinator({
            "local_library": lambda value, cancel: Outcome(value, (
                Rail("unreadable", "No shows", (), status="error", error="Unreadable"),
                Rail("movies", "Movies", cards[:513]),
            ), ())
        })
        self.wakeup.clear()
        self.assertTrue(mixed.start(self.intent(kind="local_library", source="mixed")))
        self.assertTrue(self.wakeup.wait(2))
        mixed_outcomes = coalesce_rail_chunks(mixed.drain())
        self.assertEqual(len(mixed_outcomes), 1)
        rails = mixed_outcomes[0].payload_or_symbolic_failure
        self.assertEqual([rail.key for rail in rails], ["unreadable", "movies"])
        self.assertEqual((rails[0].status, rails[0].error), ("error", "Unreadable"))
        self.assertEqual([len(rail.cards) for rail in rails], [0, 513])

    def test_invalid_fragments_fail_whole_payload_and_still_clean_terminal(self):
        for failure in ("malformed", "first-card", "middle-card"):
            with self.subTest(failure=failure):
                self.lifecycle = RecordingLifecycle()
                self.wakeup.clear()
                cards = list(frozen_file_cards(1000))
                rail = Rail("movies", "Movies", tuple(cards))
                if failure == "malformed":
                    object.__setattr__(rail, "cards", None)
                else:
                    index = 0 if failure == "first-card" else 300
                    object.__setattr__(cards[index], "plot", object())
                    rail = Rail("movies", "Movies", tuple(cards))
                coordinator = self.coordinator({
                    "local_library": lambda value, cancel: Outcome(value, (rail,), ())
                })
                intent = self.intent(kind="local_library", source=failure)

                self.assertTrue(coordinator.start(intent))
                self.assertTrue(self.wakeup.wait(2))
                outcomes = coalesce_rail_chunks(coordinator.drain())

                self.assertEqual(len(outcomes), 1)
                self.assertEqual(outcomes[0].payload_or_symbolic_failure, "unsupported")
                self.assertEqual(self.lifecycle.consumed, [()])
                self.assertEqual(self.lifecycle.acknowledged, [()])
                self.assertEqual(coordinator._entries, {})

    def test_allowlisted_registration_starts_once_and_rejections_have_no_side_effects(self):
        started = threading.Event()
        release = threading.Event()
        self.releases.append(release)
        calls = []
        handle = PendingRead("job-1", "waiter-1", "pending")
        intent = self.intent()

        def operation(value, cancel):
            calls.append(value)
            started.set()
            release.wait()
            return Outcome(value, Rail("movies", "Movies"), handle)

        coordinator = self.coordinator({"discovery": operation})
        self.assertTrue(coordinator.start(intent))
        self.assertTrue(started.wait(1))
        self.assertFalse(coordinator.start(intent))
        for rejected in (
            self.intent(sequence=2, kind="download"),
            self.intent(sequence=3, kind="mutation"),
            self.intent(sequence=4, kind="settings"),
            self.intent(sequence=5, kind="history"),
            self.intent(sequence=6, kind="unknown"),
            lambda: Outcome(intent, "TMDB", handle),
        ):
            self.assertFalse(coordinator.start(rejected))
        self.assertEqual(calls, [intent])
        self.assertEqual(self.lifecycle.consumed, [])
        self.assertEqual(self.lifecycle.acknowledged, [])
        release.set()
        coordinator.close()
        self.assertEqual(len(coordinator.workers), 1)
        self.assertFalse(coordinator.workers[0].daemon)
        self.assertFalse(coordinator.workers[0].is_alive())

    def test_two_active_plus_four_pending_saturate_without_fake_output_or_current_replacement(self):
        calls = []
        release = threading.Event()
        self.releases.append(release)
        started = [threading.Event() for _ in range(2)]

        def operation(value, cancel):
            calls.append(value.sequence)
            if value.sequence <= 2:
                started[value.sequence - 1].set()
            release.wait()
            return Outcome(value, Rail(str(value.sequence), "Current"), object())

        coordinator = self.coordinator({"discovery": operation})
        intents = [self.intent(sequence=index) for index in range(1, 7)]
        for value in intents[:2]:
            self.assertTrue(coordinator.start(value))
        for event in started:
            self.assertTrue(event.wait(1))
        for value in intents[2:]:
            self.assertTrue(coordinator.start(value))
        self.assertEqual(MAX_ACTIVE_WORKERS, 2)
        self.assertEqual(MAX_PENDING_REGISTRATIONS, 4)
        self.assertEqual(coordinator.active_count, 2)
        self.assertEqual(coordinator.pending_count, 4)
        rejected = self.intent(sequence=7)
        self.assertFalse(coordinator.start(rejected))
        self.assertEqual(coordinator.current_intent, intents[-1])
        self.assertEqual(calls, [1, 2])
        self.assertEqual(self.lifecycle.consumed, [])
        release.set()
        coordinator.close()
        self.assertNotIn(rejected, coordinator.presented_history)

    def test_current_detached_payload_drains_once_and_lifecycle_identity_is_literal(self):
        completed = threading.Event()
        handle = PendingRead("job-current", "waiter-current", "pending")
        original = Rail("movies", "Movies", (media_card(1, "One"),))
        intent = self.intent()

        def operation(value, cancel):
            completed.set()
            return Outcome(value, original, handle)

        coordinator = self.coordinator({"discovery": operation})
        self.assertTrue(coordinator.start(intent))
        self.assertTrue(completed.wait(1))
        self.assertTrue(self.wakeup.wait(1))
        worker_thread = self.wakeups[0]
        self.assertIsNot(worker_thread, threading.current_thread())
        self.assertEqual(threading.current_thread(), coordinator.gui_thread)

        outcomes = coordinator.drain()

        self.assertEqual(len(outcomes), 1)
        self.assertIsNot(outcomes[0].payload_or_symbolic_failure, original)
        self.assertIsNot(outcomes[0].payload_or_symbolic_failure.cards[0], original.cards[0])
        self.assertEqual(outcomes[0].payload_or_symbolic_failure, original)
        self.assertEqual(self.lifecycle.consumed, [handle])
        self.assertEqual(self.lifecycle.acknowledged, [handle])
        self.assertIs(self.lifecycle.consumed[0], handle)
        self.assertIs(self.lifecycle.acknowledged[0], handle)
        self.assertIs(self.lifecycle.acknowledged_threads[0], worker_thread)
        self.assertIsNot(self.lifecycle.acknowledged_threads[0], threading.current_thread())
        self.assertIsInstance(coordinator.presented_history[0].payload_or_symbolic_failure, Rail)
        self.assertIsNot(
            coordinator.presented_history[0].payload_or_symbolic_failure,
            outcomes[0].payload_or_symbolic_failure,
        )
        duplicate = Outcome(intent, original, handle)
        coordinator.submit(duplicate)
        self.assertEqual(coordinator.drain(), [])
        self.assertEqual(len(self.lifecycle.consumed), 1)
        self.assertEqual(len(self.lifecycle.acknowledged), 1)
        coordinator.close()

    def test_independent_current_results_keep_detached_payload_identity(self):
        handles = [object(), object()]
        payloads = [Rail("first", "First"), Rail("second", "Second")]

        def operation(value, cancel):
            index = value.sequence - 1
            return Outcome(value, payloads[index], handles[index])

        coordinator = self.coordinator({"discovery": operation})
        first = self.intent(sequence=1)
        second = self.intent(sequence=2)
        results = []
        for value in (first, second):
            self.assertTrue(coordinator.start(value))
            while not coordinator.has_inbound():
                self.wakeup.wait(1)
            self.wakeup.clear()
            results.extend(coordinator.drain())
        coordinator.close()
        self.assertEqual([item.payload_or_symbolic_failure.title for item in results], ["First", "Second"])
        self.assertIsNot(results[0].payload_or_symbolic_failure, results[1].payload_or_symbolic_failure)
        self.assertIsNot(results[0].payload_or_symbolic_failure, payloads[0])
        self.assertIsNot(results[1].payload_or_symbolic_failure, payloads[1])

    def test_delivery_uses_worker_detachment_plus_one_gui_copy_only(self):
        import yawsp_app.nocturne_operation_coordinator as module

        rail = Rail("files", "Files", frozen_file_cards(500), status="content")
        coordinator = self.coordinator({
            "webshare_search": lambda intent, cancel: Outcome(intent, rail, None),
        })
        clones = []
        original_clone = module._clone

        def counting_clone(value):
            if value.__class__.__name__ == "Card":
                clones.append(threading.current_thread().name)
            return original_clone(value)

        with mock.patch.object(module, "_clone", wraps=counting_clone):
            self.assertTrue(coordinator.start(self.intent(
                kind="webshare_search", source=("q", 0, None, None, "q"),
            )))
            for worker in coordinator.workers:
                worker.join(2)
                self.assertFalse(worker.is_alive())
            outcomes = coordinator.drain()

        self.assertEqual(len(clones), 1000)
        self.assertEqual(clones.count("MainThread"), 500)
        self.assertEqual(len(outcomes), 1)
        retained = coordinator._presented_history[0].payload_or_symbolic_failure
        delivered = outcomes[0].payload_or_symbolic_failure
        self.assertIsNot(retained, delivered)
        self.assertIsNot(retained.cards[0], rail.cards[0])
        self.assertIsNot(delivered.cards[0], retained.cards[0])
        inspected = coordinator.presented_history[0].payload_or_symbolic_failure
        self.assertIsNot(inspected.cards[0], retained.cards[0])

    def test_completed_worker_roster_and_diagnostic_history_are_bounded(self):
        coordinator = self.coordinator({
            "discovery": lambda intent, cancel: Outcome(
                intent,
                Rail("movies", "Movies", frozen_file_cards(1), status="content"),
                None,
            ),
        })
        for sequence in range(1, 129):
            self.assertTrue(coordinator.start(self.intent(sequence=sequence)))
            for worker in coordinator.workers:
                worker.join(2)
                self.assertFalse(worker.is_alive())
            self.assertEqual(len(coordinator.drain()), 1)

        self.assertEqual(len(coordinator.presented_history), 32)
        self.assertEqual(coordinator.workers, ())
        self.assertEqual(len(coordinator._presented_history), 32)
        self.assertEqual(len(coordinator._seen_keys), 128)
        replay = self.intent(sequence=1)
        self.assertFalse(coordinator.start(replay))
        self.assertEqual(coordinator.close(), "CLOSED")

    def test_retire_stale_reads_skips_queued_provider_and_preserves_newest(self):
        calls = []
        releases = threading.Event()
        self.releases.append(releases)
        started = {"A": threading.Event(), "B": threading.Event()}

        def read(intent, cancel):
            name = intent.source_key[0]
            calls.append(name)
            if name in started:
                started[name].set()
                if not releases.wait(2):
                    raise AssertionError("blocked reads were not released")
            return Outcome(
                intent, Rail(name, name, frozen_file_cards(1), status="content"), None,
            )

        coordinator = self.coordinator({"discovery": read})
        for sequence, name in enumerate(("A", "B", "stale"), 1):
            self.assertTrue(coordinator.start(self.intent(
                sequence=sequence, generation=1, kind="discovery", source=(name,),
            )))
            if name in started:
                self.assertTrue(started[name].wait(2))
        self.assertIn("stale", [entry.intent.source_key[0] for entry in coordinator._entries.values() if entry.queued])

        coordinator.retire_stale_reads()
        self.assertTrue(coordinator.start(self.intent(
            sequence=4, generation=1, kind="discovery", source=("newest",),
        )))
        releases.set()
        joined = set()
        for unused_round in range(10):
            current_workers = tuple(worker for worker in coordinator.workers if worker.ident not in joined)
            if not current_workers:
                break
            for worker in current_workers:
                worker.join(2)
                self.assertFalse(worker.is_alive())
                joined.add(worker.ident)
        outcomes = coordinator.drain()

        self.assertNotIn("stale", calls)
        self.assertCountEqual(calls, ["A", "B", "newest"])
        self.assertEqual([outcome.intent.source_key[0] for outcome in outcomes], ["newest"])
        self.assertFalse(any(item.detail == "WORKER_LIFECYCLE_TIMEOUT" for item in coordinator.lifecycle_evidence))

    def test_concurrent_current_outcomes_coalesce_one_wakeup_per_ready_batch(self):
        release = threading.Event()
        self.releases.append(release)

        def read(intent, cancel):
            release.wait(2)
            return Outcome(
                intent, Rail(intent.source_key[0], "Movies", frozen_file_cards(1)), None,
            )

        coordinator = self.coordinator({"discovery": read})
        for sequence, source in ((1, "movies"), (2, "shows")):
            self.assertTrue(coordinator.start(self.intent(
                sequence=sequence, kind="discovery", source=(source,),
            )))
        release.set()
        for worker in coordinator.workers:
            worker.join(2)
            self.assertFalse(worker.is_alive())

        self.assertEqual(len(self.wakeups), 1)
        outcomes = coordinator.drain()
        self.assertEqual(len(outcomes), 2)
        self.assertEqual(coordinator.drain(), [])
        self.assertEqual(len(self.wakeups), 1)

    def test_stale_generation_source_error_and_closed_terminals_cleanup_once_without_render(self):
        outcomes = {}
        handles = {}
        for source in ("old", "new"):
            handle = PendingRead("job-" + source, "waiter-" + source, "pending")
            handles[source] = handle
            outcomes[source] = Outcome(
                self.intent(sequence=2 if source == "new" else 1, source=source),
                "TMDB" if source == "old" else Rail("new", "New"),
                handle,
            )

        def operation(value, cancel):
            return outcomes[value.source_key]

        coordinator = self.coordinator({"discovery": operation})
        old = self.intent(source="old")
        new = self.intent(sequence=2, source="new")
        self.assertTrue(coordinator.start(old))
        while not coordinator.has_inbound():
            self.wakeup.wait(1)
        self.wakeup.clear()
        self.assertTrue(coordinator.start(new))
        # Closing before GUI delivery fences the new outcome; the old source is stale.
        coordinator.close()
        self.assertEqual(self.lifecycle.consumed.count(handles["old"]), 1)
        self.assertEqual(self.lifecycle.acknowledged.count(handles["old"]), 1)
        self.assertEqual(self.lifecycle.consumed.count(handles["new"]), 1)
        self.assertEqual(self.lifecycle.acknowledged.count(handles["new"]), 1)
        coordinator.submit(outcomes["old"])
        self.assertEqual(coordinator.drain(), [])
        self.assertEqual(self.lifecycle.consumed.count(handles["old"]), 1)
        self.assertEqual(self.lifecycle.acknowledged.count(handles["old"]), 1)
        self.assertEqual(coordinator.presented_history, ())

    def test_queued_before_close_and_terminal_during_close_are_cleanup_only(self):
        first_terminal = threading.Event()
        permit_during_close = threading.Event()
        first = self.intent(sequence=1, source="queued")
        second = self.intent(sequence=2, source="during")
        handles = {1: object(), 2: object()}

        def operation(value, cancel):
            if value.sequence == 1:
                first_terminal.set()
                return Outcome(value, Rail("queued", "Queued"), handles[1])
            self.lifecycle.closed.wait(1)
            permit_during_close.wait(1)
            return Outcome(value, Rail("during", "During"), handles[2])

        coordinator = self.coordinator({"discovery": operation})
        self.assertTrue(coordinator.start(first))
        self.assertTrue(first_terminal.wait(1))
        self.assertTrue(self.wakeup.wait(1))
        # Make the second operation current before invalidating the whole lifetime.
        self.assertTrue(coordinator.start(second))
        close_result = []
        permit_during_close.set()
        closer = threading.Thread(target=lambda: close_result.append(coordinator.close()))
        closer.start()
        closer.join(2)
        self.assertFalse(closer.is_alive())
        self.assertEqual(close_result, ["CLOSED"])
        self.assertEqual(coordinator.presented_history, ())
        self.assertEqual(coordinator.drain(), [])
        self.assertEqual(self.lifecycle.consumed.count(handles[1]), 1)
        self.assertEqual(self.lifecycle.acknowledged.count(handles[1]), 1)
        self.assertEqual(self.lifecycle.consumed.count(handles[2]), 1)
        self.assertEqual(self.lifecycle.acknowledged.count(handles[2]), 1)

    def test_close_rejects_work_detaches_only_own_waiter_and_proves_workers_stopped(self):
        entered = threading.Event()
        host_service = mock.Mock()
        peer_waiter = mock.Mock()
        own_worker_threads = []

        def operation(value, cancel):
            own_worker_threads.append(threading.current_thread())
            entered.set()
            self.assertTrue(cancel.wait(1))
            return Outcome(value, Rail("late", "Late"), object())

        coordinator = self.coordinator({"discovery": operation})
        self.assertTrue(coordinator.start(self.intent()))
        self.assertTrue(entered.wait(1))
        wakeups_before = len(self.wakeups)
        self.assertEqual(coordinator.close(), "CLOSED")
        self.assertFalse(coordinator.start(self.intent(sequence=99)))
        self.assertEqual(len(self.wakeups), wakeups_before)
        self.assertEqual(self.lifecycle.close_calls, 1)
        host_service.stop.assert_not_called()
        host_service.close.assert_not_called()
        peer_waiter.close.assert_not_called()
        self.assertEqual(coordinator.drain(), [])
        self.assertEqual(coordinator.presented_history, ())
        self.assertEqual(len(own_worker_threads), 1)
        for worker in coordinator.workers:
            self.assertIsInstance(worker, threading.Thread)
            self.assertFalse(worker.is_alive())

    def test_blocked_real_worker_reports_timeout_and_is_released_by_test(self):
        entered = threading.Event()
        release = threading.Event()
        self.releases.append(release)

        def operation(value, cancel):
            entered.set()
            release.wait()
            return Outcome(value, Rail("hung", "Hung"), object())

        coordinator = self.coordinator({"discovery": operation})
        self.assertTrue(coordinator.start(self.intent()))
        self.assertTrue(entered.wait(1))
        worker = coordinator.workers[0]
        started_at = time.monotonic()
        state = coordinator.close()
        elapsed = time.monotonic() - started_at
        self.assertEqual(state, WORKER_LIFECYCLE_TIMEOUT)
        self.assertEqual(coordinator.lifecycle_state, WORKER_LIFECYCLE_TIMEOUT)
        self.assertEqual(CLOSE_DRAIN_BUDGET_MS, 500)
        self.assertGreaterEqual(elapsed, 0.45)
        self.assertLess(elapsed, 1.0)
        self.assertTrue(worker.is_alive())
        self.assertNotEqual(coordinator.lifecycle_state, "CLOSED")
        release.set()
        worker.join(1)
        self.assertFalse(worker.is_alive())
        self.assertEqual(coordinator.lifecycle_state, WORKER_LIFECYCLE_TIMEOUT)

    def test_ack_rejection_and_consume_error_are_visible_lifecycle_evidence(self):
        self.lifecycle.ack_result = False
        self.lifecycle.consume_error = RuntimeError("private terminal detail")
        handle = object()

        def operation(value, cancel):
            return Outcome(value, Rail("current", "Current"), handle)

        coordinator = self.coordinator({"discovery": operation})
        coordinator.start(self.intent())
        self.assertTrue(self.wakeup.wait(1))
        outcomes = coordinator.drain()
        self.assertEqual(len(outcomes), 1)
        self.assertEqual(len(self.lifecycle.consumed), 1)
        self.assertEqual(len(self.lifecycle.acknowledged), 1)
        codes = [event.code for event in coordinator.lifecycle_evidence]
        self.assertIn("CONSUME_ERROR", codes)
        self.assertIn("ACK_REJECTED", codes)
        self.assertNotIn("private terminal detail", repr(codes))

    def test_epoch_invalidation_retains_owned_terminal_cleanup_without_render(self):
        entered = threading.Event()
        release = threading.Event()
        self.releases.append(release)
        handle = PendingRead("job-epoch", "waiter-epoch", "pending")
        intent = self.intent()

        def operation(value, cancel):
            entered.set()
            release.wait()
            return Outcome(value, Rail("stale", "Stale"), handle)

        coordinator = self.coordinator({"discovery": operation})
        coordinator.set_epoch("discovery", 1)
        self.assertTrue(coordinator.start(intent))
        self.assertTrue(entered.wait(1))
        coordinator.set_epoch("discovery", 2)
        release.set()
        coordinator.close()
        self.assertEqual(self.lifecycle.consumed, [handle])
        self.assertEqual(self.lifecycle.acknowledged, [handle])
        self.assertEqual(coordinator.presented_history, ())
        self.assertFalse(coordinator.start(intent))

    def test_equal_valued_foreign_worker_cannot_capture_genuine_registration(self):
        local_intent = self.intent(sequence=2, generation=2, source=("local", 2))
        foreign_intent = self.intent(sequence=2, generation=2, source=("local", 2))
        self.assertEqual(local_intent, foreign_intent)
        self.assertIsNot(local_intent, foreign_intent)
        local_handle = PendingRead("job-local", "waiter-local", "pending")
        foreign_handle = PendingRead("job-foreign", "waiter-foreign", "pending")
        local_entered = threading.Event()
        local_release = threading.Event()
        foreign_submitted = threading.Event()
        self.releases.append(local_release)
        local = None

        def local_operation(value, cancel):
            self.assertIs(value, local_intent)
            local_entered.set()
            local_release.wait()
            return Outcome(value, Rail("genuine", "Genuine"), local_handle)

        def foreign_operation(value, cancel):
            self.assertIs(value, foreign_intent)
            local.submit(Outcome(value, Rail("foreign", "Foreign"), foreign_handle))
            foreign_submitted.set()
            return None

        local = self.coordinator({"discovery": local_operation})
        foreign_lifecycle = RecordingLifecycle()
        foreign = NocturneOperationCoordinator(
            owner=object(), operations={"discovery": foreign_operation},
            lifecycle=foreign_lifecycle,
        )
        self.coordinators.append(foreign)
        self.assertTrue(local.start(local_intent))
        self.assertTrue(local_entered.wait(1))
        self.assertTrue(foreign.start(foreign_intent))
        self.assertTrue(foreign_submitted.wait(1))
        foreign.workers[0].join(1)
        local_release.set()
        local.workers[0].join(1)
        outcomes = local.drain()

        self.assertEqual(self.lifecycle.consumed, [local_handle])
        self.assertEqual(self.lifecycle.acknowledged, [local_handle])
        self.assertNotIn(foreign_handle, self.lifecycle.consumed)
        self.assertNotIn(foreign_handle, self.lifecycle.acknowledged)
        self.assertEqual(foreign_lifecycle.consumed, [])
        self.assertEqual(foreign_lifecycle.acknowledged, [])
        self.assertEqual(len(outcomes), 1)
        self.assertEqual(outcomes[0].payload_or_symbolic_failure.key, "genuine")
        self.assertIs(outcomes[0].intent, local_intent)

    def test_swapped_worker_outcomes_do_not_claim_each_others_registration(self):
        first = self.intent(sequence=1, source="first")
        second = self.intent(sequence=2, source="second")
        release = threading.Event()
        self.releases.append(release)
        handles = {1: object(), 2: object()}

        def operation(value, cancel):
            release.wait()
            other = second if value.sequence == 1 else first
            return Outcome(other, Rail("swap-" + str(value.sequence), "Swapped"), handles[value.sequence])

        coordinator = self.coordinator({"discovery": operation})
        self.assertTrue(coordinator.start(first))
        self.assertTrue(coordinator.start(second))
        release.set()
        for worker in coordinator.workers:
            worker.join(1)
            self.assertFalse(worker.is_alive())
        self.assertEqual(coordinator.drain(), [])
        self.assertEqual(self.lifecycle.consumed, [])
        self.assertEqual(self.lifecycle.acknowledged, [])
        self.assertEqual(coordinator.pending_count, 0)

    def test_owned_terminal_after_timeout_is_worker_cleanup_only_with_false_ack_evidence(self):
        entered = threading.Event()
        release = threading.Event()
        self.releases.append(release)
        handle = PendingRead("job-after-timeout", "waiter-after-timeout", "pending")
        self.lifecycle.ack_result = False

        def operation(value, cancel):
            entered.set()
            release.wait()
            return Outcome(value, Rail("late-timeout", "Late timeout"), handle)

        coordinator = self.coordinator({"discovery": operation})
        self.assertTrue(coordinator.start(self.intent()))
        self.assertTrue(entered.wait(1))
        worker = coordinator.workers[0]
        self.assertEqual(coordinator.close(), WORKER_LIFECYCLE_TIMEOUT)
        self.assertTrue(worker.is_alive())
        self.assertEqual(self.lifecycle.consumed, [])
        self.assertEqual(self.lifecycle.acknowledged, [])
        self.assertEqual(self.wakeups, [])

        release.set()
        worker.join(1)

        self.assertFalse(worker.is_alive())
        self.assertEqual(self.lifecycle.consumed, [handle])
        self.assertEqual(self.lifecycle.acknowledged, [handle])
        self.assertIn("ACK_REJECTED", [event.code for event in coordinator.lifecycle_evidence])
        self.assertEqual(self.wakeups, [])
        self.assertEqual(coordinator.presented_history, ())
        self.assertEqual(coordinator.drain(), [])
        coordinator.submit(Outcome(self.intent(), Rail("duplicate", "Duplicate"), handle))
        self.assertEqual(self.lifecycle.consumed, [handle])
        self.assertEqual(self.lifecycle.acknowledged, [handle])
        self.assertEqual(coordinator.lifecycle_state, WORKER_LIFECYCLE_TIMEOUT)
        self.assertNotEqual(coordinator.close(), "CLOSED")

    def test_nested_raw_object_in_rail_is_rejected_but_owned_terminal_is_cleaned(self):
        handle = PendingRead("job-raw-card", "waiter-raw-card", "pending")
        raw_control = object()
        invalid_card = media_card(1, "Raw object")
        object.__setattr__(invalid_card, "media_id", raw_control)

        def operation(value, cancel):
            return Outcome(value, Rail("raw", "Raw", (invalid_card,)), handle)

        coordinator = self.coordinator({"discovery": operation})
        self.assertTrue(coordinator.start(self.intent()))
        self.assertTrue(self.wakeup.wait(1))
        outcomes = coordinator.drain()
        self.assertEqual(len(outcomes), 1)
        self.assertEqual(outcomes[0].payload_or_symbolic_failure, "unsupported")
        self.assertEqual(self.lifecycle.consumed, [handle])
        self.assertEqual(self.lifecycle.acknowledged, [handle])
        self.assertIn("INVALID_PAYLOAD", [event.code for event in coordinator.lifecycle_evidence])

    def test_payload_handout_is_deeply_read_only_and_detached(self):
        handle = PendingRead("job-read-only", "waiter-read-only", "pending")
        metadata = {"nested": {"count": 1}, "title": "Detached"}
        history = ({"scope": "movies", "revision": 3},)
        record = FrozenReadRecord(media_card(7, "Read only"), metadata, history)

        def operation(value, cancel):
            return Outcome(value, record, handle)

        coordinator = self.coordinator({"discovery": operation})
        self.assertTrue(coordinator.start(self.intent()))
        self.assertTrue(self.wakeup.wait(1))
        metadata["nested"]["count"] = 99
        outcome = coordinator.drain()[0]
        payload = outcome.payload_or_symbolic_failure

        self.assertIsInstance(payload.metadata, MappingProxyType)
        self.assertIsInstance(payload.metadata["nested"], MappingProxyType)
        self.assertIsInstance(payload.history, tuple)
        self.assertIsInstance(payload.history[0], MappingProxyType)
        self.assertIsInstance(payload.primary.art, MappingProxyType)
        self.assertEqual(payload.metadata["nested"]["count"], 1)
        self.assertEqual(metadata["nested"]["count"], 99)
        with self.assertRaises(TypeError):
            payload.metadata["title"] = "Changed"
        with self.assertRaises(TypeError):
            payload.metadata["nested"]["count"] = 4
        with self.assertRaises(TypeError):
            payload.history[0]["scope"] = "shows"
        with self.assertRaises(TypeError):
            payload.primary.art["poster"] = "changed"
        self.assertEqual(self.lifecycle.consumed, [handle])
        self.assertEqual(self.lifecycle.acknowledged, [handle])

    def test_repeated_worker_errors_recycle_capacity_and_allow_valid_later_read(self):
        attempted = []
        condition = threading.Condition()
        valid_handle = PendingRead("job-valid-after-errors", "waiter-valid", "pending")

        def operation(value, cancel):
            if value.sequence <= 6:
                with condition:
                    attempted.append(value.sequence)
                    condition.notify_all()
                raise ValueError("expected test worker error " + str(value.sequence))
            return Outcome(value, Rail("valid-after-errors", "Valid"), valid_handle)

        coordinator = self.coordinator({"discovery": operation})
        for sequence in range(1, 7):
            self.assertTrue(coordinator.start(self.intent(sequence=sequence)))
            with condition:
                self.assertTrue(condition.wait_for(lambda: sequence in attempted, 1))
        self.assertEqual(attempted, list(range(1, 7)))
        valid = self.intent(sequence=7)
        self.assertTrue(coordinator.start(valid))
        self.assertTrue(self.wakeup.wait(1), "valid worker outcome was not ready within the test budget")
        for worker in coordinator.workers:
            worker.join(1)
            self.assertFalse(worker.is_alive())
        outcomes = coordinator.drain()
        self.assertEqual(len(outcomes), 1, (
            outcomes, coordinator.presented_history, coordinator.lifecycle_evidence,
            [(entry.key, entry.active, entry.outcome, entry.terminal_claimed, entry.terminal_cleaned)
             for entry in coordinator._entries.values()],
        ))
        self.assertEqual(outcomes[0].payload_or_symbolic_failure.key, "valid-after-errors")
        self.assertEqual(self.lifecycle.consumed, [valid_handle])
        self.assertEqual(self.lifecycle.acknowledged, [valid_handle])
        self.assertEqual(coordinator.pending_count, 0)

    def test_independent_same_kind_sources_present_in_reverse_completion_order(self):
        releases = {"source-a": threading.Event(), "source-b": threading.Event()}
        self.releases.extend(releases.values())
        handles = {source: PendingRead("job-" + source, "waiter-" + source, "pending") for source in releases}
        intents = {
            "source-a": self.intent(sequence=1, generation=1, source="source-a"),
            "source-b": self.intent(sequence=2, generation=1, source="source-b"),
        }

        def operation(value, cancel):
            releases[value.source_key].wait()
            return Outcome(value, Rail(value.source_key, value.source_key), handles[value.source_key])

        coordinator = self.coordinator({"discovery": operation})
        self.assertTrue(coordinator.start(intents["source-a"]))
        self.assertTrue(coordinator.start(intents["source-b"]))
        releases["source-b"].set()
        coordinator.workers[-1].join(1)
        first = coordinator.drain()
        self.assertEqual([item.intent.source_key for item in first], ["source-b"])
        releases["source-a"].set()
        coordinator.workers[0].join(1)
        second = coordinator.drain()

        self.assertEqual([item.intent.source_key for item in second], ["source-a"])
        self.assertEqual(
            [item.intent.source_key for item in coordinator.presented_history],
            ["source-b", "source-a"],
        )
        for handle in handles.values():
            self.assertEqual(self.lifecycle.consumed.count(handle), 1)
            self.assertEqual(self.lifecycle.acknowledged.count(handle), 1)
        self.assertLessEqual(coordinator.active_count, MAX_ACTIVE_WORKERS)
        coordinator.close()

    def test_open_window_stale_generation_and_source_cleanup_without_render(self):
        old = self.intent(sequence=1, generation=1, source="same-source")
        new = self.intent(sequence=2, generation=2, source="same-source")
        old_handle = PendingRead("job-stale-open", "waiter-stale-open", "pending")
        new_handle = PendingRead("job-current-open", "waiter-current-open", "pending")
        new_release = threading.Event()
        self.releases.append(new_release)

        def operation(value, cancel):
            if value.sequence == 1:
                return Outcome(value, Rail("old-open", "Old"), old_handle)
            new_release.wait()
            return Outcome(value, Rail("new-open", "New"), new_handle)

        coordinator = self.coordinator({"discovery": operation})
        self.assertTrue(coordinator.start(old))
        self.assertTrue(self.wakeup.wait(1))
        self.wakeup.clear()
        self.assertTrue(coordinator.start(new))
        # The window remains open; the really delivered old source/generation is stale.
        self.assertEqual(coordinator.drain(), [])
        self.assertEqual(self.lifecycle.consumed, [old_handle])
        self.assertIs(self.lifecycle.consumed[0], old_handle)
        self.assertEqual(self.lifecycle.acknowledged, [old_handle])
        self.assertIs(self.lifecycle.acknowledged[0], old_handle)
        self.assertEqual(coordinator.presented_history, ())
        new_release.set()
        coordinator.workers[-1].join(1)
        current = coordinator.drain()
        self.assertEqual(len(current), 1)
        self.assertIs(current[0].intent, new)
        coordinator.close()

    def test_open_window_stale_epoch_cleanup_without_close_or_render(self):
        handle = PendingRead("job-stale-epoch-open", "waiter-stale-epoch-open", "pending")

        def operation(value, cancel):
            return Outcome(value, Rail("stale-epoch-open", "Stale epoch"), handle)

        coordinator = self.coordinator({"discovery": operation})
        coordinator.set_epoch("discovery", 1)
        self.assertTrue(coordinator.start(self.intent()))
        self.assertTrue(self.wakeup.wait(1))
        coordinator.set_epoch("discovery", 2)
        self.assertEqual(coordinator.drain(), [])
        self.assertEqual(self.lifecycle.consumed, [handle])
        self.assertIs(self.lifecycle.consumed[0], handle)
        self.assertEqual(self.lifecycle.acknowledged, [handle])
        self.assertIs(self.lifecycle.acknowledged[0], handle)
        self.assertEqual(coordinator.presented_history, ())
        self.assertEqual(coordinator.lifecycle_state, "OPEN")
        coordinator.close()

    def test_realistic_frozen_webshare_pages_preserve_all_cards_at_358_and_500(self):
        for count in (358, 500):
            with self.subTest(card_count=count):
                cards = frozen_file_cards(count)
                handle = PendingRead(
                    "job-files-{0}".format(count), "waiter-files-{0}".format(count), "pending",
                )

                def operation(value, cancel):
                    return Outcome(value, Rail("files", "Webshare files", cards), handle)

                coordinator = self.coordinator({"webshare_search": operation})
                self.assertTrue(coordinator.start(self.intent(kind="webshare_search")))
                self.assertTrue(self.wakeup.wait(1))
                self.wakeup.clear()
                drained = coordinator.drain()
                self.assertEqual(len(drained), 1)
                payload = drained[0].payload_or_symbolic_failure
                self.assertNotEqual(payload, "unsupported")
                self.assertEqual(len(payload.cards), count)
                self.assertEqual(
                    tuple(card.media_id for card in payload.cards),
                    tuple(card.media_id for card in cards),
                )
                card_fields = (
                    "media", "media_id", "title", "original_title", "year", "genres",
                    "rating", "plot", "action", "original_action", "season", "episode", "duration",
                )
                for index, (original, detached) in enumerate(zip(cards, payload.cards)):
                    self.assertIsNot(detached, original)
                    for field in card_fields:
                        self.assertEqual(getattr(detached, field), getattr(original, field), (count, index, field))
                    self.assertIsInstance(detached.art, MappingProxyType)
                    self.assertEqual(dict(detached.art), dict(original.art))
                with self.assertRaises(TypeError):
                    payload.cards[0].art["poster"] = "changed"
                self.assertEqual(self.lifecycle.consumed[-1], handle)
                self.assertEqual(self.lifecycle.acknowledged[-1], handle)
                self.assertLessEqual(coordinator.active_count, MAX_ACTIVE_WORKERS)
                self.assertEqual(coordinator.pending_count, 0)
                coordinator.close()

    def test_raising_dispatcher_retains_current_terminal_for_exactly_one_drain_and_cleanup(self):
        handle = PendingRead("job-wakeup-error", "waiter-wakeup-error", "pending")
        dispatcher_calls = []

        def broken_dispatcher():
            dispatcher_calls.append(threading.current_thread())
            raise RuntimeError("injected dispatcher failure with no terminal secret")

        def operation(value, cancel):
            return Outcome(value, Rail("dispatcher-retained", "Retained"), handle)

        coordinator = NocturneOperationCoordinator(
            owner=object(), operations={"discovery": operation},
            lifecycle=self.lifecycle, wakeup=broken_dispatcher,
        )
        self.coordinators.append(coordinator)
        self.assertTrue(coordinator.start(self.intent()))
        worker = coordinator.workers[0]
        worker.join(1)
        self.assertFalse(worker.is_alive())
        outcomes = coordinator.drain()
        self.assertEqual(len(outcomes), 1)
        self.assertEqual(outcomes[0].payload_or_symbolic_failure.key, "dispatcher-retained")
        self.assertEqual(self.lifecycle.consumed, [handle])
        self.assertIs(self.lifecycle.consumed[0], handle)
        self.assertEqual(self.lifecycle.acknowledged, [handle])
        self.assertIs(self.lifecycle.acknowledged[0], handle)
        self.assertEqual(coordinator.active_count, 0)
        self.assertEqual(coordinator.pending_count, 0)
        self.assertEqual(dispatcher_calls, [worker])
        codes = [event.code for event in coordinator.lifecycle_evidence]
        self.assertIn("WAKEUP_ERROR", codes)
        self.assertNotIn("WORKER_ERROR", codes)

    def test_worker_submission_during_detach_waits_for_detach_before_cleanup(self):
        entered = threading.Event()
        release_worker = threading.Event()
        detach_started = threading.Event()
        finish_detach = threading.Event()
        self.releases.extend((release_worker, finish_detach))
        handle = PendingRead("job-detach-race", "waiter-detach-race", "pending")
        events = []
        original_detach = self.lifecycle.close
        original_consume = self.lifecycle.consume_terminal
        original_ack = self.lifecycle.acknowledge_terminal

        def paused_detach():
            events.append("detach-start")
            detach_started.set()
            self.assertTrue(finish_detach.wait(1))
            original_detach()
            events.append("detach-finished")

        def observed_consume(terminal_identity):
            events.append("consume")
            return original_consume(terminal_identity)

        def observed_ack(terminal_identity):
            events.append("ack")
            return original_ack(terminal_identity)

        self.lifecycle.close = paused_detach
        self.lifecycle.consume_terminal = observed_consume
        self.lifecycle.acknowledge_terminal = observed_ack

        def operation(value, cancel):
            entered.set()
            release_worker.wait()
            return Outcome(value, Rail("during-detach", "During detach"), handle)

        coordinator = self.coordinator({"discovery": operation})
        self.assertTrue(coordinator.start(self.intent()))
        self.assertTrue(entered.wait(1))
        worker = coordinator.workers[0]
        close_result = []
        closer = threading.Thread(target=lambda: close_result.append(coordinator.close()))
        closer.start()
        self.addCleanup(closer.join, 1)
        self.assertTrue(detach_started.wait(1))
        release_worker.set()
        # Terminal delivery owns its bounded worker until detach completes. The
        # closer/test never joins this worker on the GUI path to make progress.
        self.assertTrue(worker.is_alive())
        self.assertEqual(self.lifecycle.consumed, [])
        self.assertEqual(self.lifecycle.acknowledged, [])
        self.assertEqual(self.wakeups, [])
        finish_detach.set()
        closer.join(1)
        self.assertFalse(closer.is_alive())
        self.assertEqual(close_result, ["CLOSED"])
        self.assertEqual(events, ["detach-start", "detach-finished", "consume", "ack"])
        self.assertEqual(self.lifecycle.consumed, [handle])
        self.assertIs(self.lifecycle.consumed[0], handle)
        self.assertEqual(self.lifecycle.acknowledged, [handle])
        self.assertIs(self.lifecycle.acknowledged[0], handle)
        self.assertEqual(self.wakeups, [])
        self.assertEqual(coordinator.presented_history, ())

    def test_concurrent_closer_cannot_complete_before_owned_cleanup_finishes(self):
        handle = PendingRead("job-concurrent-close", "waiter-concurrent-close", "pending")
        ack_started = threading.Event()
        release_cleanup = threading.Event()
        self.releases.append(release_cleanup)
        lifecycle_events = []
        original_ack = self.lifecycle.acknowledge_terminal
        original_detach = self.lifecycle.close

        def operation(value, cancel):
            return Outcome(value, Rail("concurrent-close", "Concurrent close"), handle)

        def gated_ack(terminal_identity):
            lifecycle_events.append("ack-start")
            ack_started.set()
            self.assertTrue(release_cleanup.wait(2))
            value = original_ack(terminal_identity)
            lifecycle_events.append("ack-finished")
            return value

        def observed_detach():
            original_detach()
            lifecycle_events.append("detach-finished")

        self.lifecycle.acknowledge_terminal = gated_ack
        self.lifecycle.close = observed_detach
        coordinator = self.coordinator({"discovery": operation})
        self.assertTrue(coordinator.start(self.intent()))
        worker = coordinator.workers[0]
        self.assertTrue(ack_started.wait(2))
        first_done = threading.Event()
        second_done = threading.Event()
        first_result = []
        second_result = []

        def close_first():
            try:
                first_result.append(coordinator.close())
            finally:
                first_done.set()

        def close_second():
            try:
                second_result.append(coordinator.close())
            finally:
                second_done.set()

        first_closer = threading.Thread(target=close_first)
        second_closer = threading.Thread(target=close_second)
        first_closer.start()
        self.addCleanup(first_closer.join, 2)
        self.addCleanup(second_closer.join, 2)
        self.assertTrue(self.lifecycle.closed.wait(2))
        second_closer.start()
        self.assertTrue(second_done.wait(2))
        self.assertEqual(second_result, ["CLOSE_IN_PROGRESS"])
        self.assertFalse(first_done.is_set(), first_result)
        self.assertEqual(self.lifecycle.acknowledged, [])
        self.assertTrue(worker.is_alive())

        release_cleanup.set()
        first_closer.join(2)
        second_closer.join(2)
        worker.join(2)
        self.assertFalse(first_closer.is_alive())
        self.assertFalse(second_closer.is_alive())
        self.assertFalse(worker.is_alive())
        self.assertEqual(first_result, ["CLOSED"])
        self.assertEqual(
            lifecycle_events,
            ["ack-start", "detach-finished", "ack-finished"],
        )
        self.assertEqual(self.lifecycle.close_calls, 1)
        self.assertEqual(self.lifecycle.consumed, [handle])
        self.assertIs(self.lifecycle.consumed[0], handle)
        self.assertEqual(self.lifecycle.acknowledged, [handle])
        self.assertIs(self.lifecycle.acknowledged[0], handle)
        self.assertEqual(coordinator.lifecycle_state, "CLOSED")
        self.assertEqual(coordinator.close(), "CLOSED")
        self.assertEqual(self.lifecycle.close_calls, 1)
        self.assertEqual(self.lifecycle.consumed, [handle])
        self.assertEqual(self.lifecycle.acknowledged, [handle])

    def test_tmdb_pending_adapter_passes_the_same_handle_to_poll_ack_and_close(self):
        client = mock.Mock()
        handle = PendingRead("job-real", "waiter-real", "pending")
        replacement = PendingRead("job-real", "waiter-real", "pending")
        adapter = TMDBPendingReadLifecycle(client)
        client.poll_if_terminal.return_value = object()
        adapter.consume_terminal(handle)
        adapter.acknowledge_terminal(handle)
        adapter.close()
        client.poll_if_terminal.assert_called_once_with(handle)
        self.assertIs(client.poll_if_terminal.call_args.args[0], handle)
        client.acknowledge_terminal.assert_called_once_with(handle)
        self.assertIs(client.acknowledge_terminal.call_args.args[0], handle)
        client.close.assert_called_once_with(wait=False)
        self.assertEqual(handle, replacement)
        self.assertIsNot(handle, replacement)


class CurrentClientReadWindowTests(unittest.TestCase):
    def setUp(self):
        self.request = protocol.catalog_request("popular_movies", "en-US")
        self.ready = threading.Event()
        self.dispatched = threading.Event()
        self.dispatch_calls = []
        result = protocol.make_result("a" * 32, "succeeded", {"rows": []})
        request = self.request

        class Store(ScriptedStore):
            def __init__(self):
                super().__init__(request, result=result)
                self.candidate = False
                self.candidates = {}
                self.rows_by_job = {}
                self.read_events = {}

            def result_candidate(self, job_id):
                self.calls.append(("candidate", job_id))
                return self.candidates.get(job_id, self.candidate)

            def join(self, request, waiter_id):
                source = request["params"]["source"]
                self.row["job_id"] = "a" * 32 if source == "popular_movies" else "b" * 32
                self.row["request"] = request
                self.read_events.setdefault(self.row["job_id"], threading.Event())
                return super().join(request, waiter_id)

            def read_wait_result(self, job_id, waiter_id):
                self.calls.append(("read", job_id, waiter_id))
                self.read_events[job_id].set()
                return protocol.make_result(
                    job_id, "succeeded", {"rows": self.rows_by_job.get(job_id, [])},
                )

        self.store = Store()
        self.waiter_ids = ("{0:032x}".format(index + 1) for index in range(8))
        self.client = TMDBServiceClient(
            self.store, Settings(), None, None,
            locale_mapper=lambda: "en-US",
            id_factory=lambda _size: next(self.waiter_ids),
        )
        self.polls = []
        self.poll_started = threading.Event()
        self.acknowledgements = []
        original_poll = self.client.poll_if_terminal
        original_acknowledge = self.client.acknowledge_terminal

        def observed_poll(pending):
            self.polls.append((pending, threading.current_thread()))
            self.poll_started.set()
            return original_poll(pending)

        def observed_acknowledge(pending):
            self.acknowledgements.append((pending, threading.current_thread()))
            return original_acknowledge(pending)

        self.client.poll_if_terminal = observed_poll
        self.client.acknowledge_terminal = observed_acknowledge
        self.client._read_result = lambda *_args: (_ for _ in ()).throw(
            AssertionError("blocking _read_result entered the Nocturne read path")
        )
        runtime = Runtime()
        self.providers = NetflixProviders(
            runtime, self.client, Genres(), snapshot_store=SnapshotStore(),
            language=lambda: "en-US",
        )
        self.gui = mock.Mock(WindowXML=WindowXML, ListItem=ListItem)

    def make_window(self):
        def dispatcher(command):
            self.dispatch_calls.append((command, threading.current_thread()))
            if command == "Control.SetFocus(59999)":
                self.dispatched.set()

        self.window = create_window(
            Addon(), providers=self.providers, gui=self.gui,
            notification_dispatcher=dispatcher,
        )
        self.window.drain_after_init = False
        self.addCleanup(self.finish)
        return self.window

    def finish(self):
        self.ready.set()
        self.store.candidate = True
        if hasattr(self, "window"):
            self.window.close_resources()
            for worker in self.window._operation_coordinator.workers:
                worker.join(2)
                self.assertFalse(worker.is_alive())
        self.client.close(wait=False)

    def open_popular_discovery(self, window):
        window.initialized = True
        window.screen = "movies"
        window._reset_rails([Rail("popular_movies", "Popular movies", status="loading")])
        window._begin_nocturne_read(
            "discovery", ("popular_movies", 0, "Popular movies"), (0,),
        )

    def test_real_pending_poll_decodes_once_and_same_literal_handle_is_acked_on_worker(self):
        window = self.make_window()
        self.open_popular_discovery(window)
        self.assertEqual(window.controller.rails[0].status, "loading")
        self.assertTrue(self.poll_started.wait(2))
        self.assertEqual(self.polls[0][0].state, "pending")
        self.assertIsNot(self.polls[0][1], threading.current_thread())

        self.store.candidate = True
        self.ready.set()
        self.assertTrue(self.dispatched.wait(2))
        pending = self.polls[-1][0]
        workers_before_drain = window._operation_coordinator.workers
        window.onFocus(NOTIFICATION_CONTROL_ID)

        self.assertEqual(window.controller.rails[0].status, "empty")
        reads = [call for call in self.store.calls if call[0] == "read"]
        acknowledgements = [call for call in self.store.calls if call[0] == "acknowledge"]
        self.assertEqual(len(reads), 1)
        self.assertEqual(len(acknowledgements), 1)
        self.assertEqual(len(self.acknowledgements), 1)
        self.assertIs(self.acknowledgements[0][0], pending)
        self.assertIsNot(self.acknowledgements[0][1], threading.current_thread())
        self.assertIn(self.acknowledgements[0][1], workers_before_drain)
        self.assertNotIn(self.acknowledgements[0][1], window._operation_coordinator.workers)
        self.assertEqual(self.window._operation_coordinator.lifecycle_evidence, ())
        self.assertTrue(all(call[0] != "RunPlugin" for call in self.store.calls))
        operation_wakeups = [
            command for command, thread in self.dispatch_calls
            if command == "Control.SetFocus(59999)"
        ]
        self.assertEqual(operation_wakeups, ["Control.SetFocus(59999)"])

    def test_delayed_original_store_ack_never_runs_or_blocks_native_notification_drain(self):
        ack_started = threading.Event()
        release_ack = threading.Event()
        gui_returned = threading.Event()
        gui_errors = []
        ack_threads = []
        self.addCleanup(release_ack.set)
        original_store_ack = self.store.acknowledge

        def delayed_store_acknowledge(job_id, waiter_id):
            ack_threads.append(threading.current_thread())
            ack_started.set()
            if not release_ack.wait(2):
                raise RuntimeError("test ACK release was not supplied")
            return original_store_ack(job_id, waiter_id)

        self.store.acknowledge = delayed_store_acknowledge
        window = self.make_window()
        self.open_popular_discovery(window)
        self.store.candidate = True
        self.ready.set()
        self.assertTrue(self.store.read_events["a" * 32].wait(2))
        worker = window._operation_coordinator.workers[0]
        original_gui_thread = window._operation_coordinator.gui_thread

        def native_notification_drain():
            try:
                window.onFocus(NOTIFICATION_CONTROL_ID)
            except BaseException as error:
                gui_errors.append(error)
            finally:
                gui_returned.set()

        gui = threading.Thread(target=native_notification_drain, name="test-native-notification-drain")
        window._operation_coordinator.gui_thread = gui
        gui.start()
        self.addCleanup(gui.join, 2)
        self.assertTrue(ack_started.wait(2))
        try:
            self.assertTrue(gui_returned.wait(1), "GUI drain waited for original store.acknowledge")
        finally:
            release_ack.set()
        self.assertEqual(gui_errors, [])
        self.assertEqual(ack_threads, [worker])
        self.assertEqual(window.controller.rails[0].status, "loading")

        release_ack.set()
        self.assertTrue(self.dispatched.wait(2))
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(ack_threads, [worker])
        self.assertIsNot(ack_threads[0], gui)
        self.assertEqual(len(self.acknowledgements), 1)
        self.assertIs(self.acknowledgements[0][1], worker)

        window._operation_coordinator.gui_thread = original_gui_thread
        window.onFocus(NOTIFICATION_CONTROL_ID)
        self.assertEqual(window.controller.rails[0].status, "empty")
        acknowledgements = [call for call in self.store.calls if call[0] == "acknowledge"]
        self.assertEqual(len(acknowledgements), 1)
        self.assertEqual(window._operation_coordinator.lifecycle_evidence, ())

    def test_same_screen_cold_sources_render_reverse_completion_with_real_ack_identity(self):
        window = self.make_window()
        window.initialized = True
        window.screen = "movies"

        def record(media_id, title):
            return {
                "media": "movie", "media_id": media_id, "title": title,
                "original_title": title, "year": 2024, "genres": ["Drama"],
                "rating": 8.0, "plot": "Detached plot", "art": {},
            }

        self.store.rows_by_job["a" * 32] = [record(10, "Popular current")]
        self.store.rows_by_job["b" * 32] = [record(20, "Top current")]
        window._reset_rails([
            Rail("popular_movies", "Popular label", status="cold"),
            Rail("top_rated_movies", "Top label", status="cold"),
        ])
        window.setFocusId(legacy_grid_control(window, 5001))
        window.setFocusId(legacy_grid_control(window, 5002))
        self.assertEqual([rail.status for rail in window.controller.rails], ["loading", "loading"])

        self.store.candidates["b" * 32] = True
        self.assertTrue(self.store.read_events["b" * 32].wait(2))
        window.onFocus(NOTIFICATION_CONTROL_ID)
        self.assertEqual(window.controller.rails[0].status, "loading")
        self.assertEqual(window.controller.rails[1].cards[0].title, "Top current")
        self.store.candidates["a" * 32] = True
        self.assertTrue(self.store.read_events["a" * 32].wait(2))
        window.onFocus(NOTIFICATION_CONTROL_ID)

        self.assertEqual([rail.status for rail in window.controller.rails], ["content", "content"])
        self.assertEqual(window.controller.rails[0].cards[0].title, "Popular current")
        self.assertEqual(window.controller.rails[1].cards[0].title, "Top current")
        first = window._grid_control_for_target(0, 0)
        second = window._grid_control_for_target(1, 0)
        self.assertIsNotNone(first, (window._grid_renderer._slot_targets, window._grid_offset))
        self.assertIsNotNone(second, (window._grid_renderer._slot_targets, window._grid_offset))
        self.assertEqual(
            window.getControl(first).label, "Popular current",
            (legacy_grid_slots(window), window._visible_start, window.getFocusId()),
        )
        self.assertEqual(window.getControl(second).label, "Top current")
        self.assertEqual(window.getControl(5101).label, "Popular movies")
        self.assertEqual(window.getControl(5102).label, "Top-rated movies")
        acknowledgements = [call for call in self.store.calls if call[0] == "acknowledge"]
        self.assertEqual(len(acknowledgements), 2)
        self.assertEqual(len(self.acknowledgements), 2)
        original_handles = {
            job_id: next(handle for handle, thread in reversed(self.polls) if handle.job_id == job_id)
            for job_id in ("a" * 32, "b" * 32)
        }
        for job_id, handle in original_handles.items():
            acknowledged = next(item for item, thread in self.acknowledgements if item.job_id == job_id)
            self.assertIs(acknowledged, handle)
        self.assertEqual(window._operation_coordinator.lifecycle_evidence, ())

    def test_real_terminal_close_cleanup_never_presents_or_acks_twice(self):
        window = self.make_window()
        self.open_popular_discovery(window)
        self.store.candidate = True
        self.ready.set()
        self.assertTrue(self.dispatched.wait(2))
        window._show_media("shows")  # a distinct current source owns presentation before close
        for worker in window._operation_coordinator.workers:
            worker.join(2)
            self.assertFalse(worker.is_alive())
        rails_before = window.controller.rails
        wakeups_before_close = len(self.dispatch_calls)
        self.assertEqual(wakeups_before_close, 1)

        window.close_resources()
        window.onFocus(NOTIFICATION_CONTROL_ID)

        self.assertEqual(window.controller.rails, rails_before)
        acknowledgements = [call for call in self.store.calls if call[0] == "acknowledge"]
        self.assertGreaterEqual(len(acknowledgements), 2)
        self.assertEqual(len(self.acknowledgements), len(acknowledgements))
        self.assertEqual(len({id(handle) for handle, thread in self.acknowledgements}), len(acknowledgements))
        self.assertEqual(self.window._operation_coordinator.presented_history, ())
        self.assertEqual(len(self.dispatch_calls), wakeups_before_close)


class WatchlistPresentationWindowTests(unittest.TestCase):
    def setUp(self):
        self.lifecycle = RecordingLifecycle()
        self.releases = {}
        self.started = {}
        self.workers = {}
        self.handles = {}

        def operation(intent, cancel):
            label = "{0}-{1}".format(intent.kind, intent.sequence)
            self.workers[intent.sequence] = threading.current_thread()
            self.started.setdefault(label, threading.Event()).set()
            release = self.releases[label]
            if not release.wait(2):
                raise RuntimeError("test operation release was not supplied: " + label)
            handle = PendingRead("job-" + label, "waiter-" + label, "pending")
            self.handles[intent.sequence] = handle
            if intent.kind == "watchlist_refresh":
                payload = Rail(
                    "watchlist_" + intent.source_key[1], intent.source_key[2],
                    (media_card(300 + intent.sequence, label + " retry"),),
                    status="content",
                )
            elif intent.kind == "discovery":
                payload = Rail("popular_movies", "Unrelated", (media_card(999, "Unrelated discovery"),))
            else:
                payload = tuple(Rail(
                    "watchlist_" + category, category,
                    (media_card(100 * intent.sequence + offset, label + " " + category),),
                    status="content",
                ) for offset, category in enumerate(("movies", "shows"), 1))
            return Outcome(intent, payload, handle)

        self.coordinator = NocturneOperationCoordinator(
            owner=object(), operations={
                kind: operation for kind in (
                    "watchlist_open", "watchlist_open_manual", "watchlist_refresh", "discovery",
                )
            }, lifecycle=self.lifecycle,
        )
        self.gui = mock.Mock(WindowXML=WindowXML, ListItem=ListItem)
        self.dispatch_calls = []
        self.window = create_window(
            Addon(), providers=Providers(), gui=self.gui,
            operation_coordinator=self.coordinator,
            notification_dispatcher=self.dispatch_calls.append,
        )
        self.window.initialized = True
        self.addCleanup(self.finish)

    def finish(self):
        for release in self.releases.values():
            release.set()
        self.window.close_resources()
        for worker in self.coordinator.workers:
            worker.join(2)
            self.assertFalse(worker.is_alive())

    def begin(self, manual):
        kind = "watchlist_open_manual" if manual else "watchlist_open"
        label = "{0}-{1}".format(kind, self.window._nocturne_sequence + 1)
        self.releases[label] = threading.Event()
        self.window._show_watchlist(manual_refresh=manual)
        self.assertTrue(self.started[label].wait(2), "real worker operation was not entered")
        return label

    def complete(self, label):
        self.releases[label].set()
        sequence = int(label.rsplit("-", 1)[1])
        self.workers[sequence].join(2)
        self.assertFalse(self.workers[sequence].is_alive())
        self.window.onFocus(NOTIFICATION_CONTROL_ID)

    def assert_only_pair(self, label):
        self.assertEqual(self.window.screen, "watchlist")
        self.assertEqual(len(self.window.controller.rails), 2)
        self.assertEqual(
            [[card.title for card in rail.cards] for rail in self.window.controller.rails],
            [[label + " movies"], [label + " shows"]],
        )
        for control_id in (5001, 5002):
            self.assertEqual(self.window.getControl(control_id).size(), 1)
            self.assertTrue(self.window.getControl(control_id).visible)
        self.assertEqual(self.coordinator.pending_count, 0)

    def assert_exact_worker_cleanup(self):
        self.assertEqual(len(self.lifecycle.consumed), len(self.handles))
        self.assertEqual(len(self.lifecycle.acknowledged), len(self.handles))
        for sequence, handle in self.handles.items():
            self.assertEqual(self.lifecycle.consumed.count(handle), 1)
            self.assertEqual(self.lifecycle.acknowledged.count(handle), 1)
            index = self.lifecycle.acknowledged.index(handle)
            self.assertIs(self.lifecycle.acknowledged_threads[index], self.workers[sequence])
            self.assertIsNot(self.lifecycle.acknowledged_threads[index], threading.current_thread())

    def assert_newest_pair_supersedes(self, first_manual):
        first = self.begin(first_manual)
        second = self.begin(not first_manual)
        self.complete(second)
        self.assert_only_pair(second)
        self.complete(first)
        self.assert_only_pair(second)
        self.assertEqual(
            [item.intent.kind for item in self.coordinator.presented_history],
            ["watchlist_open_manual" if not first_manual else "watchlist_open"],
        )
        self.assert_exact_worker_cleanup()

    def test_ordinary_reverse_completion_cannot_replace_newer_manual_pair(self):
        self.assert_newest_pair_supersedes(first_manual=False)

    def test_manual_reverse_completion_cannot_replace_newer_ordinary_pair(self):
        self.assert_newest_pair_supersedes(first_manual=True)

    def test_stale_reverse_terminal_does_not_schedule_gui_notification(self):
        ordinary = self.begin(False)
        manual = self.begin(True)
        self.complete(manual)
        self.assert_only_pair(manual)
        self.assertEqual(self.dispatch_calls, ["Control.SetFocus(59999)"])
        self.complete(ordinary)
        self.assert_only_pair(manual)
        self.assertEqual(
            self.dispatch_calls, ["Control.SetFocus(59999)"],
            "stale worker terminal must not move native focus to the drain control",
        )
        self.assert_exact_worker_cleanup()

    def test_obsolete_open_cannot_replace_part_of_newer_single_category_retry(self):
        ordinary = self.begin(False)
        label = "watchlist_refresh-2"
        self.releases[label] = threading.Event()
        self.window._begin_nocturne_read(
            "watchlist_refresh", ("retry", "movies", "Movies"), (0,),
        )
        self.assertTrue(self.started[label].wait(2))
        self.complete(label)
        self.assertEqual(
            [[card.title for card in rail.cards] for rail in self.window.controller.rails],
            [[label + " retry"], []],
        )
        self.complete(ordinary)
        self.assertEqual(
            [[card.title for card in rail.cards] for rail in self.window.controller.rails],
            [[label + " retry"], []],
        )
        self.assert_exact_worker_cleanup()

    def test_obsolete_single_category_retry_cannot_replace_newer_pair(self):
        label = "watchlist_refresh-1"
        self.releases[label] = threading.Event()
        self.window.screen = "watchlist"
        self.window._reset_rails([
            Rail("watchlist_movies", "Movies", status="error"),
            Rail("watchlist_shows", "Shows", status="content"),
        ])
        self.window._begin_nocturne_read(
            "watchlist_refresh", ("retry", "movies", "Movies"), (0,),
        )
        self.assertTrue(self.started[label].wait(2))
        newest = self.begin(False)
        self.complete(newest)
        self.assert_only_pair(newest)
        self.complete(label)
        self.assert_only_pair(newest)
        self.assert_exact_worker_cleanup()

    def test_unrelated_discovery_read_remains_current_during_pair_supersession(self):
        ordinary = self.begin(False)
        manual = self.begin(True)
        discovery_intent = Intent(50, 1, "discovery", "popular_movies")
        discovery_label = "discovery-50"
        self.releases[discovery_label] = threading.Event()
        self.assertTrue(self.coordinator.start(discovery_intent))
        self.complete(manual)
        self.releases[discovery_label].set()
        self.assertTrue(self.started[discovery_label].wait(2))
        self.workers[50].join(2)
        self.window.onFocus(NOTIFICATION_CONTROL_ID)
        self.complete(ordinary)
        self.assert_only_pair(manual)
        self.assertIn(
            "popular_movies",
            [item.payload_or_symbolic_failure.key for item in self.coordinator.presented_history
             if not isinstance(item.payload_or_symbolic_failure, tuple)],
        )
        self.assert_exact_worker_cleanup()


class NativeNotificationWindow(WindowXML):
    def __init__(self, *args):
        super().__init__(*args)
        self.send_clicks = []

    def SendClick(self, window_id, control_id):
        self.send_clicks.append((window_id, control_id))
        self.onClick(control_id)


class NotificationWindowTests(unittest.TestCase):
    def setUp(self):
        self.gui = mock.Mock(WindowXML=NativeNotificationWindow, ListItem=ListItem)
        self.providers = Providers()
        self.lifecycle = RecordingLifecycle()
        self.dispatch_calls = []
        self.dispatched = threading.Event()
        self.applications = []

    def dispatcher(self, command):
        self.dispatch_calls.append((command, threading.current_thread()))
        self.dispatched.set()

    def test_real_sendclick_and_notification_remain_separate_on_actual_owner_thread(self):
        release = threading.Event()
        started = threading.Event()
        handle = PendingRead("job-window", "waiter-window", "pending")
        outcome_intent = Intent(1, 1, "discovery", "popular_movies")

        def operation(value, cancel):
            started.set()
            release.wait()
            return Outcome(value, Rail("async", "Detached", (media_card(99, "Async"),)), handle)

        coordinator = NocturneOperationCoordinator(
            owner=object(), operations={"discovery": operation}, lifecycle=self.lifecycle,
        )

        def apply_outcome(outcome):
            self.applications.append((threading.current_thread(), outcome))

        window = create_window(
            Addon(), providers=self.providers, gui=self.gui,
            operation_coordinator=coordinator,
            notification_dispatcher=self.dispatcher,
            nocturne_outcome_handler=apply_outcome,
        )
        window.initialized = True  # explicit fixture operator; Home is not part of this notification test
        window._reset_rails([Rail(
            "watchlist_movies", "Movies", (media_card(1, "Alpha"),), status="content",
        )])
        primary = mock.Mock(wraps=window._primary)
        window._primary = primary
        window.setFocusId(1005)
        self.assertTrue(coordinator.start(outcome_intent))
        self.assertTrue(started.wait(1))
        release.set()
        self.assertTrue(self.dispatched.wait(1))
        self.assertEqual(len(self.dispatch_calls), 1)
        self.assertEqual(self.dispatch_calls[0][0], "Control.SetFocus(59999)")
        self.assertIsNot(self.dispatch_calls[0][1], threading.current_thread())
        self.assertEqual(coordinator.gui_thread, threading.current_thread())

        window.SendClick(13000, 1005)
        self.assertEqual(primary.call_count, 1)
        self.assertEqual(window.screen, "files")
        provider_calls = list(self.providers.calls)
        focus_after_actions = mock.Mock(wraps=window._focus_after_actions)
        window._focus_after_actions = focus_after_actions

        window.onFocus(NOTIFICATION_CONTROL_ID)

        self.assertEqual(primary.call_count, 1)
        self.assertEqual(window.send_clicks, [(13000, 1005)])
        self.assertEqual(self.providers.calls, provider_calls)
        self.assertIsNone(window.destination)
        focus_after_actions.assert_not_called()
        self.assertEqual(len(self.applications), 1)
        self.assertIs(self.applications[0][0], threading.current_thread())
        self.assertEqual(self.applications[0][1].intent, outcome_intent)
        self.assertEqual(coordinator.lifecycle_evidence, ())
        self.assertEqual(self.lifecycle.consumed, [handle])
        self.assertEqual(self.lifecycle.acknowledged, [handle])
        self.assertEqual(coordinator.drain(), [])
        window.onClick(NOTIFICATION_CONTROL_ID)
        self.assertEqual(primary.call_count, 1)
        self.assertEqual(window.send_clicks, [(13000, 1005)])
        window.onFocus(NOTIFICATION_CONTROL_ID)
        self.assertEqual(len(self.applications), 1)
        window.close_resources()
        self.assertFalse(any(worker.is_alive() for worker in coordinator.workers))

    def test_notification_without_result_close_and_worker_identity_are_inert(self):
        coordinator = NocturneOperationCoordinator(owner=object(), operations={}, lifecycle=self.lifecycle)
        window = create_window(
            Addon(), providers=self.providers, gui=self.gui,
            operation_coordinator=coordinator,
            notification_dispatcher=self.dispatcher,
            nocturne_outcome_handler=self.applications.append,
        )
        window.doModal()
        primary = mock.Mock(wraps=window._primary)
        window._primary = primary
        window.onFocus(59999)
        window.close_resources()
        window.onFocus(59999)
        self.assertFalse(coordinator.start(Intent(9, 1, "discovery", "movies")))
        primary.assert_not_called()
        self.assertEqual(self.applications, [])
        self.assertEqual(self.dispatch_calls, [])


class NotificationXmlTests(unittest.TestCase):
    def test_only_drain_control_is_added_without_navigation_or_media_wiring(self):
        for filename in ("NetflixHome.xml", "NetflixFontsetHome.xml"):
            with self.subTest(layout=filename):
                path = ROOT / "resources" / "skins" / "default" / "720p" / filename
                root = ET.parse(str(path)).getroot()
                controls = root.findall(".//control[@id='59999']")
                self.assertEqual(len(controls), 1)
                control = controls[0]
                self.assertEqual(control.get("type"), "button")
                self.assertLess(int(control.findtext("posx")), 0)
                self.assertLess(int(control.findtext("posy")), 0)
                self.assertEqual((control.findtext("width"), control.findtext("height")), ("1", "1"))
                for child in control:
                    self.assertNotIn(child.tag, (
                        "label", "onclick", "onfocus", "onleft", "onright",
                        "onup", "ondown", "itemlayout", "focusedlayout",
                    ))
                self.assertEqual(path.read_text(encoding="utf-8").count('id="59999"'), 1)
                self.assertEqual(root.findtext("defaultcontrol"), "2001")


if __name__ == "__main__":
    unittest.main()
