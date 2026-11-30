import unittest
from unittest import mock

from yawsp_app.nocturne_actions import ActionReceipt, PrivatePlaybackHandoff, ResolvedPlayback


class PrivatePlaybackHandoffTests(unittest.TestCase):
    def test_private_descriptor_does_not_expose_token_in_diagnostics(self):
        resolved = ResolvedPlayback("Film", "https://private.invalid/video|Cookie=wst=secret")
        self.assertEqual(resolved.name, "Film")
        self.assertNotIn("secret", repr(resolved))
        self.assertNotIn("private.invalid", repr(resolved))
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


if __name__ == "__main__":
    unittest.main()
