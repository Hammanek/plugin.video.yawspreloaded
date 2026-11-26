"""Kodi WindowXML construction; expanded media behavior stays separate."""


def create_window(addon):
    """Construct the four-argument binding and return one close-guarded window."""
    import xbmcgui

    class NativeNetflixWindow(xbmcgui.WindowXML):
        def __init__(self, xml_filename, script_path, default_skin, default_res):
            super(NativeNetflixWindow, self).__init__(
                xml_filename, script_path, default_skin, default_res
            )
            self.closed = False

        def onInit(self):
            self.getControl(1001).setLabel(addon.getLocalizedString(30448))

        def onAction(self, action):
            if action.getId() in (9, 10, 92) and not self.closed:
                self.closed = True
                self.close()

    return NativeNetflixWindow(
        "NetflixHome.xml", addon.getAddonInfo("path"), "default", "720p"
    )
