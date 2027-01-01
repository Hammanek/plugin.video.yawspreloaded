"""Invocation-local Kodi/service composition for the on-demand Nocturne UI."""

import logging
import os
import time

import requests

from yawsp_app.free_playback import FreePlaybackCache
from yawsp_app.genre_file_cache import GenreFileCache
from yawsp_app.json_cache import AtomicJsonCache
from yawsp_app.local_library import LocalLibraryService
from yawsp_app.local_scanner import configure_local_source, scan_vfs
from yawsp_app.netflix_providers import NetflixProviders
from yawsp_app.router import _PluginAdapter, _Settings
from yawsp_app.runtime import KodiRuntime
from yawsp_app.tmdb import GenreRepository, ShowRepository, TMDBClient, TrailerRepository, public_tmdb_client
from yawsp_app.tmdb_service_client import TMDBServiceClient
from yawsp_app.tmdb_service_store import IdentityTransactionAdapter, ServiceStateStore
from yawsp_app.tmdb_ui import kodi_language
from yawsp_app.watchlist_snapshot import WatchlistSnapshotStore
from yawsp_app.webshare import WebshareClient
from yawsp_app.webshare_operations import SearchHistoryStore, WebshareOperations


_LOGGER = logging.getLogger(__name__)


def build_netflix_environment(addon):
    import xbmc
    import xbmcgui
    import xbmcplugin
    import xbmcvfs

    session = requests.Session()
    settings = _Settings(addon)
    translate = getattr(xbmc, "translatePath", None)
    if translate is None:
        import xbmcvfs

        translate = xbmcvfs.translatePath
    profile = os.path.normpath(translate(addon.getAddonInfo("profile")))
    if isinstance(profile, bytes):
        profile = profile.decode("utf-8")
    plugin = _PluginAdapter(xbmc, xbmcgui, xbmcplugin)
    monitor = xbmc.Monitor()
    language = lambda: kodi_language(xbmc.getLanguage())
    runtime = KodiRuntime(
        base_url="plugin://plugin.video.yawspreloaded/",
        handle=-1,
        plugin=plugin,
        addon=addon,
        session=session,
        profile=profile,
        listitem_factory=xbmcgui.ListItem,
        keyboard_factory=xbmc.Keyboard,
        textviewer=xbmcgui.Dialog().textviewer,
        logger=_LOGGER,
        clock=time.time,
        monitor_factory=xbmc.Monitor,
        current_window_id=xbmcgui.getCurrentWindowId,
        addon_available=lambda addon_id: bool(xbmc.getCondVisibility("System.HasAddon({0})".format(addon_id))),
        skin_dir=xbmc.getSkinDir,
    )
    trailer_cache = AtomicJsonCache(os.path.join(profile, "tmdb_trailers.json"), logger=_LOGGER)
    show_cache = AtomicJsonCache(os.path.join(profile, "tmdb_shows.json"), logger=_LOGGER)
    snapshot_store = WatchlistSnapshotStore(
        AtomicJsonCache(os.path.join(profile, "tmdb_watchlist.json"), logger=_LOGGER)
    )
    genre_repository = GenreRepository(
        file_cache=GenreFileCache(
            os.path.join(profile, "tmdb_genres.json"), logger=_LOGGER
        )
    )
    store = ServiceStateStore(profile)
    background = TMDBServiceClient(
        store=store,
        settings=settings,
        trailer_cache=trailer_cache,
        show_cache=show_cache,
        locale_mapper=language,
        snapshot_store=snapshot_store,
        abort=monitor.abortRequested,
        wait_for_abort=monitor.waitForAbort,
        logger=_LOGGER,
    )
    background.identity_lock = store
    background.genre_repository = genre_repository
    tmdb_client = TMDBClient(
        session,
        settings,
        locale_mapper=language,
        abort=monitor.abortRequested,
        logger=_LOGGER,
        identity_lock=IdentityTransactionAdapter(store),
    )
    repositories = {
        "trailers": TrailerRepository(tmdb_client, trailer_cache, logger=_LOGGER),
        "shows": ShowRepository(tmdb_client, show_cache, logger=_LOGGER),
    }
    background.attach_repositories(repositories["trailers"], repositories["shows"])

    closed = [False]

    def close():
        if closed[0]:
            return
        closed[0] = True
        background.close(wait=False)
        try:
            session.close()
        except Exception:
            _LOGGER.exception("Unable to close Nocturne HTTP session")

    webshare = WebshareOperations(
        WebshareClient(session, settings), settings, _LOGGER
    )
    free_buffer_cache = FreePlaybackCache(os.path.join(profile, "free_playback"))
    free_buffer_cache.cleanup_stale()

    def local_source_loader():
        path = settings.get("local_path")
        try:
            source = configure_local_source(
                path,
                settings.get("local_username"),
                settings.get("local_password"),
            )
        except ValueError as error:
            _LOGGER.warning("YAWSP_LOCAL source=invalid,reason=%s", error)
            xbmcgui.Dialog().notification("YAWSP_LOCAL", "invalid=" + str(error), time=10000)
            return None
        state = "valid" if source is not None else "empty"
        _LOGGER.warning("YAWSP_LOCAL source=%s", state)
        xbmcgui.Dialog().notification("YAWSP_LOCAL", "source=" + state, time=10000)
        return source

    def local_source_scanner(source, current_year, cancel=None):
        return scan_vfs(
            xbmcvfs, source, current_year,
            abort=lambda: monitor.abortRequested() or cancel is not None and cancel.is_set(),
        )

    local_library = LocalLibraryService(
        runtime=runtime,
        tmdb_client=public_tmdb_client(tmdb_client),
        cache=AtomicJsonCache(os.path.join(profile, "local_library.json"), logger=_LOGGER),
        source_loader=local_source_loader,
        language=language,
        source_scanner=local_source_scanner,
        genre_repository=genre_repository,
    )
    providers = NetflixProviders(
        runtime,
        background,
        genre_repository=genre_repository,
        repositories=repositories,
        snapshot_store=snapshot_store,
        language=language,
        webshare=webshare,
        search_history=SearchHistoryStore(
            os.path.join(profile, "search_history"),
            lambda: runtime.get_setting("shistory") or 20,
            _LOGGER,
        ),
        free_buffer_cache=free_buffer_cache,
        local_library=local_library,
    )
    return providers, close
