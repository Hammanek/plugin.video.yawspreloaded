import os
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import uuid
from unittest import mock

from yawsp_app.free_playback import (
    FreePlaybackCache,
    FreePlaybackCancelled,
    FreePlaybackError,
    FreePlaybackUnsupported,
    _remove_marked_directory,
)
from yawsp_app.tmdb_service_store import _new_lock


SECRET_URL = "https://user:secret@example.invalid/private?token=secret"
FTYP = b"\x00\x00\x00\x10ftypisom\x00\x00\x00\x00"
MOOV = b"\x00\x00\x00\x0cmoovabcd"
EARLY_MP4 = FTYP + MOOV
MP4_WITHOUT_MOOV = FTYP + b"\x00\x00\x00\x0cmdatabcd"
MKV_PREFIX = b"\x1a\x45\xdf\xa3\x93B\x82\x88matroska"
AVI_PREFIX = b"RIFF\x24\x00\x00\x00AVI LIST"
OWNER_MARKER = ".yawsp-free-playback-owner"


def write_owner_marker(directory, identifier):
    with open(os.path.join(directory, OWNER_MARKER), "wb") as marker:
        marker.write("yawsp-free-playback-v1:{0}\n".format(identifier).encode("ascii"))


def media_payload(media_type, size=8192):
    if media_type == "mkv":
        prefix = MKV_PREFIX
    else:
        prefix = AVI_PREFIX
    return prefix + bytes((value % 251 for value in range(size - len(prefix))))


def incremental_clock():
    current = [0.0]

    def tick():
        current[0] += 0.001
        return current[0]

    return tick


class FakeSession:
    def __init__(self, close_gate=None):
        self.close_calls = 0
        self.close_gate = close_gate
        self.close_entered = threading.Event()
        self.closed = threading.Event()
        self.close_thread_ids = []

    def close(self):
        self.close_calls += 1
        self.close_thread_ids.append(threading.get_ident())
        self.close_entered.set()
        if self.close_gate is not None:
            self.close_gate.wait()
        self.closed.set()


class ChunkedResponse:
    def __init__(
        self,
        chunks,
        declared_length=None,
        status_code=200,
        gates=None,
        stream_error=None,
        close_gate=None,
        clock=None,
        advances=None,
    ):
        self.chunks = list(chunks)
        self.headers = {}
        if declared_length is not None:
            self.headers["Content-Length"] = str(declared_length)
        self.status_code = status_code
        self.gates = gates or {}
        self.stream_error = stream_error
        self.session = FakeSession()
        self.clock = clock
        self.advances = advances or {}
        self.raise_for_status_calls = 0
        self.close_calls = 0
        self.close_gate = close_gate
        self.close_entered = threading.Event()
        self.close_thread_ids = []
        self.closed = threading.Event()
        self.entered = threading.Event()
        self.after_chunk = {index: threading.Event() for index in range(len(chunks))}
        self.requested_chunk_sizes = []

    @property
    def url(self):
        return SECRET_URL

    def raise_for_status(self):
        self.raise_for_status_calls += 1
        self.entered.set()
        if self.status_code >= 400:
            raise RuntimeError("HTTP failure for " + SECRET_URL)

    def iter_content(self, chunk_size):
        self.requested_chunk_sizes.append(chunk_size)
        for index, chunk in enumerate(self.chunks):
            gate = self.gates.get(index)
            if gate is not None:
                gate.wait()
            if self.closed.is_set():
                raise RuntimeError("response closed")
            if self.clock is not None and index in self.advances:
                self.clock.advance(self.advances[index])
            yield chunk
            self.after_chunk[index].set()
        if self.stream_error is not None:
            raise self.stream_error

    def close(self):
        self.close_calls += 1
        self.close_thread_ids.append(threading.get_ident())
        self.close_entered.set()
        if self.close_gate is not None:
            self.close_gate.wait()
        self.closed.set()

    def unblock(self):
        for gate in self.gates.values():
            gate.set()


class SyntheticWrite:
    def __init__(self, result):
        self.result = result
        self.flush_calls = 0
        self.close_calls = 0

    def write(self, data):
        if self.result == "short":
            return len(data) - 1
        return self.result

    def flush(self):
        self.flush_calls += 1

    def fileno(self):
        raise OSError("synthetic output has no descriptor")

    def close(self):
        self.close_calls += 1


class BufferWaiter:
    def __init__(self, buffer, cancel=None, progress=None):
        self.buffer = buffer
        self.cancel = cancel
        self.progress = progress
        self.done = threading.Event()
        self.path = None
        self.error = None
        self.thread = threading.Thread(target=self.run, daemon=True)

    def start(self):
        self.thread.start()
        return self

    def run(self):
        try:
            if self.progress is None:
                self.path = self.buffer.wait_ready(cancel=self.cancel)
            else:
                self.path = self.buffer.wait_ready(cancel=self.cancel, progress=self.progress)
        except Exception as error:
            self.error = error
        finally:
            self.done.set()


class FreePlaybackTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.cache_number = 0
        self.buffers = []
        self.unblockers = []

    def tearDown(self):
        for unblock in self.unblockers:
            unblock()
        for buffer in self.buffers:
            buffer.release()
        for buffer in self.buffers:
            self.assertTrue(
                buffer._cleanup_done.wait(2), "buffer cleanup did not quiesce"
            )

    def make_cache(self, **kwargs):
        self.cache_number += 1
        root = os.path.join(self.tempdir.name, "cache-{0}".format(self.cache_number))
        return FreePlaybackCache(root, **kwargs)

    def make_buffer(self, response, media_type="mkv", cache=None, bitrate_bps=0.8):
        cache = cache or self.make_cache(monotonic=incremental_clock())
        # Tiny synthetic streams keep the ten-second reserve below these
        # legacy fixtures' first chunks; adaptive behavior has dedicated tests.
        buffer = cache.create(media_type, lambda: response, bitrate_bps=bitrate_bps)
        self.buffers.append(buffer)
        if hasattr(response, "unblock"):
            self.unblockers.append(response.unblock)
        return buffer

    def wait_for(self, buffer, cancel=None):
        waiter = BufferWaiter(buffer, cancel).start()
        self.assertTrue(waiter.done.wait(2), "readiness waiter did not wake")
        return waiter

    def wait_error(self, buffer, error_type=FreePlaybackError, cancel=None):
        waiter = self.wait_for(buffer, cancel)
        self.assertIsNone(waiter.path)
        self.assertIsInstance(waiter.error, error_type)
        return waiter.error

    def wait_cleanup(self, buffer):
        self.assertTrue(buffer._cleanup_done.wait(2), "cleanup did not complete")
        self.assertTrue(buffer.cleanup_complete)

    def test_http_status_is_validated_before_any_filesystem_effect(self):
        response = ChunkedResponse([b"forbidden"], status_code=403)
        buffer = self.make_buffer(response, "avi")

        buffer.start()
        error = self.wait_error(buffer)

        self.assertNotIn(SECRET_URL, str(error))
        self.assertEqual(response.raise_for_status_calls, 1)
        self.assertEqual(response.close_calls, 1)
        self.assertEqual(response.session.close_calls, 1)
        self.assertFalse(os.path.exists(cache_root(buffer)))
        buffer.release()
        self.wait_cleanup(buffer)

    def test_factory_takes_no_request_arguments_and_handoff_is_owned_local_file(self):
        response = ChunkedResponse(
            [EARLY_MP4], declared_length=len(EARLY_MP4)
        )
        calls = []

        def response_factory():
            calls.append({})
            return response

        cache = self.make_cache()
        buffer = cache.create(" .MP4 ", response_factory, bitrate_bps=0.8)
        self.buffers.append(buffer)

        self.assertIs(buffer.start(), buffer)
        waiter = self.wait_for(buffer)

        self.assertIsNone(waiter.error)
        self.assertEqual(calls, [{}])
        self.assertTrue(os.path.isfile(waiter.path))
        self.assertTrue(waiter.path.endswith(".mp4"))
        self.assertFalse(waiter.path.startswith(("http:", "https:")))
        identifier = os.path.basename(os.path.dirname(waiter.path))
        self.assertEqual(uuid.UUID(identifier).hex, identifier)
        with open(waiter.path, "rb") as downloaded:
            self.assertEqual(downloaded.read(), EARLY_MP4)
        self.assertEqual(response.requested_chunk_sizes, [256 * 1024])
        self.assertEqual(response.close_calls, 1)
        self.assertEqual(response.session.close_calls, 1)
        buffer.release()
        self.wait_cleanup(buffer)
        self.assertEqual(response.close_calls, 1)
        self.assertEqual(response.session.close_calls, 1)

    def test_mp4_hands_off_after_complete_moov_before_end_of_stream(self):
        second_chunk = threading.Event()
        response = ChunkedResponse(
            [EARLY_MP4, b"remaining-mdat"],
            declared_length=len(EARLY_MP4) + 14,
            gates={1: second_chunk},
        )
        buffer = self.make_buffer(response, "mp4")

        buffer.start()
        waiter = self.wait_for(buffer)

        self.assertIsNone(waiter.error)
        self.assertTrue(os.path.isfile(waiter.path))
        self.assertFalse(second_chunk.is_set())
        self.assertFalse(buffer.cleanup_complete)

    def test_mp4_without_early_moov_is_rejected_without_declared_completion(self):
        finish = threading.Event()
        cutoff = len(MP4_WITHOUT_MOOV) - 4
        response = ChunkedResponse(
            [MP4_WITHOUT_MOOV[:cutoff], MP4_WITHOUT_MOOV[cutoff:]],
            declared_length=len(MP4_WITHOUT_MOOV),
            gates={1: finish},
        )
        buffer = self.make_buffer(response, "mp4")
        buffer.start()
        self.wait_error(buffer, FreePlaybackUnsupported)
        self.assertFalse(finish.is_set(), "Rejection must not require the remaining media")
        buffer.release()
        self.wait_cleanup(buffer)
        self.assertFalse(os.path.exists(os.path.dirname(buffer.path)))

    def test_mkv_is_rejected_before_requesting_media(self):
        factory_calls = []
        buffer = self.make_cache().create(
            "mkv", lambda: factory_calls.append(True), bitrate_bps=800_000,
        )
        self.buffers.append(buffer)
        buffer.start()
        self.wait_error(buffer, FreePlaybackUnsupported)
        self.assertEqual(factory_calls, [])
        buffer.release()
        self.wait_cleanup(buffer)
        self.assertFalse(os.path.exists(os.path.dirname(buffer.path)))

    def test_html_success_response_is_rejected_before_player_handoff(self):
        payload = b"<!DOCTYPE html><html><body>UNKNOWN</body></html>"
        response = ChunkedResponse([payload], declared_length=len(payload))
        buffer = self.make_buffer(response, "mp4")

        buffer.start()
        error = self.wait_error(buffer)

        buffer.release()
        self.wait_cleanup(buffer)
        self.assertFalse(os.path.exists(buffer.path))

    def test_short_zero_and_negative_writes_fail_closed(self):
        for result in ("short", 0, -1):
            with self.subTest(result=result):
                response = ChunkedResponse(
                    [MP4_WITHOUT_MOOV], declared_length=len(MP4_WITHOUT_MOOV)
                )
                buffer = self.make_buffer(response, "mp4")
                output = SyntheticWrite(result)
                with mock.patch(
                    "yawsp_app.free_playback.open", create=True, return_value=output
                ):
                    buffer.start()
                    self.wait_error(buffer)
                self.assertEqual(output.close_calls, 1)
                self.assertEqual(response.close_calls, 1)
                buffer.release()
                self.wait_cleanup(buffer)

    def test_declared_length_mismatch_and_early_eof_never_become_ready(self):
        cases = (
            (AVI_PREFIX + b"short", 4096),
            (AVI_PREFIX + b"overlong", 4),
        )
        for payload, declared_length in cases:
            with self.subTest(declared_length=declared_length):
                response = ChunkedResponse([payload], declared_length=declared_length)
                buffer = self.make_buffer(response, "avi")
                buffer.start()
                self.wait_error(buffer)
                buffer.release()
                self.wait_cleanup(buffer)

    def test_readiness_waiter_wakes_on_late_producer_error(self):
        fail = threading.Event()
        response = ChunkedResponse(
            [AVI_PREFIX],
            declared_length=8192,
            gates={0: fail},
            stream_error=RuntimeError("stream failed: " + SECRET_URL),
        )
        buffer = self.make_buffer(response, "avi")
        buffer.start()
        waiter = BufferWaiter(buffer).start()
        self.assertTrue(response.entered.wait(2))
        self.assertFalse(waiter.done.is_set())

        fail.set()
        self.assertTrue(waiter.done.wait(2))

        self.assertIsInstance(waiter.error, FreePlaybackError)
        self.assertNotIn(SECRET_URL, str(waiter.error))
        self.assertEqual(response.close_calls, 1)

    def test_cancellation_wakes_waiter_releases_producer_and_never_returns_path(self):
        first_chunk = threading.Event()
        response = ChunkedResponse(
            [EARLY_MP4], declared_length=len(EARLY_MP4), gates={0: first_chunk}
        )
        buffer = self.make_buffer(response, "mp4")
        cancel = threading.Event()
        buffer.start()
        waiter = BufferWaiter(buffer, cancel).start()
        self.assertTrue(response.entered.wait(2))

        cancel.set()
        self.assertTrue(waiter.done.wait(2))
        first_chunk.set()
        self.wait_cleanup(buffer)

        self.assertIsInstance(waiter.error, FreePlaybackCancelled)
        self.assertIsNone(waiter.path)
        self.assertEqual(response.close_calls, 1)
        self.assertFalse(os.path.exists(buffer.path))

    def test_release_waits_for_producer_quiescence_before_removing_owned_tree(self):
        allow_iterator_exit = threading.Event()
        response = ChunkedResponse(
            [EARLY_MP4, b"tail"],
            declared_length=len(EARLY_MP4) + 4,
            gates={1: allow_iterator_exit},
        )
        buffer = self.make_buffer(response, "mp4")
        unrelated = os.path.join(cache_root(buffer), "not-a-buffer.txt")
        os.makedirs(cache_root(buffer))
        with open(unrelated, "wb") as user_file:
            user_file.write(b"keep")
        buffer.start()
        waiter = self.wait_for(buffer)
        owned_directory = os.path.dirname(waiter.path)

        buffer.release()
        buffer.release()

        self.assertTrue(response.closed.wait(2))
        self.assertTrue(response.session.closed.wait(2))
        self.assertEqual(response.close_calls, 1)
        self.assertEqual(response.session.close_calls, 1)
        self.assertFalse(buffer.cleanup_complete)
        self.assertTrue(os.path.exists(waiter.path))
        allow_iterator_exit.set()
        self.wait_cleanup(buffer)
        self.assertFalse(os.path.exists(owned_directory))
        self.assertTrue(os.path.isfile(unrelated))
        buffer.release()
        self.assertEqual(response.close_calls, 1)
        self.assertEqual(response.session.close_calls, 1)

    def test_release_returns_while_response_or_session_close_is_blocked(self):
        for blocked_handle in ("response", "session"):
            with self.subTest(blocked_handle=blocked_handle):
                close_gate = threading.Event()
                iterator_gate = threading.Event()
                response = ChunkedResponse(
                    [EARLY_MP4, b"tail"],
                    declared_length=len(EARLY_MP4) + 4,
                    gates={1: iterator_gate},
                    close_gate=close_gate if blocked_handle == "response" else None,
                )
                if blocked_handle == "session":
                    response.session.close_gate = close_gate
                blocked_close = (
                    response if blocked_handle == "response" else response.session
                )
                buffer = self.make_buffer(response, "mp4")
                self.unblockers.extend((close_gate.set, iterator_gate.set))
                buffer.start()
                self.wait_for(buffer)
                release_returned = threading.Event()
                release_thread_ids = []

                def release():
                    release_thread_ids.append(threading.get_ident())
                    buffer.release()
                    release_returned.set()

                threading.Thread(target=release, daemon=True).start()
                self.assertTrue(blocked_close.close_entered.wait(2))
                self.assertTrue(
                    release_returned.wait(2), "release waited for blocking close"
                )
                self.assertNotEqual(blocked_close.close_thread_ids, release_thread_ids)
                self.assertFalse(buffer.cleanup_complete)

                close_gate.set()
                iterator_gate.set()
                self.wait_cleanup(buffer)
                self.assertEqual(response.close_calls, 1)
                self.assertEqual(response.session.close_calls, 1)

    def test_release_preserves_directory_when_generated_marker_is_invalid(self):
        response = ChunkedResponse(
            [EARLY_MP4], declared_length=len(EARLY_MP4)
        )
        buffer = self.make_buffer(response, "mp4")
        buffer.start()
        waiter = self.wait_for(buffer)
        owned_directory = os.path.dirname(waiter.path)
        user_file = os.path.join(owned_directory, "user.keep")
        with open(user_file, "wb") as output:
            output.write(b"keep")
        descriptor = buffer._owner_lease._descriptor
        os.ftruncate(descriptor, 0)
        os.lseek(descriptor, 0, os.SEEK_SET)
        os.write(descriptor, b"invalid")

        buffer.release()
        self.wait_cleanup(buffer)

        self.assertTrue(os.path.isdir(owned_directory))
        self.assertTrue(os.path.isfile(user_file))
        with open(user_file, "rb") as preserved:
            self.assertEqual(preserved.read(), b"keep")

    def test_release_before_first_byte_is_asynchronous_and_wakes_waiter(self):
        first_chunk = threading.Event()
        response = ChunkedResponse(
            [EARLY_MP4], declared_length=len(EARLY_MP4), gates={0: first_chunk}
        )
        buffer = self.make_buffer(response, "mp4")
        buffer.start()
        waiter = BufferWaiter(buffer).start()
        self.assertTrue(response.entered.wait(2))
        release_returned = threading.Event()

        def release():
            buffer.release()
            release_returned.set()

        threading.Thread(target=release, daemon=True).start()
        self.assertTrue(release_returned.wait(2))
        self.assertTrue(waiter.done.wait(2))
        self.assertIsInstance(waiter.error, FreePlaybackCancelled)
        self.assertIsNone(waiter.path)

        first_chunk.set()
        self.wait_cleanup(buffer)
        self.assertFalse(os.path.exists(os.path.dirname(buffer.path)))

    def test_blocked_response_request_does_not_block_release_or_leak_reservation(self):
        cache = self.make_cache()
        factory_entered = threading.Event()
        finish_factory = threading.Event()
        response = ChunkedResponse([], declared_length=0)

        def response_factory():
            factory_entered.set()
            finish_factory.wait()
            return response

        buffer = cache.create("avi", response_factory, bitrate_bps=0.8)
        self.buffers.append(buffer)
        self.unblockers.append(finish_factory.set)
        buffer.start()
        self.assertTrue(factory_entered.wait(2))
        release_returned = threading.Event()

        def release():
            buffer.release()
            release_returned.set()

        threading.Thread(target=release, daemon=True).start()
        self.assertTrue(release_returned.wait(2))
        self.assertFalse(buffer.cleanup_complete)
        rejected_factory_calls = []
        with self.assertRaises(FreePlaybackError):
            cache.create("mkv", lambda: rejected_factory_calls.append(True))
        self.assertEqual(rejected_factory_calls, [])

        finish_factory.set()
        self.wait_cleanup(buffer)
        self.assertEqual(response.close_calls, 1)
        self.assertEqual(response.session.close_calls, 1)
        replacement = cache.create("mkv", lambda: ChunkedResponse([]))
        self.buffers.append(replacement)
        replacement.release()
        self.wait_cleanup(replacement)

    def test_release_after_producer_start_failure_cleans_without_thread_error(self):
        response = ChunkedResponse([MP4_WITHOUT_MOOV])
        buffer = self.make_buffer(response, "mp4")
        thread_errors = []
        with mock.patch(
            "yawsp_app.free_playback.threading.excepthook", new=thread_errors.append
        ):
            with mock.patch(
                "yawsp_app.free_playback.threading.Thread.start",
                side_effect=RuntimeError(SECRET_URL),
            ):
                with self.assertRaises(FreePlaybackError) as raised:
                    buffer.start()
            self.assertNotIn(SECRET_URL, str(raised.exception))

            buffer.release()
            self.wait_cleanup(buffer)

        self.assertEqual(thread_errors, [])
        self.assertEqual(response.close_calls, 0)

    def test_uuid_collision_preserves_preexisting_directory_on_release(self):
        cache = self.make_cache()
        os.makedirs(cache._root)
        identifier = uuid.UUID(int=7).hex
        existing_directory = os.path.join(cache._root, identifier)
        os.makedirs(existing_directory)
        user_file = os.path.join(existing_directory, "user.keep")
        with open(user_file, "wb") as output:
            output.write(b"keep")
        response = ChunkedResponse(
            [MP4_WITHOUT_MOOV], declared_length=len(MP4_WITHOUT_MOOV)
        )
        with mock.patch(
            "yawsp_app.free_playback.uuid.uuid4",
            return_value=uuid.UUID(identifier),
        ):
            buffer = cache.create("mp4", lambda: response, bitrate_bps=0.8)
        self.buffers.append(buffer)

        buffer.start()
        self.wait_error(buffer)
        buffer.release()
        self.wait_cleanup(buffer)

        self.assertTrue(os.path.isdir(existing_directory))
        self.assertTrue(os.path.isfile(user_file))
        with open(user_file, "rb") as preserved:
            self.assertEqual(preserved.read(), b"keep")
        self.assertEqual(response.close_calls, 1)

    def test_cleanup_completion_is_published_after_reservation_release(self):
        cache = self.make_cache()
        buffer = cache.create("mkv", lambda: ChunkedResponse([]))
        self.buffers.append(buffer)
        active_at_publication = []
        original_set = buffer._cleanup_done.set

        def observe_publication():
            with cache._condition:
                active_at_publication.append(cache._active)
            original_set()

        buffer._cleanup_done.set = observe_publication
        buffer.release()
        self.wait_cleanup(buffer)

        self.assertEqual(active_at_publication, [None])
        replacement = cache.create("mkv", lambda: ChunkedResponse([]))
        self.buffers.append(replacement)
        replacement.release()
        self.wait_cleanup(replacement)

    def test_cleanup_thread_start_failures_release_reservation_without_raising(self):
        for failure_point in ("constructor", "start"):
            with self.subTest(failure_point=failure_point):
                cache = self.make_cache()
                buffer = cache.create("mkv", lambda: ChunkedResponse([]))
                self.buffers.append(buffer)
                target = (
                    "yawsp_app.free_playback.threading.Thread"
                    if failure_point == "constructor"
                    else "yawsp_app.free_playback.threading.Thread.start"
                )
                with mock.patch(target, side_effect=RuntimeError(SECRET_URL)):
                    buffer.release()
                self.wait_cleanup(buffer)

                replacement = cache.create("mkv", lambda: ChunkedResponse([]))
                self.buffers.append(replacement)
                replacement.release()
                self.wait_cleanup(replacement)

    def test_cleanup_start_failure_with_live_stream_never_blocks_release_caller(self):
        for failure_point in ("constructor", "start"):
            for blocked_handle in ("response", "session"):
                with self.subTest(
                    failure_point=failure_point, blocked_handle=blocked_handle
                ):
                    close_gate = threading.Event()
                    iterator_gate = threading.Event()
                    response = ChunkedResponse(
                        [EARLY_MP4, b"tail"],
                        declared_length=len(EARLY_MP4) + 4,
                        gates={1: iterator_gate},
                        close_gate=(
                            close_gate if blocked_handle == "response" else None
                        ),
                    )
                    if blocked_handle == "session":
                        response.session.close_gate = close_gate
                    blocked_close = (
                        response if blocked_handle == "response" else response.session
                    )
                    buffer = self.make_buffer(response, "mp4")
                    self.unblockers.extend((close_gate.set, iterator_gate.set))
                    buffer.start()
                    waiter = self.wait_for(buffer)
                    owned_directory = os.path.dirname(waiter.path)
                    release_returned = threading.Event()
                    begin_release = threading.Event()
                    release_thread_ids = []
                    target = (
                        "yawsp_app.free_playback.threading.Thread"
                        if failure_point == "constructor"
                        else "yawsp_app.free_playback.threading.Thread.start"
                    )

                    def release():
                        release_thread_ids.append(threading.get_ident())
                        begin_release.wait()
                        buffer.release()
                        release_returned.set()

                    release_thread = threading.Thread(target=release, daemon=True)
                    release_thread.start()
                    with mock.patch(target, side_effect=RuntimeError(SECRET_URL)):
                        begin_release.set()
                        self.assertTrue(
                            release_returned.wait(2),
                            "release called blocking close or joined its producer",
                        )
                        self.assertFalse(
                            blocked_close.close_entered.is_set(),
                            "cleanup-start fallback invoked close on the caller",
                        )
                        self.assertFalse(buffer.cleanup_complete)

                    iterator_gate.set()
                    self.assertTrue(blocked_close.close_entered.wait(2))
                    self.assertNotIn(
                        release_thread_ids[0], blocked_close.close_thread_ids
                    )
                    self.assertFalse(buffer.cleanup_complete)
                    close_gate.set()
                    self.wait_cleanup(buffer)
                    self.assertFalse(os.path.exists(owned_directory))
                    self.assertEqual(response.close_calls, 1)
                    self.assertEqual(response.session.close_calls, 1)

    def test_cleanup_start_failure_with_blocked_factory_never_joins_release_caller(self):
        for failure_point in ("constructor", "start"):
            with self.subTest(failure_point=failure_point):
                cache = self.make_cache()
                factory_entered = threading.Event()
                finish_factory = threading.Event()
                response = ChunkedResponse(
                    [MP4_WITHOUT_MOOV], declared_length=len(MP4_WITHOUT_MOOV)
                )
                factory_thread_ids = []

                def response_factory():
                    factory_thread_ids.append(threading.get_ident())
                    factory_entered.set()
                    finish_factory.wait()
                    return response

                buffer = cache.create("mp4", response_factory, bitrate_bps=0.8)
                self.buffers.append(buffer)
                self.unblockers.append(finish_factory.set)
                buffer.start()
                self.assertTrue(factory_entered.wait(2))
                release_returned = threading.Event()
                begin_release = threading.Event()
                release_thread_ids = []
                target = (
                    "yawsp_app.free_playback.threading.Thread"
                    if failure_point == "constructor"
                    else "yawsp_app.free_playback.threading.Thread.start"
                )

                def release():
                    release_thread_ids.append(threading.get_ident())
                    begin_release.wait()
                    buffer.release()
                    release_returned.set()

                release_thread = threading.Thread(target=release, daemon=True)
                release_thread.start()
                with mock.patch(target, side_effect=RuntimeError(SECRET_URL)):
                    begin_release.set()
                    self.assertTrue(
                        release_returned.wait(2),
                        "release joined a producer blocked in response_factory",
                    )
                    self.assertFalse(buffer.cleanup_complete)

                finish_factory.set()
                self.wait_cleanup(buffer)
                self.assertEqual(response.close_calls, 1)
                self.assertEqual(response.session.close_calls, 1)
                self.assertEqual(response.close_thread_ids, factory_thread_ids)
                self.assertNotIn(release_thread_ids[0], response.close_thread_ids)
                replacement = cache.create("mkv", lambda: ChunkedResponse([]))
                self.buffers.append(replacement)
                replacement.release()
                self.wait_cleanup(replacement)

    def test_duplicate_active_creation_never_invokes_remote_factory(self):
        cache = self.make_cache()
        first = cache.create("mkv", lambda: ChunkedResponse([]))
        self.buffers.append(first)
        calls = []

        def duplicate_factory():
            calls.append(True)
            return ChunkedResponse([])

        with self.assertRaises(FreePlaybackError):
            cache.create("avi", duplicate_factory)
        self.assertEqual(calls, [])

        first.release()
        self.wait_cleanup(first)
        second = cache.create("avi", duplicate_factory)
        self.buffers.append(second)
        second.release()
        self.wait_cleanup(second)

    def test_independent_cache_preserves_live_buffer_until_lease_release(self):
        payload = media_payload("avi")
        response = ChunkedResponse([payload], declared_length=len(payload))
        buffer = self.make_buffer(response, "avi")
        buffer.start()
        waiter = self.wait_for(buffer)
        self.assertIsNone(waiter.error)
        directory = os.path.dirname(waiter.path)
        foreign = os.path.join(directory, "user.keep")
        with open(foreign, "wb") as output:
            output.write(b"keep")
        other = FreePlaybackCache(cache_root(buffer))

        other.cleanup_stale(max_age_seconds=0)

        self.assertTrue(os.path.isfile(waiter.path))
        self.assertTrue(os.path.isfile(os.path.join(directory, OWNER_MARKER)))
        buffer.release()
        self.wait_cleanup(buffer)
        other.cleanup_stale(max_age_seconds=0)
        self.assertFalse(os.path.exists(waiter.path))
        self.assertFalse(os.path.exists(os.path.join(directory, OWNER_MARKER)))
        with open(foreign, "rb") as source:
            self.assertEqual(b"keep", source.read())

    def _leased_owned_directory(self):
        cache = self.make_cache()
        root = cache_root_from(cache)
        os.makedirs(root)
        identifier = uuid.uuid4().hex
        directory = os.path.join(root, identifier)
        os.makedirs(directory)
        write_owner_marker(directory, identifier)
        media = os.path.join(directory, "playback.avi")
        with open(media, "wb") as output:
            output.write(b"media")
        marker = os.path.join(directory, OWNER_MARKER)
        lease = _new_lock(marker)
        self.assertTrue(lease.acquire(blocking=False))
        self.addCleanup(lease.release)
        return cache, directory, identifier, marker, media, lease

    def test_missing_marker_branch_releases_supplied_lease_and_allows_collection(self):
        cache, directory, identifier, marker, media, lease = self._leased_owned_directory()
        original_lstat = os.lstat
        missing = [True]

        def missing_marker(path, *args, **kwargs):
            if missing and os.path.normcase(path) == os.path.normcase(marker):
                missing.clear()
                raise FileNotFoundError("synthetic missing marker")
            return original_lstat(path, *args, **kwargs)

        with mock.patch("yawsp_app.free_playback.os.lstat", side_effect=missing_marker):
            _remove_marked_directory(directory, identifier, owner_lease=lease)
        self.assertFalse(lease.acquired)
        self.assertIsNone(lease._descriptor)
        self.assertTrue(os.path.isfile(media))
        cache.cleanup_stale(max_age_seconds=0)
        self.assertFalse(os.path.exists(directory))

    def test_marker_lstat_failure_releases_lease_without_false_collection(self):
        cache, directory, identifier, marker, media, lease = self._leased_owned_directory()
        original_lstat = os.lstat
        calls = []

        def fail_validation(path, *args, **kwargs):
            if os.path.normcase(path) == os.path.normcase(marker):
                calls.append(path)
                if len(calls) == 1:
                    raise OSError("synthetic marker read failure")
            return original_lstat(path, *args, **kwargs)

        with mock.patch("yawsp_app.free_playback.os.lstat", side_effect=fail_validation):
            _remove_marked_directory(directory, identifier, owner_lease=lease)
        self.assertFalse(lease.acquired)
        self.assertIsNone(lease._descriptor)
        self.assertEqual(1, len(calls))
        self.assertTrue(os.path.isfile(media))
        cache.cleanup_stale(max_age_seconds=0)
        self.assertFalse(os.path.exists(directory))

    def test_child_buffer_lease_survives_cleanup_and_hard_exit_recovers_it(self):
        script = r'''
import os
import sys
from yawsp_app.free_playback import FreePlaybackCache
class Response:
    def __init__(self):
        self.headers = {"Content-Length": "8192"}
        self.session = self
    def raise_for_status(self):
        pass
    def iter_content(self, chunk_size):
        yield b"RIFF\x24\x00\x00\x00AVI LIST" + bytes(8192 - 16)
    def close(self):
        pass
cache = FreePlaybackCache(sys.argv[1])
buffer = cache.create("avi", Response, bitrate_bps=0.8)
buffer.start()
path = buffer.wait_ready()
with open(sys.argv[2], "w") as output:
    output.write(os.path.dirname(path))
deadline = __import__("time").monotonic() + 20
while not os.path.exists(sys.argv[3]) and __import__("time").monotonic() < deadline:
    __import__("time").sleep(0.01)
os._exit(0)
'''
        root = os.path.join(self.tempdir.name, "process-cache")
        ready = os.path.join(self.tempdir.name, "ready")
        release = os.path.join(self.tempdir.name, "release-child")
        child = subprocess.Popen(
            [sys.executable, "-c", script, root, ready, release],
            cwd=os.getcwd(), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        try:
            deadline = time.monotonic() + 15
            while not os.path.exists(ready) and child.poll() is None and time.monotonic() < deadline:
                time.sleep(0.01)
            error = child.stderr.read().decode("utf-8", "replace") if child.poll() is not None else ""
            self.assertTrue(os.path.exists(ready), "child did not publish a buffer: " + error)
            with open(ready) as source:
                directory = source.read()
            media = os.path.join(directory, "playback.avi")
            marker = os.path.join(directory, OWNER_MARKER)
            FreePlaybackCache(root).cleanup_stale(max_age_seconds=0)
            self.assertIsNone(child.poll())
            self.assertTrue(os.path.isfile(media))
            self.assertTrue(os.path.isfile(marker))
            with open(release, "w") as output:
                output.write("exit")
            self.assertEqual(0, child.wait(10))
            FreePlaybackCache(root).cleanup_stale(max_age_seconds=0)
            self.assertFalse(os.path.exists(directory))
        finally:
            if not os.path.exists(release):
                with open(release, "w") as output:
                    output.write("exit")
            if child.poll() is None:
                child.kill()
            child.wait()
            child.stderr.close()

    def test_cleanup_stale_removes_only_expired_owned_uuid_directories(self):
        now = 2_000_000.0
        cache = self.make_cache(clock=lambda: now)
        root = cache_root_from(cache)
        os.makedirs(root)
        old_name = uuid.UUID(int=1).hex
        recent_name = uuid.UUID(int=2).hex
        future_name = uuid.UUID(int=3).hex
        unmarked_old_name = uuid.UUID(int=5).hex
        lookalike_name = "g" * 32
        for name, modified, marked in (
            (old_name, now - 86401, True),
            (recent_name, now - 100, True),
            (future_name, now + 10000, True),
            (unmarked_old_name, now - 86401, False),
            (lookalike_name, now - 86401, False),
        ):
            directory = os.path.join(root, name)
            os.makedirs(directory)
            if marked:
                write_owner_marker(directory, name)
                generated = os.path.join(directory, "playback.mkv")
                with open(generated, "wb") as payload:
                    payload.write(b"media")
            else:
                with open(os.path.join(directory, "payload.bin"), "wb") as payload:
                    payload.write(b"user data")
            os.utime(directory, (modified, modified))
        unrelated = os.path.join(root, "not-a-buffer.txt")
        with open(unrelated, "wb") as user_file:
            user_file.write(b"keep")
        active = cache.create("mkv", lambda: ChunkedResponse([]))
        self.buffers.append(active)
        os.makedirs(os.path.dirname(active.path))
        os.utime(os.path.dirname(active.path), (now - 90000, now - 90000))

        cache.cleanup_stale(max_age_seconds=86400)

        self.assertFalse(os.path.exists(os.path.join(root, old_name)))
        for name in (recent_name, future_name, unmarked_old_name, lookalike_name):
            self.assertTrue(os.path.isdir(os.path.join(root, name)), name)
        self.assertTrue(
            os.path.isfile(os.path.join(root, unmarked_old_name, "payload.bin"))
        )
        self.assertTrue(os.path.isfile(unrelated))
        self.assertTrue(os.path.isdir(os.path.dirname(active.path)))

    def test_cleanup_stale_rejects_nonfinite_age_without_touching_owned_entries(self):
        now = 2_000_000.0
        for nonfinite_age in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(max_age_seconds=nonfinite_age):
                cache = self.make_cache(clock=lambda: now)
                root = cache_root_from(cache)
                os.makedirs(root)
                marked_names = (uuid.UUID(int=11).hex, uuid.UUID(int=12).hex)
                for name, modified in zip(marked_names, (now - 100, now + 10000)):
                    directory = os.path.join(root, name)
                    os.makedirs(directory)
                    write_owner_marker(directory, name)
                    with open(os.path.join(directory, "playback.mkv"), "wb") as payload:
                        payload.write(b"media")
                    os.utime(directory, (modified, modified))
                unrelated = os.path.join(root, "not-a-buffer.txt")
                with open(unrelated, "wb") as user_file:
                    user_file.write(b"keep")

                with self.assertRaises(ValueError):
                    cache.cleanup_stale(max_age_seconds=nonfinite_age)

                for name in marked_names:
                    self.assertTrue(os.path.isdir(os.path.join(root, name)), name)
                    self.assertTrue(os.path.isfile(os.path.join(root, name, "playback.mkv")))
                self.assertTrue(os.path.isfile(unrelated))

    def test_uuid_symlink_is_never_recursively_removed(self):
        if not hasattr(os, "symlink"):
            self.skipTest("symlinks unavailable")
        now = 2_000_000.0
        cache = self.make_cache(clock=lambda: now)
        root = cache_root_from(cache)
        os.makedirs(root)
        outside = os.path.join(self.tempdir.name, "user-directory")
        os.makedirs(outside)
        user_file = os.path.join(outside, "keep.bin")
        with open(user_file, "wb") as output:
            output.write(b"keep")
        link = os.path.join(root, uuid.UUID(int=4).hex)
        try:
            os.symlink(outside, link, target_is_directory=True)
        except OSError:
            self.skipTest("symlink creation not permitted")
        os.utime(link, (now - 90000, now - 90000), follow_symlinks=False)

        cache.cleanup_stale(max_age_seconds=86400)

        self.assertTrue(os.path.isfile(user_file))
        self.assertTrue(stat.S_ISLNK(os.lstat(link).st_mode))

    def test_exceptions_and_buffer_repr_never_expose_source_secrets(self):
        for failure_stage in ("factory", "stream"):
            with self.subTest(failure_stage=failure_stage):
                if failure_stage == "factory":
                    response = None
                    cache = self.make_cache()

                    def factory():
                        raise RuntimeError(SECRET_URL)

                    buffer = cache.create("avi", factory, bitrate_bps=0.8)
                    self.buffers.append(buffer)
                else:
                    response = ChunkedResponse(
                        [MKV_PREFIX],
                        declared_length=8192,
                        stream_error=RuntimeError(SECRET_URL),
                    )
                    buffer = self.make_buffer(response, "mkv")
                buffer.start()
                error = self.wait_error(buffer)

                for rendered in (str(error), repr(error), repr(buffer)):
                    self.assertNotIn(SECRET_URL, rendered)
                self.assertNotIn("token=secret", repr(buffer))


def cache_root(buffer):
    return os.path.dirname(os.path.dirname(buffer.path))


def cache_root_from(cache):
    return cache._root


if __name__ == "__main__":
    unittest.main()
