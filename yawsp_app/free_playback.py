"""Single-owner local media buffers for ordinary full-file HTTP streams."""

import math
import os
import stat
import threading
import time
import uuid
from collections import deque

from yawsp_app.free_playback_media import (
    MP4MoovTracker,
    is_media_header,
    normalize_media_type,
)
from yawsp_app.free_playback_progress import FreePlaybackProgress
from yawsp_app.free_playback_readiness import (
    remaining_media_seconds,
    required_media_bytes,
)
from yawsp_app.tmdb_service_store import _new_lock, _process_lock


_CHUNK_SIZE = 256 * 1024
_EARLY_PREFIX_BYTES = 4096
_MAX_HEADER_BYTES = 64 * 1024
_CANCEL_CHECK_SECONDS = 0.05
_PROGRESS_CHECK_SECONDS = 1.0
_RATE_WINDOW_SECONDS = 5.0
_OWNER_MARKER = ".yawsp-free-playback-owner"
_GENERATED_MEDIA_NAMES = ("playback.mp4", "playback.mkv", "playback.avi")


class FreePlaybackError(RuntimeError):
    """A local playback buffer could not provide validated media."""


class FreePlaybackUnsupported(FreePlaybackError):
    """Free playback cannot safely start before the entire file is downloaded."""


class FreePlaybackCancelled(FreePlaybackError):
    """The playback preparation was cancelled or released."""


def _cancel_requested(cancel):
    if cancel is None:
        return False
    try:
        is_set = getattr(cancel, "is_set", None)
        if callable(is_set):
            return bool(is_set())
        abort_requested = getattr(cancel, "abortRequested", None)
        if callable(abort_requested):
            return bool(abort_requested())
        if callable(cancel):
            return bool(cancel())
        return bool(cancel)
    except Exception:
        return True


def _declared_length(response):
    value = None
    for name, header_value in response.headers.items():
        if name.lower() == "content-length":
            value = header_value
            break
    if value is None:
        return None
    try:
        length = int(value)
    except (TypeError, ValueError):
        raise FreePlaybackError("Invalid declared media length") from None
    if length < 0:
        raise FreePlaybackError("Invalid declared media length")
    return length


def _owner_marker_contents(identifier):
    return "yawsp-free-playback-v1:{0}\n".format(identifier).encode("ascii")


def _has_valid_owner_marker(directory, identifier, descriptor=None):
    marker_path = os.path.join(directory, _OWNER_MARKER)
    expected = _owner_marker_contents(identifier)
    try:
        metadata = os.lstat(marker_path)
        if not stat.S_ISREG(metadata.st_mode):
            return False
        if descriptor is not None:
            os.lseek(descriptor, 0, os.SEEK_SET)
            return os.read(descriptor, len(expected) + 1) == expected
        with open(marker_path, "rb") as marker:
            return marker.read(len(expected) + 1) == expected
    except OSError:
        return False


def _remove_marked_directory(directory, identifier, owner_lease=None):
    """Collect owned files only after their marker lease has been released."""
    marker_path = os.path.join(directory, _OWNER_MARKER)
    valid = False
    with _process_lock(marker_path):
        lease = owner_lease
        try:
            try:
                if not stat.S_ISREG(os.lstat(marker_path).st_mode):
                    return
            except OSError:
                return
            if lease is None:
                lease = _new_lock(marker_path)
            if owner_lease is None and not lease.acquire(blocking=False):
                return
            valid = _has_valid_owner_marker(
                directory, identifier, descriptor=lease._descriptor
            )
        finally:
            if lease is not None:
                lease.release()
    if not valid:
        return
    removable = True
    for name in _GENERATED_MEDIA_NAMES:
        generated_path = os.path.join(directory, name)
        try:
            metadata = os.lstat(generated_path)
            if not stat.S_ISREG(metadata.st_mode):
                removable = False
                continue
            os.remove(generated_path)
        except FileNotFoundError:
            continue
        except OSError:
            removable = False
    if not removable:
        return
    try:
        os.remove(marker_path)
        os.rmdir(directory)
    except OSError:
        # Foreign, partial or locked artifacts remain untouched in place.
        pass


