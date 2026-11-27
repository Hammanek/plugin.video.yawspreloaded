"""On-demand Netflix GUI entry point; never a service."""
import logging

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


def run(addon=None, window_factory=None, properties=None, activation_id=None, lock_factory=None):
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
        if window_factory is None:
            from yawsp_app.netflix_window import create_window
            window_factory = create_window
        window = None
        try:
            window = window_factory(addon)
            window.doModal()
            destination = getattr(window, "destination", None)
            if destination:
                import xbmc
                xbmc.executebuiltin("Container.Update({0})".format(destination))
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
