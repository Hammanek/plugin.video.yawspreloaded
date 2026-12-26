"""Window-owned, thread-safe playback preparation state and native text."""

import math
import threading

from yawsp_app.free_playback_progress import FreePlaybackProgress


class PlaybackProgressChannel:
    """Accept snapshots only for the current action and wake safely outside its lock."""

    def __init__(self, notify):
        if not callable(notify):
            raise TypeError("Playback progress notification must be callable")
        self._notify = notify
        self._lock = threading.Lock()
        self._sequence = None
        self._snapshot = None

    def begin(self, sequence):
        with self._lock:
            self._sequence = sequence
            self._snapshot = None
        return True

    def publish(self, sequence, snapshot):
        if type(snapshot) is not FreePlaybackProgress:
            return False
        with self._lock:
            if sequence != self._sequence or snapshot == self._snapshot:
                return False
            self._snapshot = snapshot
        self._notify(snapshot)
        return True

    def finish(self, sequence):
        with self._lock:
            if sequence != self._sequence:
                return False
            self._sequence = None
            self._snapshot = None
            return True

    def clear(self):
        with self._lock:
            self._sequence = None
            self._snapshot = None

    def snapshot(self):
        with self._lock:
            return self._snapshot


def _duration(seconds):
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
        return None
    try:
        value = float(seconds)
    except (OverflowError, TypeError, ValueError):
        return None
    if not math.isfinite(value) or value < 0:
        return None
    total = int(math.ceil(value))
    hours, remainder = divmod(total, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return "{0}:{1:02d}:{2:02d}".format(hours, minutes, seconds)
    return "{0}:{1:02d}".format(minutes, seconds)


def _percent(snapshot):
    total = snapshot.total_bytes
    durable = snapshot.durable_bytes
    if isinstance(total, bool) or isinstance(durable, bool):
        return 0
    if not isinstance(total, (int, float)) or not isinstance(durable, (int, float)):
        return 0
    try:
        if not math.isfinite(total) or not math.isfinite(durable) or total <= 0:
            return 0
        ratio = durable / total
    except (OverflowError, TypeError, ValueError, ZeroDivisionError):
        return 0
    if not math.isfinite(ratio):
        return 0
    return min(100, max(0, int(ratio * 100)))


def format_playback_preparation(snapshot, localize):
    """Return a bounded, honest user-facing preparation snapshot text."""
    phase = snapshot.phase
    if phase == "ready":
        return ""
    percent = _percent(snapshot)
    total = snapshot.total_bytes
    full_download = phase == "full_download" or (
        isinstance(total, (int, float)) and not isinstance(total, bool)
        and total > 0
        and snapshot.required_bytes is not None
        and snapshot.required_bytes >= total
    )
    if full_download:
        if isinstance(total, bool) or not isinstance(total, (int, float)):
            return localize(30490)
        try:
            if not math.isfinite(total) or total <= 0:
                return localize(30490)
        except (OverflowError, TypeError, ValueError):
            return localize(30490)
        return localize(30489).format(percent)
    if phase == "estimated":
        remaining = _duration(snapshot.remaining_seconds)
        if remaining is not None:
            return localize(30488).format(remaining, percent)
    return localize(30487).format(percent)