class FreePlaybackCache:
    """Reserve one owned buffer and conservatively collect stale UUID trees."""

    def __init__(self, root, clock=time.time, monotonic=time.monotonic):
        root = os.fspath(root)
        if not isinstance(root, str) or not root:
            raise ValueError("Free playback cache requires a local root directory")
        self._root = os.path.abspath(root)
        self._clock = clock
        self._monotonic = monotonic
        self._condition = threading.Condition()
        self._active = None

    def create(self, media_type, response_factory, bitrate_bps=None):
        media_type = normalize_media_type(media_type)
        if not callable(response_factory):
            raise ValueError("Free playback requires a response factory")
        with self._condition:
            if self._active is not None:
                raise FreePlaybackError("Another free playback buffer is active")
            identifier = uuid.uuid4().hex
            buffer = FreePlaybackBuffer(
                self, identifier, media_type, response_factory, bitrate_bps
            )
            self._active = buffer
            return buffer

    def _cleanup_finished(self, buffer):
        with self._condition:
            if self._active is buffer:
                self._active = None
            self._condition.notify_all()

    def cleanup_stale(self, max_age_seconds=86400):
        try:
            max_age = float(max_age_seconds)
        except (TypeError, ValueError):
            raise ValueError("Stale buffer age must be numeric") from None
        if not math.isfinite(max_age):
            raise ValueError("Stale buffer age must be finite")
        if max_age < 0:
            raise ValueError("Stale buffer age cannot be negative")
        now = self._clock()
        with self._condition:
            active = self._active
        try:
            entries = os.scandir(self._root)
        except OSError:
            return
        with entries:
            for entry in entries:
                try:
                    if uuid.UUID(entry.name).hex != entry.name:
                        continue
                    if active is not None and entry.name == active._identifier:
                        continue
                    metadata = entry.stat(follow_symlinks=False)
                    if not stat.S_ISDIR(metadata.st_mode):
                        continue
                    age = now - metadata.st_mtime
                    if age <= max_age:
                        continue
                    _remove_marked_directory(entry.path, entry.name)
                except (OSError, ValueError):
                    # Cleanup is deliberately best-effort and narrowly scoped.
                    continue


