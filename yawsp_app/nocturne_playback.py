"""Deterministic, event-driven Nocturne playback return coordination."""

from dataclasses import dataclass
import logging
import threading
import time


_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class PlaybackReturnState:
    started: bool
    outcome: str


def playback_transition(state, event):
    """Apply one playback/abort event; terminal outcomes absorb duplicates."""
    if state.outcome != "waiting":
        return state
    if event == "started":
        return PlaybackReturnState(True, "waiting")
    if event in ("stopped", "ended") and state.started:
        return PlaybackReturnState(True, "restore")
    if event in ("error", "abort"):
        return PlaybackReturnState(state.started, "exit")
    if event in ("stopped", "ended"):
        return state
    raise ValueError("unsupported playback event")


def _kodi_monitor(notify):
    import xbmc

    class PlaybackPlayer(xbmc.Player):
        def onPlayBackStarted(self):
            notify("started")

        def onPlayBackStopped(self):
            notify("stopped")

        def onPlayBackEnded(self):
            notify("ended")

        def onPlayBackError(self):
            notify("error")

        def abortRequested(self):
            return self._abort_monitor.abortRequested()

        def waitForAbort(self, seconds):
            return self._abort_monitor.waitForAbort(seconds)

    player = PlaybackPlayer()
    player._abort_monitor = xbmc.Monitor()
    return player


def wait_for_playback_return(
    destination, start_playback, monitor_factory=None,
    start_timeout=60.0, clock=None,
):
    """Invoke owned playback once and return a detached restore/exit decision."""
    condition = threading.Condition()
    state = PlaybackReturnState(False, "waiting")
    restore_cause = None
    clock = time.monotonic if clock is None else clock
    timeout = float(start_timeout)
    if timeout < 0:
        raise ValueError("start timeout must not be negative")

    def notify(event):
        nonlocal state, restore_cause
        with condition:
            previous = state
            state = playback_transition(state, event)
            if previous.outcome == "waiting" and state.outcome == "restore":
                restore_cause = event
            condition.notify_all()

    factory = _kodi_monitor if monitor_factory is None else monitor_factory
    monitor = factory(notify)
    wait_for_abort = getattr(monitor, "waitForAbort", None)
    try:
        # The same native Player that starts playback receives Kodi's callbacks.
        deadline = clock() + timeout
        if callable(getattr(monitor, "play", None)):
            started = start_playback(destination, monitor)
        else:
            started = start_playback(destination)
        if started is False:
            return "exit"
        while True:
            with condition:
                if state.outcome != "waiting":
                    break
                abort_requested = getattr(monitor, "abortRequested", None)
                if callable(abort_requested) and abort_requested():
                    state = playback_transition(state, "abort")
                    continue
                remaining = None
                if not state.started:
                    remaining = deadline - clock()
                    if remaining <= 0:
                        return "exit"
                if not callable(wait_for_abort):
                    condition.wait(remaining)
                    continue
                # Kodi dispatches pending Player callbacks only from its native
                # waitForAbort/sleep pump. Release our lock for same-thread events.
                wait_seconds = 0.1 if remaining is None else min(remaining, 0.1)
            if wait_for_abort(wait_seconds):
                with condition:
                    state = playback_transition(state, "abort")
        if (
            state.outcome == "restore"
            and restore_cause in ("stopped", "ended")
            and callable(wait_for_abort)
        ):
            # Stopped and Ended arrive before Kodi dismisses the fullscreen player.
            # One extra native pump lets its modal GUI teardown finish first.
            if wait_for_abort(0.5):
                return "exit"
        return state.outcome
    except Exception:
        _LOGGER.error("Nocturne playback coordination failed; exiting without restore")
        return "exit"
