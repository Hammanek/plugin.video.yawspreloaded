"""Pure correlation and native-action normalization for Nocturne remote input."""

from dataclasses import dataclass

from yawsp_app.nocturne_grid import move_grid_target


FOCUS = "FOCUS"
ACTIVATE = "ACTIVATE"
BACK = "BACK"
SCROLL = "SCROLL"
NOP = "NOP"
LOADING = "LOADING"
RETRY = "RETRY"
EMPTY_QUERY = "EMPTY_QUERY"
EMPTY_INERT = "EMPTY_INERT"

_SELECT = 7
_NOTIFICATION_FOCUS = 59999
_BACK_ACTIONS = frozenset((9, 10, 92))
_SCROLL_ACTIONS = frozenset((5, 6, 104, 105))


def navigation_for_screen(screen, detail_origin, detail_source_key):
    origin = detail_origin if screen == "detail" else screen
    source = detail_source_key if screen == "detail" and origin == "home" else None
    if origin == "home" and source:
        if source.startswith("watchlist_"):
            origin = "watchlist"
        elif source.endswith("movies"):
            origin = "movies"
        elif source.endswith("shows"):
            origin = "shows"
    return {
        "home": 2001,
        "movies": 2002,
        "shows": 2003,
        "watchlist": 2004,
        "search": 2005,
        "files": 2005,
        "queue": 2006,
        "history": 2007,
        "settings": 2008,
        "local_library": 2009,
        "local_seasons": 2009,
        "local_episodes": 2009,
        "seasons": 2003,
        "episodes": 2003,
    }.get(origin, 2001)


@dataclass(frozen=True)
class RouteCommand:
    kind: str
    target: object = None


@dataclass(frozen=True)
class NavigationRouteTargets:
    visible: tuple
    active: int
    fallback: int = 2001

    def __post_init__(self):
        object.__setattr__(self, "visible", tuple(self.visible))


@dataclass(frozen=True)
class ActionRouteTargets:
    visible: tuple
    known: tuple

    def __post_init__(self):
        object.__setattr__(self, "visible", tuple(self.visible))
        object.__setattr__(self, "known", tuple(self.known))


@dataclass(frozen=True)
class GridRouteTargets:
    slots: object
    document: object
    fully_visible: object = frozenset()
    positions: object = None
    visited: object = frozenset()

    def target(self, control_id):
        return self.slots.get(control_id)

    def contains(self, target):
        if type(target) is not tuple or len(target) != 2:
            return False
        if self.document is None:
            return target in self.slots.values()
        section, card = target
        rows = self.document.section_rows.get(section)
        if rows is None:
            return False
        if not rows:
            return card == 0 and any(
                block.kind == "status" and block.section == section
                for block in self.document.blocks
            )
        return any(card in row.card_indices for row in rows)

    def position(self, section):
        card = (self.positions or {}).get(section, 0)
        if self.document is None:
            return section, card
        candidates = [
            card_index
            for row in self.document.section_rows.get(section, ())
            for card_index in row.card_indices
        ]
        if candidates:
            card = min(max(0, card), len(candidates) - 1)
        return section, card

    def first_target(self):
        if self.document is None:
            return None
        sections = sorted(self.document.section_rows)
        if not sections:
            return None
        return self.position(sections[0]) if self.document.section_rows[sections[0]] else (sections[0], 0)


@dataclass(frozen=True)
class VisibleGridPreference:
    delta: int
    require_visible: bool = False


@dataclass(frozen=True)
class PresentationRouteState:
    screen: str
    epoch: int
    focus_id: int
    selected_target: tuple
    navigation_targets: NavigationRouteTargets
    action_targets: ActionRouteTargets
    grid_targets: GridRouteTargets
    more_targets: object
    status_roles: object


@dataclass(frozen=True)
class _ClickToken:
    control_id: int
    screen: str
    epoch: int
    noted_at: float


