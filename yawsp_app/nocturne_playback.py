"""Deterministic, event-driven Nocturne playback return coordination."""

from dataclasses import dataclass
import threading
import time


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

    class PlaybackMonitor(xbmc.Monitor):
        def onPlayBackStarted(self):
            notify("started")

        def onPlayBackStopped(self):
            notify("stopped")

        def onPlayBackEnded(self):
            notify("ended")

        def onPlayBackError(self):
            notify("error")

        def onAbortRequested(self):
            notify("abort")

    return PlaybackMonitor()


def wait_for_playback_return(
    destination, start_playback, monitor_factory=None,
    start_timeout=60.0, clock=None,
):
    """Invoke owned playback once and return a detached restore/exit decision."""
    condition = threading.Condition()
    state = PlaybackReturnState(False, "waiting")
    clock = time.monotonic if clock is None else clock
    timeout = float(start_timeout)
    if timeout < 0:
        raise ValueError("start timeout must not be negative")

    def notify(event):
        nonlocal state
        with condition:
            state = playback_transition(state, event)
            condition.notify_all()

    factory = _kodi_monitor if monitor_factory is None else monitor_factory
    monitor = factory(notify)
    try:
        # The monitor is registered before the caller's allowlisted PlayMedia closure.
        deadline = clock() + timeout
        if start_playback(destination) is False:
            return "exit"
        with condition:
            while state.outcome == "waiting":
                abort_requested = getattr(monitor, "abortRequested", None)
                if callable(abort_requested) and abort_requested():
                    state = playback_transition(state, "abort")
                    break
                remaining = None
                if not state.started:
                    remaining = deadline - clock()
                    if remaining <= 0:
                        return "exit"
                # No periodic wait or UI timer: playback and abort callbacks wake us.
                condition.wait(remaining)
            return state.outcome
    except Exception:
        return "exit"
