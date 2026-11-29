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

class PlaybackResumeTests(ActivationFenceTests):
    def setUp(self):
        super().setUp()
        self.destination = "plugin://plugin.video.yawspreloaded/?action=play&ident=file-1&name=Example"
        self.builtin = mock.Mock()
        self.events = []

        outer = self

        class Scope:
            layout_filename = "NetflixFontsetHome.xml"

            def __enter__(self):
                outer.events.append("font_enter")
                return self

            def __exit__(self, *args):
                outer.events.append("font_restore")
                return False

        self.scope = Scope()

    def run_windows(self, destinations, outcomes):
        snapshots = [object() for unused in destinations]
        self.snapshots = snapshots
        self.windows = []
        self.factory_snapshots = []

        outer = self

        class Window:
            def __init__(self, index):
                self.index = index
                self.destination = destinations[index]
                self.closed = 0
                self.snapshot_calls = 0

            def doModal(self):
                outer.events.append("modal-{0}".format(self.index))

            def capture_presentation_snapshot(self):
                self.snapshot_calls += 1
                return snapshots[self.index]

            def close_resources(self):
                self.closed += 1
                outer.events.append("close-{0}".format(self.index))

        def factory(addon, **kwargs):
            index = len(self.windows)
            self.factory_snapshots.append(kwargs.get("presentation_snapshot"))
            outer.events.append("factory-{0}".format(index))
            window = Window(index)
            self.windows.append(window)
            return window

        operations = iter(outcomes)

        def waiter(destination, start_playback):
            outer.events.append(("wait", self.properties.value))
            start_playback(destination)
            outcome = next(operations)
            outer.events.append(outcome)
            return outcome

        with mock.patch.dict("sys.modules", {"xbmc": self.builtin}):
            result = netflix_home.run(
                addon=self.addon, properties=self.properties,
                window_factory=factory, activation_id="a", lock_factory=self.lock,
                fontset_scope=self.scope, playback_waiter=waiter,
            )
        return result

    def test_owned_playback_restores_snapshot_then_publishes_one_exit(self):
        result = self.run_windows([self.destination, None], ["restore"])

        self.assertEqual(result, self.destination)
        self.assertEqual(len(self.windows), 2)
        self.assertIs(self.windows[1].snapshot_calls, 0)
        self.assertEqual([window.closed for window in self.windows], [1, 1])
        self.assertEqual(self.windows[0].snapshot_calls, 1)
        self.assertIs(self.windows[1].destination, None)
        self.assertIsNone(self.factory_snapshots[0])
        self.assertIs(self.factory_snapshots[1], self.snapshots[0])
        self.builtin.executebuiltin.assert_called_once_with("PlayMedia(" + self.destination + ")")
        self.assertEqual(self.properties.value, "exited")
        self.assertEqual(self.properties.writes.count((LIFECYCLE_PROPERTY, "exited")), 1)
        self.assertEqual(self.events[-2:], ["close-1", "font_restore"])
        self.assertLess(self.events.index("restore"), self.events.index("factory-1"))

    def test_failed_start_abort_and_non_owned_destination_exit_without_restore(self):
        for outcome in ("exit", "exit"):
            with self.subTest(outcome=outcome):
                self.setUp()
                result = self.run_windows([self.destination], [outcome])
                self.assertEqual(result, self.destination)
                self.assertEqual(len(self.windows), 1)
                self.assertEqual(self.windows[0].closed, 1)
                self.builtin.executebuiltin.assert_called_once_with("PlayMedia(" + self.destination + ")")

        self.setUp()
        non_owned = "plugin://plugin.video.yawspreloaded/?action=download&ident=file-1"
        result = self.run_windows([non_owned], [])
        self.assertEqual(result, non_owned)
        self.assertEqual(len(self.windows), 1)
        self.assertEqual(self.windows[0].snapshot_calls, 0)
        self.builtin.executebuiltin.assert_called_once_with("Container.Update(" + non_owned + ")")

        self.properties.value = "running:a"
        self.builtin.executebuiltin.reset_mock()
        self.factory_snapshots = []
        with mock.patch.dict("sys.modules", {"xbmc": self.builtin}):
            result = netflix_home.run(
                addon=self.addon, properties=self.properties,
                window_factory=lambda addon, **kwargs: self.factory_snapshots.append(kwargs),
                activation_id="a", lock_factory=self.lock,
                playback_waiter=lambda destination, start: "restore",
            )
        self.assertIsNone(result)
        self.assertEqual(self.factory_snapshots, [])
        self.builtin.executebuiltin.assert_not_called()

    def test_positional_only_factory_does_not_claim_snapshot_compatibility(self):
        windows = []
        destination = self.destination

        class Window:
            def doModal(self):
                return None

            def capture_presentation_snapshot(self):
                return object()

            def close_resources(self):
                return None

        Window.destination = destination

        def factory(addon, presentation_snapshot=None, /, **kwargs):
            self.assertNotIn("presentation_snapshot", kwargs)
            windows.append(Window())
            return windows[-1]

        waiter = mock.Mock(return_value="restore")
        with mock.patch.dict("sys.modules", {"xbmc": self.builtin}):
            result = netflix_home.run(
                addon=self.addon, properties=self.properties,
                window_factory=factory, activation_id="a", lock_factory=self.lock,
                fontset_scope=self.scope, playback_waiter=waiter,
            )

        self.assertEqual(result, destination)
        self.assertEqual(len(windows), 1)
        waiter.assert_not_called()
        self.builtin.executebuiltin.assert_called_once_with("PlayMedia(" + destination + ")")

    def test_font_scope_is_reentered_per_window_not_playback_and_latest_snapshot_wins(self):
        result = self.run_windows(
            [self.destination, self.destination, None], ["restore", "restore"],
        )
        self.assertEqual(result, self.destination)
        self.assertEqual([window.snapshot_calls for window in self.windows], [1, 1, 0])
        self.assertEqual(self.windows[2].destination, None)
        self.assertIs(self.factory_snapshots[1], self.snapshots[0])
        self.assertIs(self.factory_snapshots[2], self.snapshots[1])
        self.assertEqual(self.builtin.executebuiltin.call_count, 2)
        self.assertEqual(self.events.count("font_enter"), 3)
        self.assertEqual(self.events.count("font_restore"), 3)
        self.assertLess(self.events.index("font_restore"), self.events.index(("wait", "running:a")))
        for index in (1, 2):
            self.assertLess(
                self.events.index("close-{0}".format(index - 1)),
                self.events.index(("wait", "running:a"), self.events.index("factory-{0}".format(index - 1))),
            )
        self.assertEqual(self.properties.value, "exited")
        self.assertEqual(self.properties.writes.count((LIFECYCLE_PROPERTY, "exited")), 1)


class LauncherCompatibilityTests(unittest.TestCase):
    def test_launcher_passes_activation_id_to_script(self):
        self.assertEqual(
            launch_command("C:\\Kodi Addons", activation_id="a"),
            'RunScript("C:\\Kodi Addons\\netflix_home.py",a)',
        )
        with self.assertRaises(ValueError):
            launch_command("C:\\Kodi Addons", activation_id="bad,id")
