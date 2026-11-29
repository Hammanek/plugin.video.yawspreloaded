"""Detached in-memory presentation snapshots for Nocturne playback return."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from yawsp_app.netflix_data import Card, Rail


def _integer(value, name):
    if type(value) is not int:
        raise TypeError(name + " must be an integer")
    return value


def _optional_integer(value, name):
    if value is not None:
        return _integer(value, name)
    return None


def _optional_string(value, name):
    if value is not None and not isinstance(value, str):
        raise TypeError(name + " must be text or None")
    return value


def _optional_card(value, name):
    if value is not None and not isinstance(value, Card):
        raise TypeError(name + " must be an immutable Card or None")
    return value


def _positions(value):
    if not isinstance(value, Mapping):
        raise TypeError("rail_positions must be a mapping")
    result = {}
    for key, position in value.items():
        if not isinstance(key, str):
            raise TypeError("rail_positions keys must be source keys")
        result[key] = _integer(position, "rail position")
    return MappingProxyType(result)


@dataclass(frozen=True)
class ViewState:
    screen: str
    rails: tuple
    section_index: int
    card_index: int
    focus_id: object
    detail_card: object
    detail_origin: object
    detail_source_key: object
    season_show_card: object
    rail_positions: object
    visible_start: int
    grid_offset: int
    search_query: str
    search_offset: int
    search_category: object
    search_sort: object
    previous_offset: object
    next_offset: object

    def __post_init__(self):
        if not isinstance(self.screen, str):
            raise TypeError("screen must be text")
        rails = tuple(self.rails)
        if not all(isinstance(rail, Rail) for rail in rails):
            raise TypeError("rails must contain immutable Rail values")
        object.__setattr__(self, "rails", rails)
        _integer(self.section_index, "section_index")
        _integer(self.card_index, "card_index")
        _optional_integer(self.focus_id, "focus_id")
        _optional_card(self.detail_card, "detail_card")
        _optional_string(self.detail_origin, "detail_origin")
        _optional_string(self.detail_source_key, "detail_source_key")
        _optional_card(self.season_show_card, "season_show_card")
        object.__setattr__(self, "rail_positions", _positions(self.rail_positions))
        _integer(self.visible_start, "visible_start")
        _integer(self.grid_offset, "grid_offset")
        if not isinstance(self.search_query, str):
            raise TypeError("search_query must be text")
        _integer(self.search_offset, "search_offset")
        _optional_string(self.search_category, "search_category")
        _optional_string(self.search_sort, "search_sort")
        _optional_integer(self.previous_offset, "previous_offset")
        _optional_integer(self.next_offset, "next_offset")


@dataclass(frozen=True)
class SessionSnapshot:
    current: ViewState
    controller_history: tuple
    presentation_history: tuple

    def __post_init__(self):
        if not isinstance(self.current, ViewState):
            raise TypeError("current must be a ViewState")
        controller_history = tuple(self.controller_history)
        presentation_history = tuple(self.presentation_history)
        if not all(isinstance(value, ViewState) for value in controller_history + presentation_history):
            raise TypeError("snapshot histories must contain ViewState values")
        object.__setattr__(self, "controller_history", controller_history)
        object.__setattr__(self, "presentation_history", presentation_history)


def _view(
    screen, rails, section_index, card_index, focus_id=None, detail_card=None,
    detail_origin=None, detail_source_key=None, season_show_card=None,
    rail_positions=None, visible_start=0, grid_offset=0, search_query="",
    search_offset=0, search_category=None, search_sort=None,
    previous_offset=None, next_offset=None,
):
    return ViewState(
        screen=screen,
        rails=tuple(rails),
        section_index=section_index,
        card_index=card_index,
        focus_id=focus_id,
        detail_card=detail_card,
        detail_origin=detail_origin,
        detail_source_key=detail_source_key,
        season_show_card=season_show_card,
        rail_positions={} if rail_positions is None else rail_positions,
        visible_start=visible_start,
        grid_offset=grid_offset,
        search_query=search_query,
        search_offset=search_offset,
        search_category=search_category,
        search_sort=search_sort,
        previous_offset=previous_offset,
        next_offset=next_offset,
    )


def _current_view(presentation):
    controller = presentation.controller
    return _view(
        screen=presentation.screen,
        rails=controller.rails,
        section_index=controller.section_index,
        card_index=controller.card_index,
        focus_id=presentation.getFocusId(),
        detail_card=presentation.detail_card,
        detail_origin=presentation.detail_origin,
        detail_source_key=presentation._detail_source_key,
        season_show_card=presentation._season_show_card,
        rail_positions=dict(presentation._rail_positions),
        visible_start=presentation._visible_start,
        grid_offset=presentation._grid_offset,
        search_query=presentation.search_query,
        search_offset=presentation.search_offset,
        search_category=presentation.search_category,
        search_sort=presentation.search_sort,
        previous_offset=presentation.previous_offset,
        next_offset=presentation.next_offset,
    )


def _presentation_view(values, origin):
    if not isinstance(values, Mapping):
        raise TypeError("presentation history entries must be mappings")
    return _view(
        screen=values.get("screen", origin.screen),
        rails=values.get("rails", origin.rails),
        section_index=values.get("section_index", origin.section_index),
        card_index=values.get("card_index", origin.card_index),
        focus_id=values.get("focus_id"),
        detail_card=values.get("detail_card"),
        detail_origin=values.get("detail_origin"),
        detail_source_key=values.get("detail_source_key"),
        season_show_card=values.get("season_show_card"),
        rail_positions=values.get("rail_positions", {}),
        visible_start=values.get("visible_start", 0),
        grid_offset=values.get("grid_offset", 0),
        search_query=values.get("search_query", ""),
        search_offset=values.get("search_offset", 0),
        search_category=values.get("search_category"),
        search_sort=values.get("search_sort"),
        previous_offset=values.get("previous_offset"),
        next_offset=values.get("next_offset"),
    )


def _controller_view(values):
    if not isinstance(values, (tuple, list)) or len(values) != 4:
        raise TypeError("controller history must contain four-value presentation tuples")
    screen, rails, section_index, card_index = values
    return _view(screen, rails, section_index, card_index)


def capture_snapshot(presentation):
    """Capture only detached presentation values; never retain the adapter."""
    controller = presentation.controller
    history = tuple(_controller_view(values) for values in controller._history)
    fallback = _view(presentation.screen, (), 0, 0)
    presentation_history = tuple(
        _presentation_view(
            values,
            history[index] if index < len(history) else fallback,
        )
        for index, values in enumerate(presentation._presentation_history)
    )
    return SessionSnapshot(_current_view(presentation), history, presentation_history)


def restore_controller_model(snapshot, controller):
    """Restore immutable model values only; GUI rendering belongs to the window."""
    current = snapshot.current
    controller.screen = current.screen
    controller.rails = current.rails
    controller.section_index = current.section_index
    controller.card_index = current.card_index
    controller._history = [
        (view.screen, view.rails, view.section_index, view.card_index)
        for view in snapshot.controller_history
    ]
