import unittest

from yawsp_app.free_playback_progress import FreePlaybackProgress
from yawsp_app.nocturne_playback_progress import (
    PlaybackProgressChannel,
    format_playback_preparation,
)


def progress(phase="estimated", durable=500_000, total=2_000_000, required=900_000, remaining=10.0):
    return FreePlaybackProgress(phase, durable, total, required, remaining)


LABELS = {
    30487: "Preparing playback · measuring download speed… · {0}%",
    30488: "Preparing playback · estimated start in {0} · {1}%",
    30489: "Preparing playback · full download needed before start · {0}%",
    30490: "Preparing playback · downloading complete file before start",
}


class PlaybackProgressChannelTests(unittest.TestCase):
    def test_late_sequence_cannot_replace_active_preparation(self):
        notifications = []
        channel = PlaybackProgressChannel(notifications.append)
        current = progress()
        channel.begin(41)
        self.assertTrue(channel.publish(41, current))
        channel.begin(42)

        self.assertFalse(channel.publish(41, progress(remaining=2.0)))
        self.assertTrue(channel.publish(42, current))
        self.assertIs(channel.snapshot(), current)
        self.assertEqual(len(notifications), 2)

    def test_duplicate_update_does_not_notify_again(self):
        notifications = []
        channel = PlaybackProgressChannel(notifications.append)
        current = progress()
        channel.begin(1)
        channel.publish(1, current)
        channel.publish(1, current)
        channel.finish(1)

        self.assertEqual(notifications, [current])
        self.assertIsNone(channel.snapshot())
        self.assertFalse(channel.publish(1, progress()))

    def test_finish_from_another_sequence_preserves_current_snapshot(self):
        channel = PlaybackProgressChannel(lambda unused_snapshot: None)
        current = progress()
        channel.begin(10)
        channel.publish(10, current)
        channel.finish(9)
        self.assertIs(channel.snapshot(), current)
        channel.clear()
        self.assertIsNone(channel.snapshot())


class PlaybackPreparationFormattingTests(unittest.TestCase):
    def localize(self, string_id):
        return LABELS[string_id]

    def test_estimated_text_rounds_up_and_clamps_percentage(self):
        self.assertEqual(
            format_playback_preparation(progress(remaining=59.1, durable=1_000_000), self.localize),
            "Preparing playback · estimated start in 1:00 · 50%",
        )
        self.assertEqual(
            format_playback_preparation(progress(remaining=3661.0, durable=3_000_000, required=3_000_000), self.localize),
            "Preparing playback · full download needed before start · 100%",
        )
        self.assertEqual(
            format_playback_preparation(progress(durable=-1), self.localize),
            "Preparing playback · estimated start in 0:10 · 0%",
        )

    def test_missing_or_stalled_rate_does_not_fabricate_a_deadline(self):
        self.assertEqual(
            format_playback_preparation(progress(phase="measuring", total=0, required=None, remaining=None), self.localize),
            "Preparing playback · measuring download speed… · 0%",
        )
        self.assertEqual(
            format_playback_preparation(progress(phase="full_download", required=2_000_000, remaining=None), self.localize),
            "Preparing playback · full download needed before start · 25%",
        )

    def test_estimated_phase_formats_real_long_duration(self):
        self.assertEqual(
            format_playback_preparation(progress(remaining=3661.0), self.localize),
            "Preparing playback · estimated start in 1:01:01 · 25%",
        )

    def test_unknown_length_fallback_does_not_fabricate_percentage(self):
        self.assertEqual(
            format_playback_preparation(
                progress(phase="full_download", durable=4096, total=None, required=None, remaining=None),
                self.localize,
            ),
            "Preparing playback · downloading complete file before start",
        )

    def test_ready_is_not_a_preparation_message(self):
        self.assertEqual(format_playback_preparation(progress(phase="ready", remaining=0.0), self.localize), "")


if __name__ == "__main__":
    unittest.main()
