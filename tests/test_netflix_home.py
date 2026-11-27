import contextlib
import unittest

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
            window_factory=lambda addon: self.factory_calls.append(addon),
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
            window_factory=lambda addon: self.factory_calls.append(addon),
            activation_id="a", lock_factory=self.lock,
        )
        self.assertEqual(self.properties.value, "running:b")
        self.assertEqual(self.lock_calls, ["lock"])
        self.lock_calls.clear()
        self.properties.value = "pending:1:a"
        with self.assertRaisesRegex(RuntimeError, "constructor failed"):
            netflix_home.run(
                addon=self.addon, properties=self.properties,
                window_factory=lambda addon: (_ for _ in ()).throw(RuntimeError("constructor failed")),
                activation_id="a", lock_factory=self.lock,
            )
        self.assertEqual(self.lock_calls, ["lock", "lock"])
        self.assertEqual(self.properties.value, "exited")

    def test_launcher_passes_activation_id_to_script(self):
        self.assertEqual(
            launch_command("C:\\Kodi Addons", activation_id="a"),
            'RunScript("C:\\Kodi Addons\\netflix_home.py",a)',
        )
        with self.assertRaises(ValueError):
            launch_command("C:\\Kodi Addons", activation_id="bad,id")
