from contextlib import nullcontext
import os
import re
import unittest

import scripts.verify_release as release_verifier
from yawsp_app.netflix_launcher import (
    LIFECYCLE_PROPERTY,
    PENDING_TIMEOUT_MS,
    build_netflix_root,
    launch_command,
    netflix_requested,
    next_lifecycle_action,
    should_use_netflix,
)


class ListItem:
    def __init__(self, label="", path=""):
        self.label = label
        self.path = path


class Runtime:
    def __init__(self, state="", ui_mode="netflix", now_ms=200000):
        self.state = state
        self.ui_mode = ui_mode
        self.now_ms = now_ms
        self.property_calls = []
        self.builtins = []
        self.items = []
        self.setting_calls = []

    def get_setting(self, key):
        self.setting_calls.append(key)
        return self.ui_mode if key == "ui_mode" else ""

    def get_window_property(self, key):
        self.assert_key(key)
        return self.state

    def set_window_property(self, key, value):
        self.assert_key(key)
        self.property_calls.append((key, value))
        self.state = value

    def execute_builtin(self, command):
        self.builtins.append(command)

    def localized(self, string_id):
        return {30448: "Starting Netflix-like mode", 30449: "Netflix-like mode was closed"}[string_id]

    def addon_info(self, key):
        if key == "path":
            return "C:\\Kodi Addons\\YAWsP Český\\"
        raise KeyError(key)

    def clock(self):
        return self.now_ms / 1000.0

    def list_item(self, label="", path=""):
        return ListItem(label=label, path=path)

    def add_item(self, url, item, is_folder=False):
        self.items.append((url, item, is_folder))

    @staticmethod
    def assert_key(key):
        if key != LIFECYCLE_PROPERTY:
            raise AssertionError("unexpected window property: " + key)


