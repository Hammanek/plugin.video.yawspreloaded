"""Single-owner local media buffers for ordinary full-file HTTP streams."""

import os
import shutil
import stat
import threading
import time
import uuid

from yawsp_app.free_playback_media import (
    MP4MoovTracker,
    is_media_header,
    normalize_media_type,
)


_CHUNK_SIZE = 256 * 1024
_EARLY_PREFIX_BYTES = 4096
_MAX_HEADER_BYTES = 64 * 1024
_CANCEL_CHECK_SECONDS = 0.05


class FreePlaybackError(RuntimeError):
    """A local playback buffer could not provide validated media."""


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


class FreePlaybackCache:
    """Reserve one owned buffer and conservatively collect stale UUID trees."""

    def __init__(self, root, clock=time.time):
        root = os.fspath(root)
        if not isinstance(root, str) or not root:
            raise ValueError("Free playback cache requires a local root directory")
        self._root = os.path.abspath(root)
        self._clock = clock
        self._condition = threading.Condition()
        self._active = None

    def create(self, media_type, response_factory):
        media_type = normalize_media_type(media_type)
        if not callable(response_factory):
            raise ValueError("Free playback requires a response factory")
        with self._condition:
            if self._active is not None:
                raise FreePlaybackError("Another free playback buffer is active")
            identifier = uuid.uuid4().hex
            buffer = FreePlaybackBuffer(
                self, identifier, media_type, response_factory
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
                    shutil.rmtree(entry.path)
                except (OSError, ValueError):
                    # Cleanup is deliberately best-effort and narrowly scoped.
                    continue


class FreePlaybackBuffer:
    """Produce one local file and coordinate readiness, cancellation and release."""

    def __init__(self, cache, identifier, media_type, response_factory):
        self._cache = cache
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
        self._network_lock = threading.Lock()
        self._response_closed = False
        self._session_closed = False
        self._cleanup_lock = threading.Lock()
        self._cleanup_worker = None
        self._cleanup_done = threading.Event()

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

    def wait_ready(self, cancel=None):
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
            first_release = not self._released
            self._released = True
            self._state = "cancelled"
            self._condition.notify_all()
        if first_release:
            self._close_network()
        self._start_cleanup()

    def _start_cleanup(self):
        with self._cleanup_lock:
            if self._cleanup_worker is not None:
                return
            self._cleanup_worker = threading.Thread(
                target=self._cleanup,
                name="yawsp-free-playback-cleanup",
                daemon=True,
            )
            self._cleanup_worker.start()

    def _cleanup(self):
        try:
            producer = self._producer
            if producer is not None and producer is not threading.current_thread():
                producer.join()
            self._close_network()
            try:
                shutil.rmtree(self._directory)
            except FileNotFoundError:
                pass
            except OSError:
                # A foreign or locked artifact is never removed through another path.
                pass
        finally:
            self._cleanup_done.set()
            self._cache._cleanup_finished(self)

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
            ready = False
            if self._media_type == "mp4":
                ready = self._header_valid and tracker.complete
            elif durable_bytes >= _EARLY_PREFIX_BYTES:
                if not self._header_valid:
                    raise FreePlaybackError("Response is not recognized media")
                ready = True
            if ready and self._state == "producing":
                self._state = "ready"
            self._condition.notify_all()

    def _validate_complete(self, durable_bytes, declared_length, tracker):
        if declared_length is not None and durable_bytes != declared_length:
            raise FreePlaybackError("Downloaded media length does not match declaration")
        if not self._header_valid:
            raise FreePlaybackError("Response is not recognized media")
        if self._media_type in ("mkv", "avi") and durable_bytes < _EARLY_PREFIX_BYTES:
            raise FreePlaybackError("Recognized media prefix is incomplete")
        if self._media_type == "mp4" and not tracker.complete:
            # A complete file is the documented fallback for tail-moov/no-moov media.
            pass

    def _produce(self):
        error = None
        try:
            self._raise_if_released()
            response = self._response_factory()
            with self._condition:
                self._response = response
            self._raise_if_released()
            response.raise_for_status()
            declared_length = _declared_length(response)
            self._raise_if_released()

            # No filesystem effects occur until HTTP status and length validation pass.
            os.makedirs(self._directory, exist_ok=False)
            with self._condition:
                if self._released:
                    raise FreePlaybackCancelled("Free playback buffer was released")
                self._output = open(self._path, "wb")
            tracker = MP4MoovTracker() if self._media_type == "mp4" else None
            durable_bytes = 0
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
                self._condition.notify_all()
