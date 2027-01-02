import os
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

from tests.support.kodi_stubs import AddonRecorder, KodiRecorder
from tests.support.vfs_stubs import LocalFilesystemVFS, RecordingVFS
from yawsp_app.runtime import (
    ActionResult,
    ActionRunner,
    CompletionKind,
    DirectoryResult,
    PlaybackResult,
    KodiRuntime,
    KodiVfsFileOps,
    completion_for,
)


_NATIVE_VFS_COMPETITOR_CHILD = r'''
import sys
from tests.support.vfs_stubs import LocalFilesystemVFS
from yawsp_app.runtime import KodiVfsFileOps
root, profile, source, destination, ready, release, result = sys.argv[1:]
vfs = LocalFilesystemVFS(
    root, gate_destination=destination, ready_path=ready, release_path=release
)
vfs.write(source, b"child")
operations = KodiVfsFileOps(vfs)
operations.profile = profile
try:
    operations.replace(source, destination)
except FileExistsError:
    outcome = "FileExistsError"
else:
    outcome = "false-success"
with open(result, "w") as output:
    output.write(outcome)
'''


class ListItem:
    def __init__(self, label="", path=""):
        self.label = label
        self.path = path
        self.properties = {}

    def setProperty(self, key, value):
        self.properties[key] = value


class RecordingLogger:
    def __init__(self):
        self.calls = []

    def exception(self, *args, **kwargs):
        self.calls.append((args, kwargs))

    def error(self, *args, **kwargs):
        self.calls.append((args, kwargs))


class OrderingRecorder(KodiRecorder):
    def __init__(self, events):
        super().__init__()
        self.events = events

    def endOfDirectory(self, *args, **kwargs):
        self.events.append("end")
        return super().endOfDirectory(*args, **kwargs)

    def setResolvedUrl(self, *args, **kwargs):
        self.events.append("resolve")
        return super().setResolvedUrl(*args, **kwargs)

    def executeBuiltin(self, command):
        self.events.append(command)
        return super().executeBuiltin(command)


class CompletionSelectionTests(unittest.TestCase):
    def test_every_matrix_action_has_its_required_completion_kind(self):
        cases = (
            ({}, CompletionKind.DIRECTORY),
            ({"action": "unknown"}, CompletionKind.DIRECTORY),
            ({"action": "search"}, CompletionKind.DIRECTORY),
            ({"action": "queue"}, CompletionKind.DIRECTORY),
            ({"action": "history"}, CompletionKind.DIRECTORY),
            ({"action": "db"}, CompletionKind.DIRECTORY),
            ({"action": "searchdb"}, CompletionKind.DIRECTORY),
            ({"action": "tmdb_watchlist"}, CompletionKind.DIRECTORY),
            (
                {"action": "tmdb_watchlist", "media": "tv", "season": "2"},
                CompletionKind.DIRECTORY,
            ),
            (
                {"action": "tmdb_watchlist", "watched": "1"},
                CompletionKind.ACTION,
            ),
            ({"action": "play"}, CompletionKind.PLAYBACK),
            ({"action": "settings"}, CompletionKind.ACTION),
            ({"action": "download"}, CompletionKind.ACTION),
            ({"action": "info"}, CompletionKind.ACTION),
            ({"action": "tmdb_auth"}, CompletionKind.ACTION),
            ({"action": "tmdb_trailer"}, CompletionKind.ACTION),
        )

        for params, expected in cases:
            with self.subTest(params=params):
                self.assertIs(completion_for(params.get("action"), params), expected)

    def test_empty_watched_parameter_remains_a_directory(self):
        self.assertIs(
            completion_for("tmdb_watchlist", {"action": "tmdb_watchlist", "watched": ""}),
            CompletionKind.DIRECTORY,
        )