class RemoteRouter:
    """Route native input and presentation focus without Kodi adapter dependencies."""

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

    @staticmethod
    def _navigation(state):
        return state.navigation_targets.visible

    @staticmethod
    def _actions(state):
        return state.action_targets.visible

    @staticmethod
    def _known_actions(state):
        return state.action_targets.known

    @staticmethod
    def _is_grid_target(target):
        return type(target) is tuple and len(target) == 2

    def _actionable(self, state, target):
        return (
            state.grid_targets.contains(target)
            and state.status_roles.get(target[0]) != "empty-inert"
        )

    def _grid_fallback(self, state):
        selected = state.selected_target
        if (
            self._is_grid_target(selected)
            and state.status_roles.get(selected[0]) == "empty-actionable"
            and self._actions(state)
        ):
            return RouteCommand(FOCUS, self._actions(state)[0])
        if self._actionable(state, selected):
            return RouteCommand(FOCUS, selected)

        candidates = []
        selected_section, selected_card = selected if self._is_grid_target(selected) else (0, 0)
        for control_id in state.grid_targets.fully_visible:
            target = state.grid_targets.target(control_id)
            if not self._actionable(state, target):
                continue
            section, card = target
            candidates.append((
                section != selected_section,
                abs(card - selected_card) if section == selected_section else 0,
                abs(section - selected_section),
                card,
                control_id,
                target,
            ))
        if candidates:
            candidates.sort()
            return RouteCommand(FOCUS, candidates[0][-1])
        if self._actions(state):
            return RouteCommand(FOCUS, self._actions(state)[0])
        return RouteCommand(FOCUS, state.navigation_targets.fallback)

    def _visible_grid_fallback(self, state, preference):
        delta = preference.delta
        selected = state.selected_target
        if self._actionable(state, selected):
            selected_control = next((
                control_id for control_id in state.grid_targets.fully_visible
                if state.grid_targets.target(control_id) == selected
            ), None)
            if selected_control is not None:
                return RouteCommand(FOCUS, selected_control)
        candidates = [
            (control_id, state.grid_targets.target(control_id))
            for control_id in state.grid_targets.fully_visible
            if self._actionable(state, state.grid_targets.target(control_id))
        ]
        if not candidates:
            if preference.require_visible:
                if self._actions(state):
                    return RouteCommand(FOCUS, self._actions(state)[0])
                navigation = self._navigation(state)
                return RouteCommand(
                    FOCUS,
                    navigation[0] if navigation else state.navigation_targets.fallback,
                )
            return self._grid_fallback(state)
        candidates.sort()
        unused_control, target = candidates[0] if delta > 0 else candidates[-1]
        if (
            target[0] != selected[0]
            and target[0] not in state.grid_targets.visited
            and state.status_roles.get(target[0]) == "content"
        ):
            target = target[0], 0
        return RouteCommand(FOCUS, target)

    def reconcile_focus(self, state, preferred_target=None):
        if type(preferred_target) is VisibleGridPreference:
            return self._visible_grid_fallback(state, preferred_target)
        navigation = self._navigation(state)
        actions = self._actions(state)
        entering = self._is_grid_target(preferred_target) and (
            state.focus_id in navigation
            or state.focus_id in self._known_actions(state)
            or state.focus_id in state.more_targets
        )
        if entering:
            return self._grid_fallback(state)

        candidate = state.focus_id if preferred_target is None else preferred_target
        if candidate in navigation:
            return RouteCommand(FOCUS, candidate)
        if candidate in actions:
            return RouteCommand(FOCUS, candidate)
        if candidate in state.more_targets:
            return RouteCommand(FOCUS, candidate)

        if candidate in self._known_actions(state) and actions:
            return RouteCommand(FOCUS, actions[0])

        focused_target = state.grid_targets.target(candidate)
        if (
            focused_target == state.selected_target
            and candidate in state.grid_targets.fully_visible
            and self._actionable(state, focused_target)
        ):
            return RouteCommand(FOCUS, candidate)
        return self._grid_fallback(state)

    def _grid_direction(self, state, target, direction):
        document = state.grid_targets.document
        if document is None or not self._actionable(state, target):
            if direction == "up":
                if self._actions(state):
                    return RouteCommand(FOCUS, self._actions(state)[0])
                return RouteCommand(FOCUS, state.navigation_targets.active)
            return RouteCommand(NOP)

        next_target = move_grid_target(document, target[0], target[1], direction)
        visited = set()
        while next_target != target and next_target not in visited:
            visited.add(next_target)
            if self._actionable(state, next_target):
                break
            following = move_grid_target(document, next_target[0], next_target[1], direction)
            if following == next_target:
                next_target = target
                break
            next_target = following

        if next_target == target:
            if direction == "up":
                if self._actions(state):
                    return RouteCommand(FOCUS, self._actions(state)[0])
                return RouteCommand(FOCUS, state.navigation_targets.active)
            if direction == "right":
                more = next((
                    control_id for control_id, section in state.more_targets.items()
                    if section == target[0]
                ), None)
                if more is not None:
                    return RouteCommand(FOCUS, more)
            return RouteCommand(NOP)

        if (
            next_target[0] != target[0]
            and next_target[0] not in state.grid_targets.visited
            and state.status_roles.get(next_target[0]) == "content"
        ):
            next_target = next_target[0], 0
        return RouteCommand(FOCUS, next_target)

    def route_direction(self, direction, state):
        direction = {
            1: "left", 2: "right", 3: "up", 4: "down",
        }.get(direction, str(direction).lower())
        if direction not in ("left", "right", "up", "down"):
            return RouteCommand(NOP)

        navigation = self._navigation(state)
        if state.focus_id in navigation:
            if direction in ("left", "right"):
                step = 1 if direction == "right" else -1
                position = navigation.index(state.focus_id)
                return RouteCommand(FOCUS, navigation[(position + step) % len(navigation)])
            if direction == "down":
                return self.reconcile_focus(state, preferred_target=state.selected_target)
            return RouteCommand(NOP)

        if state.focus_id in self._known_actions(state):
            actions = self._actions(state)
            if direction in ("left", "right") and actions:
                current = state.focus_id if state.focus_id in actions else actions[0]
                position = actions.index(current) + (1 if direction == "right" else -1)
                if 0 <= position < len(actions):
                    return RouteCommand(FOCUS, actions[position])
                return RouteCommand(NOP)
            if direction == "down":
                return self.reconcile_focus(state, preferred_target=state.selected_target)
            if direction == "up":
                if state.selected_target == state.grid_targets.first_target():
                    return RouteCommand(FOCUS, state.navigation_targets.active)
                return self._grid_direction(state, state.selected_target, "up")
            return RouteCommand(NOP)

        if state.focus_id in state.more_targets:
            section = state.more_targets[state.focus_id]
            target = state.grid_targets.position(section)
            if direction == "left":
                return RouteCommand(FOCUS, target) if self._actionable(state, target) else RouteCommand(NOP)
            if direction == "right":
                return self.reconcile_focus(state, VisibleGridPreference(-1))
            if direction == "up" and self._actions(state):
                return RouteCommand(FOCUS, self._actions(state)[0])
            if direction in ("up", "down"):
                return self._grid_direction(state, target, direction)
            return RouteCommand(NOP)

        target = state.grid_targets.target(state.focus_id)
        if target is not None:
            return self._grid_direction(state, target, direction)
        return RouteCommand(NOP)

    @staticmethod
    def grid_activation_role(state, control_id):
        target = state.grid_targets.target(control_id)
        if target is None:
            return EMPTY_INERT
        return {
            "loading": LOADING,
            "error": RETRY,
            "empty-actionable": EMPTY_QUERY,
            "empty-inert": EMPTY_INERT,
        }.get(state.status_roles.get(target[0]), ACTIVATE)

    def route_grid_activation(self, control_id, state):
        role = self.grid_activation_role(state, control_id)
        if role in (LOADING, EMPTY_INERT):
            return RouteCommand(NOP)
        return RouteCommand(role, state.grid_targets.target(control_id))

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
