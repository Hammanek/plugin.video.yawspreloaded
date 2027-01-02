import threading
import unittest
from dataclasses import FrozenInstanceError
from unittest import mock

from yawsp_app.nocturne_playback import (
    PlaybackReturnState,
    _kodi_monitor,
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


class KodiPlaybackAdapterTests(unittest.TestCase):
    def test_kodi_adapter_owns_player_callbacks_and_monitor_abort(self):
        class Player:
            pass

        class Monitor:
            def abortRequested(self):
                return True

        events = []
        native = mock.Mock(Player=Player, Monitor=Monitor)
        with mock.patch.dict("sys.modules", {"xbmc": native}):
            observer = _kodi_monitor(events.append)

        self.assertIsInstance(observer, Player)
        for callback in (
            "onPlayBackStarted", "onPlayBackStopped",
            "onPlayBackEnded", "onPlayBackError",
        ):
            self.assertTrue(
                callable(getattr(observer, callback, None)),
                "Kodi dispatches playback callbacks to Player, not Monitor",
            )
        observer.onPlayBackStarted()
        observer.onPlayBackStopped()
        observer.onPlayBackEnded()
        observer.onPlayBackError()
        self.assertEqual(events, ["started", "stopped", "ended", "error"])
        self.assertTrue(observer.abortRequested())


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

    def test_native_player_that_receives_callbacks_is_the_same_object_that_starts_playback(self):
        class FakePlaybackMonitor(FakeMonitor):
            def play(self, destination):
                raise AssertionError("start callback owns destination-specific ListItem handling")

        self.monitor = FakePlaybackMonitor()
        observers = []

        def start_playback(destination, observer=None):
            observers.append(observer)
            self.created[-1]("started")
            self.created[-1]("stopped")

        outcome = wait_for_playback_return(
            "owned-destination", start_playback, monitor_factory=self.factory,
        )

        self.assertEqual(outcome, "restore")
        self.assertEqual(observers, [self.monitor])

    def test_native_wait_for_abort_pumps_callbacks_without_holding_condition_lock(self):
        real_condition = threading.Condition()

        class PumpOnlyCondition:
            def __enter__(self):
                return real_condition.__enter__()

            def __exit__(self, *args):
                return real_condition.__exit__(*args)

            def acquire(self):
                return real_condition.acquire()

            def release(self):
                return real_condition.release()

            def notify_all(self):
                return real_condition.notify_all()

            def wait(self, remaining):
                raise AssertionError("Condition.wait cannot dispatch Kodi's pending callbacks")

        class PumpMonitor(FakeMonitor):
            def __init__(self, outer):
                super().__init__()
                self.outer = outer
                self.waits = []
                self.terminal = "stopped"

            def play(self):
                raise AssertionError("destination-specific start remains in the caller")

            def waitForAbort(self, seconds):
                self.waits.append(seconds)
                self.outer.created[-1]("started")
                self.outer.created[-1](self.terminal)
                return False

        self.monitor = PumpMonitor(self)
        with mock.patch(
            "yawsp_app.nocturne_playback.threading.Condition",
            return_value=PumpOnlyCondition(),
        ):
            outcome = wait_for_playback_return(
                "owned-destination", lambda destination, observer: None,
                monitor_factory=self.factory,
            )

        self.assertEqual(outcome, "restore")
        self.assertEqual(self.monitor.waits, [0.1, 0.5])

        self.setUp()
        self.monitor = PumpMonitor(self)
        self.monitor.terminal = "ended"
        with mock.patch(
            "yawsp_app.nocturne_playback.threading.Condition",
            return_value=PumpOnlyCondition(),
        ):
            outcome = wait_for_playback_return(
                "owned-destination", lambda destination, observer: None,
                monitor_factory=self.factory,
            )
        self.assertEqual(outcome, "restore")
        self.assertEqual(self.monitor.waits, [0.1, 0.5])

    def test_immediate_ended_without_a_native_wait_restores_instead_of_exiting(self):
        result = wait_for_playback_return(
            "owned-destination", self.start(("started", "ended")),
            monitor_factory=self.factory,
        )
        self.assertEqual(result, "restore")

    def test_first_restore_cause_survives_later_callbacks_for_the_extra_pump(self):
        class SequencePumpMonitor(FakeMonitor):
            def __init__(self, outer, events, abort_on_extra=False):
                super().__init__()
                self.outer = outer
                self.events = events
                self.abort_on_extra = abort_on_extra
                self.waits = []

            def play(self):
                raise AssertionError("start callback owns playback")

            def waitForAbort(self, seconds):
                self.waits.append(seconds)
                if len(self.waits) == 1:
                    for event in self.events:
                        self.outer.created[-1](event)
                    return False
                return self.abort_on_extra

        for events, expected_waits in (
            (("started", "ended", "stopped"), [0.1, 0.5]),
            (("started", "stopped", "ended"), [0.1, 0.5]),
            (("started", "ended", "error"), [0.1, 0.5]),
        ):
            with self.subTest(events=events):
                self.setUp()
                self.monitor = SequencePumpMonitor(self, events)
                result = wait_for_playback_return(
                    "owned-destination", lambda destination, observer: None,
                    monitor_factory=self.factory,
                )
                self.assertEqual(result, "restore")
                self.assertEqual(self.monitor.waits, expected_waits)

        for terminal in ("stopped", "ended"):
            with self.subTest(terminal=terminal, abort_on_extra=True):
                self.setUp()
                self.monitor = SequencePumpMonitor(
                    self, ("started", terminal), abort_on_extra=True,
                )
                result = wait_for_playback_return(
                    "owned-destination", lambda destination, observer: None,
                    monitor_factory=self.factory,
                )
                self.assertEqual(result, "exit")
                self.assertEqual(self.monitor.waits, [0.1, 0.5])

    def test_native_teardown_pump_is_not_used_for_silent_error_or_abort(self):
        class ControlMonitor(FakeMonitor):
            def __init__(self):
                super().__init__()
                self.waits = []

            def waitForAbort(self, seconds):
                self.waits.append(seconds)
                return False

        for events in (
            (), ("stopped",), ("error",), ("abort",),
            ("started", "error"), ("started", "abort"),
        ):
            with self.subTest(events=events):
                self.setUp()
                self.monitor = ControlMonitor()
                result = wait_for_playback_return(
                    "owned-destination", self.start(events),
                    monitor_factory=self.factory, start_timeout=0.0,
                )
                self.assertEqual(result, "exit")
                self.assertEqual(self.monitor.waits, [])

    def test_starter_exception_exits_once_with_one_sanitized_diagnostic(self):
        sensitive = "https://media.invalid/private/file.mkv?token=synthetic-secret"
        attempts = []

        def fail_start(destination):
            attempts.append(destination)
            raise RuntimeError("starter failed for " + destination)

        with self.assertLogs("yawsp_app.nocturne_playback", level="ERROR") as captured:
            result = wait_for_playback_return(
                sensitive, fail_start, monitor_factory=self.factory,
            )

        self.assertEqual(result, "exit")
        self.assertEqual(attempts, [sensitive])
        self.assertEqual(len(captured.records), 1)
        self.assertEqual(captured.records[0].exc_info, None)
        self.assertNotIn(sensitive, captured.output[0])
        self.assertNotIn("synthetic-secret", captured.output[0])
        self.assertNotIn("Traceback", captured.output[0])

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
