"""Nocturne WindowXML: focus-driven hero, independent rails and media details."""

import inspect
import math
import threading
import time

try:
    from urllib.parse import parse_qs, urlencode, urlsplit
except ImportError:  # pragma: no cover
    from urllib import urlencode
    from urlparse import parse_qs, urlsplit

from yawsp_app.local_scanner import LocalSourceError
from yawsp_app.netflix_controller import NetflixController
from yawsp_app.netflix_data import CATALOG_LABEL_IDS, WATCHLIST_LABEL_IDS, Card, Rail
from yawsp_app.netflix_grid_view import NativeGridRenderer
from yawsp_app import nocturne_action_layout as action_layout
from yawsp_app.nocturne_grid import (
    BLOCK_GAP, CARD_ROW_HEIGHT, FILE_ROW_HEIGHT, build_grid_document, clamp_scroll,
    move_grid_target, page_scroll, scroll_to_target, visible_blocks,
)
from yawsp_app.nocturne_actions import ActionReceipt, PrivatePlaybackHandoff, ResolvedPlayback
from yawsp_app.nocturne_playback_progress import (
    PlaybackProgressChannel,
    format_playback_preparation,
)
from yawsp_app.runtime import PlaybackResult
from yawsp_app.nocturne_session import capture_snapshot, restore_controller_model
from yawsp_app.nocturne_operation_coordinator import (
    NOTIFICATION_CONTROL_ID,
    Intent,
    NocturneOperationCoordinator,
    Outcome,
    TMDBPendingReadLifecycle,
    coalesce_rail_chunks,
    presentation_domain,
)
from yawsp_app.nocturne_remote_router import (
    ACTIVATE, EMPTY_QUERY, FOCUS, NOP, RETRY, ActionRouteTargets, GridRouteTargets,
    NavigationRouteTargets, PresentationRouteState, RemoteRouter, VisibleGridPreference,
    navigation_for_screen,
)
from yawsp_app.tmdb import TMDBError
from yawsp_app.tmdb_service_client import PendingRead
from yawsp_app.webshare import WebshareError
from yawsp_app.webshare_operations import BROWSING_SENTINEL


_SOURCES = (
    "popular_movies",
    "popular_shows",
    "top_rated_movies",
    "top_rated_shows",
)
_GRID_CONTROL_IDS = tuple(range(5600, 5636)) + tuple(range(5650, 5656)) + tuple(range(5800, 5812))
_NAVIGATION = {
    2001: "home",
    2002: "movies",
    2003: "shows",
    2004: "watchlist",
    2005: "search",
    2006: "queue",
    2007: "history",
    2009: "local_library",
}
_LOCAL_SCREENS = frozenset(("local_library", "local_seasons", "local_episodes"))
_NATIVE_WINDOW_TYPES = {}


def _accepts_keyword(resolver, name):
    try:
        parameters = inspect.signature(resolver).parameters.values()
    except (TypeError, ValueError):
        return False
    return any(
        parameter.kind is inspect.Parameter.VAR_KEYWORD
        or parameter.name == name and parameter.kind in (
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            inspect.Parameter.KEYWORD_ONLY,
        )
        for parameter in parameters
    )


def _accepts_cancel(resolver):
    return _accepts_keyword(resolver, "cancel")


def _registered_native_window_type(window_type):
    """Reuse Kodi's callback type identity for each native WindowXML base."""
    return _NATIVE_WINDOW_TYPES.setdefault(window_type.__base__, window_type)


def _card_item(xbmcgui, card):
    item = xbmcgui.ListItem(label=card.title)
    thumbnail = card.art.get("fanart", "") or card.art.get("thumb", "") or card.art.get("poster", "")
    if not thumbnail:
        thumbnail = "special://home/addons/plugin.video.yawspreloaded/resources/skins/default/media/poster-empty.png"
    values = {
        "poster": card.art.get("poster", ""), "thumb": thumbnail,
        "icon": thumbnail, "fanart": card.art.get("fanart", ""),
    }
    item.setArt({key: value for key, value in values.items() if value})
    return item


class _Labels:
    def __init__(self, addon):
        self.addon = addon

    def text(self, string_id):
        return self.addon.getLocalizedString(string_id)

    def source(self, source):
        return self.text(CATALOG_LABEL_IDS[source])

    def media(self, category):
        return self.text(30421 if category == "movies" else 30422)


class _WindowReadLifecycle:
    """ACK handles already consumed by their worker; never poll again on GUI."""

    def __init__(self, client):
        self._adapter = (
            TMDBPendingReadLifecycle(client)
            if all(callable(getattr(client, name, None)) for name in (
                "begin_read", "poll_if_terminal", "acknowledge_terminal", "close",
            )) else None
        )

    @staticmethod
    def _handles(terminal_identity):
        if type(terminal_identity) is not tuple:
            return ()
        return tuple(item for item in terminal_identity if type(item) is PendingRead)

    def consume_terminal(self, terminal_identity):
        # The worker's poll_if_terminal has already decoded every returned handle.
        # Re-polling here would violate the client's exactly-once consume contract.
        return terminal_identity

    def acknowledge_terminal(self, terminal_identity):
        acknowledged = True
        for handle in self._handles(terminal_identity):
            acknowledged = self._adapter.acknowledge_terminal(handle) and acknowledged
        return acknowledged

    def close(self):
        if self._adapter is not None:
            self._adapter.close()


