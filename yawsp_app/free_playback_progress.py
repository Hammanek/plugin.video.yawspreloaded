"""Secret-free immutable progress values for local playback preparation."""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class FreePlaybackProgress:
    phase: str
    durable_bytes: int
    total_bytes: Optional[int]
    required_bytes: Optional[int]
    remaining_seconds: Optional[float]
