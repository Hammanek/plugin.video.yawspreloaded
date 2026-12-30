import contextlib
import os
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


class CloseCountingLease:
    def __init__(self, events=None, label="lease-close"):
        self.close_count = 0
        self.events = events
        self.label = label

    def close(self):
        self.close_count += 1
        if self.events is not None:
            self.events.append(self.label)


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
        factory.assert_called_once_with(
            self.addon, layout_filename="NetflixFontsetHome.xml",
            playback_starter=netflix_home._start_owned_playback,
        )

    def test_custom_window_factory_does_not_receive_default_playback_starter(self):
        class Scope:
            layout_filename = "NetflixHome.xml"

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        received = []

        def factory(addon, **kwargs):
            received.append(kwargs)
            return type("Window", (), {"destination": None, "doModal": lambda self: None})()

        netflix_home.run(
            addon=self.addon, properties=self.properties, window_factory=factory,
            activation_id="a", lock_factory=self.lock, fontset_scope=Scope(),
        )

        self.assertEqual(received, [{"layout_filename": "NetflixHome.xml"}])
        self.assertNotIn("playback_starter", received[0])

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

    def test_play_destination_uses_direct_player_and_preserves_run_cleanup(self):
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
        mocked_xbmc.Player.return_value.play.assert_called_once_with(destination)
        mocked_xbmc.executebuiltin.assert_not_called()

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

    def run_windows(self, destinations, outcomes, resources=None):
        snapshots = [object() for unused in destinations]
        self.snapshots = snapshots
        self.windows = []
        self.factory_snapshots = []
        self.factory_retained_windows = []

        outer = self

        class Window:
            def __init__(self, index):
                self.index = index
                self.destination = destinations[index]
                if resources is not None:
                    self.destination_resource = resources[index]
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
            self.factory_retained_windows.append("retained_window" in kwargs)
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
        self.assertEqual(self.factory_retained_windows, [False, False])
        self.builtin.Player.return_value.play.assert_called_once_with(self.destination)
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
                self.assertEqual(self.properties.value, "exited")
                self.assertEqual(self.properties.writes.count((LIFECYCLE_PROPERTY, "exited")), 1)
                self.builtin.Player.return_value.play.assert_called_once_with(self.destination)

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
        self.builtin.Player.return_value.play.assert_called_once_with(destination)

    def test_resolved_webshare_item_plays_directly_without_nested_plugin_or_builtin(self):
        from yawsp_app.runtime import PlaybackResult

        item = mock.Mock()
        item.getPath.return_value = "https://cdn.invalid/resolved.mkv|Cookie=wst%3Dsynthetic"
        destination = PlaybackResult(True, item)

        result = self.run_windows([destination], ["exit"])

        self.assertIs(result, destination)
        self.builtin.Player.return_value.play.assert_called_once_with(item.getPath(), item)
        self.builtin.executebuiltin.assert_not_called()

    @staticmethod
    def buffered_destination():
        from yawsp_app.runtime import PlaybackResult

        item = mock.Mock()
        item.getPath.return_value = "C:\\owned\\playback.mp4"
        return PlaybackResult(True, item)

    def test_buffered_lease_closes_once_after_each_terminal_decision(self):
        scenarios = (
            ("restore", "restore"),
            ("player error", "exit"),
            ("natural end", "restore"),
            ("never-started timeout", "exit"),
        )
        for label, outcome in scenarios:
            with self.subTest(decision=label):
                self.setUp()
                destination = self.buffered_destination()
                lease = CloseCountingLease(self.events)
                destinations = [destination, None] if outcome == "restore" else [destination]
                resources = [lease, None] if outcome == "restore" else [lease]

                result = self.run_windows(destinations, [outcome], resources=resources)

                self.assertIs(result, destination)
                self.assertEqual(lease.close_count, 1)
                self.builtin.Player.return_value.play.assert_called_once_with(
                    "C:\\owned\\playback.mp4", destination.list_item,
                )
                if outcome == "restore":
                    self.assertEqual(len(self.windows), 2)
                    self.assertLess(
                        self.events.index("lease-close"), self.events.index("factory-1"),
                    )

    def test_buffered_lease_closes_once_after_playback_starter_exception(self):
        destination = self.buffered_destination()
        lease = CloseCountingLease()
        self.builtin.Player.return_value.play.side_effect = RuntimeError("starter failed")

        with self.assertRaisesRegex(RuntimeError, "starter failed"):
            self.run_windows([destination], [], resources=[lease])

        self.assertEqual(lease.close_count, 1)
        self.builtin.Player.return_value.play.assert_called_once_with(
            "C:\\owned\\playback.mp4", destination.list_item,
        )

    def test_modal_or_close_failure_reacquires_accepted_lease_before_resource_close(self):
        for failure_stage in ("modal", "coordinator close"):
            with self.subTest(failure_stage=failure_stage):
                self.setUp()
                destination = self.buffered_destination()
                lease = CloseCountingLease()
                windows = []

                class Window:
                    def __init__(self):
                        self.destination = None
                        self.destination_resource = None
                        self.close_resource_calls = 0

                    def doModal(self):
                        self.destination = destination
                        self.destination_resource = lease
                        if failure_stage == "coordinator close":
                            raise RuntimeError("coordinator close failed")
                        raise RuntimeError("modal failed")

                    def close_resources(self):
                        self.close_resource_calls += 1
                        if failure_stage == "coordinator close":
                            raise RuntimeError("provider close failed")

                def factory(addon, **kwargs):
                    window = Window()
                    windows.append(window)
                    return window

                waiter = mock.Mock()
                error_message = (
                    "coordinator close failed"
                    if failure_stage == "coordinator close" else "modal failed"
                )
                log_context = (
                    self.assertLogs("netflix_home", level="ERROR")
                    if failure_stage == "coordinator close" else contextlib.nullcontext()
                )
                with self.assertRaisesRegex(RuntimeError, error_message), log_context:
                    netflix_home.run(
                        addon=self.addon, properties=self.properties,
                        window_factory=factory, activation_id="a", lock_factory=self.lock,
                        fontset_scope=self.scope, playback_waiter=waiter,
                    )

                self.assertEqual(lease.close_count, 1)
                self.assertEqual(windows[0].close_resource_calls, 1)
                waiter.assert_not_called()
                self.builtin.Player.return_value.play.assert_not_called()

    def test_unexpected_resource_is_released_without_owned_play_destination(self):
        for destination in (None, "plugin://plugin.video.yawspreloaded/?action=download&ident=file-1"):
            with self.subTest(destination=destination):
                self.setUp()
                lease = CloseCountingLease()

                result = self.run_windows(
                    [destination], [], resources=[lease],
                )

                self.assertEqual(result, destination)
                self.assertEqual(lease.close_count, 1)
                self.builtin.Player.return_value.play.assert_not_called()

    def test_legacy_no_resource_window_skips_cleanup_helper(self):
        with mock.patch("netflix_home._close_playback_resource", create=True) as cleanup:
            result = self.run_windows([None], [])

        self.assertIsNone(result)
        cleanup.assert_not_called()

    def test_file_playback_stop_and_end_restore_origin_row_from_actual_capture(self):
        from dataclasses import replace
        from tests.test_netflix_window import (
            Addon as NativeAddon, BASE, ListItem, Providers, WindowXML,
            create_native_window, media_card,
        )
        from yawsp_app.netflix_data import Rail
        from yawsp_app.nocturne_grid import scroll_to_target

        for terminal in ("stop", "ended"):
            with self.subTest(terminal=terminal):
                self.setUp()
                gui = mock.Mock(WindowXML=WindowXML, ListItem=ListItem)
                source = create_native_window(
                    NativeAddon(), providers=Providers(), gui=gui,
                )
                source.initialized = True
                source.screen = "files"
                source.search_query = "Long file result"
                cards = tuple(
                    media_card(
                        index, "File {0}".format(index), "file",
                        BASE + "?action=play&ident=file-{0}".format(index),
                    ) for index in range(40)
                )
                source._reset_rails([Rail("files", "Files", cards, status="content")])
                source._grid_offset = scroll_to_target(
                    source._grid_document, 0, 24, 0,
                    source._grid_renderer.viewport_top,
                    source._grid_renderer.viewport_bottom,
                    source._grid_renderer.bottom_margin,
                )
                source._render_rail_controls()
                source.setFocusId(source._grid_control_for_target(0, 24))
                selected = source.controller.hero
                original_offset = source._grid_offset
                source._open_detail(selected)
                self.assertEqual(source.getFocusId(), 1005)
                source.destination = selected.action
                lease = CloseCountingLease()
                source.destination_resource = lease
                original_capture = source.capture_presentation_snapshot

                def capture_with_remote_deletion():
                    snapshot = original_capture()
                    if terminal != "ended":
                        return snapshot
                    history = list(snapshot.presentation_history)
                    origin = history[-1]
                    history[-1] = replace(
                        origin,
                        rails=(Rail(
                            "files", "Files",
                            tuple(card for card in cards if card.media_id != 24),
                            status="content",
                        ),),
                    )
                    return replace(snapshot, presentation_history=tuple(history))

                source.capture_presentation_snapshot = capture_with_remote_deletion
                windows = []

                def factory(addon, **kwargs):
                    if not windows:
                        windows.append(source)
                        return source
                    restored = create_native_window(
                        NativeAddon(), providers=Providers(),
                        gui=mock.Mock(WindowXML=WindowXML, ListItem=ListItem),
                        presentation_snapshot=kwargs["presentation_snapshot"],
                    )
                    windows.append(restored)
                    return restored

                observed = []

                def waiter(destination, start_playback):
                    observed.append(terminal)
                    start_playback(destination)
                    return "restore"

                with mock.patch.dict("sys.modules", {"xbmc": self.builtin}):
                    result = netflix_home.run(
                        addon=self.addon, properties=self.properties,
                        window_factory=factory, activation_id="a", lock_factory=self.lock,
                        fontset_scope=self.scope, playback_waiter=waiter,
                    )

                self.assertEqual(result, selected.action)
                self.assertEqual(observed, [terminal])
                self.assertEqual(len(windows), 2)
                restored = windows[1]
                self.assertEqual(restored.screen, "files")
                self.assertIsNone(restored.detail_card)
                self.assertIn(restored.getFocusId(), range(5800, 5812))
                self.assertEqual(restored.getControl(restored.getFocusId()).getHeight(), 56)
                self.assertEqual(restored._grid_offset, original_offset)
                if terminal == "ended":
                    self.assertNotEqual(restored.controller.hero.media_id, 24)
                else:
                    self.assertEqual(restored.controller.hero.media_id, 24)
                self.assertIsNone(restored.destination)
                self.assertEqual(lease.close_count, 1)
                self.builtin.Player.return_value.play.assert_called_once_with(selected.action)

    def test_default_factory_rebinds_native_restore_owner_and_fresh_context(self):
        from tests.test_netflix_window import (
            Addon as NativeAddon, ListItem, Providers, WindowXML, media_card,
        )
        from yawsp_app.netflix_data import Rail

        destination = self.destination
        environments = []
        resource_closes = []

        class NativeOwnerRegistry(WindowXML):
            bindings = {}
            instances = []
            init_owners = []
            coordinators = []
            modal_count = 0

            def __new__(cls, xml_filename, script_path, default_skin, default_res):
                return super().__new__(cls)

            def __init__(self, xml_filename, script_path, default_skin, default_res):
                super().__init__(xml_filename, script_path, default_skin, default_res)
                type(self).bindings[type(self)] = self
                type(self).instances.append(self)

            def doModal(self):
                type(self).modal_count += 1
                owner = next(iter(type(self).bindings.values()))
                type(self).coordinators.append(owner._operation_coordinator)
                owner.onFocus(59999)
                owner.onInit()
                type(self).init_owners.append(owner)
                if type(self).modal_count == 1:
                    owner._reset_rails([Rail(
                        "files", "Files", (media_card(24, "Played file", "file", destination),),
                        status="content",
                    )])
                    owner.screen = "files"
                    owner.destination = destination
                    owner._close_once()

        def build_environment(addon):
            providers = Providers()
            environments.append(providers)
            return providers, lambda providers=providers: resource_closes.append(providers)

        def waiter(target, start_playback):
            start_playback(target)
            return "restore"

        gui = mock.Mock(WindowXML=NativeOwnerRegistry, ListItem=ListItem)
        with mock.patch(
            "yawsp_app.netflix_bootstrap.build_netflix_environment",
            side_effect=build_environment,
        ), mock.patch.dict("sys.modules", {"xbmc": self.builtin, "xbmcgui": gui}):
            try:
                result = netflix_home.run(
                    addon=NativeAddon(), properties=self.properties, window_factory=None,
                    activation_id="a", lock_factory=self.lock,
                    fontset_scope=self.scope, playback_waiter=waiter,
                )
            except TypeError as error:
                self.fail("native WindowXML construction rejected the owner candidate: {0}".format(error))

        self.assertEqual(result, destination)
        self.assertEqual(len(NativeOwnerRegistry.instances), 1)
        original = restored = NativeOwnerRegistry.instances[0]
        self.assertEqual(NativeOwnerRegistry.init_owners, [original, original])
        self.assertIsNot(NativeOwnerRegistry.coordinators[0], NativeOwnerRegistry.coordinators[1])
        self.assertTrue(restored.initialized)
        self.assertEqual(restored.screen, "files")
        self.assertEqual(restored.controller.hero.media_id, 24)
        self.assertIs(restored.providers, environments[1])
        self.assertEqual(resource_closes, environments)

    def test_font_scope_is_reentered_per_window_not_playback_and_latest_snapshot_wins(self):
        result = self.run_windows(
            [self.destination, self.destination, None], ["restore", "restore"],
        )
        self.assertEqual(result, self.destination)
        self.assertEqual([window.snapshot_calls for window in self.windows], [1, 1, 0])
        self.assertEqual(self.windows[2].destination, None)
        self.assertIs(self.factory_snapshots[1], self.snapshots[0])
        self.assertIs(self.factory_snapshots[2], self.snapshots[1])
        self.assertEqual(self.builtin.Player.return_value.play.call_count, 2)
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


