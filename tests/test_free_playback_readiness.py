import unittest

from yawsp_app.free_playback_readiness import (
    remaining_media_seconds,
    required_media_bytes,
)


class AdaptiveReadinessTests(unittest.TestCase):
    def test_slower_download_covers_safety_and_remaining_deficit(self):
        # 2 MB at 400 kbps is 40 seconds. At 25 kB/s, playback finishes
        # downloading 1 MB short; add 500 kB of ten-second safety reserve.
        self.assertEqual(
            required_media_bytes(2_000_000, 400_000, 25_000),
            1_500_000,
        )

    def test_download_faster_than_playback_needs_only_safety_reserve(self):
        self.assertEqual(
            required_media_bytes(2_000_000, 400_000, 60_000),
            500_000,
        )

    def test_required_bytes_are_clamped_to_the_media(self):
        self.assertEqual(required_media_bytes(1_000, 8_000_000, 1), 1_000)
        self.assertEqual(required_media_bytes(10, 0.0008, 100), 1)

    def test_remaining_seconds_uses_bytes_not_yet_downloaded(self):
        self.assertEqual(remaining_media_seconds(1_500_000, 1_000_000, 25_000), 20.0)
        self.assertEqual(remaining_media_seconds(500_000, 750_000, 25_000), 0.0)

    def test_invalid_and_extreme_values_fail_safe(self):
        bad_values = (None, True, False, 0, -1, "400000", float("nan"), float("inf"), float("-inf"), 10 ** 400)
        for value in bad_values:
            with self.subTest(argument="total", value=value):
                self.assertIsNone(required_media_bytes(value, 400_000, 25_000))
            with self.subTest(argument="bitrate", value=value):
                self.assertIsNone(required_media_bytes(2_000_000, value, 25_000))
            with self.subTest(argument="download", value=value):
                self.assertIsNone(required_media_bytes(2_000_000, 400_000, value))
            with self.subTest(argument="remaining-required", value=value):
                self.assertIsNone(remaining_media_seconds(value, 1_000_000, 25_000))
            with self.subTest(argument="remaining-download", value=value):
                self.assertIsNone(remaining_media_seconds(1_500_000, 1_000_000, value))

        for durable in (None, True, -1, "1000", float("nan"), float("inf")):
            with self.subTest(argument="durable", value=durable):
                self.assertIsNone(remaining_media_seconds(1_500_000, durable, 25_000))


if __name__ == "__main__":
    unittest.main()
