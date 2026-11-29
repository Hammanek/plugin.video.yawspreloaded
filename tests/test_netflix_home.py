import contextlib
import unittest
from unittest import mock

import netflix_home
from yawsp_app.netflix_launcher import LIFECYCLE_PROPERTY, launch_command


class Addon:
    def __init__(self):
        self.profile = "C:\\profile"

    def getAddonInfo(self, key):
        return self.profile


class Properties:
    def __init__(self):
        self.value = "pending:1:a"
        self.writes = []

    def getProperty(self, key):
        return self.value

    def setProperty(self, key, value):
        self.value = value
        self.writes.append((key, value))


class ActivationFenceTests(unittest.TestCase):
    def setUp(self):
        self.addon = Addon()
        self.properties = Properties()
        self.factory_calls = []
        self.lock_calls = []

    @contextlib.contextmanager
    def lock(self):
        self.lock_calls.append("lock")
        yield

    def test_delayed_activation_cannot_create_gui_or_overwrite_replacement(self):
        self.properties.value = "running:b"
        window = netflix_home.run(
            addon=self.addon, properties=self.properties,
            window_factory=lambda addon, **kwargs: self.factory_calls.append(addon),
            activation_id="a", lock_factory=self.lock,
        )
        self.assertIsNone(window)
        self.assertEqual(self.factory_calls, [])
        self.assertEqual(self.properties.value, "running:b")
        self.assertEqual(self.lock_calls, ["lock"])

    def test_only_owner_publishes_running_and_exited_after_failure(self):
        self.properties.value = "running:b"
        self.lock_calls.clear()
        netflix_home.run(
            addon=self.addon, properties=self.properties,
            window_factory=lambda addon, **kwargs: self.factory_calls.append(addon),
            activation_id="a", lock_factory=self.lock,
        )
        self.assertEqual(self.properties.value, "running:b")
        self.assertEqual(self.lock_calls, ["lock"])
        self.lock_calls.clear()
        self.properties.value = "pending:1:a"
        with self.assertRaisesRegex(RuntimeError, "constructor failed"):
            netflix_home.run(
                addon=self.addon, properties=self.properties,
                window_factory=lambda addon, **kwargs: (_ for _ in ()).throw(RuntimeError("constructor failed")),
                activation_id="a", lock_factory=self.lock,
            )
        self.assertEqual(self.lock_calls, ["lock", "lock"])
        self.assertEqual(self.properties.value, "exited")

    def test_default_run_passes_scope_layout_directly_to_window_factory(self):
        class Scope:
            layout_filename = "NetflixFontsetHome.xml"

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        with mock.patch("yawsp_app.netflix_window.create_window") as factory:
            factory.return_value.destination = None
            netflix_home.run(
                addon=self.addon, properties=self.properties, window_factory=None,
                activation_id="a", lock_factory=self.lock, fontset_scope=Scope(),
            )
        factory.assert_called_once_with(self.addon, layout_filename="NetflixFontsetHome.xml")

    def test_existing_addon_only_window_factory_remains_compatible(self):
        class Scope:
            layout_filename = "NetflixFontsetHome.xml"

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        class Window:
            destination = None

            def doModal(self):
                return None

        def addon_only_factory(addon):
            self.factory_calls.append(addon)
            return Window()

        netflix_home.run(
            addon=self.addon, properties=self.properties,
            window_factory=addon_only_factory, activation_id="a",
            lock_factory=self.lock, fontset_scope=Scope(),
        )
        self.assertEqual(self.factory_calls, [self.addon])

    def test_fontset_scope_is_entered_before_factory_and_restored_before_exit(self):
        calls = []

        class Scope:
            layout_filename = "NetflixHome.xml"

            def __enter__(self):
                calls.append("font_enter")
                return self

            def __exit__(self, *args):
                calls.append("font_restore")
                return False

        import netflix_home
        netflix_home.run(
            addon=self.addon, properties=self.properties,
            window_factory=lambda addon, **kwargs: (
                calls.append("factory") or type("Window", (), {"destination": None, "doModal": lambda self: None})()
            ),
            activation_id="a", lock_factory=self.lock,
            fontset_scope=Scope(),
        )
        self.assertEqual(calls, ["font_enter", "factory", "font_restore"])
        self.assertEqual(self.properties.value, "exited")

    def test_fontset_scope_restores_previous_font_after_constructor_failure(self):
        calls = []

        class Scope:
            layout_filename = "NetflixHome.xml"

            def __enter__(self):
                calls.append("font_enter")
                return self

            def __exit__(self, *args):
                calls.append("font_restore")
                return False

        with self.assertRaisesRegex(RuntimeError, "constructor failed"):
            netflix_home.run(
                addon=self.addon, properties=self.properties,
                window_factory=lambda addon, **kwargs: (_ for _ in ()).throw(RuntimeError("constructor failed")),
                activation_id="a", lock_factory=self.lock,
                fontset_scope=Scope(),
            )
        self.assertEqual(calls, ["font_enter", "font_restore"])
        self.assertEqual(self.properties.value, "exited")

    def test_only_owned_plugin_play_destination_selects_play_media(self):
        play = "plugin://plugin.video.yawspreloaded/?action=play&ident=file-1&name=Example"
        self.assertEqual(netflix_home._destination_builtin_name(play), "PlayMedia")
        unchanged = (
            "plugin://plugin.video.yawspreloaded/?action=download&ident=file-1",
            "plugin://plugin.video.other/?action=play&ident=file-1",
            "https://plugin.video.yawspreloaded/?action=play&ident=file-1",
            "plugin://plugin.video.yawspreloaded/?action=play&action=play",
            "plugin://plugin.video.yawspreloaded/?action=play&action=",
            "plugin://plugin.video.yawspreloaded/?action=&action=play",
            "plugin://plugin.video.yawspreloaded/?action",
            "plugin://[invalid",
            "plugin://plugin.video.yawspreloaded/",
            None,
            42,
        )
        for destination in unchanged:
            with self.subTest(destination=destination):
                self.assertEqual(netflix_home._destination_builtin_name(destination), "Container.Update")

    def test_play_destination_uses_play_media_and_preserves_run_cleanup(self):
        destination = "plugin://plugin.video.yawspreloaded/?action=play&ident=file-1&name=Example"
        resources = []

        class Scope:
            layout_filename = "NetflixHome.xml"

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        class Window:
            def doModal(self):
                return None

            def close_resources(self):
                resources.append("closed")

        window = Window()
        window.destination = destination
        mocked_xbmc = mock.Mock()
        with mock.patch.dict("sys.modules", {"xbmc": mocked_xbmc}):
            result = netflix_home.run(
                addon=self.addon, properties=self.properties,
                window_factory=lambda addon, **kwargs: window,
                activation_id="a", lock_factory=self.lock, fontset_scope=Scope(),
            )
        self.assertEqual(result, destination)
        self.assertEqual(resources, ["closed"])
        mocked_xbmc.executebuiltin.assert_called_once_with("PlayMedia(" + destination + ")")

    def test_malformed_destination_uses_container_update_and_preserves_run_cleanup(self):
        destination = "plugin://[invalid"
        resources = []

        class Scope:
            layout_filename = "NetflixHome.xml"

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        class Window:
            def doModal(self):
                return None

            def close_resources(self):
                resources.append("closed")

        window = Window()
        window.destination = destination
        mocked_xbmc = mock.Mock()
        with mock.patch.dict("sys.modules", {"xbmc": mocked_xbmc}):
            result = netflix_home.run(
                addon=self.addon, properties=self.properties,
                window_factory=lambda addon, **kwargs: window,
                activation_id="a", lock_factory=self.lock, fontset_scope=Scope(),
            )
        self.assertEqual(result, destination)
        self.assertEqual(resources, ["closed"])
        mocked_xbmc.executebuiltin.assert_called_once_with("Container.Update(" + destination + ")")

    def test_launcher_passes_activation_id_to_script(self):
        self.assertEqual(
            launch_command("C:\\Kodi Addons", activation_id="a"),
            'RunScript("C:\\Kodi Addons\\netflix_home.py",a)',
        )
        with self.assertRaises(ValueError):
            launch_command("C:\\Kodi Addons", activation_id="bad,id")