class NetflixLauncherTests(unittest.TestCase):
    def test_netflix_setting_is_opt_in_and_never_used_for_explicit_actions(self):
        runtime = Runtime(ui_mode="classic")
        for value in ("classic", "0", "", "Netflix", "NETFLIX", "true", "2", None):
            runtime.ui_mode = value
            self.assertFalse(netflix_requested(runtime), value)
            self.assertFalse(should_use_netflix(runtime, {}), value)
        runtime.ui_mode = "1"
        self.assertTrue(netflix_requested(runtime), "localized Kodi select exposes enabled index 1")
        runtime.ui_mode = "netflix"
        self.assertTrue(netflix_requested(runtime))
        self.assertTrue(should_use_netflix(runtime, {}))
        for params in ({"action": "unknown"}, {"action": "search"}, {"action": ""}):
            with self.subTest(params=params):
                self.assertFalse(should_use_netflix(runtime, params))

    def test_lifecycle_transition_boundaries_are_exact_and_fail_safe(self):
        cases = (
            (None, 200000, "launch"),
            ("", 200000, "launch"),
            ("running", 200000, "restore"),
            ("exited", 200000, "launch"),
            ("unknown", 200000, "consume"),
            ("pending:not-a-number", 200000, "consume"),
            ("pending:-1", 200000, "consume"),
            ("pending:200000", 200000, "wait"),
            ("pending:185001", 200000, "wait"),
            ("pending:185000", 200000, "launch"),
            ("pending:1", 14999, "wait"),
            ("pending:1", 15000, "wait"),
            ("pending:1", 15001, "launch"),
        )
        for value, now_ms, expected in cases:
            with self.subTest(value=value, now_ms=now_ms, expected=expected):
                self.assertEqual(expected, next_lifecycle_action(value, now_ms))
        self.assertEqual(15000, PENDING_TIMEOUT_MS)

    def test_launch_sets_pending_before_post_completion_run_script(self):
        runtime = Runtime(now_ms=200000)
        result = build_netflix_root(runtime, lock_factory=nullcontext)

        self.assertTrue(result.succeeded)
        self.assertFalse(result.cache_to_disc)
        self.assertRegex(runtime.property_calls[0][1], re.compile(r"^pending:200000:[a-f0-9]{32}$"))
        self.assertEqual(runtime.items, [])
        self.assertEqual(runtime.builtins, [])
        result.post_complete()
        activation_id = runtime.property_calls[0][1].rsplit(":", 1)[1]
        self.assertEqual(
            runtime.builtins,
            ['RunScript("C:\\Kodi Addons\\YAWsP Český\\netflix_home.py",{0})'.format(activation_id)],
        )

    def test_written_pending_state_waits_and_expires_without_losing_ownership(self):
        runtime = Runtime(now_ms=200000)
        build_netflix_root(runtime, lock_factory=nullcontext)
        persisted = runtime.state
        self.assertRegex(persisted, r"^pending:200000:[a-f0-9]{32}$")
        self.assertEqual(next_lifecycle_action(persisted, 200000), "wait")
        self.assertEqual(next_lifecycle_action(persisted, 215000), "launch")
        self.assertEqual(next_lifecycle_action(persisted, 215001), "launch")

        second = build_netflix_root(runtime, lock_factory=nullcontext)
        self.assertEqual(runtime.state, persisted)
        self.assertIsNone(second.post_complete)
        self.assertEqual(runtime.builtins, [])

    def test_running_restores_existing_window_without_touching_state_or_launcher(self):
        runtime = Runtime(state="running")
        result = build_netflix_root(runtime, lock_factory=nullcontext)

        self.assertEqual(runtime.property_calls, [])
        self.assertEqual(runtime.items, [])
        result.post_complete()
        self.assertEqual(runtime.builtins, ["ActivateWindow(13000)"])

    def test_valid_pending_waits_without_launch_row_write_or_builtin(self):
        runtime = Runtime(state="pending:199000", now_ms=200000)
        result = build_netflix_root(runtime, lock_factory=nullcontext)

        self.assertIsNone(result.post_complete)
        self.assertEqual(runtime.property_calls, [])
        self.assertEqual(runtime.builtins, [])
        self.assertEqual(runtime.items, [])

    def test_exited_starts_fresh_launch_instead_of_closed_message(self):
        runtime = Runtime(state="exited")
        result = build_netflix_root(runtime, lock_factory=nullcontext)
        self.assertEqual(runtime.items, [])
        self.assertEqual(len(runtime.property_calls), 1)
        pending = runtime.property_calls[0][1]
        self.assertRegex(pending, re.compile(r"^pending:200000:[a-f0-9]{32}$"))
        activation_id = pending.rsplit(":", 1)[1]
        result.post_complete()
        self.assertEqual(runtime.builtins, [
            'RunScript("C:\\Kodi Addons\\YAWsP Český\\netflix_home.py",{0})'.format(activation_id),
        ])

    def test_malformed_state_consumes_with_explanatory_non_action_row(self):
        for value in ("bad",):
            with self.subTest(value=value):
                runtime = Runtime(state=value)
                result = build_netflix_root(runtime, lock_factory=nullcontext)
                self.assertIsNone(result.post_complete)
                self.assertEqual(runtime.property_calls, [(LIFECYCLE_PROPERTY, "")])
                self.assertEqual(runtime.builtins, [])
                self.assertEqual(len(runtime.items), 1)
                url, item, is_folder = runtime.items[0]
                self.assertEqual(url, "")
                self.assertEqual(item.label, "Netflix-like mode was closed")
                self.assertFalse(is_folder)

    def test_launch_state_transition_is_locked_but_gui_handoff_is_outside_lock(self):
        events = []
        runtime = Runtime(now_ms=200000)

        class Guard:
            def __enter__(self):
                events.append("enter")

            def __exit__(self, *args):
                events.append("exit")

        original_get = runtime.get_window_property
        original_set = runtime.set_window_property
        original_builtin = runtime.execute_builtin
        runtime.get_window_property = lambda key: (events.append("read"), original_get(key))[1]
        runtime.set_window_property = lambda key, value: (events.append("write"), original_set(key, value))[1]
        runtime.execute_builtin = lambda command: (events.append("builtin"), original_builtin(command))[1]

        result = build_netflix_root(runtime, lock_factory=Guard)
        self.assertEqual(events, ["enter", "read", "write", "exit"])
        result.post_complete()
        self.assertEqual(events[-1], "builtin")

    def test_expired_pending_is_fresh_launch_not_stale_wait(self):
        runtime = Runtime(state="pending:1", now_ms=16001)
        result = build_netflix_root(runtime, lock_factory=nullcontext)
        self.assertRegex(runtime.property_calls[0][1], re.compile(r"^pending:16001:[a-f0-9]{32}$"))
        self.assertIsNotNone(result.post_complete)

    def test_launch_command_accepts_only_local_script_basename(self):
        self.assertEqual(
            'RunScript("C:\\Kodi Addons\\YAWsP Český\\netflix_home.py")',
            launch_command("C:\\Kodi Addons\\YAWsP Český"),
        )
        for name in ("../service.py", "folder/script.py", 'bad"name.py', "", "C:\\evil.py"):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    launch_command("C:\\addon", script_name=name)

    def test_launcher_and_skin_are_selected_by_real_release_inventory(self):
        self.assertTrue(release_verifier._is_runtime_path("netflix_home.py"))
        self.assertTrue(release_verifier._is_runtime_path("yawsp_app/netflix_launcher.py"))
        self.assertTrue(release_verifier._is_runtime_path("resources/skins/default/720p/NetflixHome.xml"))
        self.assertFalse(release_verifier._is_runtime_path("scripts/not-a-runtime-script.py"))


if __name__ == "__main__":
    unittest.main()
