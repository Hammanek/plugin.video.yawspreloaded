"""On-demand Netflix GUI entry point; never a service."""
import logging

from yawsp_app.netflix_launcher import LIFECYCLE_PROPERTY


ADDON_ID = "plugin.video.yawspreloaded"
_LOGGER = logging.getLogger(__name__)


def run(addon=None, window_factory=None, properties=None):
    """Mark the script state before construction and always publish its exit."""
    if properties is None:
        import xbmcgui

        properties = xbmcgui.Window(10000)
    properties.setProperty(LIFECYCLE_PROPERTY, "running")
    try:
        if addon is None:
            import xbmcaddon

            addon = xbmcaddon.Addon(ADDON_ID)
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
        properties.setProperty(LIFECYCLE_PROPERTY, "exited")


if __name__ == "__main__":
    run()
