"""On-demand Netflix GUI entry point; never a service."""
from dataclasses import replace
import inspect
import logging
from urllib.parse import parse_qs, urlsplit

from yawsp_app.runtime import PlaybackResult
from yawsp_app.nocturne_fontset import NocturneFontScope
from yawsp_app.netflix_launcher import (
    LIFECYCLE_PROPERTY,
    _ACTIVATION_ID,
    netflix_lifecycle_lock,
)


ADDON_ID = "plugin.video.yawspreloaded"
_LOGGER = logging.getLogger(__name__)


def _profile(addon):
    import xbmc
    translate = getattr(xbmc, "translatePath", None)
    if translate is None:
        import xbmcvfs
        translate = xbmcvfs.translatePath
    return translate(addon.getAddonInfo("profile"))


def _claims_activation(properties, activation_id, profile, lock_factory):
    if not isinstance(activation_id, str) or not _ACTIVATION_ID.fullmatch(activation_id):
        return False
    lock = lock_factory() if lock_factory is not None else netflix_lifecycle_lock(profile)
    with lock:
        state = properties.getProperty(LIFECYCLE_PROPERTY)
        prefix, separator, owner = state.rpartition(":")
        if not separator or owner != activation_id or not prefix.startswith("pending:"):
            return False
        properties.setProperty(LIFECYCLE_PROPERTY, "running:" + activation_id)
        return True


def _publish_exit(properties, activation_id, profile, lock_factory):
    lock = lock_factory() if lock_factory is not None else netflix_lifecycle_lock(profile)
    with lock:
        if properties.getProperty(LIFECYCLE_PROPERTY) == "running:" + activation_id:
            properties.setProperty(LIFECYCLE_PROPERTY, "exited")


def _accepts_keyword(factory, name):
    try:
        parameters = inspect.signature(factory).parameters.values()
    except (TypeError, ValueError):
        return False
    for parameter in parameters:
        if parameter.name == name:
            return parameter.kind in (
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                inspect.Parameter.KEYWORD_ONLY,
            )
        if parameter.kind == inspect.Parameter.VAR_KEYWORD:
            return True
    return False


def _accepts_layout_filename(factory):
    return _accepts_keyword(factory, "layout_filename")


def _create_window(factory, addon, scope, default_factory, snapshot=None, retained_window=None):
    kwargs = {}
    if default_factory or _accepts_layout_filename(factory):
        kwargs["layout_filename"] = scope.layout_filename
    if default_factory:
        kwargs["playback_starter"] = _start_owned_playback
    if snapshot is not None and (
        default_factory or _accepts_keyword(factory, "presentation_snapshot")
    ):
        kwargs["presentation_snapshot"] = snapshot
    if default_factory and retained_window is not None:
        kwargs["retained_window"] = retained_window
    return factory(addon, **kwargs)


def _destination_builtin_name(destination, addon_id=ADDON_ID):
    if isinstance(destination, PlaybackResult) and destination.succeeded and destination.list_item is not None:
        return "Player"
    if not isinstance(destination, str):
        return "Container.Update"
    try:
        parsed = urlsplit(destination)
        is_owned_play = parsed.scheme == "plugin" and parsed.netloc == addon_id and parse_qs(parsed.query, keep_blank_values=True).get("action") == ["play"]
    except ValueError:
        return "Container.Update"
    if is_owned_play:
        return "PlayMedia"
    return "Container.Update"


def _playback_resume_snapshot(snapshot):
    """Return the file-list origin when owned Play consumed its file detail."""
    current = getattr(snapshot, "current", None)
    detail_card = getattr(current, "detail_card", None)
    presentation_history = getattr(snapshot, "presentation_history", ())
    controller_history = getattr(snapshot, "controller_history", ())
    if (
        getattr(current, "screen", None) == "detail"
        and getattr(current, "detail_origin", None) == "files"
        and getattr(detail_card, "media", None) == "file"
        and presentation_history and controller_history
        and presentation_history[-1].screen == "files"
        and controller_history[-1].screen == "files"
    ):
        return replace(
            snapshot,
            current=replace(presentation_history[-1], detail_card=None),
            presentation_history=presentation_history[:-1],
            controller_history=controller_history[:-1],
        )
    return snapshot


