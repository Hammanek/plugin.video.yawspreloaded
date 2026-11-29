import threading
import unittest
from dataclasses import FrozenInstanceError
from unittest import mock

from yawsp_app.nocturne_playback import (
    PlaybackReturnState,
    playback_transition,
    wait_for_playback_return,
)


class PlaybackTransitionTests(unittest.TestCase):
    def test_transition_table_is_absorbing_and_requires_real_start(self):
        waiting = PlaybackReturnState(False, "waiting")
        with self.assertRaises(FrozenInstanceError):
            waiting.started = True
        self.assertEqual(playback_transition(waiting, "started"), PlaybackReturnState(True, "waiting"))
        self.assertEqual(playback_transition(waiting, "stopped"), waiting)
        self.assertEqual(playback_transition(waiting, "ended"), waiting)

        started = playback_transition(waiting, "started")
        for event in ("stopped", "ended"):
            with self.subTest(event=event):
                restored = playback_transition(started, event)
                self.assertEqual(restored, PlaybackReturnState(True, "restore"))
                for duplicate in ("stopped", "ended", "started"):
                    self.assertIs(playback_transition(restored, duplicate), restored)

        for event in ("error", "abort"):
            with self.subTest(event=event):
                exited = playback_transition(started, event)
                self.assertEqual(exited, PlaybackReturnState(True, "exit"))
                self.assertIs(playback_transition(exited, "stopped"), exited)
                self.assertIs(playback_transition(exited, "ended"), exited)
        self.assertEqual(playback_transition(waiting, "abort"), PlaybackReturnState(False, "exit"))


class FakeClock:
    def __init__(self):
        self.value = 10.0

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


class FakeMonitor:
    def __init__(self):
        self.aborted = False
        self.abort_calls = 0

    def abortRequested(self):
        self.abort_calls += 1
        return self.aborted


class PlaybackWaiterTests(unittest.TestCase):
    def setUp(self):
        self.monitor = FakeMonitor()
        self.created = []
        self.starts = []

    def factory(self, emit):
        self.created.append(emit)
        return self.monitor

    def start(self, events=(), clock=None):
        def start_playback(destination):
            self.starts.append((destination, len(self.created)))
            for event in events:
                self.created[-1](event)
            if clock is not None:
                clock.advance(61.0)

        return start_playback

    def test_immediate_and_duplicate_playback_events_restore_once(self):
        for terminal in ("stopped", "ended"):
            with self.subTest(terminal=terminal):
                self.setUp()
                result = wait_for_playback_return(
                    "owned-destination",
                    self.start(("started", terminal, terminal, "error")),
                    monitor_factory=self.factory,
                    start_timeout=60.0,
                )
                self.assertEqual(result, "restore")
                self.assertEqual(self.starts, [("owned-destination", 1)])
                self.assertEqual(len(self.created), 1)

    def test_failed_silent_error_and_aborted_start_exit_without_wait_or_replay(self):
        clock = FakeClock()
        silent = wait_for_playback_return(
            "owned-destination", self.start(clock=clock),
            monitor_factory=self.factory, start_timeout=60.0, clock=clock,
        )
        self.assertEqual(silent, "exit")
        self.assertEqual(len(self.starts), 1)

        for event in ("error", "abort"):
            with self.subTest(event=event):
                self.starts = []
                result = wait_for_playback_return(
                    "owned-destination", self.start(("started", event)),
                    monitor_factory=self.factory,
                )
                self.assertEqual(result, "exit")
                self.assertEqual(len(self.starts), 1)

    def test_stop_before_start_does_not_restore(self):
        outcome = wait_for_playback_return(
            "owned-destination", self.start(("stopped", "error")),
            monitor_factory=self.factory,
        )
        self.assertEqual(outcome, "exit")

    def test_monitor_registration_precedes_playback_and_no_worker_or_timer_is_created(self):
        with mock.patch("yawsp_app.nocturne_playback.threading.Thread") as thread, mock.patch(
            "yawsp_app.nocturne_playback.threading.Timer",
        ) as timer:
            result = wait_for_playback_return(
                "owned-destination", self.start(("started", "stopped")),
                monitor_factory=self.factory,
            )
        self.assertEqual(result, "restore")
        self.assertEqual(self.starts, [("owned-destination", 1)])
        thread.assert_not_called()
        timer.assert_not_called()

    def test_kodi_abort_method_is_only_a_safe_fallback_not_a_polling_loop(self):
        self.monitor.aborted = True
        result = wait_for_playback_return(
            "owned-destination", self.start(), monitor_factory=self.factory,
        )
        self.assertEqual(result, "exit")
        self.assertEqual(self.monitor.abort_calls, 1)


if __name__ == "__main__":
    unittest.main()
