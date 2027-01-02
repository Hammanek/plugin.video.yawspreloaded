"""Nonblocking TMDB client read lifecycle, using the existing service protocol."""

import copy
import hashlib
import itertools
import json
import os
import tempfile
import threading
import unittest

from yawsp_app import tmdb_service_protocol as protocol
from yawsp_app.json_cache import AtomicJsonCache
from yawsp_app.tmdb import TMDBAbortError, TMDBServiceUnavailableError
from yawsp_app.tmdb_service_client import TMDBServiceClient
from yawsp_app.tmdb_service_store import ServiceStateStore
from tests.test_tmdb_service_client import (
    CLAIM,
    EPOCH,
    JOB_ID,
    SCOPE,
    SESSION_BINDING,
    WAITER_ID,
    ScriptedStore,
    Settings,
)


class CandidateStore(ScriptedStore):
    def __init__(self, request, row=None, result=None, candidate=False):
        super().__init__(request, row=row, result=result)
        self.candidate = candidate
        self.forbid_reads = False

    def result_candidate(self, job_id):
        self.calls.append(("candidate", job_id))
        return self.candidate

    def read_wait_result(self, job_id, waiter_id):
        if self.forbid_reads:
            raise AssertionError("pending candidate triggered an authoritative read")
        return super().read_wait_result(job_id, waiter_id)


class LifecycleClientTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.cache = AtomicJsonCache(os.path.join(self.temporary.name, "cache.json"))

    def make_client(self, store, **kwargs):
        return TMDBServiceClient(
            store,
            Settings(),
            self.cache,
            self.cache,
            locale_mapper=lambda: "cs-CZ",
            id_factory=lambda _size: WAITER_ID,
            **kwargs,
        )

    @staticmethod
    def forbidden_blocking_call(*_args, **_kwargs):
        raise AssertionError("blocking read/wait lifecycle was invoked")

    def test_pending_poll_uses_candidate_without_read_wait_or_registration(self):
        request = protocol.catalog_request("popular_movies", "cs-CZ")
        store = CandidateStore(request, candidate=False)
        store.forbid_reads = True

        def forbidden_wait(_seconds):
            raise AssertionError("pending poll invoked the monitor wait")

        client = self.make_client(store, wait_for_abort=forbidden_wait)
        client._read_result = self.forbidden_blocking_call
        client._wait_slice = self.forbidden_blocking_call
        pending = client.begin_read(
            "discovery.catalog",
            {"source": "popular_movies", "language": "cs-CZ"},
        )

        self.assertEqual(tuple(pending), (JOB_ID, WAITER_ID, "pending"))
        self.assertNotIn("synthetic-secret-session", repr(pending))
        self.assertNotIn("callback", repr(pending))
        self.assertIsNone(client.poll_if_terminal(pending))
        self.assertIsNone(client.poll_if_terminal(pending))
        self.assertEqual(
            store.calls,
            [
                ("join", request, WAITER_ID),
                ("candidate", JOB_ID),
                ("candidate", JOB_ID),
            ],
        )

    def test_typed_error_and_duplicate_ack_are_visible_without_double_ack(self):
        request = protocol.catalog_request("popular_movies", "cs-CZ")
        result = protocol.make_result(JOB_ID, "failed", "UNAVAILABLE")
        store = CandidateStore(request, result=result, candidate=True)
        client = self.make_client(store)
        pending = client.begin_read(request, None)

        decoded = client.poll_if_terminal(pending)

        self.assertEqual(decoded.job_id, JOB_ID)
        self.assertEqual(decoded.outcome, "failed")
        self.assertIsNone(decoded.value)
        self.assertEqual(decoded.error, result["error"])
        self.assertIsNot(decoded.error, result["error"])
        self.assertTrue(client.acknowledge_terminal(pending))
        self.assertFalse(client.acknowledge_terminal(pending))
        acknowledgements = [call for call in store.calls if call[0] == "acknowledge"]
        self.assertEqual(acknowledgements, [("acknowledge", JOB_ID, WAITER_ID)])

        legacy_store = CandidateStore(request, result=result, candidate=True)
        legacy = self.make_client(legacy_store)
        legacy._read_result = self.forbidden_blocking_call
        with self.assertRaises(TMDBServiceUnavailableError):
            legacy.run_operation(request)
        self.assertEqual(legacy_store.calls[-1], ("acknowledge", JOB_ID, WAITER_ID))

    def test_duplicate_terminal_and_stale_handle_cannot_consume_or_ack_new_read(self):
        request = protocol.catalog_request("popular_movies", "cs-CZ")
        value = {"rows": [{"title": "one"}]}
        store = CandidateStore(
            request,
            result=protocol.make_result(JOB_ID, "succeeded", value),
            candidate=True,
        )
        client = self.make_client(store)
        first = client.begin_read(request, None)

        decoded = client.poll_if_terminal(first)
        self.assertEqual(decoded.value, value)
        with self.assertRaises(protocol.ProtocolError):
            client.poll_if_terminal(first)
        self.assertTrue(client.acknowledge_terminal(first))
        self.assertFalse(client.acknowledge_terminal(first))

        second = client.begin_read(request, None)
        self.assertEqual(first, second)
        self.assertIsNot(first, second)
        with self.assertRaises(protocol.ProtocolError):
            client.acknowledge_terminal(first)
        self.assertEqual(client.poll_if_terminal(second).value, value)
        self.assertTrue(client.acknowledge_terminal(second))
        acknowledgements = [call for call in store.calls if call[0] == "acknowledge"]
        self.assertEqual(
            acknowledgements,
            [
                ("acknowledge", JOB_ID, WAITER_ID),
                ("acknowledge", JOB_ID, WAITER_ID),
            ],
        )
        client._read_result = self.forbidden_blocking_call
        self.assertEqual(client.run_operation(request), value)


    def test_malformed_candidate_is_not_converted_to_pending_or_success(self):
        request = protocol.catalog_request("popular_movies", "cs-CZ")
        store = CandidateStore(
            request,
            result={"job_id": JOB_ID, "outcome": "queued", "value": {}},
            candidate=True,
        )
        client = self.make_client(store)
        pending = client.begin_read(request, None)

        with self.assertRaises(protocol.ProtocolError):
            client.poll_if_terminal(pending)


class RealStoreLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = self.temporary.name
        self.service = ServiceStateStore(self.root)
        self.assertTrue(self.service.lease.acquire())
        self.service.recover(EPOCH)
        self.service.set_ready(EPOCH)
        self.identifiers = itertools.count(1)
        self.clients = []
        cache = AtomicJsonCache(os.path.join(self.root, "cache.json"))
        self.cache = cache

    def tearDown(self):
        for client in self.clients:
            client.close()
        self.service.lease.release()
        self.temporary.cleanup()

    def make_client(self):
        class TrackedStore(ServiceStateStore):
            def __init__(self, root):
                super().__init__(root)
                self.probes = 0
                self.raw_result_reads = 0

            def result_candidate(self, job_id):
                self.probes += 1
                return super().result_candidate(job_id)

            def _read_result(self, job):
                self.raw_result_reads += 1
                return super()._read_result(job)

        caller = TrackedStore(self.root)
        client = TMDBServiceClient(
            caller,
            Settings(),
            self.cache,
            self.cache,
            locale_mapper=lambda: "cs-CZ",
            id_factory=self.next_identifier,
            wait_for_abort=lambda _seconds: self.fail("poll invoked monitor wait"),
        )
        self.clients.append(client)
        return client

    def next_identifier(self, _size):
        return "%032x" % next(self.identifiers)

    def manifest(self):
        with open(
            os.path.join(self.root, "tmdb_service_state", "manifest.json"),
            encoding="utf-8",
        ) as handle:
            return json.load(handle)

    def complete(self, request, outcome="succeeded", value=None):
        claim = self.service.claim_next(EPOCH, CLAIM)
        self.assertIsNotNone(claim)
        document = protocol.make_result(claim["job_id"], outcome, value)
        self.service.complete(claim, document)
        return document

    def test_concurrent_ack_claims_only_one_fresh_transport_ack(self):
        client = self.make_client()
        request = protocol.catalog_request("popular_movies", "cs-CZ")
        pending = client.begin_read(request, None)
        expected = self.complete(request, value={"rows": []})
        self.assertEqual(client.poll_if_terminal(pending).value, expected["value"])

        entered = threading.Event()
        release = threading.Event()
        self.addCleanup(release.set)
        original_acknowledge = client.store.acknowledge
        attempts = []

        def gated_acknowledge(job_id, waiter_id):
            attempts.append((job_id, waiter_id))
            if len(attempts) == 1:
                entered.set()
                if not release.wait(5):
                    raise AssertionError("timed out waiting to release first ACK")
            return original_acknowledge(job_id, waiter_id)

        client.store.acknowledge = gated_acknowledge
        first_results = []
        first = threading.Thread(
            target=lambda: first_results.append(
                client.acknowledge_terminal(pending)
            )
        )
        first.start()
        try:
            self.assertTrue(entered.wait(5))
            second_result = client.acknowledge_terminal(pending)
        finally:
            release.set()
            first.join(5)
        self.assertFalse(first.is_alive())
        self.assertEqual(first_results, [True])
        self.assertFalse(second_result)
        self.assertEqual(attempts, [(pending.job_id, pending.waiter_id)])
        self.assertEqual(self.manifest()["jobs"][0]["waiters"], [])

    def test_ack_during_candidate_poll_cannot_read_or_consume_fresh_registration(self):
        client = self.make_client()
        request = protocol.catalog_request("popular_movies", "cs-CZ")
        old_pending = client.begin_read(request, None)

        entered = threading.Event()
        release = threading.Event()
        self.addCleanup(release.set)
        original_candidate = client.store.result_candidate
        original_acknowledge = client.store.acknowledge
        acknowledgements = []

        def gated_candidate(job_id):
            original_candidate(job_id)
            entered.set()
            if not release.wait(5):
                raise AssertionError("timed out waiting to release old candidate")
            # A result may be published after a false probe; only the subsequent
            # authoritative store read may classify the terminal.
            return True

        def record_acknowledgement(job_id, waiter_id):
            acknowledgements.append((job_id, waiter_id))
            return original_acknowledge(job_id, waiter_id)

        client.store.result_candidate = gated_candidate
        client.store.acknowledge = record_acknowledgement
        old_results = []

        def poll_old():
            try:
                old_results.append(("decoded", client.poll_if_terminal(old_pending)))
            except Exception as error:
                old_results.append(("error", error))

        old_poll = threading.Thread(target=poll_old)
        old_poll.start()
        new_poll = None
        new_decoded = None
        try:
            self.assertTrue(entered.wait(5))
            self.assertTrue(client.acknowledge_terminal(old_pending))
            client._id_factory = lambda _size: old_pending.waiter_id
            new_pending = client.begin_read(request, None)
            self.assertNotEqual(new_pending.job_id, old_pending.job_id)
            self.assertEqual(new_pending.waiter_id, old_pending.waiter_id)
            self.assertIsNot(new_pending, old_pending)
            value = {"rows": [{"title": "new-registration"}]}
            self.complete(request, value=value)
            client.store.result_candidate = original_candidate
            release.set()
            old_poll.join(5)
            self.assertFalse(old_poll.is_alive())
            new_decoded = client.poll_if_terminal(new_pending)
            with self.assertRaises(protocol.ProtocolError):
                client.poll_if_terminal(new_pending)
            self.assertTrue(client.acknowledge_terminal(new_pending))
            new_poll = new_pending
        finally:
            client.store.result_candidate = original_candidate
            release.set()
            old_poll.join(5)

        self.assertIsNotNone(new_poll)
        self.assertEqual(len(old_results), 1)
        old_kind, old_outcome = old_results[0]
        self.assertEqual(old_kind, "error")
        self.assertIsInstance(old_outcome, protocol.ProtocolError)
        self.assertEqual(client.store.raw_result_reads, 1)
        self.assertEqual(new_decoded.value, {"rows": [{"title": "new-registration"}]})
        self.assertEqual(
            acknowledgements,
            [
                (old_pending.job_id, old_pending.waiter_id),
                (new_poll.job_id, new_poll.waiter_id),
            ],
        )
        self.assertEqual(self.manifest()["jobs"][0]["waiters"], [])

    def test_close_during_candidate_poll_aborts_without_a_authoritative_read(self):
        client = self.make_client()
        request = protocol.catalog_request("popular_movies", "cs-CZ")
        pending = client.begin_read(request, None)
        entered = threading.Event()
        release = threading.Event()
        self.addCleanup(release.set)
        original_candidate = client.store.result_candidate

        def gated_candidate(job_id):
            original_candidate(job_id)
            entered.set()
            if not release.wait(5):
                raise AssertionError("timed out waiting to release closed candidate")
            return True

        client.store.result_candidate = gated_candidate
        outcomes = []

        def poll():
            try:
                outcomes.append(("decoded", client.poll_if_terminal(pending)))
            except Exception as error:
                outcomes.append(("error", error))

        invocation = threading.Thread(target=poll)
        invocation.start()
        try:
            self.assertTrue(entered.wait(5))
            client.close(wait=True)
        finally:
            release.set()
            invocation.join(5)
        self.assertFalse(invocation.is_alive())
        self.assertEqual(len(outcomes), 1)
        self.assertEqual(outcomes[0][0], "error")
        self.assertIsInstance(outcomes[0][1], TMDBAbortError)
        self.assertEqual(client.store.raw_result_reads, 0)
        self.assertTrue(self.service.service_ready())
        self.assertTrue(self.service.lease.acquired)

    def test_terminal_obeys_digest_decode_detachment_and_explicit_ack(self):
        client = self.make_client()
        request = protocol.watchlist_request(SCOPE, 7, False, False, SESSION_BINDING)
        pending = client.begin_read(request, None)

        self.assertIsNone(client.poll_if_terminal(pending))
        self.assertEqual(client.store.probes, 1)
        self.assertEqual(client.store.raw_result_reads, 0)
        value = {"scope": SCOPE, "revision": 3, "generation": 7}
        expected = self.complete(request, value=value)

        decoded = client.poll_if_terminal(pending)

        self.assertEqual(decoded.job_id, pending.job_id)
        self.assertEqual(decoded.outcome, "succeeded")
        self.assertEqual(decoded.value, value)
        self.assertIsNone(decoded.error)
        self.assertEqual(client.store.probes, 2)
        self.assertEqual(client.store.raw_result_reads, 1)
        job = self.manifest()["jobs"][0]
        self.assertEqual(job["request"]["generation"], 7)
        result_path = os.path.join(
            self.root, "tmdb_service_state", job["result_ref"]["path"]
        )
        with open(result_path, "rb") as handle:
            raw = handle.read()
        self.assertEqual(len(raw), job["result_ref"]["bytes"])
        self.assertLessEqual(len(raw), protocol.MAX_RESULT_CANONICAL_BYTES)
        self.assertEqual(
            hashlib.sha256(raw).hexdigest(), job["result_ref"]["digest"]
        )
        self.assertIn(pending.waiter_id, job["waiters"])

        decoded.value["scope"]["account_id"] = "changed"
        self.assertEqual(
            client.store.read_wait_result(pending.job_id, pending.waiter_id),
            expected,
        )
        self.assertTrue(client.acknowledge_terminal(pending))
        self.assertFalse(client.acknowledge_terminal(pending))
        self.assertEqual(self.manifest()["jobs"][0]["waiters"], [])

    def test_digest_mismatch_remains_an_error_not_a_pending_or_typed_success(self):
        client = self.make_client()
        request = protocol.catalog_request("popular_movies", "cs-CZ")
        pending = client.begin_read(request, None)
        self.complete(request, value={"rows": []})
        job = self.manifest()["jobs"][0]
        path = os.path.join(self.root, "tmdb_service_state", job["result_ref"]["path"])
        with open(path, "r+b") as handle:
            handle.write(b" ")

        with self.assertRaises(protocol.ProtocolError):
            client.poll_if_terminal(pending)

    def test_close_detaches_only_this_waiter_and_late_poll_cannot_succeed(self):
        closing = self.make_client()
        remaining = self.make_client()
        request = protocol.catalog_request("popular_movies", "cs-CZ")
        closed_pending = closing.begin_read(request, None)
        live_pending = remaining.begin_read(request, None)
        self.assertEqual(closed_pending.job_id, live_pending.job_id)
        self.assertEqual(len(self.manifest()["jobs"][0]["waiters"]), 2)

        closing.close(wait=True)

        current = self.manifest()["jobs"][0]
        self.assertEqual(current["waiters"], [live_pending.waiter_id])
        self.assertTrue(self.service.service_ready())
        self.assertTrue(self.service.lease.acquired)
        with self.assertRaises(TMDBAbortError):
            closing.poll_if_terminal(closed_pending)
        self.assertFalse(closing.acknowledge_terminal(closed_pending))

        expected = self.complete(request, value={"rows": []})
        decoded = remaining.poll_if_terminal(live_pending)
        self.assertEqual(decoded.value, expected["value"])
        self.assertTrue(remaining.acknowledge_terminal(live_pending))
        self.assertEqual(self.manifest()["jobs"][0]["waiters"], [])
        self.assertTrue(self.service.service_ready())
        self.assertTrue(self.service.lease.acquired)


if __name__ == "__main__":
    unittest.main()
