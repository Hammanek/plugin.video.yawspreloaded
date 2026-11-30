"""Non-sensitive action receipts and one-use in-memory Play results."""

from dataclasses import dataclass, field
import threading


@dataclass(frozen=True)
class ActionReceipt:
    sequence: int
    kind: str
    status: str


@dataclass(frozen=True)
class ResolvedPlayback:
    name: str
    path: str = field(repr=False)


class PrivatePlaybackHandoff:
    """Hold native playback results outside cloneable coordinator payloads."""

    def __init__(self):
        self._condition = threading.Condition()
        self._values = {}
        self._closed = False

    def store(self, sequence, playback):
        with self._condition:
            if self._closed:
                raise RuntimeError("private playback handoff is closed")
            if sequence in self._values:
                raise ValueError("private playback handoff already exists")
            self._values[sequence] = playback

    def take(self, sequence):
        with self._condition:
            return self._values.pop(sequence, None)

    def discard(self, sequence):
        with self._condition:
            self._values.pop(sequence, None)

    def close(self):
        with self._condition:
            self._closed = True
            self._values.clear()
