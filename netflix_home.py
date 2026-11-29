"""On-demand Netflix GUI entry point; never a service."""
import inspect
import logging
from urllib.parse import parse_qs, urlsplit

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


def _accepts_layout_filename(factory):
    try:
        parameters = inspect.signature(factory).parameters.values()
    except (TypeError, ValueError):
        return False
    return any(
        parameter.kind == inspect.Parameter.VAR_KEYWORD
        or parameter.name == "layout_filename"
        for parameter in parameters
    )


def _destination_builtin_name(destination, addon_id=ADDON_ID):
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


def run(addon=None, window_factory=None, properties=None, activation_id=None, lock_factory=None, fontset_scope=None):
    """Claim one activation before constructing GUI and publish only its owned exit."""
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
        with scope:
            window = None
            try:
                if default_factory or _accepts_layout_filename(window_factory):
                    window = window_factory(addon, layout_filename=scope.layout_filename)
                else:
                    window = window_factory(addon)
                window.doModal()
                destination = getattr(window, "destination", None)
                if destination:
                    import xbmc
                    xbmc.executebuiltin("{0}({1})".format(_destination_builtin_name(destination), destination))
                return destination
            finally:
                if window is not None and hasattr(window, "close_resources"):
                    try:
                        window.close_resources()
                    except Exception:
                        _LOGGER.exception("Unable to close Nocturne resources")
    finally:
        if legacy:
            properties.setProperty(LIFECYCLE_PROPERTY, "exited")
        elif owned:
            _publish_exit(properties, activation_id, profile, lock_factory)


if __name__ == "__main__":
    import sys
    run(activation_id=sys.argv[1] if len(sys.argv) > 1 else None)
