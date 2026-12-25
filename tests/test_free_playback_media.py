import unittest

from yawsp_app.free_playback_media import (
    MP4MoovTracker,
    is_media_header,
    normalize_media_type,
)


class MediaTypeTests(unittest.TestCase):
    def test_normalizes_supported_media_types(self):
        cases = (
            ("mp4", "mp4"),
            (" MP4 ", "mp4"),
            (".MkV", "mkv"),
            (" .AVI ", "avi"),
        )
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(normalize_media_type(value), expected)

    def test_rejects_empty_trimmed_and_unknown_media_types(self):
        for value in ("", "   ", ".", "video", ".webm", "mp4.exe"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    normalize_media_type(value)


class MediaHeaderTests(unittest.TestCase):
    def test_recognizes_complete_mp4_ftyp_box(self):
        data = b"\x00\x00\x00\x10ftypisom\x00\x00\x00\x00"
        self.assertTrue(is_media_header(data, " .MP4 "))

    def test_rejects_truncated_or_invalid_mp4_ftyp_box(self):
        cases = (
            b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00",
            b"\x00\x00\x00\x00ftypisom\x00\x00\x00\x00",
            b"\x00\x00\x00\x08ftyp",
            b"\x00\x00\x00\x07ftyp",
            b"\x00\x00\x00\x10mdatisom\x00\x00\x00\x00",
        )
        for data in cases:
            with self.subTest(data=data):
                self.assertFalse(is_media_header(data, "mp4"))

    def test_recognizes_ebml_header(self):
        self.assertTrue(is_media_header(b"\x1a\x45\xdf\xa3\x93B\x82\x88matroska", "mkv"))

    def test_recognizes_riff_avi_header(self):
        self.assertTrue(is_media_header(b"RIFF\x24\x00\x00\x00AVI LIST", "avi"))

    def test_rejects_non_media_and_wrong_container_headers(self):
        cases = (
            (b"<html><body>not media</body></html>", "mp4"),
            (b"<?xml version='1.0'?><error />", "mkv"),
            (b"ordinary text response", "avi"),
            (b"\x1a\x45\xdf\xa3", "mp4"),
            (b"RIFF\x24\x00\x00\x00WAVEfmt ", "avi"),
            (b"RIFF\x24\x00\x00\x00AVI ", ""),
            (b"\x00\x00\x00\x10ftypisom\x00\x00\x00\x00", "webm"),
        )
        for data, media_type in cases:
            with self.subTest(data=data, media_type=media_type):
                if media_type in ("", "webm"):
                    with self.assertRaises(ValueError):
                        is_media_header(data, media_type)
                else:
                    self.assertFalse(is_media_header(data, media_type))


class MP4MoovTrackerTests(unittest.TestCase):
    FTYP = b"\x00\x00\x00\x10ftypisom\x00\x00\x00\x00"

    def test_one_byte_feed_completes_moov_only_on_final_byte(self):
        data = self.FTYP + b"\x00\x00\x00\x0cmoovabcd"
        tracker = MP4MoovTracker()
        for index, value in enumerate(data):
            tracker.feed(bytes((value,)))
            self.assertEqual(tracker.complete, index == len(data) - 1, index)

    def test_irregular_splits_support_extended_size_moov(self):
        data = self.FTYP + b"\x00\x00\x00\x01moov\x00\x00\x00\x00\x00\x00\x00\x18abcdefgh"
        tracker = MP4MoovTracker()
        offset = 0
        for size in (1, 2, 7, 3, 11, 5, 4, 7):
            chunk = data[offset:offset + size]
            if not chunk:
                continue
            offset += len(chunk)
            tracker.feed(chunk)
            self.assertEqual(tracker.complete, offset == len(data), offset)
        self.assertEqual(offset, len(data))
        self.assertTrue(tracker.complete)

    def test_truncated_moov_never_completes(self):
        tracker = MP4MoovTracker()
        tracker.feed(self.FTYP + b"\x00\x00\x00\x14moovabcd")
        self.assertFalse(tracker.complete)

    def test_zero_size_box_never_completes(self):
        tracker = MP4MoovTracker()
        tracker.feed(self.FTYP + b"\x00\x00\x00\x00moov")
        tracker.feed(b"\x00\x00\x00\x08moov")
        self.assertFalse(tracker.complete)

    def test_incomplete_next_header_never_completes(self):
        tracker = MP4MoovTracker()
        tracker.feed(self.FTYP + b"\x00\x00\x00\x08m")
        self.assertFalse(tracker.complete)

    def test_moov_bytes_inside_mdat_are_not_a_top_level_box(self):
        data = self.FTYP + b"\x00\x00\x00\x14mdat\x00\x00\x00\x08moov"
        tracker = MP4MoovTracker()
        tracker.feed(data)
        self.assertFalse(tracker.complete)


if __name__ == "__main__":
    unittest.main()