class FreePlaybackBuffer:
    """Produce one local file and coordinate readiness, cancellation and release."""

    def __init__(self, cache, identifier, media_type, response_factory, bitrate_bps=None):
        self._cache = cache
        self._bitrate_bps = bitrate_bps
        self._identifier = identifier
        self._media_type = media_type
        self._response_factory = response_factory
        self._directory = os.path.join(cache._root, identifier)
        self._path = os.path.join(self._directory, "playback." + media_type)
        self._condition = threading.Condition()
        self._state = "created"
        self._error = None
        self._started = False
        self._released = False
        self._producer = None
        self._response = None
        self._output = None
        self._prefix = bytearray()
        self._header_valid = False
        self._durable_bytes = 0
        self._total_bytes = None
        self._required_bytes = None
        self._remaining_seconds = None
        self._progress_phase = "measuring"
        self._progress_callback = None
        self._progress_delivery_lock = threading.Lock()
        self._last_progress = None
        self._last_progress_seconds = None
        self._download_started = None
        self._download_samples = deque()
        self._network_lock = threading.Lock()
        self._response_closed = False
        self._session_closed = False
        self._cleanup_lock = threading.Lock()
        self._cleanup_started = False
        self._cleanup_on_producer = False
        self._producer_quiescent = False
        self._cleanup_worker = None
        self._cleanup_done = threading.Event()
        self._directory_created = False
        self._marker_created = False
        self._owner_lease = None

    @property
    def path(self):
        return self._path

    @property
    def cleanup_complete(self):
        return self._cleanup_done.is_set()

    def __repr__(self):
        with self._condition:
            state = self._state
        return "<FreePlaybackBuffer media_type={0!r} state={1!r} cleanup_complete={2!r}>".format(
            self._media_type, state, self.cleanup_complete
        )

    def start(self):
        with self._condition:
            if self._released:
                raise FreePlaybackCancelled("Free playback buffer was released")
            if self._started:
                return self
            self._started = True
            self._state = "producing"
            self._producer = threading.Thread(
                target=self._produce,
                name="yawsp-free-playback-producer",
                daemon=True,
            )
            try:
                self._producer.start()
            except Exception:
                self._producer = None
                self._state = "failed"
                self._error = FreePlaybackError("Unable to start media producer")
                self._condition.notify_all()
                raise self._error from None
            self._condition.notify_all()
        return self

    def _media_bitrate_is_valid(self):
        if isinstance(self._bitrate_bps, bool) or not isinstance(
            self._bitrate_bps, (int, float)
        ):
            return False
        try:
            bitrate = float(self._bitrate_bps)
        except (OverflowError, TypeError, ValueError):
            return False
        return math.isfinite(bitrate) and bitrate > 0

    def _measured_download_bps(self, now):
        if self._download_started is None:
            return None
        elapsed = now - self._download_started
        if not math.isfinite(elapsed) or elapsed <= 0 or self._durable_bytes <= 0:
            return None
        total_rate = self._durable_bytes / elapsed
        if not math.isfinite(total_rate) or total_rate <= 0:
            return None
        if elapsed < _RATE_WINDOW_SECONDS:
            return total_rate
        cutoff = now - _RATE_WINDOW_SECONDS
        while len(self._download_samples) > 1 and self._download_samples[1][0] <= cutoff:
            self._download_samples.popleft()
        first_seconds, first_bytes = self._download_samples[0]
        if first_seconds > cutoff:
            return total_rate
        recent_elapsed = max(_RATE_WINDOW_SECONDS, now - first_seconds)
        recent_rate = (self._durable_bytes - first_bytes) / recent_elapsed
        if not math.isfinite(recent_rate) or recent_rate <= 0:
            return total_rate
        return min(total_rate, recent_rate)

    def _update_progress_values(self, structural_ready):
        now = self._cache._monotonic()
        self._download_samples.append((now, self._durable_bytes))
        download_bps = self._measured_download_bps(now)
        total = self._total_bytes
        ready = self._state in ("ready", "complete")

        self._required_bytes = None
        self._remaining_seconds = None
        self._progress_phase = "measuring"
        if total is not None and download_bps is not None:
            required = required_media_bytes(total, self._bitrate_bps, download_bps)
            if required is None or required >= total or self._media_type == "mkv":
                if self._state == "producing":
                    raise FreePlaybackUnsupported(
                        "Free playback requires the complete media file"
                    )
            else:
                if self._media_type == "mp4" and not structural_ready and self._durable_bytes >= required:
                    raise FreePlaybackUnsupported("MP4 metadata is not available in the prefix")
                self._required_bytes = required
                self._remaining_seconds = remaining_media_seconds(
                    required, self._durable_bytes, download_bps
                )
                if self._remaining_seconds is not None:
                    self._progress_phase = "estimated"
        if ready:
            self._progress_phase = "ready"
            if self._required_bytes is None:
                self._required_bytes = total
            self._remaining_seconds = 0.0
        self._condition.notify_all()

    def _emit_progress(self, force=False):
        with self._progress_delivery_lock:
            with self._condition:
                callback = self._progress_callback
                if callback is None:
                    return
                snapshot = FreePlaybackProgress(
                    self._progress_phase,
                    self._durable_bytes,
                    self._total_bytes,
                    self._required_bytes,
                    self._remaining_seconds,
                )
                now = self._cache._monotonic()
                phase_changed = self._last_progress is None or snapshot.phase != self._last_progress.phase
                interval_elapsed = (
                    self._last_progress_seconds is None
                    or now - self._last_progress_seconds >= _PROGRESS_CHECK_SECONDS
                )
                if snapshot == self._last_progress or not (
                    force or phase_changed or interval_elapsed
                ):
                    return
                self._last_progress = snapshot
                self._last_progress_seconds = now
            callback(snapshot)

    def wait_ready(self, cancel=None, progress=None):
        if progress is not None and not callable(progress):
            raise TypeError("Free playback progress must be callable")
        with self._condition:
            self._progress_callback = progress
        self._emit_progress(force=True)
        cancelled = False
        with self._condition:
            while True:
                if self._released or _cancel_requested(cancel):
                    cancelled = True
                    break
                if self._state in ("ready", "complete"):
                    # Explicit cancellation wins a same-time readiness race.
                    if _cancel_requested(cancel):
                        cancelled = True
                        break
                    return self._path
                if self._state == "cancelled":
                    cancelled = True
                    break
                if self._state == "failed":
                    raise self._error
                timeout = _CANCEL_CHECK_SECONDS if cancel is not None else None
                self._condition.wait(timeout=timeout)
        if cancelled:
            self.release()
            raise FreePlaybackCancelled("Free playback preparation was cancelled")

    def release(self):
        with self._condition:
            self._released = True
            self._state = "cancelled"
            self._condition.notify_all()
        self._start_cleanup()

    def _start_cleanup(self):
        inline_fallback = False
        with self._cleanup_lock:
            if self._cleanup_started:
                return
            self._cleanup_started = True
            try:
                self._cleanup_worker = threading.Thread(
                    target=self._cleanup,
                    name="yawsp-free-playback-cleanup",
                    daemon=True,
                )
                self._cleanup_worker.start()
            except Exception:
                self._cleanup_worker = None
                if self._producer is None or self._producer_quiescent:
                    inline_fallback = True
                else:
                    self._cleanup_on_producer = True
        if inline_fallback:
            # Resource exhaustion must not trap the one active reservation.
            self._cleanup()

    def _cleanup(self):
        try:
            # Both close calls stay off the release caller on the normal path.
            self._close_network()
            producer = self._producer
            if producer is not None and producer is not threading.current_thread():
                producer.join()
            # A factory may have published its response after the first close pass.
            self._close_network()
            lease = self._owner_lease
            self._owner_lease = None
            if self._directory_created:
                _remove_marked_directory(
                    self._directory, self._identifier, owner_lease=lease
                )
            elif lease is not None:
                with _process_lock(os.path.join(self._directory, _OWNER_MARKER)):
                    lease.release()
        except Exception:
            # Cleanup is best-effort and must never expose third-party failures.
            pass
        finally:
            self._cache._cleanup_finished(self)
            self._cleanup_done.set()

    def _close_network(self):
        with self._network_lock:
            response = self._response
            close_response = response is not None and not self._response_closed
            if close_response:
                self._response_closed = True
            session = getattr(response, "session", None) if response is not None else None
            close_session = (
                session is not None
                and session is not response
                and not self._session_closed
            )
            if close_session:
                self._session_closed = True
        if close_response:
            try:
                response.close()
            except Exception:
                pass
        if close_session:
            try:
                session.close()
            except Exception:
                pass

    def _close_output(self):
        with self._condition:
            output = self._output
            self._output = None
        if output is not None:
            try:
                output.close()
            except Exception:
                pass

    def _raise_if_released(self):
        with self._condition:
            if self._released:
                raise FreePlaybackCancelled("Free playback buffer was released")

    def _write_chunk(self, chunk):
        output = self._output
        written = output.write(chunk)
        if (
            isinstance(written, bool)
            or not isinstance(written, int)
            or written != len(chunk)
        ):
            raise FreePlaybackError("Local media write did not complete")
        output.flush()
        os.fsync(output.fileno())

    def _publish_chunk(self, chunk, tracker, durable_bytes):
        if len(self._prefix) < _MAX_HEADER_BYTES:
            remaining = _MAX_HEADER_BYTES - len(self._prefix)
            self._prefix.extend(chunk[:remaining])
        if not self._header_valid:
            self._header_valid = is_media_header(bytes(self._prefix), self._media_type)
            stripped = bytes(self._prefix).lstrip()
            if stripped.startswith(b"<"):
                raise FreePlaybackError("Response is not recognized media")
        if self._media_type == "mp4":
            tracker.feed(chunk)
        with self._condition:
            if self._released:
                raise FreePlaybackCancelled("Free playback buffer was released")
            self._durable_bytes = durable_bytes
            if self._media_type == "mp4":
                structural_ready = self._header_valid and tracker.complete
            elif durable_bytes >= _EARLY_PREFIX_BYTES:
                if not self._header_valid:
                    raise FreePlaybackError("Response is not recognized media")
                structural_ready = True
            else:
                structural_ready = False
            self._update_progress_values(structural_ready)
            if (
                structural_ready
                and self._required_bytes is not None
                and durable_bytes >= self._required_bytes
                and self._state == "producing"
            ):
                self._state = "ready"
                self._update_progress_values(structural_ready)
        self._emit_progress()

    def _validate_complete(self, durable_bytes, declared_length, tracker):
        if declared_length is not None and durable_bytes != declared_length:
            raise FreePlaybackError("Downloaded media length does not match declaration")
        if not self._header_valid:
            raise FreePlaybackError("Response is not recognized media")
        if self._media_type in ("mkv", "avi") and durable_bytes < _EARLY_PREFIX_BYTES:
            raise FreePlaybackError("Recognized media prefix is incomplete")
        if self._media_type == "mp4" and not tracker.complete:
            raise FreePlaybackUnsupported("MP4 metadata is not available in the prefix")
        if self._media_type == "mkv":
            raise FreePlaybackUnsupported("Free playback requires the complete media file")

    def _create_owned_directory(self):
        os.makedirs(self._directory, exist_ok=False)
        self._directory_created = True
        marker_path = os.path.join(self._directory, _OWNER_MARKER)
        with _process_lock(marker_path):
            lease = _new_lock(marker_path)
            if not lease.acquire(blocking=False):
                raise FreePlaybackError("Local media ownership is already held")
            self._owner_lease = lease
            # The lock adapter creates one byte; replace it without changing the locked file.
            contents = _owner_marker_contents(self._identifier)
            descriptor = lease._descriptor
            os.ftruncate(descriptor, 0)
            os.lseek(descriptor, 0, os.SEEK_SET)
            written = os.write(descriptor, contents)
            if written != len(contents):
                raise FreePlaybackError("Unable to initialize local media ownership")
            os.fsync(descriptor)
            self._marker_created = True

    def _produce(self):
        error = None
        try:
            self._raise_if_released()
            if not self._media_bitrate_is_valid() or self._media_type == "mkv":
                raise FreePlaybackUnsupported("Free playback requires supported media and valid bitrate metadata")
            response = self._response_factory()
            with self._condition:
                self._response = response
            self._raise_if_released()
            response.raise_for_status()
            declared_length = _declared_length(response)
            with self._condition:
                self._total_bytes = declared_length
            self._emit_progress(force=True)
            self._raise_if_released()
            if declared_length is None:
                raise FreePlaybackUnsupported("Free playback requires a known media size")

            # No filesystem effects occur until HTTP status and length validation pass.
            self._create_owned_directory()
            with self._condition:
                if self._released:
                    raise FreePlaybackCancelled("Free playback buffer was released")
                self._output = open(self._path, "wb")
            tracker = MP4MoovTracker() if self._media_type == "mp4" else None
            durable_bytes = 0
            self._download_started = self._cache._monotonic()
            for chunk in response.iter_content(chunk_size=_CHUNK_SIZE):
                self._raise_if_released()
                if not chunk:
                    continue
                if not isinstance(chunk, bytes):
                    raise FreePlaybackError("Media stream returned non-byte content")
                if declared_length is not None and durable_bytes + len(chunk) > declared_length:
                    raise FreePlaybackError("Downloaded media exceeds declared length")
                self._write_chunk(chunk)
                durable_bytes += len(chunk)
                self._publish_chunk(chunk, tracker, durable_bytes)
            self._validate_complete(durable_bytes, declared_length, tracker)
            self._raise_if_released()
        except FreePlaybackCancelled as cancellation:
            error = cancellation
        except FreePlaybackError as failure:
            error = failure
        except Exception:
            error = FreePlaybackError("Free playback media producer failed")
        finally:
            self._close_output()
            self._close_network()
            with self._condition:
                if self._released:
                    self._state = "cancelled"
                    self._error = None
                elif error is not None:
                    self._state = "cancelled" if isinstance(
                        error, FreePlaybackCancelled
                    ) else "failed"
                    self._error = error
                else:
                    self._state = "complete"
                    self._error = None
                if self._state in ("ready", "complete"):
                    self._progress_phase = "ready"
                    if self._required_bytes is None:
                        self._required_bytes = self._total_bytes
                    self._remaining_seconds = 0.0
                self._condition.notify_all()
            self._emit_progress(force=self._state in ("ready", "complete"))
            with self._cleanup_lock:
                # No file/network operation remains beyond this handoff boundary.
                self._producer_quiescent = True
                cleanup_on_producer = self._cleanup_on_producer and self._released
            if cleanup_on_producer:
                self._cleanup()