def _start_owned_playback(destination, player=None):
    if player is None:
        import xbmc
        player = xbmc.Player()
    if isinstance(destination, PlaybackResult):
        item = destination.list_item
        player.play(item.getPath(), item)
    else:
        player.play(destination)


def _close_playback_resource(resource):
    if resource is None:
        return
    close = getattr(resource, "close", None)
    if not callable(close):
        return
    try:
        close()
    except Exception:
        _LOGGER.exception("Unable to close buffered playback resource")


def run(
    addon=None, window_factory=None, properties=None, activation_id=None,
    lock_factory=None, fontset_scope=None, playback_waiter=None,
):
    """Own one activation across initial presentation, playback and any restore."""
    if properties is None:
        import xbmcgui
        properties = xbmcgui.Window(10000)
    legacy = activation_id is None
    if addon is None:
        import xbmcaddon
        addon = xbmcaddon.Addon(ADDON_ID)
    profile = addon.getAddonInfo("profile") if lock_factory is not None else _profile(addon)
    if not legacy and not _claims_activation(properties, activation_id, profile, lock_factory):
        return None
    if legacy:
        properties.setProperty(LIFECYCLE_PROPERTY, "running")
    owned = False if legacy else True
    try:
        default_factory = window_factory is None
        if window_factory is None:
            from yawsp_app.netflix_window import create_window
            window_factory = create_window
        scope = fontset_scope if fontset_scope is not None else NocturneFontScope(addon)
        resume_factory = default_factory or _accepts_keyword(window_factory, "presentation_snapshot")
        resume_snapshot = None
        retained_window = None
        last_destination = None
        while True:
            window = None
            snapshot = None
            active_resource = None
            try:
                with scope:
                    try:
                        window = _create_window(
                            window_factory, addon, scope, default_factory, resume_snapshot,
                            retained_window,
                        )
                        window.doModal()
                        destination = getattr(window, "destination", None)
                        active_resource = getattr(window, "destination_resource", None)
                        owned_play = _destination_builtin_name(destination) in ("PlayMedia", "Player")
                        if destination and owned_play and resume_factory:
                            capture = getattr(window, "capture_presentation_snapshot", None)
                            if callable(capture):
                                snapshot = _playback_resume_snapshot(capture())
                    finally:
                        if active_resource is None and window is not None:
                            active_resource = getattr(window, "destination_resource", None)
                        if window is not None and hasattr(window, "close_resources"):
                            try:
                                window.close_resources()
                            except Exception:
                                _LOGGER.exception("Unable to close Nocturne resources")

                if not destination:
                    break
                last_destination = destination
                if owned_play and snapshot is not None:
                    if playback_waiter is None:
                        from yawsp_app.nocturne_playback import wait_for_playback_return
                        playback_waiter = wait_for_playback_return

                    def start_playback(target, player=None):
                        _start_owned_playback(target, player)

                    outcome = playback_waiter(destination, start_playback)
                    if outcome == "restore":
                        resume_snapshot = snapshot
                        if default_factory:
                            retained_window = window
                        continue
                else:
                    if owned_play:
                        _start_owned_playback(destination)
                    else:
                        import xbmc
                        xbmc.executebuiltin("Container.Update({0})".format(destination))
                break
            finally:
                if active_resource is not None:
                    _close_playback_resource(active_resource)
                    active_resource = None
        return last_destination
    finally:
        if legacy:
            properties.setProperty(LIFECYCLE_PROPERTY, "exited")
        elif owned:
            _publish_exit(properties, activation_id, profile, lock_factory)


if __name__ == "__main__":
    import sys
    run(activation_id=sys.argv[1] if len(sys.argv) > 1 else None)