class ActionRunnerTests(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.plugin = OrderingRecorder(self.events)
        self.errors = []
        self.logger = RecordingLogger()
        self.runner = ActionRunner(
            self.plugin,
            handle=7,
            listitem_factory=ListItem,
            logger=self.logger,
            error_handler=self.errors.append,
        )

    def test_directory_handler_cannot_inner_complete_and_adapter_ends_once(self):
        def handler():
            self.events.append("handler")
            return DirectoryResult(update_listing=True, cache_to_disc=False)

        result = self.runner.run_directory(handler)

        self.assertEqual(result, DirectoryResult(True, True, False))
        self.assertEqual(self.events, ["handler", "end"])
        self.assertEqual(len(self.plugin.end_of_directory_calls), 1)
        self.assertEqual(
            self.plugin.end_of_directory_calls[0],
            {
                "handle": 7,
                "succeeded": True,
                "updateListing": True,
                "cacheToDisc": False,
            },
        )
        self.assertEqual(self.plugin.resolved_url_calls, [])

    def test_directory_post_completion_hook_runs_after_the_only_end(self):
        def handler():
            self.events.append("handler")
            return DirectoryResult(post_complete=lambda: self.events.append("after"))

        result = self.runner.run_directory(handler)

        self.assertTrue(result.succeeded)
        self.assertEqual(self.events, ["handler", "end", "after"])
        self.assertEqual(len(self.plugin.end_of_directory_calls), 1)

    def test_directory_failure_and_exception_both_end_unsuccessfully_once(self):
        results = (
            self.runner.run_directory(lambda: DirectoryResult(succeeded=False)),
            self.runner.run_directory(lambda: (_ for _ in ()).throw(ValueError("bad"))),
        )

        self.assertEqual([result.succeeded for result in results], [False, False])
        self.assertEqual(len(self.plugin.end_of_directory_calls), 2)
        self.assertEqual(
            [call["succeeded"] for call in self.plugin.end_of_directory_calls],
            [False, False],
        )
        self.assertEqual(len(self.errors), 1)
        self.assertIsInstance(self.errors[0], ValueError)

    def test_directory_rejects_none_instead_of_returning_it(self):
        result = self.runner.run_directory(lambda: None)

        self.assertIsInstance(result, DirectoryResult)
        self.assertFalse(result.succeeded)
        self.assertEqual(len(self.errors), 1)
        self.assertIsInstance(self.errors[0], TypeError)
        self.assertEqual(len(self.plugin.end_of_directory_calls), 1)

    def test_playback_success_and_invalid_link_each_resolve_exactly_once(self):
        playable = ListItem("Movie", "https://cdn.invalid/movie")

        success = self.runner.run_play(lambda: PlaybackResult(True, playable))
        invalid = self.runner.run_play(
            lambda: PlaybackResult(False, ListItem("Movie"))
        )

        self.assertIs(success.list_item, playable)
        self.assertFalse(invalid.succeeded)
        self.assertEqual(len(self.plugin.resolved_url_calls), 2)
        self.assertEqual(
            [call["succeeded"] for call in self.plugin.resolved_url_calls], [True, False]
        )
        self.assertIs(self.plugin.resolved_url_calls[0]["listitem"], playable)
        self.assertEqual(self.plugin.end_of_directory_calls, [])

    def test_playback_exception_resolves_false_once_and_is_reported(self):
        result = self.runner.run_play(
            lambda: (_ for _ in ()).throw(RuntimeError("metadata failed"))
        )

        self.assertIsInstance(result, PlaybackResult)
        self.assertFalse(result.succeeded)
        self.assertIsNotNone(result.list_item)
        self.assertEqual(len(self.plugin.resolved_url_calls), 1)
        self.assertFalse(self.plugin.resolved_url_calls[0]["succeeded"])
        self.assertEqual(len(self.errors), 1)

    def test_action_refresh_happens_only_after_false_resolution(self):
        def handler():
            self.events.append("handler")
            return ActionResult(handled=True, refresh=True)

        result = self.runner.run_action(handler)

        self.assertTrue(result.handled)
        self.assertEqual(self.events, ["handler", "resolve", "Container.Refresh"])
        self.assertEqual(len(self.plugin.resolved_url_calls), 1)
        self.assertFalse(self.plugin.resolved_url_calls[0]["succeeded"])

    def test_unhandled_action_and_exception_never_refresh(self):
        self.runner.run_action(ActionResult)
        self.runner.run_action(lambda: ActionResult(handled=False, refresh=True))
        self.runner.run_action(lambda: (_ for _ in ()).throw(ValueError("bad API")))

        self.assertEqual(self.plugin.builtin_commands, [])
        self.assertEqual(len(self.plugin.resolved_url_calls), 3)
        self.assertTrue(
            all(not call["succeeded"] for call in self.plugin.resolved_url_calls)
        )

    def test_external_media_is_ordered_after_action_resolution(self):
        command = "PlayMedia(plugin://plugin.video.youtube/play/?video_id=abc123)"

        self.runner.run_action(
            lambda: ActionResult(handled=True, play_media=command)
        )

        self.assertEqual(self.events, ["resolve", command])

    def test_failed_lookup_never_invokes_external_media(self):
        self.runner.run_action(
            lambda: ActionResult(
                handled=False,
                play_media="PlayMedia(plugin://plugin.video.youtube/play/?video_id=bad)",
            )
        )

        self.assertEqual(self.plugin.builtin_commands, [])
        self.assertEqual(len(self.plugin.resolved_url_calls), 1)


class RuntimeLocalizationTests(unittest.TestCase):
    def make_runtime(self, addon, **kwargs):
        profile = kwargs.pop("profile", "")
        return KodiRuntime(
            plugin=KodiRecorder(),
            addon=addon,
            session=object(),
            profile=profile,
            base_url="plugin://test/",
            handle=1,
            listitem_factory=ListItem,
            keyboard_factory=lambda *args: None,
            textviewer=lambda *args: None,
            **kwargs
        )

    def test_runtime_retains_addon_localization_without_obsolete_core_localizer(self):
        addon = AddonRecorder(strings={1040: "Legacy compatible loading"})
        runtime = self.make_runtime(addon)

        self.assertEqual(runtime.localized(1040), "Legacy compatible loading")
        self.assertEqual(addon.calls, [("getLocalizedString", 1040)])
        self.assertFalse(hasattr(runtime, "system_localized"))
        with self.assertRaises(TypeError):
            self.make_runtime(addon, system_localizer=lambda string_id: "Core string")

    def test_vfs_file_ops_receive_the_profile_for_promotion_locks(self):
        with tempfile.TemporaryDirectory() as profile:
            runtime = self.make_runtime(AddonRecorder(), profile=profile)
            with mock.patch.dict(sys.modules, {"xbmcvfs": RecordingVFS()}):
                operations = runtime.file_ops_for("smb://host/share/movie.mkv")

            self.assertEqual(operations.profile, profile)


class RuntimeFileOperationTests(unittest.TestCase):
    def test_vfs_replace_refuses_existing_destination(self):
        class VFS:
            def __init__(self):
                self.renames = []

            def exists(self, path):
                return True

            def rename(self, source, destination):
                self.renames.append((source, destination))
                return True

        vfs = VFS()
        operations = KodiVfsFileOps(vfs)
        with self.assertRaises(FileExistsError):
            operations.replace("part", "smb://synthetic-user:synthetic-pass@host/movie")
        self.assertEqual(vfs.renames, [])

    def test_unavailable_promotion_lock_never_renames_the_destination(self):
        vfs = RecordingVFS()
        source = "smb://host/share/movie.part"
        destination = "smb://host/share/movie.mkv"
        vfs.files[source] = b"partial"
        operations = KodiVfsFileOps(vfs)
        with tempfile.TemporaryDirectory() as profile:
            operations.profile = profile
            with mock.patch(
                "yawsp_app.tmdb_service_store._new_lock",
                side_effect=OSError("synthetic lock failure"),
            ):
                with self.assertRaisesRegex(OSError, "synthetic lock failure"):
                    operations.replace(source, destination)

        self.assertEqual(vfs.renames, [])
        self.assertNotIn(destination, vfs.files)


@unittest.skipUnless(
    os.name == "nt",
    "live child-process VFS locking is verified on native Windows; POSIX is not claimed",
)
class NativeWindowsVfsPromotionTests(unittest.TestCase):
    def test_competitor_between_initial_check_and_promotion_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            profile = os.path.join(directory, "profile")
            os.makedirs(profile)
            root = os.path.join(directory, "vfs")
            source = "smb://HOST/share/child.part"
            parent_source = "smb://HOST/share/parent.part"
            destination = "smb://HOST/share/Movie.mkv"
            ready = os.path.join(directory, "ready")
            release = os.path.join(directory, "release")
            result = os.path.join(directory, "result")
            vfs = LocalFilesystemVFS(root)
            vfs.write(parent_source, b"parent")
            operations = KodiVfsFileOps(vfs)
            operations.profile = profile
            child = subprocess.Popen(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    _NATIVE_VFS_COMPETITOR_CHILD,
                    root,
                    profile,
                    source,
                    destination,
                    ready,
                    release,
                    result,
                ],
                cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )
            try:
                deadline = time.monotonic() + 15
                while (
                    not os.path.exists(ready)
                    and child.poll() is None
                    and time.monotonic() < deadline
                ):
                    time.sleep(0.01)
                child_error = (
                    child.stderr.read().decode("utf-8", "replace")
                    if child.poll() is not None
                    else ""
                )
                self.assertTrue(os.path.exists(ready), child_error)

                operations.replace(parent_source, destination)
                with open(release, "w") as output:
                    output.write("go")
                self.assertEqual(child.wait(timeout=15), 0)
                with open(result, encoding="utf-8") as outcome:
                    self.assertEqual(outcome.read(), "FileExistsError")
                self.assertEqual(vfs.read(destination), b"parent")
                self.assertEqual(vfs.read(source), b"child")
            finally:
                if not os.path.exists(release):
                    with open(release, "w") as output:
                        output.write("go")
                if child.poll() is None:
                    child.kill()
                child.wait(timeout=5)
                child.stderr.close()


if __name__ == "__main__":
    unittest.main()
