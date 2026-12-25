"""Bounded recognition of media downloaded for local playback."""

_SUPPORTED_MEDIA_TYPES = {"mp4", "mkv", "avi"}


def normalize_media_type(value: str) -> str:
    media_type = value.strip().lower()
    if media_type.startswith("."):
        media_type = media_type[1:].strip()
    if media_type not in _SUPPORTED_MEDIA_TYPES:
        raise ValueError("Unsupported media type")
    return media_type


def is_media_header(data: bytes, media_type: str) -> bool:
    media_type = normalize_media_type(media_type)
    if media_type == "mkv":
        return data.startswith(b"\x1a\x45\xdf\xa3")
    if media_type == "avi":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"AVI "
    if len(data) < 16 or data[4:8] != b"ftyp":
        return False
    size = int.from_bytes(data[:4], "big")
    if size == 1:
        if len(data) < 24:
            return False
        extended_size = int.from_bytes(data[8:16], "big")
        return 24 <= extended_size <= len(data)
    return 16 <= size <= len(data)


class MP4MoovTracker:
    """Track complete top-level MP4 boxes without retaining their contents."""

    def __init__(self) -> None:
        self.complete = False
        self._header = bytearray()
        self._box_type = None
        self._remaining = 0
        self._invalid = False

    def feed(self, data: bytes) -> None:
        offset = 0
        while offset < len(data) and not self.complete and not self._invalid:
            if self._box_type is not None:
                consumed = min(self._remaining, len(data) - offset)
                self._remaining -= consumed
                offset += consumed
                if self._remaining == 0:
                    if self._box_type == b"moov":
                        self.complete = True
                    self._box_type = None
                continue

            needed = 16 if self._header[:4] == b"\x00\x00\x00\x01" else 8
            consumed = min(needed - len(self._header), len(data) - offset)
            self._header.extend(data[offset:offset + consumed])
            offset += consumed
            if len(self._header) < needed:
                continue

            size = int.from_bytes(self._header[:4], "big")
            header_size = 8
            if size == 1:
                if len(self._header) < 16:
                    continue
                size = int.from_bytes(self._header[8:16], "big")
                header_size = 16
            if size < header_size:
                self._invalid = True
                self._header.clear()
                continue

            self._box_type = bytes(self._header[4:8])
            self._remaining = size - header_size
            self._header.clear()
            if self._remaining == 0:
                if self._box_type == b"moov":
                    self.complete = True
                self._box_type = None
