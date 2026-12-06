"""Pure correlation and native-action normalization for Nocturne remote input."""

from dataclasses import dataclass


FOCUS = "FOCUS"
ACTIVATE = "ACTIVATE"
BACK = "BACK"
SCROLL = "SCROLL"
NOP = "NOP"

_SELECT = 7
_NOTIFICATION_FOCUS = 59999
_BACK_ACTIONS = frozenset((9, 10, 92))
_SCROLL_ACTIONS = frozenset((5, 6, 104, 105))


@dataclass(frozen=True)
class RouteCommand:
    kind: str
    target: object = None


@dataclass(frozen=True)
class _ClickToken:
    control_id: int
    screen: str
    epoch: int
    noted_at: float


class RemoteRouter:
    """Correlate native input and lease stable focus across notification drains."""

    def __init__(self, clock, select_echo_window=0.250):
        self._clock = clock
        self._select_echo_window = select_echo_window
        self._click_token = None
        self._stable_focus = None

    def note_click(self, control_id, screen, epoch):
        self.cancel_select_echo()
        token = _ClickToken(control_id, screen, epoch, self._clock())
        self._click_token = token
        return token

    def should_suppress_select(self, screen, epoch):
        token, self._click_token = self._click_token, None
        if token is None:
            return False
        elapsed = self._clock() - token.noted_at
        return (
            elapsed < self._select_echo_window
            and token.screen == screen
            and token.epoch == epoch
        )

    def cancel_select_echo(self):
        self._click_token = None

    def note_focus(self, control_id):
        if type(control_id) is int and control_id > 0 and control_id != _NOTIFICATION_FOCUS:
            self._stable_focus = control_id

    def restore_focus_after_notification(self, current_focus_id, resolve_valid_focus):
        if current_focus_id != _NOTIFICATION_FOCUS:
            return current_focus_id
        if self._stable_focus is None:
            return None
        resolved = resolve_valid_focus(self._stable_focus)
        if type(resolved) is int and resolved > 0 and resolved != _NOTIFICATION_FOCUS:
            return resolved
        return None

    def route_action(self, action_id, control_id, screen, epoch):
        if action_id == _SELECT:
            if self.should_suppress_select(screen, epoch):
                return RouteCommand(NOP)
            return RouteCommand(ACTIVATE, control_id)

        self.cancel_select_echo()
        if action_id in _SCROLL_ACTIONS:
            return RouteCommand(SCROLL, action_id)
        if action_id in _BACK_ACTIONS:
            return RouteCommand(BACK)
        return RouteCommand(NOP)