class BootstrapFreePlaybackTests(unittest.TestCase):
    def test_cache_is_scoped_to_profile_and_parent_session_is_not_a_producer(self):
        from yawsp_app.netflix_bootstrap import build_netflix_environment

        addon = Addon()
        parent_session = mock.Mock()
        xbmc = mock.Mock()
        xbmc.translatePath.side_effect = lambda value: value
        xbmcgui = mock.Mock()
        xbmcplugin = mock.Mock()
        xbmcvfs = mock.Mock()
        providers = object()

        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.dict("sys.modules", {
                "xbmc": xbmc, "xbmcgui": xbmcgui, "xbmcplugin": xbmcplugin,
                "xbmcvfs": xbmcvfs,
            }))
            session_factory = stack.enter_context(mock.patch(
                "requests.Session", return_value=parent_session,
            ))
            for name in (
                "GenreFileCache", "AtomicJsonCache", "GenreRepository",
                "ServiceStateStore", "TMDBServiceClient", "TMDBClient",
                "TrailerRepository", "ShowRepository", "IdentityTransactionAdapter",
                "WatchlistSnapshotStore", "WebshareClient", "WebshareOperations",
                "SearchHistoryStore",
            ):
                stack.enter_context(mock.patch(
                    "yawsp_app.netflix_bootstrap." + name,
                ))
            cache = stack.enter_context(mock.patch(
                "yawsp_app.netflix_bootstrap.FreePlaybackCache",
            ))
            provider_factory = stack.enter_context(mock.patch(
                "yawsp_app.netflix_bootstrap.NetflixProviders", return_value=providers,
            ))

            environment, close = build_netflix_environment(addon)

        self.assertIs(environment, providers)
        session_factory.assert_called_once_with()
        expected_root = os.path.join(os.path.normpath(addon.profile), "free_playback")
        cache.assert_called_once_with(expected_root)
        cache.return_value.cleanup_stale.assert_called_once_with()
        self.assertIs(
            provider_factory.call_args.kwargs["free_buffer_cache"], cache.return_value,
        )
        runtime = provider_factory.call_args.args[0]
        self.assertIs(runtime.session, parent_session)
        close()
        parent_session.close.assert_called_once_with()


class LauncherCompatibilityTests(unittest.TestCase):
    def test_launcher_passes_activation_id_to_script(self):
        self.assertEqual(
            launch_command("C:\\Kodi Addons", activation_id="a"),
            'RunScript("C:\\Kodi Addons\\netflix_home.py",a)',
        )
        with self.assertRaises(ValueError):
            launch_command("C:\\Kodi Addons", activation_id="bad,id")
