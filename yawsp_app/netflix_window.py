"""Nocturne WindowXML: focus-driven hero, independent rails and media details."""

try:
    from urllib.parse import parse_qs, urlencode, urlsplit
except ImportError:  # pragma: no cover
    from urllib import urlencode
    from urlparse import parse_qs, urlsplit

from yawsp_app.netflix_controller import NetflixController
from yawsp_app.netflix_data import Card, Rail
from yawsp_app.tmdb import TMDBError
from yawsp_app.webshare import WebshareError
from yawsp_app.webshare_operations import BROWSING_SENTINEL


_SOURCES = (
    "popular_movies",
    "popular_shows",
    "top_rated_movies",
    "top_rated_shows",
)
_NAVIGATION = {
    2001: "home",
    2002: "movies",
    2003: "shows",
    2004: "watchlist",
    2005: "search",
    2006: "queue",
    2007: "history",
}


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
        category = "movies" if source.endswith("movies") else "shows"
        return self.media(category) + " / " + (
            self.text(30442) if source.startswith("popular") else self.text(30443)
        )

    def media(self, category):
        return self.text(30421 if category == "movies" else 30422)


def create_window(addon, providers=None, gui=None):
    """Create one native window; dependency-built resources are closed separately."""
    if gui is None:
        import xbmcgui
    else:
        xbmcgui = gui

    close_resources = None
    if providers is None:
        from yawsp_app.netflix_bootstrap import build_netflix_environment

        providers, close_resources = build_netflix_environment(addon)
    labels = _Labels(addon)

    class NativeNetflixWindow(xbmcgui.WindowXML):
        def __init__(self, xml_filename, script_path, default_skin, default_res):
            super(NativeNetflixWindow, self).__init__(
                xml_filename, script_path, default_skin, default_res
            )
            self.providers = providers
            self.controller = NetflixController(provider=providers)
            self.initialized = False
            self.closed = False
            self.screen = "home"
            self.destination = None
            self.detail_card = None
            self._controls_initialized = False
            self._resources_closed = False
            self._herofocus = None
            self._visible_start = 0
            self._rail_slots = {}
            self._select_in_progress = False
            self._plugin_in_progress = False
            self.detail_origin = None
            self.search_query = ""
            self.search_offset = 0
            self.search_category = None
            self.search_sort = None
            self.previous_offset = None
            self.next_offset = None
            self._discovery_retries = {}
            self._visible_actions = []
            self._rail_positions = {}

        @property
        def hero(self):
            return self.controller.hero

        def _make_rail(self, source, status="cold", error=""):
            if source.startswith("watchlist_"):
                category = source.rsplit("_", 1)[1]
                return Rail(source, labels.media(category), status=status, error=error)
            return Rail(source, labels.source(source), status=status, error=error)

        def _call_rail(self, method, *args):
            try:
                return method(*args)
            except (TMDBError, WebshareError, OSError, TypeError, ValueError):
                logger = getattr(providers, "runtime", None)
                if logger is not None and getattr(logger, "logger", None) is not None:
                    logger.logger.exception("Netflix media rail failed")
                raise

        def _reset_rails(self, rails):
            previous = self.controller.hero or self.detail_card
            previous_index = self.controller.card_index
            self._visible_start = 0
            self._rail_slots = {index + 5001: index for index in range(6)}
            self.controller.screen = self.screen
            self.controller.rails = ()
            self.controller.section_index = 0
            self.controller.card_index = 0
            for rail in rails:
                self.controller.replace_rail(rail)
            matched = False
            if previous is not None:
                for section, rail in enumerate(self.controller.rails):
                    for index, card in enumerate(rail.cards):
                        if card.media == previous.media and card.media_id == previous.media_id:
                            self.controller.focus(section, index)
                            self._rail_positions[rail.key] = index
                            matched = True
                            break
                    if matched:
                        break
                    if section == self.controller.section_index and rail.cards:
                        self._rail_positions[rail.key] = min(previous_index, len(rail.cards) - 1)
            if not matched:
                self.controller._focus_first_usable()
            self._render_rail_controls()
            self._update_hero()

        def _show_home(self):
            self.screen = "home"
            self.detail_card = None
            self.controller._history.clear()
            rails = [
                self._call_rail(providers.read_watchlist_preview, "movies"),
                self._call_rail(providers.read_watchlist_preview, "shows"),
            ]
            for source in _SOURCES:
                if source == "popular_movies":
                    rails.append(self._call_rail(providers.load_discovery, source))
                else:
                    rails.append(self._make_rail(source))
            self._reset_rails(rails)

        def _show_media(self, category):
            self.screen = category
            self.detail_card = None
            self.controller._history.clear()
            rails = [self._call_rail(providers.read_watchlist_preview, category)]
            for source in _SOURCES:
                if not source.endswith(category):
                    continue
                if source.startswith("popular"):
                    rails.append(self._call_rail(providers.load_discovery, source))
                else:
                    rails.append(self._make_rail(source))
            self._reset_rails(rails)

        def _show_watchlist(self, manual_refresh=False):
            self.screen = "watchlist"
            self.detail_card = None
            self.controller._history.clear()
            rails = []
            for category in ("movies", "shows"):
                try:
                    rail = self._call_rail(
                        providers.open_watchlist, category, manual_refresh
                    )
                except (TMDBError, WebshareError, OSError, TypeError, ValueError):
                    rail = self._make_rail(
                        "watchlist_" + category,
                        status="error",
                        error=labels.text(30402),
                    )
                rails.append(rail)
            self._reset_rails(rails)

        def _show_utility(self, name):
            self.detail_card = None
            self.previous_offset = None
            self.next_offset = None
            self.controller._history.clear()
            if name == "search":
                self.screen = name
                self._reset_rails([self._call_rail(providers.search_menu)])
                return
            self._show_collection(name)

        def _show_collection(self, name):
            self.screen = name
            self.detail_card = None
            self.controller._history.clear()
            try:
                rail = self._call_rail(providers.webshare_collection, name)
            except (TMDBError, WebshareError, OSError, TypeError, ValueError):
                rail = Rail(name, labels.text(30202 if name == "queue" else 30203), status="error", error=labels.text(30402))
            self._reset_rails([rail])
            self._update_action_buttons()

        def _ask_search(self):
            value = providers.runtime.ask("", labels.text(30205))
            if value is None:
                return
            providers.remember_query(value)
            self.search_category = None
            self.search_sort = None
            self._show_webshare_results(value)

        def _show_webshare_results(self, what=None, offset=0):
            if what is not None:
                self.search_query = what
            self.search_offset = offset
            if self.screen in ("search", "files"):
                self.controller.push_screen("files", ())
            else:
                self.controller._history.clear()
            self.screen = "files"
            self.detail_card = None
            try:
                result = self._call_rail(
                    providers.webshare_search, self.search_query, offset,
                    self.search_category, self.search_sort,
                )
                self.previous_offset = result.previous
                self.next_offset = result.following
                title = self.search_query or labels.text(30201)
                self._reset_rails([Rail("files", title, result.files, status="content", error=labels.text(30440) if not result.files else "")])
                if result.visible_empty:
                    self.getControl(1004).setText(labels.text(30440))
            except (TMDBError, WebshareError, OSError, TypeError, ValueError):
                self.previous_offset = None
                self.next_offset = None
                self._reset_rails([Rail("files", labels.text(30201), status="error", error=labels.text(30402))])
            self._update_action_buttons()

        def _render_rail_controls(self):
            for control_id in range(5001, 5007):
                index = self._rail_slots.get(control_id, control_id - 5001)
                list_control = self.getControl(control_id)
                title_control = self.getControl(control_id + 100)
                list_control.reset()
                visible = index in (self._visible_start, self._visible_start + 1)
                if index >= len(self.controller.rails):
                    list_control.setVisible(False)
                    title_control.setVisible(False)
                    continue
                rail = self.controller.rails[index]
                position = 0 if index == self._visible_start else 1
                list_control.setPosition(30, 395 if position == 0 else 549)
                title_control.setPosition(32, 375 if position == 0 else 525)
                list_control.setVisible(visible)
                title_control.setVisible(visible)
                title_control.setLabel(rail.title)
                if not rail.cards:
                    message = rail.error or (labels.text(30457) if rail.status != "cold" else "")
                    item = xbmcgui.ListItem(label=message)
                    list_control.addItems([item])
                else:
                    list_control.addItems([
                        _card_item(xbmcgui, card) for card in rail.cards
                    ])
                if list_control.size() > 0:
                    selected = self._rail_positions.get(rail.key, self.controller.card_index)
                    self._rail_positions[rail.key] = min(max(0, selected), list_control.size() - 1)
                    list_control.selectItem(self._rail_positions[rail.key])

        def _effective_origin(self):
            if self.screen == "detail":
                return self.detail_origin
            return self.screen

        def _update_action_buttons(self):
            card = self.detail_card if self.screen == "detail" else self.controller.hero
            media = card.media if card is not None else ""
            is_file = media == "file"
            self.getControl(1005).setLabel(labels.text(30458) if is_file else labels.text(30452))
            self.getControl(1006).setLabel(labels.text(30211) if is_file else labels.text(30213) if media == "query" else labels.text(30414))
            self.getControl(1007).setLabel(labels.text(30212) if is_file else labels.text(30416))
            origin = self._effective_origin()
            self.getControl(1008).setLabel(labels.text(30215) if origin == "queue" else labels.text(30214) if origin in ("files", "history") else labels.text(30438))
            show_secondary = is_file or media == "query" or self.screen == "detail" and media in ("movie", "tvshow")
            show_download = is_file or self.screen == "detail" and media in ("movie", "tvshow")
            show_refresh = is_file or self.screen == "watchlist"
            self.getControl(1005).setVisible(card is not None)
            self.getControl(1006).setVisible(show_secondary)
            self.getControl(1007).setVisible(show_download)
            self.getControl(1008).setVisible(show_refresh)
            show_trailer = media in ("movie", "tvshow")
            show_remove = origin == "history" and is_file
            visible_before_trailer = sum((show_secondary, show_download, show_refresh))
            self.getControl(1009).setPosition(214 + 182 * visible_before_trailer, 325)
            self.getControl(1009).setLabel(labels.text(30213) if show_remove else labels.text(30415))
            self.getControl(1009).setVisible(show_trailer or show_remove)
            self.getControl(1010).setVisible(self.screen == "files" and self.next_offset is not None)
            self.getControl(1011).setVisible(self.screen == "files" and self.previous_offset is not None)
            self._visible_actions = [1005] if card is not None else []
            for control_id, visible in (
                (1006, show_secondary), (1007, show_download), (1008, show_refresh),
                (1009, show_trailer or show_remove),
                (1010, self.screen == "files" and self.next_offset is not None),
                (1011, self.screen == "files" and self.previous_offset is not None),
            ):
                if visible:
                    self._visible_actions.append(control_id)

        def _step_actions(self, control_id, action_id):
            if control_id not in range(1005, 1012) or action_id not in (1, 2) or not self._visible_actions:
                return False
            current = control_id if control_id in self._visible_actions else self._visible_actions[0]
            index = self._visible_actions.index(current)
            target = index + (1 if action_id == 2 else -1)
            if not 0 <= target < len(self._visible_actions):
                return False
            self.setFocusId(self._visible_actions[target])
            return True

        def _update_hero(self):
            self._update_action_buttons()
            card = self.detail_card if self.screen == "detail" else self.controller.hero
            if card is None:
                self.getControl(1002).setLabel("")
                self.getControl(1003).setLabel("")
                self.getControl(1004).setText("")
                self.getControl(1001).setImage("")
                return
            self.getControl(1002).setLabel(card.title)
            metadata = [str(card.year) if card.year else "", "{0:.1f}".format(card.rating), " / ".join(card.genres)]
            self.getControl(1003).setLabel("  •  ".join(value for value in metadata if value and value != "0.0"))
            self.getControl(1004).setText(card.plot)
            self.getControl(1001).setImage(card.art.get("fanart", ""), False)
            if self.screen == "detail" and card.media == "season":
                self.getControl(1005).setLabel(labels.text(30410).format(card.season))
            self._herofocus = card

        def _sync_focus(self, control_id):
            index = self._rail_slots.get(control_id, -1)
            if not 0 <= index < len(self.controller.rails):
                self._update_hero()
                return
            rail = self.controller.rails[index]
            if rail.status == "cold" and rail.key in _SOURCES:
                rail = self._call_rail(providers.load_discovery, rail.key)
                self.controller.replace_rail(rail)
                self._render_rail_controls()
            selected = self.getControl(control_id).getSelectedPosition()
            if 0 <= selected < len(rail.cards):
                self._rail_positions[rail.key] = selected
                try:
                    self.controller.focus(index, selected)
                except IndexError:
                    pass
            self._update_hero()

        def _step_rail(self, control_id, direction):
            if control_id not in self._rail_slots or len(self.controller.rails) < 2:
                return False
            current = self._rail_slots[control_id]
            target = current + (1 if direction == 4 else -1)
            if not 0 <= target < len(self.controller.rails):
                return False
            self._rail_slots[control_id] = target
            self._visible_start = target
            adjacent = control_id - 1 if direction == 3 else control_id + 1
            if adjacent in self._rail_slots:
                neighbor = target - 1 if direction == 3 else target + 1
                if 0 <= neighbor < len(self.controller.rails):
                    self._rail_slots[adjacent] = neighbor
            self._render_rail_controls()
            self._sync_focus(control_id)
            return True

        def _retry_or_focus(self, control_id):
            index = self._rail_slots.get(control_id, -1)
            if not 0 <= index < len(self.controller.rails):
                return None
            rail = self.controller.rails[index]
            if rail.status == "error":
                if rail.key in _SOURCES:
                    generation = self._discovery_retries.get(rail.key, 0) + 1
                    self._discovery_retries[rail.key] = generation
                    self.controller.replace_rail(self._call_rail(providers.load_discovery, rail.key, generation))
                elif rail.key.startswith("watchlist_"):
                    self.controller.replace_rail(
                        self._call_rail(providers.open_watchlist, rail.key.rsplit("_", 1)[1])
                    )
                self._render_rail_controls()
                rail = self.controller.rails[index]
            if not rail.cards:
                if index == 0 and self.screen == "watchlist":
                    self._show_watchlist(manual_refresh=True)
                return None
            self._sync_focus(control_id)
            return self.controller.hero

        def _open_detail(self, card):
            if self.screen == "detail" and self.detail_card == card:
                return
            self.detail_card = card
            if card.media == "season":
                self.destination = None
                self.controller.push_screen("episodes", ())
                self.screen = "episodes"
                episodes = self._call_rail(
                    providers.open_episodes, card.media_id, card.season, card.original_title
                )
                self._reset_rails([Rail("episodes", card.original_title, episodes)])
                return
            self.detail_card = card
            self.detail_origin = self.screen
            self.destination = None
            self.screen = "detail"
            self.controller.push_screen("detail", ())
            self.controller.activate()
            self.controller.finish_handoff()
            self._update_hero()

        def _plugin_url(self, action, card):
            params = {"action": action, "ident": card.media_id}
            if action == "play":
                params["name"] = card.original_title
            return "{0}?{1}".format(providers.runtime.base_url, urlencode(params))

        def _run_plugin(self, url):
            if self._plugin_in_progress or not url:
                return
            self._plugin_in_progress = True
            try:
                providers.runtime.execute_builtin("RunPlugin({0})".format(url))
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

        def _mutate_file(self, operation, card):
            if providers.webshare_mutation(operation, card.media_id):
                origin = self._effective_origin()
                if origin in ("queue", "history"):
                    self._show_collection(origin)
                elif origin == "files":
                    self._show_webshare_results(offset=self.search_offset)

        def _primary(self, card):
            if card.media == "query":
                self._show_webshare_results(card.original_title)
                return
            if card.media in ("tvshow", "season"):
                if card.media == "tvshow":
                    self._show_seasons(card)
                else:
                    self._open_detail(card)
                return
            if self._search_handoff(card.action):
                return
            self.destination = card.action
            self._close_once()

        def _show_seasons(self, card):
            self.destination = None
            seasons = self._call_rail(providers.open_seasons, card.media_id)
            self.screen = "seasons"
            self._reset_rails([Rail("seasons", card.original_title, seasons)])

        def _close_once(self):
            if self.closed:
                return
            self.closed = True
            self.close()

        def close_resources(self):
            if self._resources_closed:
                return
            self._resources_closed = True
            if close_resources is not None:
                close_resources()

        def onInit(self):
            if self.initialized or self.closed:
                return
            self.initialized = True
            self._controls_initialized = True
            self._show_home()
            self.setFocusId(5001)
            self._update_hero()

        def onFocus(self, controlId):
            if self.closed or not self.initialized:
                return
            if 5001 <= controlId <= 5006:
                self._sync_focus(controlId)

        def onAction(self, action):
            if self.closed:
                return
            action_id = action.getId()
            if action_id == 7:
                if self._select_in_progress:
                    return
                self._select_in_progress = True
                try:
                    self.onClick(self.getFocusId())
                finally:
                    self._select_in_progress = False
                return
            if self._step_actions(self.getFocusId(), action_id):
                return
            if action_id in (9, 10, 92):
                destination = self.controller.back()
                if destination == "close":
                    self._close_once()
                elif destination == "home":
                    self._show_home()
                    return
                else:
                    self.screen = destination
                    self.detail_card = None
                    self._render_rail_controls()
                    self._update_hero()
                return
            if action_id in (3, 4) and self._step_rail(self.getFocusId(), action_id):
                return
            if action_id in (1, 2, 3, 4):
                self._sync_focus(self.getFocusId())

        def _handle_click(self, controlId):
            if self.closed:
                return
            if controlId in _NAVIGATION:
                target = _NAVIGATION[controlId]
                if target == "home":
                    self._show_home()
                elif target in ("movies", "shows"):
                    self._show_media(target)
                elif target == "watchlist":
                    self._show_watchlist()
                else:
                    self._show_utility(target)
                return
            if controlId == 2008:
                addon.openSettings()
                return
            if 5001 <= controlId <= 5006:
                if self.screen in ("seasons", "episodes") and not self.controller.rails[0].cards:
                    return
                card = self._retry_or_focus(controlId)
                if card is not None:
                    if card.media == "new_query":
                        self._ask_search()
                    elif card.media in ("browse_recent", "browse_largest"):
                        self.search_category = None
                        self.search_sort = "recent" if card.media == "browse_recent" else "largest"
                        self._show_webshare_results(BROWSING_SENTINEL)
                    else:
                        self._open_detail(card)
                return
            if controlId == 1010 and self.next_offset is not None:
                self._show_webshare_results(offset=self.next_offset)
                return
            if controlId == 1011 and self.previous_offset is not None:
                self._show_webshare_results(offset=self.previous_offset)
                return
            if controlId == 1005 and self.screen in ("seasons", "episodes"):
                card = self.controller.hero
            else:
                card = self.detail_card or self.controller.hero
            if card is None:
                return
            if controlId == 1005:
                self._primary(card)
            elif controlId == 1006 and card.media == "query":
                providers.remove_query(card.original_title)
                self._show_utility("search")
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
                category = "movies" if card.media == "movie" else "shows"
                self._call_rail(providers.mark_watched, card.media_id, category)
                self._show_watchlist()
            elif controlId == 1008 and card.media == "file":
                operation = "dequeue" if self._effective_origin() == "queue" else "queue"
                self._mutate_file(operation, card)
            elif controlId == 1008 and self.screen == "watchlist":
                self._show_watchlist(manual_refresh=True)
            elif controlId == 1009 and self._effective_origin() == "history" and card.media == "file":
                self._mutate_file("remove_history", card)
            elif controlId == 1009 and card.media in ("movie", "tvshow"):
                self._run_plugin(providers.trailer_action(card))

        def onClick(self, controlId):
            try:
                return self._handle_click(controlId)
            except (TMDBError, WebshareError, OSError, TypeError, ValueError):
                runtime = getattr(providers, "runtime", None)
                logger = getattr(runtime, "logger", None)
                if logger is not None:
                    logger.exception("Netflix action failed")
                notify = getattr(runtime, "notify", None)
                if notify is not None:
                    notify(labels.text(30107))
                return None

    try:
        return NativeNetflixWindow(
            "NetflixHome.xml", addon.getAddonInfo("path"), "default", "720p"
        )
    except Exception:
        if close_resources is not None:
            close_resources()
        raise
