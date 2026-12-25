import unittest
from unittest import mock

from yawsp_app.nocturne_actions import ActionReceipt, PrivatePlaybackHandoff, ResolvedPlayback


class PrivatePlaybackHandoffTests(unittest.TestCase):
    def test_private_descriptor_does_not_expose_token_in_diagnostics(self):
        resolved = ResolvedPlayback("Film", "https://private.invalid/video|Cookie=wst=secret")
        self.assertEqual(resolved.name, "Film")
        self.assertNotIn("secret", repr(resolved))
        self.assertNotIn("private.invalid", repr(resolved))

    def test_lease_is_private_and_excluded_from_value_comparison(self):
        first_lease = mock.Mock()
        second_lease = mock.Mock()
        first = ResolvedPlayback("Film", "C:\\owned\\playback.mp4", lease=first_lease)
        second = ResolvedPlayback("Film", "C:\\owned\\playback.mp4", lease=second_lease)

        self.assertEqual(first, second)
        self.assertNotIn("Mock", repr(first))
        self.assertNotIn("lease", repr(first))

    def test_sensitive_result_is_single_use_and_never_part_of_receipt_or_history(self):
        handoff = PrivatePlaybackHandoff()
        sensitive = mock.Mock(path="https://private.invalid/video.mkv|Cookie=wst=secret")
        receipt = ActionReceipt(7, "webshare_action_play", "success")

        handoff.store(receipt.sequence, sensitive)

        self.assertNotIn("private.invalid", repr(receipt))
        self.assertNotIn("secret", repr(receipt))
        self.assertIs(handoff.take(receipt.sequence), sensitive)
        self.assertIsNone(handoff.take(receipt.sequence))

    def test_stale_duplicate_and_close_discard_without_public_copy(self):
        handoff = PrivatePlaybackHandoff()
        sensitive = object()
        handoff.store(3, sensitive)
        with self.assertRaises(ValueError):
            handoff.store(3, object())
        handoff.discard(3)
        self.assertIsNone(handoff.take(3))
        handoff.store(4, sensitive)
        handoff.close()
        self.assertIsNone(handoff.take(4))
        with self.assertRaisesRegex(RuntimeError, "closed"):
            handoff.store(5, sensitive)

    def test_discard_and_close_release_only_stored_leases_once(self):
        for terminal in ("discard", "close"):
            with self.subTest(terminal=terminal):
                handoff = PrivatePlaybackHandoff()
                lease = mock.Mock()
                playback = ResolvedPlayback("Film", "C:\\owned\\file.mp4", lease=lease)
                handoff.store(7, playback)

                if terminal == "discard":
                    handoff.discard(7)
                    handoff.discard(7)
                    handoff.close()
                else:
                    handoff.close()
                    handoff.close()

                lease.close.assert_called_once_with()
                self.assertIsNone(handoff.take(7))

    def test_take_transfers_lease_without_closing_on_later_handoff_close(self):
        handoff = PrivatePlaybackHandoff()
        lease = mock.Mock()
        playback = ResolvedPlayback("Film", "C:\\owned\\file.mp4", lease=lease)
        handoff.store(9, playback)

        self.assertIs(handoff.take(9), playback)
        handoff.close()

        lease.close.assert_not_called()

    def test_late_store_after_close_releases_offered_lease_before_raising(self):
        handoff = PrivatePlaybackHandoff()
        lease = mock.Mock()
        playback = ResolvedPlayback("Film", "C:\\owned\\file.mp4", lease=lease)
        handoff.close()

        with self.assertRaisesRegex(RuntimeError, "closed"):
            handoff.store(9, playback)

        lease.close.assert_called_once_with()
        self.assertIsNone(handoff.take(9))


if __name__ == "__main__":
    unittest.main()