def create_window(
    addon, providers=None, gui=None, layout_filename="NetflixHome.xml",
    operation_coordinator=None, notification_dispatcher=None,
    nocturne_outcome_handler=None, presentation_snapshot=None, retained_window=None,
    playback_starter=None,
):
    """Create or rebind one native window; built resources are closed separately."""
    if gui is None:
        import xbmcgui
    else:
        xbmcgui = gui

    close_resources = None
    if providers is None:
        from yawsp_app.netflix_bootstrap import build_netflix_environment

        providers, close_resources = build_netflix_environment(addon)
    labels = _Labels(addon)

    @_registered_native_window_type
    class NativeNetflixWindow(xbmcgui.WindowXML):
        def __init__(self, xml_filename, script_path, default_skin, default_res):
            super(NativeNetflixWindow, self).__init__(
                xml_filename, script_path, default_skin, default_res
            )
            self._native_layout_filename = xml_filename

        def _bind_window_context(
            self, xml_filename, addon, providers, labels, close_resources,
            operation_coordinator, notification_dispatcher,
            nocturne_outcome_handler, presentation_snapshot, playback_starter,
        ):
            self._binding_failed = False
            self._binding_coordinator = None
            self._binding_read_lifecycle = None
            self._addon = addon
            self.providers = providers
            self._labels = labels
            self._close_provider_resources = close_resources
            self._presentation_snapshot = presentation_snapshot
            self.controller = NetflixController(provider=providers)
            self.initialized = False
            self.closed = False
            self.screen = "home"
            self.destination = None
            self.destination_resource = None
            self._playback_starter = playback_starter
            self.detail_card = None
            self._controls_initialized = False
            self._resources_closed = False
            self._herofocus = None
            self._hero_signature = None
            self._action_signature = None
            self._action_layout_family = "nocturne" if xml_filename == "NetflixFontsetHome.xml" else "default"
            self._visible_start = 0
            self._rendered_rails = {}
            self._active_rail_control = None
            self._grid_document = None
            self._grid_document_signature = None
            self._grid_screen = None
            self._grid_offset = 0
            self._grid_requested_sources = set()
            self._grid_reads_enabled = True
            self._grid_presentation = 0
            self._presentation_focus_revision = 0
            self._user_focus_revision = 0
            self._native_focus_id = None
            self._notification_focus_restore = None
            self._route_focus_apply = None
            self._grid_pointer_y = None
            self._grid_pointer_revision = 0
            self._grid_dragging = False
            self._trough_input_serial = 0
            self._trough_receipt_serial = 0
            self._trough_scroll_serial = 0
            self._trough_pointer_serial = 0
            self._trough_scroll_identity = None
            self._trough_pointer_identity = None
            self._trough_receipt = None
            self._grid_renderer = NativeGridRenderer(
                self.getControl, self._action_layout_family,
                status_label=self._placeholder_for_rail,
                show_more=lambda key: key in _SOURCES or key in ("watchlist_movies", "watchlist_shows"),
            )
            self._select_in_progress = False
            self._remote_router = RemoteRouter(time.monotonic)
            self._plugin_in_progress = False
            self._tmdb_operation_failed = False
            self._tmdb_operation = None
            self._queue_membership = None
            self._queue_epoch = 0
            self._navigation_signature = None
            self._grid_hero_layout_signature = None
            self._category_restore = None
            self.detail_origin = None
            self._detail_source_key = None
            self._season_show_card = None
            self.search_query = ""
            self.search_offset = 0
            self.search_category = None
            self.search_sort = None
            self.previous_offset = None
            self.next_offset = None
            self._discovery_retries = {}
            self._visible_actions = []
            self._rail_positions = {}
            self._visited_rails = set()
            self._presentation_history = []
            self._nocturne_lifetime = object()
            self._nocturne_lifecycle_state = "OPEN"
            self._nocturne_sequence = 0
            self._nocturne_generation = 0
            self._nocturne_source_generations = {}
            self._nocturne_active_intents = {}
            self._nocturne_active_intent = None
            self._nocturne_read_contexts = {}
            self._read_restart_descriptors = {}
            self._screen_read_descriptors = {}
            self._failed_read_rails = {}
            self._settings_invalidated_reads = None
            self._settings_open = False
            self._pending_action = None
            self._playback_snapshot = None
            self._private_playbacks = PrivatePlaybackHandoff()
            self._playback_preparation = None

            client = getattr(self.providers, "background", None)

            def service_read(request, cancel, handles):
                if client is None or not all(callable(getattr(client, name, None)) for name in (
                    "begin_read", "poll_if_terminal", "acknowledge_terminal",
                )):
                    if request["operation"] == "watchlist.refresh":
                        return client.run_watchlist(request)
                    return client.run_operation(request)
                pending = client.begin_read(request, None)
                try:
                    while True:
                        decoded = client.poll_if_terminal(pending)
                        if decoded is not None:
                            handles.append(pending)
                            if decoded.outcome == "succeeded":
                                return decoded.value
                            raise TMDBError("TMDB read returned a typed failure")
                        if cancel.wait(0.05):
                            raise TMDBError("TMDB read was cancelled")
                except BaseException:
                    if pending not in handles:
                        try:
                            client.acknowledge_terminal(pending)
                        except Exception:
                            pass
                    raise

            def error_symbol(error):
                if isinstance(error, LocalSourceError):
                    return "SMB"
                if isinstance(error, WebshareError):
                    return "Webshare"
                if isinstance(error, OSError):
                    return "storage"
                if isinstance(error, TMDBError):
                    return "TMDB"
                return "unsupported"

            def read_operation(intent, cancel):
                handles = []

                def service(request):
                    return service_read(request, cancel, handles)

                def guarded(read, key, title):
                    try:
                        return read()
                    except (LocalSourceError, TMDBError, WebshareError, OSError, TypeError, ValueError, OverflowError):
                        return Rail(key, title, status="error")

                def guarded_detail(read, key, title):
                    try:
                        return read(), None
                    except TMDBError:
                        return Rail(key, title, status="error"), "TMDB"
                    except WebshareError:
                        return Rail(key, title, status="error"), "Webshare"
                    except OSError:
                        return Rail(key, title, status="error"), "storage"
                    except (TypeError, ValueError, OverflowError):
                        return Rail(key, title, status="error"), "unsupported"

                def discovery(source, retry=0):
                    reader = getattr(self.providers, "nocturne_discovery", None)
                    if reader is not None:
                        return reader(source, retry, service)
                    return self.providers.load_discovery(source, retry)

                def open_watchlist(category, manual=False):
                    reader = getattr(self.providers, "nocturne_open_watchlist", None)
                    if reader is not None:
                        return reader(category, manual, service)
                    return self.providers.open_watchlist(category, manual)

                source = intent.source_key
                try:
                    if intent.kind == "previews":
                        movie_title, show_title, popular_title = source[-3:]
                        shared_reader = getattr(self.providers, "read_watchlist_previews", None)
                        shared = shared_reader() if shared_reader is not None else None
                        if shared is None:
                            def preview_read(category):
                                rail = self.providers.read_watchlist_preview(category)
                                return Rail(
                                    rail.key,
                                    movie_title if category == "movies" else show_title,
                                    rail.cards, status=rail.status, error=rail.error,
                                )
                            previews = tuple(
                                guarded(
                                    lambda category=category: preview_read(category),
                                    "watchlist_" + category,
                                    movie_title if category == "movies" else show_title,
                                ) for category in ("movies", "shows")
                            )
                        else:
                            try:
                                values = tuple(shared)
                                previews = tuple(
                                    Rail(
                                        rail.key,
                                        movie_title if category == "movies" else show_title,
                                        rail.cards, status=rail.status, error=rail.error,
                                    )
                                    for category, rail in zip(("movies", "shows"), values)
                                )
                                if len(previews) != 2:
                                    raise ValueError("incomplete shared watchlist preview")
                            except (TMDBError, WebshareError, OSError, TypeError, ValueError, OverflowError):
                                previews = tuple(
                                    Rail("watchlist_" + category, title, status="error")
                                    for category, title in (("movies", movie_title), ("shows", show_title))
                                )
                        def popular_read():
                            rail = discovery("popular_movies")
                            return Rail(
                                "popular_movies", popular_title, rail.cards,
                                status=rail.status, error=rail.error,
                            )
                        popular = guarded(popular_read, "popular_movies", popular_title)
                        return Outcome(intent, previews + (popular,), tuple(handles))
                    if intent.kind == "watchlist" and source[0] == "preview":
                        category = source[1]
                        rail = guarded(
                            lambda: self.providers.read_watchlist_preview(category),
                            "watchlist_" + category, source[2],
                        )
                        return Outcome(intent, rail, tuple(handles))
                    if intent.kind == "watchlist" and source[0] == "media":
                        category = source[1]
                        preview = guarded(
                            lambda: self.providers.read_watchlist_preview(category),
                            "watchlist_" + category, source[2],
                        )
                        popular_rail = guarded(
                            lambda: discovery("popular_" + category),
                            "popular_" + category, source[3],
                        )
                        return Outcome(intent, (preview, popular_rail), tuple(handles))
                    if intent.kind in ("watchlist_open", "watchlist_open_manual"):
                        manual = intent.kind == "watchlist_open_manual"
                        shared_reader = getattr(self.providers, "open_watchlists", None)
                        shared = shared_reader(manual) if shared_reader is not None else None
                        if shared is None:
                            rails = tuple(
                                guarded(lambda category=category: open_watchlist(category, manual), "watchlist_" + category, source[2 + index])
                                for index, category in enumerate(("movies", "shows"))
                            )
                        else:
                            try:
                                rails = tuple(shared)
                                if len(rails) != 2:
                                    raise ValueError("incomplete shared watchlist pair")
                            except (TMDBError, WebshareError, OSError, TypeError, ValueError, OverflowError):
                                rails = tuple(Rail("watchlist_" + category, source[2 + index], status="error") for index, category in enumerate(("movies", "shows")))
                        return Outcome(intent, rails, tuple(handles))
                    if intent.kind in ("watchlist", "watchlist_refresh"):
                        category = source[1]
                        manual = len(source) > 3 and source[3]
                        rail = guarded(
                            lambda: open_watchlist(category, manual),
                            "watchlist_" + category, source[2],
                        )
                        return Outcome(intent, rail, tuple(handles))
                    if intent.kind == "discovery":
                        rail = guarded(lambda: discovery(source[0], source[1]), source[0], source[2])
                        return Outcome(intent, rail, tuple(handles))
                    if intent.kind == "local_library":
                        try:
                            rails = tuple(self.providers.open_local_library(cancel))
                        except (LocalSourceError, TMDBError, WebshareError, OSError, TypeError, ValueError, OverflowError):
                            rails = (Rail("local_movies", self._labels.text(30495), status="error", error=self._labels.text(30499)),)
                        return Outcome(intent, rails, tuple(handles))
                    if intent.kind == "local_seasons":
                        rail = guarded(
                            lambda: self.providers.open_local_seasons(source[0], cancel),
                            "local_seasons", source[1],
                        )
                        return Outcome(intent, rail, tuple(handles))
                    if intent.kind == "local_episodes":
                        rail = guarded(
                            lambda: self.providers.open_local_episodes(source[0], source[1], cancel),
                            "local_episodes", source[2],
                        )
                        return Outcome(intent, rail, tuple(handles))
                    if intent.kind == "seasons":
                        reader = getattr(self.providers, "nocturne_open_seasons", None)
                        read = lambda: reader(source[0], service) if reader is not None else self.providers.open_seasons(source[0])
                        rail, failure = guarded_detail(read, "seasons", source[1])
                        if failure:
                            payload = (rail, failure)
                        else:
                            payload = (Rail("seasons", source[1], rail), failure)
                        return Outcome(intent, payload, tuple(handles))
                    if intent.kind == "episodes":
                        reader = getattr(self.providers, "nocturne_open_episodes", None)
                        read = lambda: reader(source[0], source[1], source[2], service) if reader is not None else self.providers.open_episodes(source[0], source[1], source[2])
                        rail, failure = guarded_detail(read, "episodes", source[2])
                        if failure:
                            payload = (rail, failure)
                        else:
                            payload = (Rail("episodes", source[2], rail), failure)
                        return Outcome(intent, payload, tuple(handles))
                    if intent.kind == "webshare_search" and source[0] == "search_menu":
                        rail = guarded(self.providers.search_menu, "search", source[1])
                        return Outcome(intent, rail, tuple(handles))
                    if intent.kind == "webshare_search":
                        query, offset, category, sort, title = source
                        try:
                            result = self.providers.webshare_search(query, offset, category, sort)
                            rail = Rail(
                                "files", title, result.files, status="content",
                                error="" if result.files else source_empty[0],
                            )
                            payload = (rail, result.previous, result.following)
                        except (TMDBError, WebshareError, OSError, TypeError, ValueError, OverflowError):
                            payload = (Rail("files", title, status="error"), None, None)
                        return Outcome(intent, payload, tuple(handles))
                    if intent.kind == "webshare_collection":
                        name, unused_epoch, title = source
                        rail = guarded(lambda: self.providers.webshare_collection(name), name, title)
                        return Outcome(intent, rail, tuple(handles))
                    if intent.kind == "webshare_action_play":
                        resolver = self.providers.resolve_webshare_action
                        options = {}
                        if _accepts_cancel(resolver):
                            options["cancel"] = cancel
                        if _accepts_keyword(resolver, "progress"):
                            options["progress"] = lambda value, sequence=intent.sequence: self._playback_preparation.publish(sequence, value)
                        status, playback = resolver(
                            "play", source[0], source[1], **options,
                        )
                        if status == "success":
                            self._private_playbacks.store(intent.sequence, playback)
                        return Outcome(intent, ActionReceipt(intent.sequence, intent.kind, status), tuple(handles))
                    if intent.kind == "webshare_action_mutate":
                        status, unused_playback = self.providers.resolve_webshare_action(
                            source[0], source[1],
                        )
                        return Outcome(intent, ActionReceipt(intent.sequence, intent.kind, status), tuple(handles))
                    if intent.kind == "webshare_history_mutate":
                        operation, value = source
                        if operation == "remember":
                            persisted = self.providers.remember_query(value)
                        else:
                            persisted = self.providers.remove_query(value)
                        status = "success" if persisted else "service_error"
                        return Outcome(intent, ActionReceipt(intent.sequence, intent.kind, status), tuple(handles))
                    if intent.kind == "tmdb_action_watched":
                        self.providers.mark_watched(source[0], source[1])
                        return Outcome(intent, ActionReceipt(intent.sequence, intent.kind, "success"), tuple(handles))
                except Exception as error:
                    if intent.kind in (
                        "webshare_action_play", "webshare_action_mutate", "webshare_history_mutate", "tmdb_action_watched",
                    ):
                        self._private_playbacks.discard(intent.sequence)
                        return Outcome(intent, ActionReceipt(intent.sequence, intent.kind, "service_error"), tuple(handles))
                    return Outcome(intent, error_symbol(error), tuple(handles))
                return Outcome(intent, "unsupported", tuple(handles))

            # GUI values needed by pure workers are captured in immutable intents.
            source_empty = [self._labels.text(30440)]
            operations = {
                kind: read_operation for kind in (
                    "previews", "watchlist", "watchlist_open",
                    "watchlist_open_manual", "watchlist_refresh", "discovery",
                    "seasons", "episodes", "local_library", "local_seasons",
                    "local_episodes", "webshare_search", "webshare_collection",
                    "webshare_action_play", "webshare_action_mutate", "webshare_history_mutate", "tmdb_action_watched",
                )
            }
            coordinator = operation_coordinator
            if coordinator is None:
                read_lifecycle = _WindowReadLifecycle(client)
                self._binding_read_lifecycle = read_lifecycle
                coordinator = NocturneOperationCoordinator(
                    owner=self._nocturne_lifetime,
                    operations=operations,
                    lifecycle=read_lifecycle,
                    gui_thread=threading.current_thread(),
                )
                self._binding_read_lifecycle = None
            self._binding_coordinator = coordinator

            def dispatch_notification(dispatcher=notification_dispatcher):
                if dispatcher is None:
                    import xbmc
                    dispatcher = xbmc.executebuiltin
                dispatcher("Control.SetFocus({0})".format(NOTIFICATION_CONTROL_ID))

            def wake_operations(coordinator=coordinator):
                if not coordinator.has_inbound():
                    return
                dispatch_notification()

            self._playback_preparation = PlaybackProgressChannel(
                lambda unused_snapshot: dispatch_notification()
            )
            coordinator.set_wakeup(wake_operations)
            self._operation_coordinator = coordinator
            self._binding_coordinator = None
            self._nocturne_outcome_handler = nocturne_outcome_handler

        def _fence_failed_binding(self):
            # Queued native callbacks and later cleanup must never reuse partial state.
            self._binding_failed = True
            self.closed = True
            self.initialized = False
            self._resources_closed = True
            coordinator = self._binding_coordinator
            self._binding_coordinator = None
            read_lifecycle = self._binding_read_lifecycle
            self._binding_read_lifecycle = None
            try:
                if coordinator is not None:
                    coordinator.close()
            except Exception:
                pass
            finally:
                if read_lifecycle is not None:
                    try:
                        read_lifecycle.close()
                    except Exception:
                        pass
                private_playbacks = getattr(self, "_private_playbacks", None)
                if private_playbacks is not None:
                    try:
                        private_playbacks.close()
                    except Exception:
                        pass
                self.closed = True
                self.initialized = False

        @property
        def hero(self):
            return self.controller.hero

        def _make_rail(self, source, status="cold", error=""):
            if source.startswith("watchlist_"):
                category = source.rsplit("_", 1)[1]
                return Rail(source, self._labels.text(WATCHLIST_LABEL_IDS[category]), status=status, error=error)
            return Rail(source, self._labels.source(source), status=status, error=error)

        def _selected_rail(self):
            target = self._grid_renderer.slot_target(self._active_rail_control)
            if target is None:
                target = (self.controller.section_index, self.controller.card_index)
            index = target[0]
            if not 0 <= index < len(self.controller.rails):
                return None, None
            return index, self.controller.rails[index]

        def _placeholder_for_rail(self, rail):
            if rail.cards or rail.status == "cold":
                return ""
            if rail.status == "loading":
                return self._labels.text(30466)
            if rail.status == "error":
                return self._labels.text(30476)
            if rail.status == "configuration":
                return rail.error or self._labels.text(30402)
            if rail.key == "queue":
                return self._labels.text(30473)
            if rail.key == "history":
                return self._labels.text(30474)
            if rail.key == "files" and rail.status == "content":
                return self._labels.text(30205)
            return rail.error or self._labels.text(30440)

        def _grid_control_for_target(self, section, card=None):
            if not 0 <= section < len(self.controller.rails):
                return None
            rail = self.controller.rails[section]
            if card is None:
                card = self.controller.card_index if self.controller.section_index == section else self._rail_positions.get(rail.key, 0)
            if rail.cards:
                card = min(max(0, card), len(rail.cards) - 1)
            else:
                card = 0
            return next((
                control_id for control_id in _GRID_CONTROL_IDS
                if self._grid_renderer.slot_target(control_id) == (section, card)
            ), None)

        def _apply_grid_target(self, target):
            if target is None or not 0 <= target[0] < len(self.controller.rails):
                return False
            section, card = target
            if target != (self.controller.section_index, self.controller.card_index):
                self._presentation_focus_revision += 1
            rail = self.controller.rails[section]
            if rail.cards:
                self._visited_rails.add(rail.key)
                if not 0 <= card < len(rail.cards):
                    return False
                self.controller.focus(section, card)
                self._rail_positions[rail.key] = card
            else:
                self.controller.section_index = section
                self.controller.card_index = 0
            self._update_hero()
            return True

        def _placeholder(self):
            unused, rail = self._selected_rail()
            if rail is None or rail.cards or rail.status == "cold":
                return None
            if rail.status == "loading":
                return self._labels.text(30466)
            if rail.status in ("error", "configuration"):
                return rail.error or self._labels.text(30402)
            if rail.key == "queue":
                return self._labels.text(30473)
            if rail.key == "history":
                return self._labels.text(30474)
            return rail.error or self._labels.text(30440)

        def _rail_has_action(self, index):
            if not 0 <= index < len(self.controller.rails):
                return False
            rail = self.controller.rails[index]
            return bool(rail.cards) or rail.status in ("loading", "error") or (
                rail.key == "files" and rail.status == "content"
            )

        def _call_rail(self, method, *args):
            try:
                return method(*args)
            except (TMDBError, WebshareError, OSError, TypeError, ValueError):
                logger = getattr(self.providers, "runtime", None)
                if logger is not None and getattr(logger, "logger", None) is not None:
                    logger.logger.exception("Netflix media rail failed")
                raise

        def _show_loading(self, index, render=True):
            rail = self.controller.rails[index]
            already_loading = rail.status == "loading" and not rail.cards
            if not already_loading:
                self.controller.replace_rail(Rail(rail.key, rail.title, status="loading"))
            if render and not already_loading:
                self._render_rail_controls()
                self._update_hero()

        def _read_focus_is_current(
            self, current_focus, previous_focus, focus_revision, focused_target, focused_card,
        ):
            if current_focus not in (previous_focus, NOTIFICATION_CONTROL_ID):
                return False
            focus_changed = focus_revision is not None and focus_revision != self._user_focus_revision
            identity_focus = self._native_focus_id if current_focus == NOTIFICATION_CONTROL_ID else current_focus
            current_target = self._grid_renderer.slot_target(identity_focus) if focus_changed else None
            if focus_changed and current_target is None:
                return False
            if focus_revision is None or focused_target is None or not focus_changed:
                return True
            current_card = None
            section, card_index = current_target
            if 0 <= section < len(self.controller.rails):
                cards = self.controller.rails[section].cards
                if 0 <= card_index < len(cards):
                    current_card = cards[card_index]
            if current_card is None:
                return True
            return not (
                current_target != focused_target
                or focused_card is not None
                and (current_card.media != focused_card.media or current_card.media_id != focused_card.media_id)
            )

        def _present_rail(
            self, index, rail, previous_focus, preserve_slot=False, queue_epoch=None,
            focus_revision=None, focused_target=None, render=True, focused_card=None,
        ):
            if queue_epoch is not None and queue_epoch != self._queue_epoch:
                return None
            current_focus = self.getFocusId()
            category_restore = self._category_restore if self.screen in ("movies", "shows") else None
            preferred_key, previous_card = category_restore or (None, None)
            preferred_section = next((
                section for section, current in enumerate(self.controller.rails)
                if current.key == preferred_key
            ), None)
            if focused_target is None:
                focused_target = self._grid_renderer.slot_target(previous_focus)
            if focused_card is None and focused_target is not None:
                section, card_index = focused_target
                if 0 <= section < len(self.controller.rails):
                    cards = self.controller.rails[section].cards
                    if 0 <= card_index < len(cards):
                        focused_card = cards[card_index]
            restore_previous = self._read_focus_is_current(
                current_focus, previous_focus, focus_revision, focused_target, focused_card,
            )
            restore_preferred = preferred_key is not None and restore_previous
            if category_restore is not None and not restore_previous:
                self._category_restore = None
            if rail.status in ("error", "configuration") and not rail.error:
                rail = Rail(rail.key, rail.title, rail.cards, status=rail.status, error=self._labels.text(30402))
            self.controller.replace_rail(rail)
            if restore_preferred and rail.key != preferred_key and preferred_section is not None:
                self.controller.section_index = preferred_section
                self.controller.card_index = 0
            if rail.status == "error" and rail.key in self._read_restart_descriptors:
                self._failed_read_rails[rail.key] = rail
            else:
                self._failed_read_rails.pop(rail.key, None)
            restored_identity = False
            if (
                restore_previous and (not restore_preferred or rail.key == preferred_key)
                and focused_target is not None and focused_target[0] == index and rail.cards
            ):
                position = next((
                    card_index for card_index, card in enumerate(rail.cards)
                    if focused_card is not None
                    and card.media == focused_card.media and card.media_id == focused_card.media_id
                ), None)
                if position is None:
                    position = min(focused_target[1], len(rail.cards) - 1)
                self.controller.focus(index, position)
                self._rail_positions[rail.key] = position
                restored_identity = True
            if rail.cards and not restored_identity:
                position = min(self._rail_positions.get(rail.key, 0), len(rail.cards) - 1)
                if restore_preferred and rail.key == preferred_key:
                    position = next((
                        card_index for card_index, card in enumerate(rail.cards)
                        if previous_card is not None
                        and card.media == previous_card.media and card.media_id == previous_card.media_id
                    ), position)
                    self.controller.focus(index, position)
                    self._category_restore = None
                elif not restore_preferred and (self.controller.hero is None or self.controller.section_index == index):
                    self.controller.focus(index, position)
                self._rail_positions[rail.key] = position
            elif rail.status in ("error", "configuration") and not rail.cards and (
                self.controller.hero is None or self.controller.section_index == index
            ):
                self.controller.section_index = index
                self.controller.card_index = 0
            self._synchronize_rail_slots(start=self._visible_start if preserve_slot else None)
            if not render:
                return rail
            self._render_rail_controls()
            self._update_hero()
            completion_focus = previous_focus if restore_previous else (
                self._native_focus_id if current_focus == NOTIFICATION_CONTROL_ID else current_focus
            )
            self._focus_after_actions(completion_focus)
            return rail

        def _invalidate_nocturne_reads(self):
            self._nocturne_generation += 1
            action_kinds = ("webshare_action_play", "webshare_action_mutate", "webshare_history_mutate", "tmdb_action_watched")
            for sequence, context in tuple(self._nocturne_read_contexts.items()):
                if context["intent"].kind not in action_kinds:
                    self._nocturne_read_contexts.pop(sequence, None)
            self._nocturne_active_intents.clear()
            self._nocturne_active_intent = None
            self._grid_requested_sources.clear()
            coordinator = getattr(self, "_operation_coordinator", None)
            if coordinator is not None:
                coordinator.retire_stale_reads(cancel_playback=True)
            pending = self._pending_action
            if pending is not None and pending["intent"].kind == "webshare_action_play":
                self._playback_preparation.finish(pending["intent"].sequence)
                self._present_playback_preparation()

        def _scoped_restart_descriptor(self, kind, source_key, index):
            if kind == "previews":
                if index in (0, 1):
                    category = "movies" if index == 0 else "shows"
                    return (
                        "watchlist", ("preview", category, source_key[4 + index]), (index,),
                    )
                return "discovery", ("popular_movies", 0, source_key[-1]), (index,)
            if kind == "watchlist" and source_key[0] == "media":
                if index == 0:
                    return "watchlist", ("preview", source_key[1], source_key[2]), (index,)
                return (
                    "discovery", ("popular_" + source_key[1], 0, source_key[3]), (index,),
                )
            if kind in ("watchlist_open", "watchlist_open_manual"):
                category = "movies" if index == 0 else "shows"
                return (
                    "watchlist_refresh",
                    ("retry", category, source_key[2 + index], kind == "watchlist_open_manual"),
                    (index,),
                )
            return kind, source_key, (index,)

        def _begin_nocturne_read(self, kind, source_key, indices, previous=None, original_focus=None):
            if self.closed:
                return False
            self._nocturne_sequence += 1
            registration = presentation_domain(kind, source_key)
            generation = self._nocturne_source_generations.get(registration, 0) + 1
            self._nocturne_source_generations[registration] = generation
            intent = Intent(
                self._nocturne_sequence, generation,
                kind, source_key,
            )
            previous_focus = self.getFocusId() if original_focus is None else original_focus
            focused_target = self._grid_renderer.slot_target(previous_focus) if type(previous_focus) is int else None
            focused_rail = focused_target[0] if focused_target is not None else None
            focused_card = None
            if focused_target is not None and 0 <= focused_rail < len(self.controller.rails):
                cards = self.controller.rails[focused_rail].cards
                if 0 <= focused_target[1] < len(cards):
                    focused_card = cards[focused_target[1]]
            if previous is None and focused_card is not None:
                previous = focused_card, focused_target[0], focused_target[1]
            context = {
                "intent": intent,
                "registration": registration,
                "lifetime_generation": self._nocturne_generation,
                "screen": self.screen,
                "presentation_epoch": self._grid_presentation,
                "previous": previous,
                "previous_focus": previous_focus,
                "focus_revision": self._user_focus_revision,
                "focused_target": focused_target,
                "focused_card": focused_card,
                "preserve_slots": {
                    index: focused_rail == index and focused_target is not None
                    for index in indices
                },
            }
            self._nocturne_read_contexts[intent.sequence] = context
            self._nocturne_active_intents[registration] = intent
            self._nocturne_active_intent = intent
            if kind == "discovery":
                self._discovery_retries[source_key[0]] = source_key[1]
            screen_descriptor = (
                self.screen,
                tuple(self.controller.rails[index].key for index in indices),
                (kind, source_key, indices),
            )
            for index in indices:
                rail = self.controller.rails[index]
                self._screen_read_descriptors[rail.key] = screen_descriptor
                self._read_restart_descriptors[rail.key] = self._scoped_restart_descriptor(
                    kind, source_key, index,
                )
                self._failed_read_rails.pop(rail.key, None)
                self._show_loading(index)
            context["focus_revision"] = self._user_focus_revision
            if self._operation_coordinator.start(intent):
                return True
            self._nocturne_read_contexts.pop(intent.sequence, None)
            if self._nocturne_active_intents.get(registration) == intent:
                self._nocturne_active_intents.pop(registration, None)
            if self._nocturne_active_intent == intent:
                self._nocturne_active_intent = None
            for index in indices:
                previous_rail = self.controller.rails[index]
                self._present_rail(
                    index,
                    Rail(previous_rail.key, previous_rail.title, status="error", error=self._labels.text(30402)),
                    previous_focus, context["preserve_slots"].get(index, False),
                )
            return False

        def _display_rail_indices(self):
            indices = []
            for index, rail in enumerate(self.controller.rails):
                skip = (
                    self.screen == "home"
                    and rail.key.startswith("watchlist_")
                    and not rail.cards
                    and rail.status not in ("configuration", "error")
                )
                if not skip:
                    indices.append(index)
            return indices

        def _synchronize_rail_slots(self, start=None):
            display_indices = self._display_rail_indices()
            if not display_indices:
                self._visible_start = 0
                return
            if start is None:
                selected = self.controller.section_index
                start = display_indices.index(selected) if selected in display_indices else 0
            self._visible_start = min(max(0, start), len(display_indices) - 1)

        def _reset_rails(
            self, rails, previous=None, preserve_read_epoch=False, render=True,
            preferred_rail_key=None,
        ):
            if not preserve_read_epoch:
                self._grid_presentation += 1
                self._grid_requested_sources.clear()
            previous_focus = self.getFocusId()
            if previous_focus == NOTIFICATION_CONTROL_ID:
                previous_focus = self._native_focus_id
            if self._grid_screen != self.screen:
                self._grid_offset = 0
                self._grid_requested_sources.clear()
            previous_card, previous_section, previous_index = previous or (
                self.controller.hero or self.detail_card,
                self.controller.section_index,
                self.controller.card_index,
            )
            self._visible_start = 0
            self.controller.screen = self.screen
            self.controller.rails = ()
            self.controller.section_index = 0
            self.controller.card_index = 0
            for rail in rails:
                self.controller.replace_rail(rail)
            preferred_section = next((
                section for section, rail in enumerate(self.controller.rails)
                if rail.key == preferred_rail_key
            ), None)
            matched = False
            if previous_card is not None:
                if preferred_section is not None:
                    sections = [preferred_section]
                else:
                    sections = [section for section in range(len(self.controller.rails)) if section != previous_section]
                    if 0 <= previous_section < len(self.controller.rails):
                        sections.insert(0, previous_section)
                for section in sections:
                    rail = self.controller.rails[section]
                    for index, card in enumerate(rail.cards):
                        if card.media == previous_card.media and card.media_id == previous_card.media_id:
                            self.controller.focus(section, index)
                            self._rail_positions[rail.key] = index
                            matched = True
                            break
                    if matched:
                        break
            if not matched and previous_card is not None:
                section = preferred_section if preferred_section is not None else min(previous_section, len(self.controller.rails) - 1)
                if section is not None and self.controller.rails and self.controller.rails[section].cards:
                    index = min(previous_index, len(self.controller.rails[section].cards) - 1)
                    self.controller.focus(section, index)
                    self._rail_positions[self.controller.rails[section].key] = index
                    matched = True
            if not matched:
                if preferred_section is not None:
                    self.controller.section_index = preferred_section
                    self.controller.card_index = 0
                    self._rail_positions[preferred_rail_key] = previous_index
                else:
                    self.controller._focus_first_usable()
            self._synchronize_rail_slots()
            if not render:
                return
            self._render_rail_controls()
            self._update_hero()
            self._focus_after_actions(previous_focus)

        def _show_home(self):
            previous = (
                self.controller.hero or self.detail_card,
                self.controller.section_index,
                self.controller.card_index,
            )
            self.screen = "home"
            self.detail_card = None
            self._detail_source_key = None
            self._season_show_card = None
            self._clear_history()
            rails = [
                self._make_rail("watchlist_movies", status="loading"),
                self._make_rail("watchlist_shows", status="loading"),
            ]
            for source in _SOURCES:
                rails.append(self._make_rail(
                    source,
                    status="loading" if source == "popular_movies" else "cold",
                ))
            self._reset_rails(rails)

            source_key = (
                "home", "watchlist_movies", "watchlist_shows", "popular_movies",
                self._labels.text(WATCHLIST_LABEL_IDS["movies"]), self._labels.text(WATCHLIST_LABEL_IDS["shows"]), self._labels.text(30464),
            )
            self._begin_nocturne_read("previews", source_key, (0, 1, 2), previous=previous)

        def _show_media(self, category, preferred_rail_key=None):
            previous = (
                self.controller.hero or self.detail_card,
                self.controller.section_index,
                self.controller.card_index,
            )
            self.screen = category
            self.detail_card = None
            self._clear_history()
            source = "popular_" + category
            rails = [
                self._make_rail(
                    candidate,
                    status="loading" if candidate == source else "cold",
                )
                for candidate in _SOURCES
                if candidate.endswith(category)
            ]
            self._category_restore = (
                (preferred_rail_key, previous[0])
                if preferred_rail_key is not None else None
            )
            self._reset_rails(rails, previous=previous, preferred_rail_key=preferred_rail_key)
            source_key = (
                source, self._discovery_retries.get(source, 0), self._labels.source(source),
            )
            self._begin_nocturne_read("discovery", source_key, (0,), previous=previous)

        def _show_watchlist(self, manual_refresh=False, original_focus=None):
            original_focus = self.getFocusId() if original_focus is None else original_focus
            previous_card = self.detail_card or self.controller.hero
            if previous_card is not None and previous_card.media == "show_all" and previous_card.media_id in ("movies", "shows"):
                category = previous_card.media_id
            else:
                category = "movies" if previous_card is None or previous_card.media == "movie" else "shows"
            previous = (
                previous_card,
                0 if category == "movies" else 1,
                self._rail_positions.get("watchlist_" + category, self.controller.card_index),
            )
            self.screen = "watchlist"
            self.detail_card = None
            self._clear_history()
            self._reset_rails([
                self._make_rail("watchlist_movies", status="loading"),
                self._make_rail("watchlist_shows", status="loading"),
            ], previous=previous)
            epoch = self._queue_epoch
            kind = "watchlist_open_manual" if manual_refresh else "watchlist_open"
            self._begin_nocturne_read(
                kind,
                ("watchlist", epoch, self._labels.text(WATCHLIST_LABEL_IDS["movies"]), self._labels.text(WATCHLIST_LABEL_IDS["shows"])),
                (0, 1), previous=previous, original_focus=original_focus,
            )

        def _show_local_library(self):
            original_focus = self.getFocusId()
            self._invalidate_nocturne_reads()
            self._clear_history()
            self.screen = "local_library"
            self.detail_card = None
            self._reset_rails([
                Rail("local_movies", self._labels.text(30495), status="loading"),
                Rail("local_shows", self._labels.text(30496), status="loading"),
            ])
            self._begin_nocturne_read(
                "local_library", ("local_library",), (0, 1),
                original_focus=original_focus,
            )

        def _show_local_seasons(self, card):
            self.destination = None
            self._season_show_card = card
            self.detail_card = card
            self._push_screen("local_seasons", ())
            self.screen = "local_seasons"
            self._reset_rails([Rail("local_seasons", card.title, status="loading")])
            self._begin_nocturne_read(
                "local_seasons", (card.media_id, card.title), (0,),
            )

        def _show_local_episodes(self, card):
            self.destination = None
            self.detail_card = card
            self._push_screen("local_episodes", ())
            self.screen = "local_episodes"
            self._reset_rails([Rail("local_episodes", card.title, status="loading")])
            self._begin_nocturne_read(
                "local_episodes", (card.action, card.season, card.title), (0,),
            )

        def _show_utility(self, name, origin="navigation"):
            restore_search = origin == "search" and self.screen == "search" and name != "search"
            if restore_search:
                self._push_screen(name)
            self._invalidate_nocturne_reads()
            self.detail_card = None
            self.previous_offset = None
            self.next_offset = None
            if name == "search":
                self._clear_history()
                original_focus = self.getFocusId()
                self.screen = name
                title = self._labels.text(30201)
                self._reset_rails([Rail("search", title, status="loading")])
                self._begin_nocturne_read(
                    "webshare_search", ("search_menu", title), (0,),
                    original_focus=original_focus,
                )
                return
            self._show_collection(name, preserve_history=restore_search)

        def _show_collection(self, name, original_focus=None, preserve_history=False):
            original_focus = self.getFocusId() if original_focus is None else original_focus
            self.screen = name
            self.detail_card = None
            if not preserve_history:
                self._clear_history()
            title = self._labels.text(30202 if name == "queue" else 30203)
            self._reset_rails([Rail(name, title, status="loading")])
            epoch = self._queue_epoch
            self._begin_nocturne_read(
                "webshare_collection", (name, epoch, title), (0,), original_focus=original_focus,
            )

        def _refresh_queue_membership(self, name, collection, epoch):
            if name == "queue" and epoch == self._queue_epoch and collection is not None and collection.status == "content":
                self._queue_membership = {str(card.media_id) for card in collection.cards}

        def _invalidated_screen_read_descriptors(self):
            descriptors = []
            seen = set()
            local_reload = self.screen == "local_library"
            statuses = ("loading", "error", "configuration", "content", "cache", "empty") if local_reload else ("loading", "error")
            for index, rail in enumerate(self.controller.rails):
                if rail.status not in statuses:
                    continue
                if local_reload:
                    descriptor = ("local_library", ("local_library",), tuple(range(len(self.controller.rails))))
                    registered = (self.screen, tuple(item.key for item in self.controller.rails), descriptor)
                else:
                    registered = self._screen_read_descriptors.get(rail.key)
                    if registered is None:
                        continue
                screen, rail_keys, descriptor = registered
                if screen != self.screen:
                    continue
                kind, source_key, indices = descriptor
                current_keys = tuple(
                    self.controller.rails[position].key
                    if 0 <= position < len(self.controller.rails) else None
                    for position in indices
                )
                if current_keys != rail_keys:
                    continue
                in_flight = False
                if len(indices) > 1:
                    registration = presentation_domain(kind, source_key)
                    active = self._nocturne_active_intents.get(registration)
                    context = self._nocturne_read_contexts.get(
                        active.sequence if active is not None else None,
                    )
                    in_flight = (
                        context is not None and context.get("intent") == active
                        and context.get("screen") == self.screen
                        and context.get("lifetime_generation") == self._nocturne_generation
                    )
                if not local_reload and len(indices) > 1 and not in_flight and any(
                    self.controller.rails[position].cards
                    or self.controller.rails[position].status in ("content", "cache")
                    for position in indices
                ):
                    if rail.status != "error":
                        continue
                    descriptor = self._read_restart_descriptors.get(rail.key)
                    if descriptor is None:
                        continue
                    kind, source_key, indices = descriptor
                    rail_keys = (rail.key,)
                identity = (kind, source_key, indices)
                if identity not in seen:
                    seen.add(identity)
                    descriptors.append((screen, rail_keys, descriptor))
            return descriptors

        def _restart_invalidated_screen_reads(self):
            descriptors = self._settings_invalidated_reads
            self._settings_invalidated_reads = None
            if descriptors is None:
                descriptors = self._invalidated_screen_read_descriptors()
            scheduled = 0
            statuses = ("loading", "error", "configuration", "content", "cache", "empty") if self.screen == "local_library" else ("loading", "error")
            for screen, rail_keys, descriptor in descriptors:
                if self.closed or self.screen != screen:
                    continue
                kind, source_key, indices = descriptor
                current_keys = tuple(
                    self.controller.rails[position].key
                    if 0 <= position < len(self.controller.rails) else None
                    for position in indices
                )
                if current_keys != rail_keys or not any(
                    self.controller.rails[position].status in statuses
                    for position in indices
                ):
                    continue
                if kind in ("watchlist_open", "watchlist_open_manual"):
                    source_key = (source_key[0], self._queue_epoch) + tuple(source_key[2:])
                elif kind == "webshare_collection":
                    source_key = (source_key[0], self._queue_epoch) + tuple(source_key[2:])
                if self._begin_nocturne_read(kind, source_key, indices):
                    scheduled += 1
            return scheduled

        def _open_settings(self):
            if self._settings_open:
                self._addon.openSettings()
                return
            self._settings_open = True
            self._settings_invalidated_reads = self._invalidated_screen_read_descriptors()
            settings_returned = False
            try:
                self._invalidate_nocturne_reads()
                self._queue_epoch += 1
                self._queue_membership = None
                self._addon.openSettings()
                settings_returned = True
            finally:
                try:
                    clear_local = (
                        not self.closed
                        and not self._addon.getSetting("local_path").strip()
                        and self.screen in _LOCAL_SCREENS
                    )
                    if clear_local:
                        self._settings_invalidated_reads = []
                        self._invalidate_nocturne_reads()
                        self._show_home()
                    elif not self.closed:
                        self._update_navigation()
                        if settings_returned:
                            self._restart_invalidated_screen_reads()
                finally:
                    self._settings_invalidated_reads = None
                    self._settings_open = False

        def _mutate_search_history(self, operation, value):
            if self.closed:
                return False
            source = (operation, value)
            self._nocturne_sequence += 1
            registration = presentation_domain("webshare_history_mutate", source)
            generation = self._nocturne_source_generations.get(registration, 0) + 1
            self._nocturne_source_generations[registration] = generation
            intent = Intent(
                self._nocturne_sequence, generation, "webshare_history_mutate", source
            )
            if self._operation_coordinator.start(intent):
                return True
            self.providers.runtime.notify(self._labels.text(30107))
            return False

        def _ask_search(self):
            value = self.providers.runtime.ask("", self._labels.text(30205))
            if value is None:
                return
            self._mutate_search_history("remember", value)
            self.search_category = None
            self.search_sort = None
            self._show_webshare_results(value)

        def _show_webshare_results(self, what=None, offset=0, original_focus=None):
            original_focus = self.getFocusId() if original_focus is None else original_focus
            if self.screen in ("search", "files", "detail", "home", "movies", "shows", "watchlist"):
                self._push_screen("files", ())
            else:
                self._clear_history()
            if what is not None:
                self.search_query = what
                self.previous_offset = None
                self.next_offset = None
            self.search_offset = offset
            self.screen = "files"
            self.detail_card = None
            if self.search_query == BROWSING_SENTINEL:
                title = self._labels.text(30209 if self.search_sort == "largest" else 30208)
            else:
                title = self.search_query or self._labels.text(30201)
            self._reset_rails([Rail("files", title, status="loading")])
            self._begin_nocturne_read(
                "webshare_search",
                (self.search_query, self.search_offset, self.search_category, self.search_sort, title),
                (0,), original_focus=original_focus,
            )

        def open_show_more(self, section_index):
            if not 0 <= section_index < len(self.controller.rails):
                return
            key = self.controller.rails[section_index].key
            if key.startswith("watchlist_"):
                self._show_watchlist()
            elif key in _SOURCES:
                self._show_media(
                    "shows" if key.endswith("shows") else "movies",
                    preferred_rail_key=key,
                )

        def _show_more_for_rail(self, rail):
            return rail.key in _SOURCES or rail.key in ("watchlist_movies", "watchlist_shows")

        def _new_grid_document(self):
            indices = self._display_rail_indices()
            hero_bottom = 385 + action_layout.plot_reflow_offset(self._action_layout_family)
            return build_grid_document(
                tuple(self.controller.rails[index] for index in indices),
                hero_bottom,
                sections=tuple(indices),
                file_rows=self.screen == "files",
            )

        def _grid_structure_signature(self):
            return (
                self.screen,
                tuple(
                    (rail.key, rail.title, rail.status, len(rail.cards))
                    for rail in self.controller.rails
                ),
            )

        def _current_grid_document(self):
            signature = self._grid_structure_signature()
            if self._grid_document is None or self._grid_document_signature != signature:
                self._grid_document = self._new_grid_document()
                self._grid_document_signature = signature
            return self._grid_document

        def _position_grid_hero(self):
            offset = self._grid_offset
            viewport_top = self._grid_renderer.viewport_top
            viewport_bottom = self._grid_renderer.viewport_bottom
            fontset = self._action_layout_family == "nocturne"
            positions = {
                1012: (32, 152),
                1002: (32, 170 if fontset else 173),
                1003: (32, 236 if fontset else 237),
                1004: (32, 261 if fontset else 265),
            }
            heights = {1002: 66, 1003: 25, 1004: 62 if fontset else 68}
            desired = []
            for control_id, (x, y) in positions.items():
                desired.append((control_id, "setPosition", (x, y - offset)))
            for control_id, height in heights.items():
                y = positions[control_id][1] - offset
                fully_visible = viewport_top <= y and y + height <= viewport_bottom
                if control_id == 1002:
                    fully_visible = fully_visible and bool(self._hero_signature and self._hero_signature[1])
                desired.append((control_id, "setVisible", (fully_visible,)))
            unused_signature, unused_labels, visibility, visible_actions, unused_widths, unused_text_widths, unused_text_offsets, positions = self._action_presentation()
            for control_id in range(1005, 1012):
                if control_id in positions:
                    x, y = positions[control_id]
                else:
                    x = {1005: 32, 1006: 213, 1007: 395, 1008: 571, 1009: 654, 1010: 729, 1011: 881}[control_id]
                    y = action_layout.ACTION_Y + action_layout.plot_reflow_offset(self._action_layout_family)
                desired.append((control_id, "setPosition", (x, y - offset)))
                fully_visible = viewport_top <= y - offset and y - offset + 36 <= viewport_bottom
                desired.append((control_id, "setVisible", (control_id in visible_actions and fully_visible,)))
            icon_y = 342 + action_layout.plot_reflow_offset(self._action_layout_family) - offset
            desired.append((1013, "setPosition", (action_layout.PLAY_ICON_X, icon_y)))
            desired.append((1013, "setVisible", (bool(visibility[1013]) and viewport_top <= icon_y and icon_y + 10 <= viewport_bottom,)))
            signature = (
                tuple(self.getControl(control_id) for control_id, unused_method, unused_args in desired),
                tuple(desired),
            )
            if signature == self._grid_hero_layout_signature:
                return
            for control_id, method, args in desired:
                getattr(self.getControl(control_id), method)(*args)
            self._grid_hero_layout_signature = signature

        def _render_rail_controls(self):
            self._grid_screen = self.screen
            self._current_grid_document()
            self._grid_offset = clamp_scroll(
                self._grid_document, self._grid_offset,
                self._grid_renderer.viewport_bottom, self._grid_renderer.bottom_margin,
            )
            selected = (self.controller.section_index, self.controller.card_index)
            self._grid_renderer.render(
                self._grid_document, self.controller.rails, self._grid_offset,
                selected, self.getFocusId(),
            )
            self._grid_offset = self._grid_renderer.scroll_offset
            self._position_grid_hero()
            self._request_visible_grid_sources()

        def _request_visible_grid_sources(self):
            if self.closed or not self._grid_reads_enabled or self._grid_document is None:
                return
            preload = CARD_ROW_HEIGHT + BLOCK_GAP
            viewport_top = self._grid_renderer.viewport_top - preload
            viewport_bottom = self._grid_renderer.viewport_bottom + preload
            placements = visible_blocks(
                self._grid_document, self._grid_offset, viewport_top, viewport_bottom,
            )
            for section in dict.fromkeys(
                placement.block.section for placement in placements
            ):
                if self.closed or not 0 <= section < len(self.controller.rails):
                    return
                rail = self.controller.rails[section]
                if (
                    rail.status != "cold" or rail.key not in _SOURCES
                    or rail.key in self._grid_requested_sources
                ):
                    continue
                source_key = (rail.key, self._discovery_retries.get(rail.key, 0), self._labels.source(rail.key))
                active = self._nocturne_active_intents.get(presentation_domain("discovery", source_key))
                context = self._nocturne_read_contexts.get(active.sequence) if active is not None else None
                if (
                    context is not None and context["screen"] == self.screen
                    and context["presentation_epoch"] == self._grid_presentation
                ):
                    continue
                self._grid_requested_sources.add(rail.key)
                self._begin_nocturne_read("discovery", source_key, (section,))

        def _grid_slot_fully_visible(self, control_id):
            return (
                self._grid_renderer.slot_target(control_id) is not None
                and self.getControl(control_id).getHeight() == self._grid_renderer.slot_height(control_id)
            )

        def _grid_selection_visible(self):
            return (
                self.getFocusId() == self._grid_control_for_target(
                    self.controller.section_index, self.controller.card_index,
                )
                and self._grid_slot_fully_visible(self.getFocusId())
            )

        def _status_route_roles(self):
            roles = {}
            for index, rail in enumerate(self.controller.rails):
                if rail.cards:
                    roles[index] = "content"
                elif rail.status == "loading":
                    roles[index] = "loading"
                elif rail.status == "error":
                    roles[index] = "error"
                elif rail.key == "files" and rail.status == "content":
                    roles[index] = "empty-actionable"
                else:
                    roles[index] = "empty-inert"
            return roles

        def _presentation_route_state(self, focus_id=None):
            if focus_id is None:
                focus_id = self.getFocusId()
            navigation = tuple(
                control_id for control_id in (2001, 2002, 2003, 2004, 2005, 2009, 2006, 2007, 2008)
                if not callable(getattr(self.getControl(control_id), "isVisible", None))
                or self.getControl(control_id).isVisible()
            )
            actions = tuple(
                control_id for control_id in self._visible_actions
                if self._cta_fully_visible(control_id)
            )
            slots = {
                control_id: self._grid_renderer.slot_target(control_id)
                for control_id in _GRID_CONTROL_IDS
                if self._grid_renderer.slot_target(control_id) is not None
            }
            fully_visible = frozenset(
                control_id for control_id in slots
                if self._grid_slot_fully_visible(control_id)
            )
            document = self._current_grid_document()
            positions = {
                index: self._rail_positions.get(rail.key, 0)
                for index, rail in enumerate(self.controller.rails)
            }
            positions[self.controller.section_index] = self.controller.card_index
            visited = frozenset(
                index for index, rail in enumerate(self.controller.rails)
                if rail.key in self._visited_rails
            )
            grid_targets = GridRouteTargets(
                slots=slots,
                document=document,
                fully_visible=fully_visible,
                positions=positions,
                visited=visited,
            )
            return PresentationRouteState(
                screen=self.screen,
                epoch=self._grid_presentation,
                focus_id=focus_id,
                selected_target=(self.controller.section_index, self.controller.card_index),
                navigation_targets=NavigationRouteTargets(navigation, self._active_navigation()),
                action_targets=ActionRouteTargets(actions, tuple(range(1005, 1012))),
                grid_targets=grid_targets,
                more_targets={
                    control_id: self._grid_renderer.more_target(control_id)
                    for control_id in range(5301, 5307)
                    if self._grid_renderer.more_target(control_id) is not None
                },
                status_roles=self._status_route_roles(),
            )

        def _focus_grid_route_target(self, target, direction=None, apply_focus=True, recover=True):
            if not self._apply_grid_target(target):
                return None
            display_indices = self._display_rail_indices()
            if direction is not None and target[0] in display_indices:
                self._synchronize_rail_slots(start=display_indices.index(target[0]))
            if self._is_first_grid_target(target) and (
                direction == "up" or (direction is None and self.screen == "home" and self._user_focus_revision == 0)
            ):
                self._grid_offset = 0
            elif direction is None and self.screen == "home" and self._grid_offset == 0:
                self._grid_offset = 0
            else:
                self._grid_offset = scroll_to_target(
                    self._grid_document, target[0], target[1], self._grid_offset,
                    self._grid_renderer.viewport_top, self._grid_renderer.viewport_bottom,
                    self._grid_renderer.bottom_margin,
                )
            if direction is None:
                reads_enabled = self._grid_reads_enabled
                self._grid_reads_enabled = False
                try:
                    self._render_rail_controls()
                finally:
                    self._grid_reads_enabled = reads_enabled
            else:
                self._render_rail_controls()
            focus_id = self._grid_control_for_target(*target)
            if not self._grid_slot_fully_visible(focus_id):
                if not recover:
                    return None
                state = self._presentation_route_state()
                command = self._remote_router.reconcile_focus(
                    state, preferred_target=VisibleGridPreference(1, require_visible=True),
                )
                if self._is_grid_target(command.target):
                    if command.target == target:
                        return None
                    return self._focus_grid_route_target(
                        command.target, direction, apply_focus, recover=False,
                    )
                self._active_rail_control = None
                if not apply_focus:
                    return command.target if type(command.target) is int else None
                return command.target if self._apply_route_command(command, direction) else None
            self._active_rail_control = focus_id
            if apply_focus:
                self._route_focus_apply = focus_id
                try:
                    if self.getFocusId() != focus_id:
                        self.setFocusId(focus_id)
                    else:
                        reads_enabled = self._grid_reads_enabled
                        self._grid_reads_enabled = False
                        try:
                            self._update_focus_frame(focus_id)
                        finally:
                            self._grid_reads_enabled = reads_enabled
                finally:
                    self._route_focus_apply = None
            return focus_id

        @staticmethod
        def _is_grid_target(target):
            return type(target) is tuple and len(target) == 2

        def _apply_route_command(self, command, direction=None):
            if command.kind == NOP:
                return False
            if command.kind != FOCUS:
                return False
            if self._is_grid_target(command.target):
                return self._focus_grid_route_target(command.target, direction)
            if type(command.target) is not int:
                return False
            if self.getFocusId() != command.target:
                self.setFocusId(command.target)
            else:
                self._update_focus_frame(command.target)
            return True

        def _reconcile_grid_focus(self, delta):
            state = self._presentation_route_state()
            command = self._remote_router.reconcile_focus(
                state, preferred_target=VisibleGridPreference(delta),
            )
            self._apply_route_command(command)

        def _scroll_grid(self, delta):
            if self._grid_document is None:
                self._render_rail_controls()
            self._grid_offset = page_scroll(
                self._grid_document, self._grid_offset, delta,
                self._grid_renderer.viewport_top, self._grid_renderer.viewport_bottom,
                self._grid_renderer.bottom_margin,
            )
            self._render_rail_controls()
            if self._active_rail_control is not None and not self._grid_selection_visible():
                self._reconcile_grid_focus(delta)
            return True

        def _scroll_grid_pointer(self, pointer_y):
            if self._grid_renderer.max_offset > 0 and type(pointer_y) in (int, float):
                thumb_height = self.getControl(5702).getHeight()
                travel = max(1, self._grid_renderer.viewport_height - thumb_height)
                ratio = (
                    pointer_y - self._grid_renderer.viewport_top - thumb_height / 2.0
                ) / float(travel)
                ratio = min(1.0, max(0.0, ratio))
                self._scroll_grid(
                    int(round(ratio * self._grid_renderer.max_offset)) - self._grid_offset,
                )
            elif self._active_rail_control is not None and not self._grid_selection_visible():
                self._reconcile_grid_focus(0)

        def _pointer_y(self, action):
            get_amount_y = getattr(action, "getAmount2", None)
            amount_y = get_amount_y() if callable(get_amount_y) else None
            value = None
            if type(amount_y) in (int, float) and math.isfinite(amount_y):
                import xbmc
                try:
                    window_height = float(self.getHeight())
                    screen_height = float(xbmc.getInfoLabel("System.ScreenHeight"))
                    if math.isfinite(window_height) and screen_height > 0 and math.isfinite(screen_height):
                        value = amount_y * window_height / screen_height
                except (TypeError, ValueError, OverflowError):
                    value = None
            if type(value) in (int, float) and math.isfinite(value):
                self._grid_pointer_y = value
                self._grid_pointer_revision += 1
            else:
                get_y = getattr(action, "getPosY", None)
                value = get_y() if callable(get_y) else None
                if type(value) in (int, float) and math.isfinite(value):
                    self._grid_pointer_y = value
                    self._grid_pointer_revision += 1
                elif self._grid_pointer_y is None:
                    import xbmc
                    try:
                        value = float(xbmc.getInfoLabel("System.Pointer(y)"))
                    except (TypeError, ValueError, OverflowError):
                        value = None
                    if value is not None and math.isfinite(value):
                        self._grid_pointer_y = int(value)
                        self._grid_pointer_revision += 1
            return self._grid_pointer_y

        def _trough_interaction_identity(self):
            return (
                self._grid_document_signature,
                self._grid_structure_signature(),
                self._grid_presentation,
                self._nocturne_sequence,
                self._nocturne_generation,
                self._presentation_focus_revision,
                self._user_focus_revision,
                self.getFocusId(),
                self.controller.section_index,
                self.controller.card_index,
            )

        def _cancel_trough_interaction(self):
            self._trough_receipt = None
            self._trough_scroll_identity = None
            self._trough_pointer_identity = None

        def _update_focus_frame(self, control_id):
            self._render_rail_controls()
        def _is_queued(self, card):
            return self._queue_membership is not None and str(card.media_id) in self._queue_membership

        def _active_navigation(self):
            return navigation_for_screen(
                self.screen, self.detail_origin, self._detail_source_key,
            )

        def _update_navigation(self):
            active = self._active_navigation()
            local_configured = bool(self._addon.getSetting("local_path").strip())
            localized = [
                (control_id, self._labels.text(label_id))
                for control_id, label_id in ((2001, 30450), (2002, 30421), (2003, 30422), (2004, 30459), (2005, 30463), (2009, 30491))
            ]
            utilities = [
                (control_id, self._labels.text(label_id))
                for control_id, label_id in ((2006, 30503), (2007, 30504), (2008, 30505))
            ]
            y = action_layout.NAVIGATION_Y[self._action_layout_family]
            entries = []
            for (control_id, text), preferred_x in zip(localized, action_layout.NAVIGATION_ORIGINS):
                entries.append((control_id, text, preferred_x, y, self.getControl(control_id).getWidth()))
            widths, positions = action_layout.layout_navigation(self._action_layout_family, entries)
            utility_entries = [
                (control_id, text, preferred_x, y, self.getControl(control_id).getWidth())
                for (control_id, text), preferred_x in zip(utilities, (820, 979, 1148))
            ]
            utility_widths, utility_positions = action_layout.layout_navigation(
                self._action_layout_family, utility_entries, right_edge=1248,
            )
            widths.update(utility_widths)
            positions.update(utility_positions)
            hidden = []
            for control_id in range(2001, 2010):
                is_visible = getattr(self.getControl(control_id), "isVisible", None)
                if callable(is_visible) and not is_visible():
                    hidden.append(control_id)
            signature = (
                active, local_configured, tuple(entries), tuple(utilities),
                tuple((control_id, widths[control_id], positions[control_id]) for control_id, text in localized + utilities),
                tuple(hidden),
                tuple(self.getControl(control_id) for control_id in range(2001, 2010)),
            )
            if signature == self._navigation_signature:
                return
            for control_id in range(2001, 2010):
                self.getControl(control_id).setVisible(control_id != 2009 or local_configured)
            for control_id, text in localized + utilities:
                control = self.getControl(control_id)
                color = "FFF6F6F7" if control_id == active else "FF9D9D9D"
                control.setLabel(text, textColor=color, focusedColor="FF101014")
                if control_id in widths:
                    # Native auto-button widths stay stale after setLabel on the
                    # current Kodi host; calibrated finite widths keep the complete
                    # label region, while unknown labels retain current native width.
                    control.setWidth(widths[control_id])
                    control.setPosition(*positions[control_id])
            self._navigation_signature = signature

        def _effective_origin(self):
            if self.screen == "detail":
                return self.detail_origin
            return self.screen

        def _file_queue_operation(self, card):
            if self._is_queued(card):
                return "dequeue"
            if self._effective_origin() == "queue" and self._queue_membership is None:
                return "dequeue"
            return "queue"

        def _has_empty_webshare(self):
            return (
                self.screen == "files" and len(self.controller.rails) == 1
                and self.controller.rails[0].key == "files"
                and self.controller.rails[0].status == "content"
                and not self.controller.rails[0].cards
            )

        def _tmdb_matches(self, card):
            if not self._tmdb_operation_failed or card is None:
                return False
            operation = self._tmdb_operation
            if operation is None:
                return False
            if operation[0] == "seasons":
                return card.media == "tvshow" and card.media_id == operation[1]
            return card.media == "season" and (card.media_id, card.season, card.original_title) == operation[1:]

        def _action_presentation(self):
            card = self.detail_card if self.screen == "detail" else self.controller.hero
            media = card.media if card is not None else "new_query" if self._has_empty_webshare() else ""
            has_primary = card is not None or media == "new_query"
            utility_card = media in ("queue", "history", "settings", "show_all")
            is_file = media == "file"
            tmdb_retry = self._tmdb_matches(card)
            origin = self._effective_origin()
            is_local = origin in _LOCAL_SCREENS
            primary_label = self._labels.text(30476) if tmdb_retry else self._labels.text(30458) if is_file else self._labels.text(30465) if media == "tvshow" else self._labels.text(30475) if media == "season" else self._labels.text(30205) if media == "new_query" else self._labels.text(30452)
            if self.screen == "detail" and card is not None and card.media == "season":
                primary_label = self._labels.text(30410).format(card.season)
            show_secondary = not tmdb_retry and (is_file or media in ("query", "movie") or self.screen == "detail" and media == "tvshow")
            show_download = not tmdb_retry and (is_file or media == "movie" or self.screen == "detail" and media == "tvshow")
            show_refresh = is_file or self.screen == "watchlist"
            show_trailer = not tmdb_retry and media in ("movie", "tvshow")
            show_remove = origin == "history" and is_file and not tmdb_retry
            if is_local:
                primary_label = self._labels.text(30458) if media in ("movie", "episode") else self._labels.text(30465) if media == "tvshow" else self._labels.text(30475)
                show_secondary = False
                show_download = False
                show_refresh = False
                show_remove = False
            labels_by_id = {
                1005: primary_label,
                1006: self._labels.text(30211) if is_file else self._labels.text(30213) if media == "query" else self._labels.text(30414),
                1007: self._labels.text(30212) if is_file else self._labels.text(30416),
                1008: self._labels.text(30484) if is_file and self._file_queue_operation(card) == "dequeue" else self._labels.text(30483) if is_file else self._labels.text(30438),
                1009: self._labels.text(30213) if show_remove else self._labels.text(30462),
                1010: self._labels.text(30207),
                1011: self._labels.text(30206),
            }
            visibility = {
                1005: has_primary and not utility_card,
                1006: show_secondary,
                1007: show_download,
                1008: show_refresh,
                1009: show_trailer or show_remove,
                1010: self.screen == "files" and self.next_offset is not None,
                1011: self.screen == "files" and self.previous_offset is not None,
                1013: False,
            }
            visible_actions = [1005] if has_primary and not utility_card else []
            visible_actions.extend(
                control_id for control_id in (1006, 1007, 1008, 1009, 1010, 1011)
                if visibility[control_id]
            )
            legacy_widths = {1005: 149, 1006: 174, 1007: 174, 1008: 174, 1009: 64, 1010: 150, 1011: 140}
            legacy_widths[1005] = 186 if card is not None and card.media == "tvshow" else 149
            legacy_widths[1009] = 150 if show_remove else 64
            widths, text_widths, text_offsets = {}, {}, {}
            for control_id in range(1005, 1012):
                width, text_width, text_offset = action_layout.measure_action(
                    self._action_layout_family, labels_by_id[control_id], legacy_widths[control_id],
                    primary=control_id == 1005, play_icon=False,
                )
                widths[control_id], text_widths[control_id], text_offsets[control_id] = width, text_width, text_offset
            positions = {}
            x = action_layout.ACTION_X
            for control_id in visible_actions:
                positions[control_id] = (x, action_layout.ACTION_Y + action_layout.plot_reflow_offset(self._action_layout_family))
                x += widths[control_id] + action_layout.ACTION_GAP
            signature = (
                tuple((control_id, labels_by_id[control_id]) for control_id in range(1005, 1012)),
                tuple((control_id, visibility[control_id]) for control_id in (1005, 1006, 1007, 1008, 1009, 1010, 1011, 1013)),
                tuple(
                    (control_id, widths[control_id], text_widths[control_id], text_offsets[control_id], positions.get(control_id))
                    for control_id in range(1005, 1012)
                ),
                tuple(visible_actions),
            )
            return signature, labels_by_id, visibility, visible_actions, widths, text_widths, text_offsets, positions

        def _update_action_buttons(self):
            signature, labels_by_id, visibility, visible_actions, widths, text_widths, text_offsets, positions = self._action_presentation()
            self._visible_actions = visible_actions
            if signature == self._action_signature:
                return
            for control_id in range(1005, 1012):
                self.getControl(control_id).setLabel(labels_by_id[control_id])
            for control_id in (1005, 1006, 1007, 1008, 1009, 1010, 1011, 1013):
                self.getControl(control_id).setVisible(visibility[control_id])
            # Native probes proved no setTextWidth/setTextOffset API. Removing the
            # fixed XML textwidth lets setWidth govern the complete text region.
            for control_id in range(1005, 1012):
                self.getControl(control_id).setWidth(widths[control_id])
            for control_id in visible_actions:
                self.getControl(control_id).setPosition(*positions[control_id])
            self.getControl(1013).setPosition(action_layout.PLAY_ICON_X, 342 + action_layout.plot_reflow_offset(self._action_layout_family))
            self._action_signature = signature
            self._grid_hero_layout_signature = None

        def _rail_control_visible(self, control_id):
            target = self._grid_renderer.slot_target(control_id)
            if target is None or not 0 <= target[0] < len(self.controller.rails):
                return False
            rail = self.controller.rails[target[0]]
            return bool(rail.cards) and target[1] < len(rail.cards) or not rail.cards

        def _focus_after_actions(self, previous_focus):
            if self.closed or type(previous_focus) is not int:
                return
            state = self._presentation_route_state(previous_focus)
            command = self._remote_router.reconcile_focus(state)
            self._apply_route_command(command)

        def _cta_fully_visible(self, control_id):
            y = self.getControl(control_id).getY()
            return (
                self._grid_renderer.viewport_top <= y
                and y + self.getControl(control_id).getHeight() <= self._grid_renderer.viewport_bottom
            )

        def _route_remote_direction(self, action_id):
            selected = (self.controller.section_index, self.controller.card_index)
            at_first_boundary = (
                action_id == 3 and self._grid_offset > 0
                and move_grid_target(self._current_grid_document(), selected[0], selected[1], "up") == selected
                and self._is_first_grid_target((selected[0], 0))
            )
            if at_first_boundary:
                self._grid_offset = 0
                self._render_rail_controls()
            state = self._presentation_route_state()
            command = self._remote_router.route_direction(action_id, state)
            direction = {1: "left", 2: "right", 3: "up", 4: "down"}.get(action_id)
            return self._apply_route_command(command, direction)

        def _render_title_text(self, text):
            original = self.getControl(1002)
            original.setLabel(text or "")
            original.setVisible(bool(text))
            self._grid_hero_layout_signature = None

        def _card_metadata(self, card):
            metadata = []
            if card.media == "episode" and card.season > 0 and card.episode > 0:
                metadata.append(self._labels.text(30467).format(card.season, card.episode))
            if card.year:
                metadata.append(str(card.year))
            if card.rating > 0:
                rating = "{0:.1f}".format(card.rating)
                if getattr(self.providers, "language", lambda: "en-US")().lower().startswith(("cs", "sk")):
                    rating = rating.replace(".", ",")
                metadata.append(rating)
            if card.media == "season" and card.episode > 0:
                string_id = 30469 if card.episode == 1 else 30470 if 2 <= card.episode <= 4 else 30471
                metadata.append(self._labels.text(string_id).format(card.episode))
            if type(card.duration) in (int, float) and 0 < card.duration < float("inf"):
                minutes = (int(card.duration) + 30) // 60
                metadata.append(self._labels.text(30468).format(minutes))
            if card.media != "episode":
                metadata.append(" / ".join(card.genres))
            return [value for value in metadata if value]

        def _update_hero(self):
            self._update_navigation()
            self._update_action_buttons()
            card = self.detail_card if self.screen == "detail" else self.controller.hero
            tmdb_retry = self._tmdb_matches(card)
            if card is None:
                title = self._placeholder()
                metadata = ""
                plot = ""
                image = ""
            else:
                title = card.title
                metadata = self._labels.text(30402) if tmdb_retry else "  •  ".join(self._card_metadata(card))
                plot = self._labels.text(30477) if tmdb_retry else card.plot
                image = card.art.get("fanart", "") or card.art.get("thumb", "") or card.art.get("poster", "")
            signature = (title, bool(title), metadata, plot, image)
            self._herofocus = card
            if signature == self._hero_signature:
                return
            self._render_title_text(title)
            self.getControl(1003).setLabel(metadata)
            self.getControl(1004).setText(plot)
            if not image:
                self.getControl(1001).setImage("")
                self.getControl(1001).setVisible(False)
            else:
                self.getControl(1001).setImage(image, True)
                self.getControl(1001).setVisible(True)
            self._hero_signature = signature

        def _sync_focus(self, control_id):
            target = self._grid_renderer.slot_target(control_id)
            if target is None:
                self._update_focus_frame(control_id)
                return
            index = target[0]
            rail = self.controller.rails[index]
            self._active_rail_control = control_id
            if self._apply_grid_target(target):
                self._grid_offset = scroll_to_target(
                    self._grid_document, index, target[1], self._grid_offset,
                    self._grid_renderer.viewport_top, self._grid_renderer.viewport_bottom,
                    self._grid_renderer.bottom_margin,
                )
                self._render_rail_controls()

        def _is_first_grid_target(self, target):
            indices = self._display_rail_indices()
            return bool(indices) and target == (indices[0], 0)

        def _fallback_restart_descriptor(self, rail, index):
            indices = (index,)
            if rail.key in _SOURCES:
                return (
                    "discovery",
                    (rail.key, self._discovery_retries.get(rail.key, 0), self._labels.source(rail.key)),
                    indices,
                )
            if rail.key.startswith("watchlist_"):
                category = rail.key.rsplit("_", 1)[1]
                return "watchlist_refresh", ("retry", category, rail.title), indices
            if rail.key == "search" and self.screen == "search":
                return "webshare_search", ("search_menu", rail.title), indices
            if rail.key == "files" and self.screen == "files":
                return (
                    "webshare_search",
                    (
                        self.search_query, self.search_offset,
                        self.search_category, self.search_sort, rail.title,
                    ),
                    indices,
                )
            if rail.key in ("queue", "history") and self.screen == rail.key:
                return (
                    "webshare_collection", (rail.key, self._queue_epoch, rail.title), indices,
                )
            if rail.key == "seasons" and self._tmdb_operation is not None:
                return "seasons", (self._tmdb_operation[1], rail.title), indices
            if rail.key == "episodes" and self._tmdb_operation is not None:
                return "episodes", tuple(self._tmdb_operation[1:]), indices
            return None

        def _retry_or_focus(self, control_id):
            target = self._grid_renderer.slot_target(control_id)
            if target is None or not 0 <= target[0] < len(self.controller.rails):
                return None
            state = self._presentation_route_state(control_id)
            command = self._remote_router.route_grid_activation(control_id, state)
            if command.kind == NOP:
                return None
            if command.kind == RETRY:
                rail = self.controller.rails[target[0]]
                descriptor = self._read_restart_descriptors.get(rail.key)
                if self._failed_read_rails.get(rail.key) is not rail:
                    descriptor = self._fallback_restart_descriptor(rail, target[0])
                if descriptor is None:
                    return None
                kind, source_key, indices = descriptor
                if kind == "discovery":
                    generation = self._discovery_retries.get(source_key[0], source_key[1]) + 1
                    self._discovery_retries[source_key[0]] = generation
                    source_key = (source_key[0], generation, source_key[2])
                self._begin_nocturne_read(kind, source_key, indices)
                return None
            if command.kind == EMPTY_QUERY:
                self._ask_search()
                return None
            self._sync_focus(control_id)
            return self.controller.hero

        def _clear_history(self):
            self._tmdb_operation_failed = False
            self._tmdb_operation = None
            self._presentation_history.clear()
            self.controller._history.clear()

        def capture_presentation_snapshot(self):
            if self._playback_snapshot is not None:
                snapshot = self._playback_snapshot
                self._playback_snapshot = None
                return snapshot
            return capture_snapshot(self)

        def _capture_presentation(self):
            return {
                "focus_id": self.getFocusId(),
                "detail_card": self.detail_card,
                "detail_origin": self.detail_origin,
                "detail_source_key": self._detail_source_key,
                "season_show_card": self._season_show_card,
                "rail_positions": dict(self._rail_positions),
                "visible_start": self._visible_start,
                "grid_offset": self._grid_offset,
                "search_query": self.search_query,
                "search_offset": self.search_offset,
                "search_category": self.search_category,
                "search_sort": self.search_sort,
                "previous_offset": self.previous_offset,
                "next_offset": self.next_offset,
            }

        @staticmethod
        def _snapshot_presentation_values(view):
            return {
                "screen": view.screen,
                "rails": view.rails,
                "section_index": view.section_index,
                "card_index": view.card_index,
                "focus_id": view.focus_id,
                "detail_card": view.detail_card,
                "detail_origin": view.detail_origin,
                "detail_source_key": view.detail_source_key,
                "season_show_card": view.season_show_card,
                "rail_positions": dict(view.rail_positions),
                "visible_start": view.visible_start,
                "grid_offset": view.grid_offset,
                "search_query": view.search_query,
                "search_offset": view.search_offset,
                "search_category": view.search_category,
                "search_sort": view.search_sort,
                "previous_offset": view.previous_offset,
                "next_offset": view.next_offset,
            }

        def _restore_presentation_snapshot(self, snapshot):
            current = snapshot.current
            grid_focus = type(current.focus_id) is int and (
                current.focus_id in _GRID_CONTROL_IDS
            )
            previous_card = current.detail_card
            if previous_card is None and (
                0 <= current.section_index < len(current.rails)
                and 0 <= current.card_index < len(current.rails[current.section_index].cards)
            ):
                previous_card = current.rails[current.section_index].cards[current.card_index]
            self._grid_reads_enabled = False
            restore_controller_model(snapshot, self.controller)
            self.screen = current.screen
            self.detail_card = current.detail_card
            self.detail_origin = current.detail_origin
            self._detail_source_key = current.detail_source_key
            self._season_show_card = current.season_show_card
            self._rail_positions = dict(current.rail_positions)
            self.search_query = current.search_query
            self.search_offset = current.search_offset
            self.search_category = current.search_category
            self.search_sort = current.search_sort
            self.previous_offset = current.previous_offset
            self.next_offset = current.next_offset
            self._presentation_history = [
                self._snapshot_presentation_values(view)
                for view in snapshot.presentation_history
            ]
            self._reset_rails(
                self.controller.rails,
                previous=(previous_card, current.section_index, current.card_index),
                render=False,
            )
            if previous_card is None:
                section = min(current.section_index, len(self.controller.rails) - 1)
                if 0 <= section < len(self.controller.rails) and self.controller.rails[section].cards:
                    index = min(current.card_index, len(self.controller.rails[section].cards) - 1)
                    self.controller.focus(section, index)
                    self._rail_positions[self.controller.rails[section].key] = index
            self._synchronize_rail_slots(start=current.visible_start)
            self._grid_offset = clamp_scroll(
                self._current_grid_document(), current.grid_offset,
                self._grid_renderer.viewport_bottom, self._grid_renderer.bottom_margin,
            )
            if grid_focus:
                self._grid_offset = scroll_to_target(
                    self._grid_document,
                    self.controller.section_index, self.controller.card_index,
                    self._grid_offset,
                    self._grid_renderer.viewport_top,
                    self._grid_renderer.viewport_bottom, self._grid_renderer.bottom_margin,
                )
            self._render_rail_controls()
            self._active_rail_control = self._grid_control_for_target(
                self.controller.section_index, self.controller.card_index,
            )
            self._update_hero()
            requested = self._snapshot_presentation_values(current)
            if grid_focus and self._active_rail_control is not None and self._rail_has_action(
                self.controller.section_index,
            ):
                requested["focus_id"] = self._active_rail_control
            if (
                previous_card is None and self.controller.hero is not None
                and type(current.focus_id) is int and 1005 <= current.focus_id <= 1011
            ):
                requested["focus_id"] = self._active_rail_control
            self._restore_presentation_focus(requested, current.screen)
            if self.getFocusId() is None:
                fallback = self._active_rail_control or (
                    self._visible_actions[0] if self._visible_actions else 2001
                )
                self.setFocusId(fallback)
                self._focus_after_actions(fallback)
            if not grid_focus:
                self._grid_offset = clamp_scroll(
                    self._current_grid_document(), current.grid_offset,
                    self._grid_renderer.viewport_bottom, self._grid_renderer.bottom_margin,
                )
                self._render_rail_controls()
            self._update_hero()
            self._grid_reads_enabled = True
            self._request_visible_grid_sources()

        def _push_screen(self, name, rails=()):
            self._presentation_history.append(self._capture_presentation())
            self.controller.push_screen(name, rails)

        def _restore_presentation_focus(self, presentation, destination):
            requested = presentation["focus_id"]
            target = None
            if type(requested) is int and self._grid_renderer.slot_target(requested) is not None:
                target = self._grid_control_for_target(self.controller.section_index, self.controller.card_index)
                if target is None or not self._rail_control_visible(target):
                    target = None
            elif requested in self._visible_actions:
                target = requested
            fallback = self._visible_actions[0] if self._visible_actions else None
            if target is None and destination == "detail":
                target = fallback
            if target is not None:
                self.setFocusId(target)
            else:
                self._focus_after_actions(self.getFocusId())

        def _restore_back(self, destination):
            self._invalidate_nocturne_reads()
            self._tmdb_operation_failed = False
            self._tmdb_operation = None
            self.screen = destination
            presentation = self._presentation_history.pop() if self._presentation_history else self._capture_presentation()
            self.detail_card = presentation["detail_card"] if destination == "detail" else None
            self.detail_origin = presentation["detail_origin"]
            self._detail_source_key = presentation["detail_source_key"]
            self._season_show_card = presentation["season_show_card"] if destination in ("detail", "seasons", "episodes") else None
            self._rail_positions = presentation["rail_positions"]
            self._grid_offset = presentation.get("grid_offset", self._grid_offset)
            self.search_query = presentation["search_query"]
            self.search_offset = presentation["search_offset"]
            self.search_category = presentation["search_category"]
            self.search_sort = presentation["search_sort"]
            self.previous_offset = presentation["previous_offset"]
            self.next_offset = presentation["next_offset"]
            self._synchronize_rail_slots(start=presentation["visible_start"])
            self._render_rail_controls()
            self._update_hero()
            self._restore_presentation_focus(presentation, destination)

        def _open_detail(self, card):
            if self.screen == "detail" and self.detail_card == card:
                return
            self._invalidate_nocturne_reads()
            if card.media == "season" and self._effective_origin() in _LOCAL_SCREENS:
                self._show_local_episodes(card)
                return
            if card.media == "season":
                self.destination = None
                operation = ("episodes", card.media_id, card.season, card.original_title)
                self._tmdb_operation_failed = False
                self._tmdb_operation = operation
                self._push_screen("episodes", ())
                self.screen = "episodes"
                self._reset_rails([Rail("episodes", card.original_title, status="loading")])
                self._begin_nocturne_read(
                    "episodes",
                    (card.media_id, card.season, card.original_title),
                    (0,),
                )
                return
            origin_rails = self.controller.rails
            origin_section = self.controller.section_index
            origin_index = self.controller.card_index
            origin_start = self._visible_start
            self.detail_card = card
            self.detail_origin = self._effective_origin()
            if self.screen == "home":
                unused, source_rail = self._selected_rail()
                self._detail_source_key = source_rail.key if source_rail is not None else None
            else:
                self._detail_source_key = None
            self.destination = None
            self.screen = "detail"
            self._push_screen("detail", origin_rails)
            self.controller.focus(origin_section, origin_index)
            # Detail retains the exact immutable origin rails on both stacks.
            # Its own hero starts exposed at the top; the origin scroll remains
            # in presentation history and ordinary Back restores it verbatim.
            self._grid_offset = 0
            self._synchronize_rail_slots(start=origin_start)
            self._render_rail_controls()
            self.controller.activate()
            self.controller.finish_handoff()
            self._update_hero()
            if self._visible_actions:
                self.setFocusId(self._visible_actions[0])
                self.providers.runtime.execute_builtin("SetFocus({0})".format(self._visible_actions[0]))

        def _plugin_url(self, action, card):
            params = {"action": action, "ident": card.media_id}
            if action == "play":
                params["name"] = card.original_title
            return "{0}?{1}".format(self.providers.runtime.base_url, urlencode(params))

        def _run_plugin(self, url):
            if self._plugin_in_progress or not url:
                return
            self._plugin_in_progress = True
            try:
                self.providers.runtime.execute_builtin("RunPlugin({0})".format(url))
            finally:
                self._plugin_in_progress = False

        def _search_handoff(self, url):
            params = {key: values[-1] for key, values in parse_qs(urlsplit(url).query).items()}
            if params.get("action") != "search":
                return False
            self.search_category = params.get("category")
            self.search_sort = params.get("sort")
            self._show_webshare_results(params.get("what", BROWSING_SENTINEL))
            return True

        def _begin_action(self, kind, source, **details):
            if self.closed or self._pending_action is not None:
                return False
            self._nocturne_sequence += 1
            registration = presentation_domain(kind, source)
            generation = self._nocturne_source_generations.get(registration, 0) + 1
            self._nocturne_source_generations[registration] = generation
            intent = Intent(self._nocturne_sequence, generation, kind, source)
            context = {
                "intent": intent,
                "registration": registration,
                "lifetime_generation": self._nocturne_generation,
                "screen": self.screen,
                "presentation_epoch": self._grid_presentation,
            }
            context.update(details)
            self._nocturne_read_contexts[intent.sequence] = context
            self._nocturne_active_intents[registration] = intent
            self._nocturne_active_intent = intent
            if kind == "webshare_action_play":
                self._playback_preparation.begin(intent.sequence)
            if not self._operation_coordinator.start(intent):
                if kind == "webshare_action_play":
                    self._playback_preparation.finish(intent.sequence)
                self._nocturne_read_contexts.pop(intent.sequence, None)
                self._nocturne_active_intents.pop(registration, None)
                self._pending_action = None
                self.providers.runtime.notify(self._labels.text(30107))
                return False
            self._pending_action = context
            return True

        def _finish_action(self, context, outcome):
            intent = context["intent"]
            if self._pending_action is context:
                self._pending_action = None
            if intent.kind == "webshare_action_play":
                self._playback_preparation.finish(intent.sequence)
                self._present_playback_preparation()
            receipt = outcome.payload_or_symbolic_failure
            if type(receipt) is not ActionReceipt or receipt.sequence != intent.sequence:
                self._private_playbacks.discard(intent.sequence)
                return False
            eligible = (
                not self.closed
                and self._nocturne_active_intents.get(context["registration"]) == intent
                and context["lifetime_generation"] == self._nocturne_generation
                and intent.generation == self._nocturne_source_generations.get(context["registration"])
                and context["screen"] == self.screen
                and context["presentation_epoch"] == self._grid_presentation
            )
            if not eligible:
                self._private_playbacks.discard(intent.sequence)
                return False
            if receipt.status == "missing_token":
                self.providers.runtime.notify(self._labels.text(30101))
            elif receipt.status == "unsupported_free_playback":
                self.providers.runtime.notify(self._labels.text(30490))
            elif receipt.status in ("rejected", "service_error", "link_failure"):
                self.providers.runtime.notify(self._labels.text(30107))
            if intent.kind == "webshare_action_play":
                if receipt.status != "success":
                    self._private_playbacks.discard(intent.sequence)
                    return True
                resolved = self._private_playbacks.take(intent.sequence)
                if type(resolved) is not ResolvedPlayback:
                    self._private_playbacks._release(resolved)
                    self.providers.runtime.notify(self._labels.text(30107))
                    return True
                lease_owner = resolved if resolved.lease is not None else None
                try:
                    item = self.providers.runtime.list_item(label=resolved.name, path=resolved.path)
                    item.setProperty("mimetype", "application/octet-stream")
                    destination = PlaybackResult(True, item)
                    playback_starter = getattr(self, "_playback_starter", None)
                    if resolved.lease is None and playback_starter is not None:
                        try:
                            playback_starter(destination)
                        except Exception:
                            self.providers.runtime.notify(self._labels.text(30107))
                        return True
                    self._playback_snapshot = context["invocation_snapshot"]
                    self.destination = destination
                    if resolved.lease is not None:
                        self.destination_resource = resolved.lease
                    lease_owner = None
                except Exception:
                    if lease_owner is None:
                        raise
                    self._private_playbacks._release(lease_owner)
                    self.providers.runtime.notify(self._labels.text(30107))
                    return True
                self._close_once()
                return True
            if receipt.status != "success":
                return True
            if intent.kind == "tmdb_action_watched":
                self._invalidate_nocturne_reads()
                self._show_watchlist(original_focus=context["invoked_control"])
                return True
            operation, card, invoked_control, origin = (
                context["operation"], context["card"],
                context["invoked_control"], context["origin"],
            )
            notify_id = {"remove_history": 30104, "dequeue": 30479, "queue": 30478}[operation]
            self.providers.runtime.notify(self._labels.text(notify_id))
            if self._queue_membership is None:
                self._queue_membership = set()
            if operation == "dequeue":
                self._queue_membership.discard(str(card.media_id))
            elif operation == "queue":
                self._queue_membership.add(str(card.media_id))
            self._invalidate_nocturne_reads()
            if origin in ("queue", "history"):
                self._show_collection(origin, original_focus=invoked_control)
            elif origin == "files" and self.screen == "detail":
                self._restore_back(self.controller.back())
            self._update_hero()
            if invoked_control in self._visible_actions:
                self.setFocusId(invoked_control)
            else:
                self._focus_after_actions(invoked_control)
            return True

        def _mutate_file(self, operation, card, invoked_control):
            if self._pending_action is not None:
                return
            origin = self._effective_origin()
            self._invalidate_nocturne_reads()
            self._begin_action(
                "webshare_action_mutate",
                (operation, card.media_id, invoked_control, origin),
                operation=operation, card=card,
                invoked_control=invoked_control, origin=origin,
            )

        def _repeat_saved_query(self, card):
            self.search_category = None
            self.search_sort = None
            self._show_webshare_results(card.original_title)

        def _play_local(self, card):
            result = self.providers.local_playback(card.action)
            if not result.succeeded:
                self.providers.runtime.notify(self._labels.text(30502))
                return
            self.destination = result
            self._close_once()

        def _primary(self, card):
            if self._effective_origin() in _LOCAL_SCREENS:
                if card.media in ("movie", "episode"):
                    self._play_local(card)
                elif card.media == "tvshow":
                    self._show_local_seasons(card)
                elif card.media == "season":
                    self._show_local_episodes(card)
                return
            if self._tmdb_matches(card):
                if card.media == "tvshow":
                    self._show_seasons(card)
                elif card.media == "season":
                    self._open_detail(card)
                return
            self._tmdb_operation_failed = False
            self._tmdb_operation = None
            if card.media == "new_query":
                self._ask_search()
                return
            if card.media in ("browse_recent", "browse_largest"):
                self.search_category = None
                self.search_sort = "recent" if card.media == "browse_recent" else "largest"
                self._show_webshare_results(BROWSING_SENTINEL)
                return
            if card.media == "query":
                self._repeat_saved_query(card)
                return
            if card.media in ("tvshow", "season"):
                if card.media == "tvshow":
                    self._show_seasons(card)
                else:
                    self._open_detail(card)
                return
            if card.media == "file":
                self._begin_action(
                    "webshare_action_play", (card.media_id, card.original_title),
                    card=card, invocation_snapshot=self.capture_presentation_snapshot(),
                )
                return
            if self._search_handoff(card.action):
                return
            self.destination = card.action
            self._close_once()

        def _show_seasons(self, card):
            self.destination = None
            operation = ("seasons", card.media_id)
            self._tmdb_operation_failed = False
            self._tmdb_operation = operation
            self._season_show_card = card
            self.detail_card = card
            self._push_screen("detail", ())
            self.screen = "seasons"
            self._reset_rails([Rail("seasons", card.original_title, status="loading")])
            self._begin_nocturne_read(
                "seasons", (card.media_id, card.original_title), (0,),
            )

        def _read_error_rail(self, key, title):
            return Rail(key, title, status="error", error=self._labels.text(30402))

        def _search_utility_rail(self, title):
            utilities = [Card(
                media=utility, media_id=0, title=self._labels.text(label_id),
                original_title="", year=0, genres=(), rating=0.0, plot="", art={}, action="",
            ) for utility, label_id in (("queue", 30202), ("history", 30203), ("settings", 30204))]
            return Rail("search_utilities", title, tuple(utilities), status="content")

        def _finish_read_group(self, context, payload, count, replace_all=False):
            intent = context["intent"]
            current_focus = self.getFocusId()
            restore_previous = self._read_focus_is_current(
                current_focus, context["previous_focus"], context["focus_revision"],
                context["focused_target"], context["focused_card"],
            )
            current_previous = (
                self.controller.hero, self.controller.section_index, self.controller.card_index,
            )
            rails = []
            for index in range(count):
                if isinstance(payload, str):
                    current = self.controller.rails[index]
                    rail = self._read_error_rail(current.key, current.title)
                else:
                    rail = payload[index]
                rails.append(rail)
                self._present_rail(
                    index, rail, context["previous_focus"],
                    context["preserve_slots"].get(index, False),
                    focus_revision=context["focus_revision"],
                    focused_target=context["focused_target"],
                    focused_card=context["focused_card"], render=False,
                )
            self._reset_rails(
                rails if replace_all else self.controller.rails,
                previous=(
                    current_previous
                    if not restore_previous and context["focus_revision"] != self._user_focus_revision
                    else context["previous"]
                ),
                preserve_read_epoch=True,
            )
            completion_focus = context["previous_focus"] if restore_previous else (
                self._native_focus_id if current_focus == NOTIFICATION_CONTROL_ID else current_focus
            )
            self._focus_after_actions(completion_focus)
            return rails

        def _apply_nocturne_outcome(self, outcome):
            intent = outcome.intent
            if intent.kind == "webshare_history_mutate":
                receipt = outcome.payload_or_symbolic_failure
                if (
                    type(receipt) is not ActionReceipt
                    or receipt.sequence != intent.sequence
                    or receipt.kind != intent.kind
                ):
                    return False
                if (
                    self.closed or receipt.status != "success"
                    or intent.source_key[:1] != ("remove",)
                    or self.screen != "search"
                ):
                    return False
                self._show_utility("search")
                return True
            context = self._nocturne_read_contexts.pop(intent.sequence, None)
            registration = context.get("registration") if context is not None else None
            if context is not None and intent.kind in (
                "webshare_action_play", "webshare_action_mutate", "tmdb_action_watched",
            ):
                return self._finish_action(context, outcome)
            if (
                self.closed or context is None or context.get("intent") != intent
                or self._nocturne_active_intents.get(registration) != intent
                or context["lifetime_generation"] != self._nocturne_generation
                or intent.generation != self._nocturne_source_generations.get(registration)
                or context["screen"] != self.screen
                or context["presentation_epoch"] != self._grid_presentation
            ):
                return False
            payload = outcome.payload_or_symbolic_failure
            kind = intent.kind
            source = intent.source_key
            if kind == "previews":
                if source[:4] != ("home", "watchlist_movies", "watchlist_shows", "popular_movies"):
                    return False
                self._finish_read_group(context, payload, 3)
                return True
            if kind == "watchlist" and source[0] == "media":
                if self.screen != source[1]:
                    return False
                self._finish_read_group(context, payload, 2)
                return True
            if kind in ("watchlist_open", "watchlist_open_manual"):
                if source[1] != self._queue_epoch:
                    return False
                self._finish_read_group(context, payload, 2)
                return True
            if kind in ("watchlist_refresh", "watchlist", "discovery"):
                index = 0
                if kind == "discovery" or kind == "watchlist_refresh" or source[0] == "preview":
                    expected_key = source[0] if kind == "discovery" else "watchlist_" + source[1]
                    index = next((
                        position for position, rail in enumerate(self.controller.rails)
                        if rail.key == expected_key
                    ), None)
                if index is None or index >= len(self.controller.rails):
                    return False
                previous = self.controller.rails[index]
                rail = self._read_error_rail(previous.key, previous.title) if isinstance(payload, str) else payload
                if kind == "watchlist_refresh" and not rail.cards and rail.status != "error":
                    self.controller._focus_first_usable()
                self._present_rail(
                    index, rail, context["previous_focus"],
                    context["preserve_slots"].get(index, False),
                    focus_revision=context["focus_revision"],
                    focused_target=context["focused_target"],
                    focused_card=context["focused_card"],
                )
                return True
            if kind == "local_library":
                if isinstance(payload, str):
                    rails = tuple(self._read_error_rail(rail.key, rail.title) for rail in self.controller.rails)
                else:
                    rails = payload
                rails = tuple(
                    Rail(
                        rail.key,
                        rail.title + " · " + rail.error if rail.cards and rail.error else rail.title,
                        rail.cards, status=rail.status, error=rail.error,
                    ) for rail in rails
                )
                self._finish_read_group(context, rails, len(rails), replace_all=True)
                return True
            if kind in ("local_seasons", "local_episodes"):
                rail = self._read_error_rail(kind, source[-1]) if isinstance(payload, str) else payload
                self._present_rail(
                    0, rail, context["previous_focus"],
                    focus_revision=context["focus_revision"],
                    focused_target=context["focused_target"],
                    focused_card=context["focused_card"],
                )
                return True
            if kind in ("seasons", "episodes"):
                if isinstance(payload, str):
                    rail = self._read_error_rail(kind, source[-1])
                    failure = payload
                else:
                    rail, failure = payload
                self._present_rail(
                    0, rail, context["previous_focus"],
                    focus_revision=context["focus_revision"],
                    focused_target=context["focused_target"],
                    focused_card=context["focused_card"],
                )
                if rail.status == "error":
                    destination = self.controller.back()
                    self._restore_back(destination)
                    if failure == "TMDB":
                        self._tmdb_operation = (
                            ("seasons", source[0]) if kind == "seasons"
                            else ("episodes", source[0], source[1], source[2])
                        )
                        self._tmdb_operation_failed = True
                        self._update_hero()
                        if self._visible_actions:
                            self.setFocusId(self._visible_actions[0])
                    else:
                        self._tmdb_operation = None
                        self._tmdb_operation_failed = False
                        self._update_hero()
                        runtime = getattr(self.providers, "runtime", None)
                        logger = getattr(runtime, "logger", None)
                        if logger is not None:
                            logger.error("Netflix action failed (%s)", failure)
                        notify = getattr(runtime, "notify", None)
                        if notify is not None:
                            notify(self._labels.text(30107))
                        self._focus_after_actions(self.getFocusId())
                else:
                    self._tmdb_operation = None
                    self._tmdb_operation_failed = False
                return True
            if kind == "webshare_search" and source[0] == "search_menu":
                rail = self._read_error_rail("search", source[1]) if isinstance(payload, str) else payload
                utilities = self._search_utility_rail(source[1])
                separated = rail.status == "error" or any(
                    current.key == utilities.key for current in self.controller.rails
                )
                if separated:
                    self._finish_read_group(context, (rail, utilities), 2)
                    return True
                self._present_rail(
                    0,
                    Rail(
                        rail.key, source[1], rail.cards + utilities.cards,
                        status=rail.status, error=rail.error,
                    ),
                    context["previous_focus"], context["preserve_slots"].get(0, False),
                    focus_revision=context["focus_revision"],
                    focused_target=context["focused_target"],
                    focused_card=context["focused_card"],
                )
                return True
            if kind == "webshare_search":
                current = (
                    self.search_query, self.search_offset,
                    self.search_category, self.search_sort,
                )
                if source[:4] != current:
                    return False
                if isinstance(payload, str):
                    payload = (self._read_error_rail("files", source[4]), None, None)
                rail, previous_offset, next_offset = payload
                if rail.status == "error":
                    self.previous_offset = None
                    self.next_offset = None
                else:
                    self.previous_offset = previous_offset
                    self.next_offset = next_offset
                self._present_rail(
                    0, rail, context["previous_focus"],
                    focus_revision=context["focus_revision"],
                    focused_target=context["focused_target"],
                    focused_card=context["focused_card"],
                )
                if rail.status == "content" and not self.controller.hero:
                    self.getControl(1004).setText(self._labels.text(30440))
                self._update_action_buttons()
                if self._has_empty_webshare():
                    self.setFocusId(1005)
                return True
            if kind == "webshare_collection":
                name, epoch, title = source
                if self.screen != name or epoch != self._queue_epoch:
                    return False
                rail = self._read_error_rail(name, title) if isinstance(payload, str) else payload
                collection = self._present_rail(
                    0, rail, context["previous_focus"],
                    context["preserve_slots"].get(0, False), queue_epoch=epoch,
                    focus_revision=context["focus_revision"],
                    focused_target=context["focused_target"],
                    focused_card=context["focused_card"],
                )
                self._refresh_queue_membership(name, collection, epoch)
                self._update_action_buttons()
                return True
            return False

        def _resolve_valid_remote_focus(self, control_id):
            if self.closed:
                return None
            if control_id == 5703 and self._grid_renderer.max_offset > 0:
                is_visible = getattr(self.getControl(control_id), "isVisible", None)
                if callable(is_visible) and is_visible():
                    return control_id
            state = self._presentation_route_state(control_id)
            command = self._remote_router.reconcile_focus(state)
            if command.kind != FOCUS:
                return None
            if self._is_grid_target(command.target):
                return self._focus_grid_route_target(command.target, apply_focus=False)
            return command.target if type(command.target) is int and command.target > 0 else None

        def _present_playback_preparation(self):
            if self.closed or not self._controls_initialized or self._playback_preparation is None:
                return
            snapshot = self._playback_preparation.snapshot()
            text = (
                "" if snapshot is None else
                format_playback_preparation(snapshot, self._labels.text)
            )
            control = self.getControl(1012)
            control.setLabel(text)
            control.setVisible(bool(text))

        def _clear_playback_preparation(self):
            if self._playback_preparation is not None:
                self._playback_preparation.clear()
            if self._controls_initialized:
                control = self.getControl(1012)
                control.setLabel("")
                control.setVisible(False)

        def _drain_and_restore_remote_focus(self):
            outcomes = self._drain_nocturne_operations()
            self._present_playback_preparation()
            if self.closed or self.getFocusId() != NOTIFICATION_CONTROL_ID:
                return outcomes
            focus = self._remote_router.restore_focus_after_notification(
                self.getFocusId(), self._resolve_valid_remote_focus,
            )
            if (
                focus is not None and not self.closed
                and self.getFocusId() == NOTIFICATION_CONTROL_ID
            ):
                self._notification_focus_restore = focus
                try:
                    self.setFocusId(focus)
                finally:
                    self._notification_focus_restore = None
            return outcomes

        def _drain_nocturne_operations(self):
            if self.closed:
                return []
            outcomes = coalesce_rail_chunks(self._operation_coordinator.drain())
            if self.closed:
                return []
            reads_enabled = self._grid_reads_enabled
            self._grid_reads_enabled = False
            try:
                for outcome in outcomes:
                    self._apply_nocturne_outcome(outcome)
                    if self._nocturne_outcome_handler is not None:
                        self._nocturne_outcome_handler(outcome)
            finally:
                self._grid_reads_enabled = reads_enabled
            return outcomes

        def _close_nocturne_operations(self):
            self._cancel_trough_interaction()
            self._nocturne_lifecycle_state = self._operation_coordinator.close()
            self._pending_action = None
            self._clear_playback_preparation()
            self._private_playbacks.close()
            return self._nocturne_lifecycle_state

        def close(self):
            # Fence presentation and local work before Kodi tears down controls.
            if getattr(self, "_binding_failed", False):
                self.closed = True
                self.initialized = False
                return None
            self.closed = True
            self._invalidate_nocturne_reads()
            self._close_nocturne_operations()
            return super(NativeNetflixWindow, self).close()

        def _close_once(self):
            if self.closed:
                return
            self.closed = True
            self.close()

        def close_resources(self):
            if getattr(self, "_binding_failed", False):
                self.closed = True
                self.initialized = False
                return
            self.closed = True
            self._invalidate_nocturne_reads()
            self._close_nocturne_operations()
            if self._resources_closed:
                return
            self._resources_closed = True
            self._rendered_rails.clear()
            self._herofocus = None
            self._hero_signature = None
            self._action_signature = None
            self._navigation_signature = None
            self._grid_hero_layout_signature = None
            self._grid_document = None
            self._grid_document_signature = None
            self._grid_renderer.reset()
            if self._close_provider_resources is not None:
                self._close_provider_resources()

        def onInit(self):
            if self.initialized or self.closed:
                return
            self.initialized = True
            self._controls_initialized = True
            self.getControl(1012).setLabel("")
            self.getControl(1012).setVisible(False)
            if self._presentation_snapshot is not None:
                self._restore_presentation_snapshot(self._presentation_snapshot)
                return
            self._show_home()
            self._grid_offset = 0
            initial_focus = self._grid_control_for_target(self.controller.section_index, self.controller.card_index)
            if initial_focus is None and self._grid_document is not None:
                self._grid_offset = scroll_to_target(
                    self._grid_document, self.controller.section_index, self.controller.card_index,
                    self._grid_offset, self._grid_renderer.viewport_top,
                    self._grid_renderer.viewport_bottom, self._grid_renderer.bottom_margin,
                )
                self._render_rail_controls()
                initial_focus = self._grid_control_for_target(self.controller.section_index, self.controller.card_index)
            if initial_focus is None:
                initial_focus = next((
                    control_id for control_id in _GRID_CONTROL_IDS
                    if self._grid_renderer.slot_target(control_id) is not None
                    and self._rail_has_action(self._grid_renderer.slot_target(control_id)[0])
                ), None)
            if initial_focus is None:
                initial_focus = self._visible_actions[0] if self._visible_actions else 2001
            self._route_focus_apply = initial_focus
            try:
                self.setFocusId(initial_focus)
            finally:
                self._route_focus_apply = None
            self._focus_after_actions(initial_focus)
            self._update_hero()

        def onFocus(self, controlId):
            if self.closed or not self.initialized:
                return
            if controlId == NOTIFICATION_CONTROL_ID:
                self._drain_and_restore_remote_focus()
                return
            self._remote_router.note_focus(controlId)
            if controlId == self._notification_focus_restore and controlId == self._native_focus_id:
                return
            if controlId != self._native_focus_id:
                self._native_focus_id = controlId
                self._presentation_focus_revision += 1
                if controlId != self._route_focus_apply and controlId != self._notification_focus_restore:
                    self._user_focus_revision += 1
            if 1005 <= controlId <= 1011:
                if self._grid_offset != 0:
                    self._grid_offset = 0
                    self._render_rail_controls()
                else:
                    self._grid_renderer.hide_focus_frame()
            elif controlId in _NAVIGATION:
                self._grid_renderer.hide_focus_frame()
            elif controlId == 5703:
                self._grid_dragging = True
                self._update_focus_frame(controlId)
            elif self._grid_renderer.slot_target(controlId) is not None:
                if controlId == self._route_focus_apply:
                    reads_enabled = self._grid_reads_enabled
                    self._grid_reads_enabled = False
                    try:
                        self._render_rail_controls()
                    finally:
                        self._grid_reads_enabled = reads_enabled
                else:
                    self._sync_focus(controlId)
            else:
                self._update_focus_frame(controlId)

        def onAction(self, action):
            if self.closed:
                self._cancel_trough_interaction()
                return
            action_id = action.getId()
            self._trough_input_serial += 1
            if action_id != 100:
                self._cancel_trough_interaction()
            else:
                self._trough_scroll_identity = None
                self._trough_pointer_identity = None
            command = self._remote_router.route_action(
                action_id, self.getFocusId(), self.screen, self._grid_presentation,
            )
            if action_id == 7 and command.kind == NOP:
                return
            if command.kind != NOP:
                self._user_focus_revision += 1
            if command.kind == ACTIVATE:
                self._activate_control(command.target, correlate_click=False)
                return
            if action_id == 7:
                return
            pointer_fresh = False
            if action_id in (100, 107):
                pointer_revision = self._grid_pointer_revision
                self._pointer_y(action)
                pointer_fresh = pointer_revision != self._grid_pointer_revision
                if action_id == 100 and pointer_fresh:
                    self._trough_pointer_serial = self._trough_input_serial
                    self._trough_pointer_identity = self._trough_interaction_identity()
            if action_id == 101:
                self._grid_dragging = False
            if action_id == 100 and self._trough_receipt is not None:
                receipt, self._trough_receipt = self._trough_receipt, None
                if not pointer_fresh or receipt["identity"] != self._trough_interaction_identity():
                    self._trough_pointer_identity = None
                    return
                self._scroll_grid_pointer(self._grid_pointer_y)
                self._trough_scroll_serial = self._trough_input_serial
                self._trough_scroll_identity = self._trough_interaction_identity()
                return
            if (
                action_id in (100, 106)
                and (self.getFocusId() == 5703 or action_id == 106 and self._grid_dragging)
            ):
                self._user_focus_revision += 1
                pointer_y = self._pointer_y(action) if action_id == 106 else self._grid_pointer_y
                self._scroll_grid_pointer(pointer_y)
                if action_id == 100:
                    self._trough_scroll_serial = self._trough_input_serial
                    self._trough_scroll_identity = self._trough_interaction_identity()
                return
            if action_id in (5, 6, 104, 105):
                if action_id in (104, 105):
                    delta = (FILE_ROW_HEIGHT if self.screen == "files" else CARD_ROW_HEIGHT) + BLOCK_GAP
                    if action_id == 104:
                        delta = -delta
                else:
                    page = self._grid_renderer.viewport_height - BLOCK_GAP
                    delta = page if action_id == 6 else -page
                self._scroll_grid(delta)
                return
            if action_id in (9, 10, 92):
                if self._pending_action is not None and self._pending_action["intent"].kind == "webshare_action_play":
                    self._invalidate_nocturne_reads()
                destination = self.controller.back()
                if destination == "close":
                    self._close_once()
                elif destination == "home" and self._presentation_history:
                    self._restore_back(destination)
                elif destination == "home":
                    self._show_home()
                    return
                else:
                    self._restore_back(destination)
                return
            if action_id in (1, 2, 3, 4):
                if self._route_remote_direction(action_id):
                    self._user_focus_revision += 1
                    return
                self._sync_focus(self.getFocusId())

        def _handle_click(self, controlId, correlate_click=False):
            if self.closed:
                self._cancel_trough_interaction()
                return
            if not correlate_click and controlId == 5703:
                self._scroll_grid_pointer(self._grid_pointer_y)
                return True
            if correlate_click:
                previous_input_serial = self._trough_input_serial
                self._trough_input_serial += 1
                if controlId != 5703:
                    self._cancel_trough_interaction()
                else:
                    identity = self._trough_interaction_identity()
                    linked_scroll = (
                        self._trough_scroll_serial == previous_input_serial
                        and self._trough_scroll_identity is not None
                    )
                    linked_pointer = (
                        self._trough_pointer_serial == previous_input_serial
                        and self._trough_pointer_identity is not None
                    )
                    use_current_pointer = linked_pointer and self._trough_pointer_identity == identity
                    self._cancel_trough_interaction()
                    if linked_scroll:
                        return True
                    if linked_pointer:
                        if use_current_pointer:
                            self._scroll_grid_pointer(self._grid_pointer_y)
                            self._trough_scroll_serial = self._trough_input_serial
                            self._trough_scroll_identity = self._trough_interaction_identity()
                        return True
                    self._trough_receipt_serial += 1
                    self._trough_receipt = {
                        "input_serial": self._trough_input_serial,
                        "receipt_serial": self._trough_receipt_serial,
                        "identity": identity,
                    }
                    return True
            if controlId in _NAVIGATION:
                target = _NAVIGATION[controlId]
                self._season_show_card = None
                if target == "home":
                    self._show_home()
                elif target in ("movies", "shows"):
                    self._show_media(target)
                elif target == "watchlist":
                    self._show_watchlist()
                elif target == "local_library":
                    self._show_local_library()
                else:
                    self._show_utility(target, origin="navigation")
                return
            if controlId == 2008:
                self._open_settings()
                return
            if controlId in _GRID_CONTROL_IDS:
                target = self._grid_renderer.slot_target(controlId)
                card = self._retry_or_focus(controlId)
                if card is not None:
                    if card.media == "show_all":
                        if (
                            target is not None
                            and 0 <= target[0] < len(self.controller.rails)
                            and 0 <= target[1] < len(self.controller.rails[target[0]].cards)
                            and self.controller.rails[target[0]].cards[target[1]] is card
                        ):
                            self.open_show_more(target[0])
                    elif card.media in ("queue", "history"):
                        self._show_utility(card.media, origin="search")
                    elif card.media == "settings":
                        self._open_settings()
                    elif card.media == "new_query":
                        self._ask_search()
                    elif card.media in ("browse_recent", "browse_largest"):
                        self.search_category = None
                        self.search_sort = "recent" if card.media == "browse_recent" else "largest"
                        self._show_webshare_results(BROWSING_SENTINEL)
                    elif card.media == "query":
                        self._repeat_saved_query(card)
                    elif card.media == "file":
                        self._primary(card)
                    elif card.media == "movie" and self._search_handoff(card.action):
                        pass
                    else:
                        self._open_detail(card)
                return
            if 5301 <= controlId <= 5306:
                index = self._grid_renderer.more_target(controlId)
                index = -1 if index is None else index
                self.open_show_more(index)
                return
            if controlId == 1010 and self.next_offset is not None:
                self._show_webshare_results(offset=self.next_offset)
                return
            if controlId == 1011 and self.previous_offset is not None:
                self._show_webshare_results(offset=self.previous_offset)
                return
            if controlId == 1005 and self.screen in ("seasons", "episodes", "local_seasons", "local_episodes"):
                card = self.controller.hero
            else:
                card = self.detail_card or self.controller.hero
            if controlId == 1005 and self._has_empty_webshare():
                self._ask_search()
                return
            if card is None:
                if controlId == 1008 and self.screen == "watchlist":
                    self._show_watchlist(manual_refresh=True)
                return
            if controlId == 1005:
                self._primary(card)
            elif controlId == 1006 and card.media == "query":
                self._mutate_search_history("remove", card.original_title)
            elif controlId == 1006 and card.media == "file":
                self._run_plugin(card.original_action)
            elif controlId == 1006 and card.original_action and self._search_handoff(card.original_action):
                return
            elif controlId == 1006 and card.original_action:
                self.destination = card.original_action
                self._close_once()
            elif controlId == 1007 and card.media == "file":
                self._run_plugin(self._plugin_url("download", card))
            elif controlId == 1007 and card.media in ("movie", "tvshow"):
                if self._pending_action is not None:
                    return
                category = "movies" if card.media == "movie" else "shows"
                self._invalidate_nocturne_reads()
                self._begin_action(
                    "tmdb_action_watched", (card.media_id, category, controlId),
                    invoked_control=controlId,
                )
            elif controlId == 1008 and card.media == "file":
                self._mutate_file(self._file_queue_operation(card), card, controlId)
            elif controlId == 1008 and self.screen == "watchlist":
                self._show_watchlist(manual_refresh=True)
            elif controlId == 1009 and self._effective_origin() == "history" and card.media == "file":
                self._mutate_file("remove_history", card, controlId)
            elif controlId == 1009 and card.media in ("movie", "tvshow"):
                if self._effective_origin() in _LOCAL_SCREENS:
                    trailer = self.providers.local_trailer_action(card)
                    if trailer is None:
                        self.providers.runtime.notify(self._labels.text(30423))
                    else:
                        self._run_plugin(trailer)
                else:
                    self._run_plugin(self.providers.trailer_action(card))

        def onClick(self, controlId):
            return self._activate_control(controlId, correlate_click=True)

        def _activate_control(self, controlId, correlate_click):
            if controlId == NOTIFICATION_CONTROL_ID or self.closed:
                return
            if self._select_in_progress:
                return
            if correlate_click:
                self._remote_router.cancel_select_echo()
            self._select_in_progress = True
            try:
                previous_focus = self.getFocusId()
                result = self._handle_click(controlId, correlate_click)
                preserve_file_detail_focus = (
                    self.screen == "detail"
                    and self.detail_card is not None and self.detail_card.media == "file"
                    and self.getFocusId() in self._visible_actions
                )
                if not preserve_file_detail_focus:
                    self._focus_after_actions(previous_focus)
                return result
            except TMDBError:
                self._tmdb_operation_failed = self._tmdb_operation is not None
                self._update_hero()
                if self._tmdb_operation_failed and self._visible_actions:
                    self.setFocusId(self._visible_actions[0])
                else:
                    self._focus_after_actions(self.getFocusId())
                return None
            except (LocalSourceError, WebshareError, OSError, TypeError, ValueError):
                runtime = getattr(self.providers, "runtime", None)
                logger = getattr(runtime, "logger", None)
                if logger is not None:
                    logger.exception("Netflix action failed")
                notify = getattr(runtime, "notify", None)
                if notify is not None:
                    notify(self._labels.text(30107))
                return None
            finally:
                if correlate_click:
                    self._remote_router.note_click(controlId, self.screen, self._grid_presentation)
                self._select_in_progress = False

    window = None
    try:
        if retained_window is None:
            window = NativeNetflixWindow(
                layout_filename, addon.getAddonInfo("path"), "default", "720p"
            )
        else:
            if type(retained_window) is not NativeNetflixWindow:
                raise TypeError("retained window must use the same native base")
            if retained_window._native_layout_filename != layout_filename:
                raise ValueError("retained window must keep its exact original layout")
            window = retained_window
        window._bind_window_context(
            layout_filename, addon, providers, labels, close_resources,
            operation_coordinator, notification_dispatcher,
            nocturne_outcome_handler, presentation_snapshot, playback_starter,
        )
        return window
    except Exception:
        if window is not None:
            window._fence_failed_binding()
        if close_resources is not None:
            try:
                close_resources()
            except Exception:
                pass
        raise
