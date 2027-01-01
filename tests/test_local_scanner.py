import unittest

from yawsp_app.local_scanner import (
    LocalScanAborted,
    LocalSource,
    LocalSourceError,
    configure_local_source,
    scan_vfs,
)


ROOT = "smb://MINIPC/Elements/Filmy"


class FakeVFS:
    def __init__(self, tree, failures=()):
        self.tree = tree
        self.failures = set(failures)
        self.listdir_calls = []

    def listdir(self, path):
        self.listdir_calls.append(path)
        if path in self.failures:
            raise OSError("fake SMB failure")
        if path in self.tree:
            return self.tree[path]
        return (), ()

    def exists(self, path):
        return path in self.tree and path not in self.failures

    def stat(self, path):
        if not self.exists(path):
            raise OSError("fake VFS stat failure")
        return object()


class LocalSourceTests(unittest.TestCase):
    def test_unc_normalization_and_secret_safe_identity(self):
        source = configure_local_source(r"\\MINIPC\Elements\Filmy", "test-user", "test-password")
        self.assertEqual(ROOT, source.root)
        self.assertNotIn("test-user", repr(source))
        self.assertNotIn("test-password", repr(source))
        self.assertIsNone(configure_local_source("  ", "", ""))
        for invalid in (r"C:\Filmy", "/mnt/filmy", "https://MINIPC/Filmy"):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    configure_local_source(invalid, "", "")

    def test_invalid_path_has_safe_specific_reason(self):
        cases = {
            r"C:\Filmy": "scheme",
            "smb:///Filmy": "server",
            "smb://MINIPC": "share",
            "smb://private-user@/Filmy": "server",
            "smb://private-user@:445/Filmy": "server",
            "smb://private-user:private-password@MINIPC\uff0f/Filmy": "server",
            "smb://MINIPC/Filmy?private=1": "query",
            "smb://MINIPC/Filmy#private": "fragment",
        }
        for invalid, reason in cases.items():
            with self.subTest(reason=reason):
                with self.assertRaises(ValueError) as caught:
                    configure_local_source(invalid, "", "")
                self.assertEqual(reason, str(caught.exception))
                self.assertNotIn("private", str(caught.exception))

    def test_embedded_credentials_are_sanitized_and_explicit_settings_win(self):
        source = configure_local_source(
            "smb://private%20user:p%40ss%2Fword@MINIPC/Elements/Filmy", "", "",
        )
        self.assertEqual(ROOT, source.root)
        self.assertEqual("private user", source.username)
        self.assertEqual("p@ss/word", source.password)
        self.assertEqual("smb://private%20user:p%40ss%2Fword@MINIPC/Elements/Filmy", source.authenticated_root)
        self.assertNotIn("private%20user", repr(source))
        self.assertNotIn("p%40ss%2Fword", repr(source))
        overridden = configure_local_source(source.authenticated_root, "setting-user", "setting-pass")
        self.assertEqual(ROOT, overridden.root)
        self.assertEqual("setting-user", overridden.username)
        self.assertEqual("setting-pass", overridden.password)
        self.assertNotIn("private", repr(overridden))
        for explicit_username, explicit_password in (("setting-user", ""), ("", "setting-pass")):
            with self.subTest(explicit_username=bool(explicit_username), explicit_password=bool(explicit_password)):
                one_sided = configure_local_source(
                    source.authenticated_root, explicit_username, explicit_password,
                )
                self.assertEqual(explicit_username, one_sided.username)
                self.assertEqual(explicit_password, one_sided.password)
                self.assertNotIn("private", repr(one_sided))

    def test_userinfo_and_file_id_round_trip(self):
        source = configure_local_source(ROOT, "u@ser ž", "p:a/ss word")
        self.assertEqual(
            "smb://u%40ser%20%C5%BE:p%3Aa%2Fss%20word@MINIPC/Elements/Filmy",
            source.authenticated_root,
        )
        relative = "Složka s ě/Film #1.mkv"
        file_id = source.file_id(relative)
        self.assertEqual(relative, source.relative_path(file_id))
        self.assertNotIn("u@ser ž", file_id)
        self.assertNotIn("p:a/ss word", file_id)
        self.assertNotIn(ROOT, source.source_id)

    def test_file_id_rejects_paths_outside_root(self):
        source = LocalSource(ROOT)
        other = LocalSource("smb://OTHER/Share")
        for invalid in ("", "/absolute.mkv", "../secret.mkv", "Dir/../../secret.mkv", "bad\0name.mkv"):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    source.file_id(invalid)
        with self.assertRaises(ValueError):
            source.relative_path(other.file_id("movie.mkv"))


class LocalScannerTests(unittest.TestCase):
    def setUp(self):
        self.source = LocalSource(ROOT)

    def test_recursive_scan_filters_videos_and_sorts(self):
        vfs = FakeVFS({
            ROOT: (["Shows", "Feature"], ["Z Movie.MKV", "poster.jpg"]),
            ROOT + "/Shows": (["Dark"], []),
            ROOT + "/Shows/Dark": ([], ["Dark.S01E02.mkv", "episode.nfo"]),
            ROOT + "/Feature": ([], ["A Movie.mp4"]),
        })
        result = scan_vfs(vfs, self.source, 2026)
        self.assertEqual(
            ["Feature/A Movie.mp4", "Shows/Dark/Dark.S01E02.mkv", "Z Movie.MKV"],
            [entry.relative_path for entry in result.files],
        )
        self.assertEqual(["", "Feature", "Shows", "Shows/Dark"], list(result.complete_directories))
        self.assertFalse(result.incomplete)
        self.assertEqual("episode", result.files[1].parsed.media)

    def test_ambiguous_empty_root_is_error(self):
        vfs = FakeVFS({}, failures=(ROOT,))
        with self.assertRaises(LocalSourceError):
            scan_vfs(vfs, self.source, 2026)

    def test_confirmed_empty_directory_is_empty(self):
        vfs = FakeVFS({ROOT: ((), ())})
        result = scan_vfs(vfs, self.source, 2026)
        self.assertEqual((), result.files)
        self.assertEqual(("",), result.complete_directories)
        self.assertFalse(result.incomplete)

    def test_nested_failure_returns_partial_scan(self):
        vfs = FakeVFS({
            ROOT: (["Unreadable", "Readable"], ["Root Movie.mkv"]),
            ROOT + "/Readable": ([], ["Show.S01E01.mp4"]),
        }, failures=(ROOT + "/Unreadable",))
        result = scan_vfs(vfs, self.source, 2026)
        self.assertTrue(result.incomplete)
        self.assertEqual(["Readable/Show.S01E01.mp4", "Root Movie.mkv"], [entry.relative_path for entry in result.files])
        self.assertEqual(["", "Readable"], list(result.complete_directories))

    def test_abort_and_visited_directory_cycle(self):
        with self.assertRaises(LocalScanAborted):
            scan_vfs(FakeVFS({ROOT: ((), ())}), self.source, 2026, abort=lambda: True)
        vfs = FakeVFS({ROOT: (["Sub", "Sub/"], []), ROOT + "/Sub": ((), ())})
        result = scan_vfs(vfs, self.source, 2026)
        self.assertEqual(1, vfs.listdir_calls.count(ROOT + "/Sub"))
        self.assertEqual(("", "Sub"), result.complete_directories)


if __name__ == "__main__":
    unittest.main()
