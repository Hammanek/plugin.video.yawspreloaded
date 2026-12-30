import contextlib
from datetime import date
import os
import sys
import unittest
from unittest import mock

from yawsp_app.netflix_bootstrap import build_netflix_environment


class Addon:
    def __init__(self):
        self.profile = r"C:\profile"
        self.settings = {
            "local_path": r"\\MINIPC\Elements\Filmy",
            "local_username": "fake-user",
            "local_password": "fake-password",
            "tmdb_api_key": "key",
        }

    def getAddonInfo(self, key):
        return self.profile if key == "profile" else "YAWsP"

    def getSetting(self, key):
        return self.settings.get(key, "")


class NetflixLocalBootstrapTests(unittest.TestCase):
    def test_local_service_uses_current_settings_public_tmdb_and_profile_cache(self):
        addon = Addon()
        parent_session = mock.Mock()
        xbmc = mock.Mock()
        xbmc.translatePath.side_effect = lambda value: value
        xbmc.getLanguage.return_value = "en"
        xbmcgui = mock.Mock()
        xbmcplugin = mock.Mock()
        xbmcvfs = mock.Mock()
        providers = object()
        public_client = object()
        source = object()

        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.dict(sys.modules, {
                "xbmc": xbmc,
                "xbmcgui": xbmcgui,
                "xbmcplugin": xbmcplugin,
                "xbmcvfs": xbmcvfs,
            }))
            session_factory = stack.enter_context(mock.patch("requests.Session", return_value=parent_session))
            for name in (
                "GenreFileCache", "AtomicJsonCache", "GenreRepository",
                "ServiceStateStore", "TMDBServiceClient", "TMDBClient",
                "TrailerRepository", "ShowRepository", "IdentityTransactionAdapter",
                "WatchlistSnapshotStore", "WebshareClient", "WebshareOperations",
                "SearchHistoryStore", "FreePlaybackCache",
            ):
                stack.enter_context(mock.patch("yawsp_app.netflix_bootstrap." + name))
            atomic_patch = stack.enter_context(mock.patch("yawsp_app.netflix_bootstrap.AtomicJsonCache"))
            public_factory = stack.enter_context(mock.patch(
                "yawsp_app.netflix_bootstrap.public_tmdb_client", return_value=public_client,
            ))
            configure = stack.enter_context(mock.patch(
                "yawsp_app.netflix_bootstrap.configure_local_source", return_value=source,
            ))
            scanner = stack.enter_context(mock.patch("yawsp_app.netflix_bootstrap.scan_vfs"))
            service = stack.enter_context(mock.patch("yawsp_app.netflix_bootstrap.LocalLibraryService"))
            provider_factory = stack.enter_context(mock.patch(
                "yawsp_app.netflix_bootstrap.NetflixProviders", return_value=providers,
            ))

            environment, close = build_netflix_environment(addon)

            self.assertIs(environment, providers)
            session_factory.assert_called_once_with()
            self.assertIs(provider_factory.call_args.kwargs["local_library"], service.return_value)
            kwargs = service.call_args.kwargs
            self.assertIs(kwargs["tmdb_client"], public_client)
            public_factory.assert_called_once()
            self.assertTrue(any(
                call.args and os.path.normpath(call.args[0]) == os.path.join(os.path.normpath(addon.profile), "local_library.json")
                for call in atomic_patch.call_args_list
            ))

            loaded = kwargs["source_loader"]()
            self.assertIs(loaded, source)
            configure.assert_called_with(
                addon.settings["local_path"],
                addon.settings["local_username"],
                addon.settings["local_password"],
            )
            cancel = mock.Mock()
            cancel.is_set.return_value = False
            xbmc.Monitor.return_value.abortRequested.return_value = False
            kwargs["source_scanner"](source, date.today().year, cancel)
            self.assertEqual(source, scanner.call_args.args[1])
            self.assertEqual(date.today().year, scanner.call_args.args[2])
            abort = scanner.call_args.kwargs["abort"]
            self.assertFalse(abort())
            cancel.is_set.return_value = True
            self.assertTrue(abort())
            self.assertEqual(kwargs["language"](), "en-US")
            close()
            parent_session.close.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
