"""Pure, fail-safe calculations for adaptive local playback readiness."""

import math


def _finite_number(value, minimum, integer=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except (OverflowError, TypeError, ValueError):
        return None
    if not math.isfinite(number) or number < minimum:
        return None
    if integer and not number.is_integer():
        return None
    return number


def required_media_bytes(total_bytes, bitrate_bps, download_bps, safety_seconds=10.0):
    """Return the byte reserve needed for deficit-free linear playback."""
    total = _finite_number(total_bytes, 1, integer=True)
    bitrate = _finite_number(bitrate_bps, 0.000001)
    download = _finite_number(download_bps, 0.000001)
    safety = _finite_number(safety_seconds, 0)
    if None in (total, bitrate, download, safety):
        return None

    media_bps = bitrate / 8.0
    duration = total / media_bps
    reserve = media_bps * safety
    deficit = max(0.0, total - download * duration)
    required = reserve + deficit
    if not all(math.isfinite(value) for value in (media_bps, duration, reserve, deficit, required)):
        return None
    return max(1, min(int(total), int(math.ceil(required))))


def remaining_media_seconds(required_bytes, durable_bytes, download_bps):
    """Estimate the wait to a byte target using the current measured rate."""
    required = _finite_number(required_bytes, 1, integer=True)
    durable = _finite_number(durable_bytes, 0, integer=True)
    download = _finite_number(download_bps, 0.000001)
    if None in (required, durable, download):
        return None
    remaining = max(0, required - durable) / download
    return remaining if math.isfinite(remaining) else None
