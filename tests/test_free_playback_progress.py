import os
import tempfile
import threading
import unittest
from dataclasses import FrozenInstanceError

from yawsp_app.free_playback import FreePlaybackCache, FreePlaybackUnsupported
from yawsp_app.free_playback_progress import FreePlaybackProgress
from tests.test_free_playback import (
    BufferWaiter,
    ChunkedResponse,
    EARLY_MP4,
    media_payload,
)


class FakeClock:
    def __init__(self):
        self.value = 0.0

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


class FreePlaybackProgressTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.buffers = []
        self.unblockers = []
        self.clock = FakeClock()

    def tearDown(self):
        for unblock in self.unblockers:
            unblock()
        for buffer in self.buffers:
            buffer.release()
        for buffer in self.buffers:
            self.assertTrue(buffer._cleanup_done.wait(2))

    def response(self, chunks, **kwargs):
        result = ChunkedResponse(chunks, clock=self.clock, **kwargs)
        self.unblockers.append(result.unblock)
        return result

    def cache(self):
        return FreePlaybackCache(
            os.path.join(self.tempdir.name, "cache"), monotonic=self.clock,
        )

    def record(self, buffer):
        snapshots = []
        lock_ownership = []

        def publish(snapshot):
            snapshots.append(snapshot)
            lock_ownership.append(buffer._condition._lock._is_owned())

        return snapshots, lock_ownership, publish

    def test_adaptive_readiness_uses_measured_deficit_and_estimate(self):
        payload = media_payload("avi", 2_000_000)
        measured = __import__("threading").Event()
        tail = __import__("threading").Event()
        chunks = (payload[:4096], payload[4096:500_000], payload[500_000:900_000], payload[900_000:])
        response = self.response(
            list(chunks), declared_length=len(payload), gates={2: measured, 3: tail},
            advances={1: 12.5, 2: 10.0},
        )
        buffer = self.cache().create("avi", lambda: response, bitrate_bps=400_000)
        self.buffers.append(buffer)
        snapshots, lock_ownership, publish = self.record(buffer)

        buffer.start()
        waiter = BufferWaiter(buffer, progress=publish).start()
        self.assertTrue(response.after_chunk[1].wait(2))

        self.assertFalse(waiter.done.is_set())
        estimated = [item for item in snapshots if item.phase == "estimated"]
        self.assertTrue(estimated)
        latest = estimated[-1]
        self.assertEqual(latest.durable_bytes, 500_000)
        self.assertEqual(latest.total_bytes, 2_000_000)
        self.assertEqual(latest.required_bytes, 913_108)
        self.assertAlmostEqual(latest.remaining_seconds, 10.41300332322385)

        measured.set()
        self.assertTrue(response.after_chunk[2].wait(2))
        self.assertTrue(waiter.done.wait(2))
        self.assertIsNone(waiter.error)
        self.assertFalse(tail.is_set())
        self.assertEqual(snapshots[-1].phase, "ready")
        self.assertEqual(snapshots[-1].remaining_seconds, 0.0)
        self.assertEqual(lock_ownership, [False] * len(lock_ownership))
        for snapshot in snapshots:
            if snapshot.total_bytes is None:
                self.assertIsNone(snapshot.required_bytes)
                self.assertIsNone(snapshot.remaining_seconds)
                continue
            self.assertLessEqual(snapshot.durable_bytes, snapshot.total_bytes)
            if snapshot.required_bytes is not None:
                self.assertLessEqual(snapshot.required_bytes, snapshot.total_bytes)
        with self.assertRaises(FrozenInstanceError):
            snapshots[-1].phase = "changed"

    def test_missing_or_invalid_bitrate_rejects_before_requesting_media(self):
        for bitrate in (None, True, False, 0, -1, "400000", float("nan"), float("inf")):
            with self.subTest(bitrate=bitrate):
                calls = []
                buffer = self.cache().create(
                    "avi", lambda: calls.append(True), bitrate_bps=bitrate,
                )
                self.buffers.append(buffer)
                buffer.start()
                waiter = BufferWaiter(buffer).start()
                self.assertTrue(waiter.done.wait(2))
                self.assertIsInstance(waiter.error, FreePlaybackUnsupported)
                self.assertIsNone(waiter.path)
                self.assertEqual(calls, [])
                self.assertFalse(os.path.exists(os.path.dirname(buffer.path)))

    def test_missing_content_length_rejects_without_filesystem_or_percentage(self):
        payload = media_payload("avi", 8192)
        response = self.response([payload[:4096], payload[4096:]])
        buffer = self.cache().create("avi", lambda: response, bitrate_bps=400_000)
        self.buffers.append(buffer)
        snapshots, unused, publish = self.record(buffer)
        buffer.start()
        waiter = BufferWaiter(buffer, progress=publish).start()

        self.assertTrue(waiter.done.wait(2))
        self.assertIsInstance(waiter.error, FreePlaybackUnsupported)
        self.assertIsNone(waiter.path)
        self.assertFalse(os.path.exists(os.path.dirname(buffer.path)))
        self.assertFalse(response.requested_chunk_sizes)
        self.assertEqual([snapshot.phase for snapshot in snapshots], ["measuring"])
        for snapshot in snapshots:
            self.assertIsNone(snapshot.total_bytes)
            self.assertIsNone(snapshot.required_bytes)
            self.assertIsNone(snapshot.remaining_seconds)
        buffer.release()
        self.assertTrue(buffer._cleanup_done.wait(2))
        self.assertFalse(os.path.exists(os.path.dirname(os.path.dirname(buffer.path))))

    def test_zero_or_stalled_rate_never_produces_a_deadline(self):
        finish = __import__("threading").Event()
        response = self.response(
            [EARLY_MP4, b"tail"], declared_length=len(EARLY_MP4) + 4,
            gates={1: finish},
        )
        buffer = self.cache().create("mp4", lambda: response, bitrate_bps=800)
        self.buffers.append(buffer)
        snapshots, unused, publish = self.record(buffer)
        buffer.start()
        waiter = BufferWaiter(buffer, progress=publish).start()

        self.assertTrue(response.after_chunk[0].wait(2))
        self.assertFalse(waiter.done.is_set())
        measuring = [item for item in snapshots if item.phase == "measuring"]
        self.assertTrue(measuring)
        self.assertIsNone(measuring[-1].required_bytes)
        self.assertIsNone(measuring[-1].remaining_seconds)
        finish.set()

    def test_sparse_download_rejects_when_reserve_reaches_the_whole_file(self):
        payload = media_payload("avi", 4_000_000)
        finish = __import__("threading").Event()
        response = self.response(
            [payload[:50_000], payload[50_000:60_000], payload[60_000:]],
            declared_length=len(payload), advances={0: 1.0, 1: 60.0}, gates={2: finish},
        )
        buffer = self.cache().create("avi", lambda: response, bitrate_bps=80_000)
        self.buffers.append(buffer)
        snapshots, unused, publish = self.record(buffer)
        buffer.start()
        waiter = BufferWaiter(buffer, progress=publish).start()

        self.assertTrue(waiter.done.wait(2))
        self.assertIsInstance(waiter.error, FreePlaybackUnsupported)
        self.assertIsNone(waiter.path)
        self.assertFalse(finish.is_set())
        self.assertTrue(all(snapshot.phase != "ready" for snapshot in snapshots))
        buffer.release()
        self.assertTrue(buffer._cleanup_done.wait(2))
        self.assertFalse(os.path.exists(os.path.dirname(buffer.path)))

    def test_slowdown_after_valid_handoff_keeps_downloading_under_the_lease(self):
        payload = media_payload("avi", 2_000_000)
        finish = threading.Event()
        response = self.response(
            [payload[:500_000], payload[500_000:600_000], payload[600_000:]],
            declared_length=len(payload), advances={0: 1.0, 1: 60.0}, gates={2: finish},
        )
        buffer = self.cache().create("avi", lambda: response, bitrate_bps=400_000)
        self.buffers.append(buffer)
        buffer.start()
        waiter = BufferWaiter(buffer).start()

        self.assertTrue(waiter.done.wait(2))
        self.assertIsNone(waiter.error)
        self.assertTrue(response.after_chunk[1].wait(2))
        with buffer._condition:
            self.assertEqual(buffer._state, "ready")
        self.assertEqual(os.path.getsize(waiter.path), 600_000)
        finish.set()
        buffer.release()
        self.assertTrue(buffer._cleanup_done.wait(2))
        self.assertFalse(os.path.exists(waiter.path))

    def test_recent_slow_window_conservatively_lengthens_the_estimate(self):
        payload = media_payload("avi", 2_000_000)
        finish = __import__("threading").Event()
        response = self.response(
            [payload[:400_000], payload[400_000:600_000], payload[600_000:]],
            declared_length=len(payload), advances={0: 1.0, 1: 5.0}, gates={2: finish},
        )
        buffer = self.cache().create("avi", lambda: response, bitrate_bps=400_000)
        self.buffers.append(buffer)
        snapshots, unused, publish = self.record(buffer)
        buffer.start()
        BufferWaiter(buffer, progress=publish).start()

        self.assertTrue(response.after_chunk[1].wait(2))
        self.assertEqual(snapshots[-1].phase, "estimated")
        self.assertEqual(snapshots[-1].required_bytes, 900_000)
        self.assertAlmostEqual(snapshots[-1].remaining_seconds, 7.5)
        finish.set()
    def test_blocked_initial_callback_cannot_publish_behind_newer_progress(self):
        buffer = self.cache().create("avi", lambda: None, bitrate_bps=800_000)
        self.buffers.append(buffer)
        initial_entered = threading.Event()
        release_initial = threading.Event()
        newer_entered = threading.Event()
        self.addCleanup(release_initial.set)
        phases = []

        def publish(snapshot):
            if snapshot.phase == "measuring":
                initial_entered.set()
                release_initial.wait(2)
            else:
                newer_entered.set()
            phases.append(snapshot.phase)

        with buffer._condition:
            buffer._progress_callback = publish
        older = threading.Thread(target=lambda: buffer._emit_progress(force=True))
        older.start()
        self.assertTrue(initial_entered.wait(2))

        # A valid later snapshot becomes available while the initial callback is blocked.
        with buffer._condition:
            buffer._state = "ready"
            buffer._durable_bytes = 4096
            buffer._total_bytes = 8192
            buffer._required_bytes = 819
            buffer._remaining_seconds = 0.0
            buffer._progress_phase = "ready"
        newer = threading.Thread(target=lambda: buffer._emit_progress(force=True))
        newer.start()
        self.assertFalse(newer_entered.wait(0.1), "Newer callback overtook blocked initial callback")

        release_initial.set()
        older.join(2)
        newer.join(2)
        self.assertFalse(older.is_alive())
        self.assertFalse(newer.is_alive())
        self.assertEqual(phases, ["measuring", "ready"])


if __name__ == "__main__":
    unittest.main()
