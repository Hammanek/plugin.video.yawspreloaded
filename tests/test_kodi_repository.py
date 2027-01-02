import contextlib
import hashlib
import io
from pathlib import Path
import stat
import tempfile
import unittest
import warnings
import xml.etree.ElementTree as ET
import zipfile

from scripts.kodi_repository import (
    RepositoryError,
    create_repository_archive,
    main,
    read_archive,
    stage_archive,
    write_catalog,
)


ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ID = "plugin.video.yawspreloaded"
REPOSITORY_ID = "repository.yawspreloaded"
SITE_URL = "https://hammanek.github.io/plugin.video.yawspreloaded/"


def manifest_bytes(
    addon_id=PLUGIN_ID,
    version="2.5.7",
    summary="Český popis ✓",
    assets=("resources/icon.png",),
    bom=False,
):
    asset_xml = ""
    if assets is not None:
        asset_xml = "<assets>{0}</assets>".format(
            "".join("<icon>{0}</icon>".format(asset) for asset in assets)
        )
    source = """<?xml version="1.0" encoding="UTF-8"?>
<addon id="{0}" version="{1}" name="Fixture">
  <extension point="xbmc.addon.metadata">
    <summary>{2}</summary>
    {3}
  </extension>
</addon>
""".format(addon_id, version, summary, asset_xml).encode("utf-8")
    return (b"\xef\xbb\xbf" + source) if bom else source


def zip_info(name, mode=0o100644):
    info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = mode << 16
    return info


class KodiRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.site = self.root / "site"
        self.icon = ROOT / "resources" / "icon.png"

    def make_archive(
        self,
        relative="fixture.zip",
        addon_id=PLUGIN_ID,
        version="2.5.7",
        manifest=None,
        extra_entries=(),
        include_icon=True,
    ):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if manifest is None:
            manifest = manifest_bytes(
                addon_id=addon_id,
                version=version,
                assets=("resources/icon.png",) if include_icon else (),
                bom=True,
            )
        with zipfile.ZipFile(str(path), "w") as archive:
            for directory in (addon_id + "/", addon_id + "/resources/"):
                archive.writestr(zip_info(directory, 0o40755), b"")
            archive.writestr(zip_info(addon_id + "/addon.xml"), manifest)
            archive.writestr(zip_info(addon_id + "/main.py"), b"# synthetic addon\n")
            if include_icon:
                archive.writestr(
                    zip_info(addon_id + "/resources/icon.png"), self.icon.read_bytes()
                )
            for name, data, mode in extra_entries:
                archive.writestr(zip_info(name, mode), data)
        return path

    def snapshot(self):
        if not self.site.exists():
            return None
        return {
            str(path.relative_to(self.site)): path.read_bytes()
            for path in self.site.rglob("*")
            if path.is_file()
        }

    def assert_rejected_without_changes(self, archive, expected_id=PLUGIN_ID, version="2.5.7"):
        self.site.mkdir(parents=True, exist_ok=True)
        (self.site / "keep.bin").write_bytes(b"preexisting sentinel")
        before = self.snapshot()
        with self.assertRaises(RepositoryError):
            stage_archive(self.site, archive, expected_id, version)
        self.assertEqual(before, self.snapshot())

    def test_stage_catalog_preserves_bom_unicode_history_md5_and_idempotence(self):
        older = self.make_archive(
            "older.zip", version="2.5.6", manifest=manifest_bytes(version="2.5.6")
        )
        current = self.make_archive(
            "current.zip",
            version="2.5.7",
            manifest=manifest_bytes(version="2.5.7", summary="Aktuální žluťoučký popis ✓", bom=True),
        )
        self.assertEqual((PLUGIN_ID, "2.5.6"), stage_archive(self.site, older, PLUGIN_ID, "2.5.6"))
        self.assertEqual((PLUGIN_ID, "2.5.7"), stage_archive(self.site, current, PLUGIN_ID, "2.5.7"))

        xml_bytes, md5_hex = write_catalog(self.site)
        catalog = ET.fromstring(xml_bytes)
        self.assertEqual("addons", catalog.tag)
        self.assertEqual(["2.5.6", "2.5.7"], [node.get("version") for node in catalog.findall("addon")])
        self.assertEqual(
            "Aktuální žluťoučký popis ✓",
            catalog.findall("addon")[1].findtext("extension/summary"),
        )
        self.assertEqual(hashlib.md5(xml_bytes).hexdigest(), md5_hex)
        self.assertEqual(xml_bytes, (self.site / "addons.xml").read_bytes())
        self.assertEqual(md5_hex.encode("ascii"), (self.site / "addons.xml.md5").read_bytes())
        self.assertEqual(1, (self.site / "addons.xml.md5").read_bytes().count(md5_hex.encode("ascii")))
        self.assertEqual(current.read_bytes(), (self.site / PLUGIN_ID / (PLUGIN_ID + "-2.5.7.zip")).read_bytes())
        self.assertEqual(self.icon.read_bytes(), (self.site / PLUGIN_ID / "resources/icon.png").read_bytes())
        self.assertTrue((self.site / PLUGIN_ID / (PLUGIN_ID + "-2.5.6.zip")).is_file())

        before = self.snapshot()
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            self.assertEqual(0, main(["stage", "--site", str(self.site), "--asset", str(current), "--tag", "v2.5.7"]))
            self.assertEqual(0, main(["catalog", "--site", str(self.site)]))
        self.assertEqual("", output.getvalue())
        self.assertEqual(before, self.snapshot())

    def test_init_builds_exact_repository_index_and_preserves_older_archive(self):
        older = self.make_archive("older.zip", version="2.5.6", manifest=manifest_bytes(version="2.5.6"))
        stage_archive(self.site, older, PLUGIN_ID, "2.5.6")
        older_destination = self.site / PLUGIN_ID / (PLUGIN_ID + "-2.5.6.zip")
        arguments = [
            "init", "--site", str(self.site),
            "--template", str(ROOT / "distribution/repository.addon.xml"),
            "--icon", str(self.icon), "--index", str(ROOT / "distribution/index.html"),
            "--site-url", SITE_URL,
        ]
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            self.assertEqual(0, main(arguments))
        self.assertEqual("", output.getvalue())
        self.assertEqual(older.read_bytes(), older_destination.read_bytes())
        self.assertEqual(self.icon.read_bytes(), (self.site / REPOSITORY_ID / "resources/icon.png").read_bytes())
        self.assertEqual((ROOT / "distribution/index.html").read_bytes(), (self.site / "index.html").read_bytes())

        repository_zip = self.site / REPOSITORY_ID / (REPOSITORY_ID + "-1.0.0.zip")
        with zipfile.ZipFile(str(repository_zip)) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(
                [REPOSITORY_ID + "/addon.xml", REPOSITORY_ID + "/resources/icon.png"],
                archive.namelist(),
            )
            for info in archive.infolist():
                self.assertEqual(0o100644, info.external_attr >> 16)
            repository_manifest = ET.fromstring(archive.read(REPOSITORY_ID + "/addon.xml"))
        self.assertEqual(REPOSITORY_ID, repository_manifest.get("id"))
        self.assertEqual("1.0.0", repository_manifest.get("version"))
        directories = repository_manifest.findall("extension[@point='xbmc.addon.repository']/dir")
        self.assertEqual(1, len(directories))
        self.assertEqual(["info", "checksum", "datadir"], [child.tag for child in directories[0]])
        self.assertEqual(SITE_URL + "addons.xml", directories[0].findtext("info"))
        self.assertEqual("false", directories[0].find("info").get("compressed"))
        self.assertEqual(SITE_URL + "addons.xml.md5", directories[0].findtext("checksum"))
        self.assertEqual(SITE_URL, directories[0].findtext("datadir"))
        self.assertEqual("true", directories[0].find("datadir").get("zip"))
        self.assertIn("repozitář", repository_manifest.findtext("extension/summary"))

        xml_bytes, _ = write_catalog(self.site)
        catalog = ET.fromstring(xml_bytes)
        self.assertEqual("addons", catalog.tag)
        self.assertEqual(2, len(catalog.findall("addon")))
        self.assertEqual({REPOSITORY_ID, PLUGIN_ID}, {node.get("id") for node in catalog.findall("addon")})

        before = self.snapshot()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            self.assertEqual(0, main(arguments))
        self.assertEqual(before, self.snapshot())

    def test_create_repository_archive_uses_https_urls_and_regular_members(self):
        output = self.root / "repository.zip"
        create_repository_archive(
            ROOT / "distribution/repository.addon.xml", self.icon, SITE_URL.rstrip("/"), output
        )
        with zipfile.ZipFile(str(output)) as archive:
            root = ET.fromstring(archive.read(REPOSITORY_ID + "/addon.xml"))
            directory = root.find("extension[@point='xbmc.addon.repository']/dir")
            self.assertTrue(directory.findtext("info").startswith("https://"))
            self.assertTrue(directory.findtext("checksum").startswith("https://"))
            self.assertEqual(SITE_URL, directory.findtext("datadir"))
            self.assertTrue(all(stat.S_ISREG(info.external_attr >> 16) for info in archive.infolist()))

    def test_read_archive_rejects_absolute_traversal_and_backslash_members(self):
        attacks = (
            "/absolute.txt",
            "../escape.txt",
            PLUGIN_ID + "/../escape.txt",
            PLUGIN_ID + "/..\\escape.txt",
            "C:/escape.txt",
        )
        for index, name in enumerate(attacks):
            with self.subTest(name=name):
                archive = self.make_archive(
                    "attack-{0}.zip".format(index),
                    extra_entries=((name, b"attack", 0o100644),),
                )
                self.assert_rejected_without_changes(archive)

    def test_read_archive_rejects_duplicate_and_multiple_root_members(self):
        duplicate = self.root / "duplicate.zip"
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(str(duplicate), "w") as archive:
                archive.writestr(PLUGIN_ID + "/addon.xml", manifest_bytes())
                archive.writestr(PLUGIN_ID + "/addon.xml", manifest_bytes())
        with self.assertRaises(RepositoryError):
            read_archive(duplicate)

        multiple = self.make_archive(
            "multiple.zip", extra_entries=(("other.addon/addon.xml", manifest_bytes(addon_id="other.addon"), 0o100644),)
        )
        self.assert_rejected_without_changes(multiple)

    def test_read_archive_rejects_symlink_and_nonregular_members(self):
        for index, mode in enumerate((0o120777, 0o010444, 0o020644)):
            with self.subTest(mode=oct(mode)):
                archive = self.make_archive(
                    "mode-{0}.zip".format(index),
                    extra_entries=((PLUGIN_ID + "/resources/nonregular", b"attack", mode),),
                )
                self.assert_rejected_without_changes(archive)

    def test_stage_rejects_malformed_mismatched_and_missing_manifests(self):
        cases = (
            b"<addon",
            manifest_bytes(addon_id="other.addon"),
            b'<?xml version="1.0"?><addon id="plugin.video.yawspreloaded"/>',
        )
        for index, manifest in enumerate(cases):
            with self.subTest(index=index):
                archive = self.make_archive("manifest-{0}.zip".format(index), manifest=manifest)
                self.assert_rejected_without_changes(archive)

        missing = self.root / "missing.zip"
        with zipfile.ZipFile(str(missing), "w") as archive:
            archive.writestr(PLUGIN_ID + "/nested/addon.xml", manifest_bytes())
        self.assert_rejected_without_changes(missing)

        valid = self.make_archive("valid.zip")
        self.assert_rejected_without_changes(valid, version="9.9.9")

    def test_cli_rejects_tag_version_mismatch_without_changes(self):
        archive = self.make_archive("valid.zip")
        self.site.mkdir()
        (self.site / "keep.bin").write_bytes(b"preexisting sentinel")
        before = self.snapshot()
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                main(["stage", "--site", str(self.site), "--asset", str(archive), "--tag", "v9.9.9"])
        self.assertNotEqual(0, raised.exception.code)
        self.assertEqual(before, self.snapshot())

    def test_cli_rejects_prerelease_and_nonnumeric_tags_without_changes(self):
        for tag in ("v2.5.7-beta", "vnightly", "vanything"):
            with self.subTest(tag=tag):
                version = tag[1:]
                self.site = self.root / ("stable-" + version)
                archive = self.make_archive(
                    "tag-" + version + ".zip",
                    version=version,
                    manifest=manifest_bytes(version=version),
                )
                self.site.mkdir()
                (self.site / "keep.bin").write_bytes(b"preexisting sentinel")
                before = self.snapshot()
                with contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as raised:
                        main([
                            "stage", "--site", str(self.site), "--asset", str(archive),
                            "--tag", tag,
                        ])
                self.assertNotEqual(0, raised.exception.code)
                self.assertEqual(before, self.snapshot())

    def test_stage_rejects_missing_and_escaping_declared_assets(self):
        cases = ("resources/missing.png", "../outside.png", "/outside.png", "..\\outside.png")
        for index, asset in enumerate(cases):
            with self.subTest(asset=asset):
                archive = self.make_archive(
                    "asset-{0}.zip".format(index),
                    manifest=manifest_bytes(assets=(asset,)),
                    include_icon=False,
                )
                self.assert_rejected_without_changes(archive)

    def test_catalog_rejects_missing_or_changed_sibling_assets_without_changes(self):
        for changed in (False, True):
            with self.subTest(changed=changed):
                site = self.root / ("changed" if changed else "missing")
                self.site = site
                archive = self.make_archive("catalog-{0}.zip".format(changed))
                stage_archive(site, archive, PLUGIN_ID, "2.5.7")
                sibling = site / PLUGIN_ID / "resources/icon.png"
                if changed:
                    sibling.write_bytes(b"different public asset")
                else:
                    sibling.unlink()
                (site / "addons.xml").write_bytes(b"old catalog")
                (site / "addons.xml.md5").write_bytes(b"old md5")
                before = self.snapshot()
                with self.assertRaises(RepositoryError):
                    write_catalog(site)
                self.assertEqual(before, self.snapshot())

    def test_stage_rejects_different_archive_or_asset_collision_without_partial_writes(self):
        for collision in ("archive", "asset"):
            with self.subTest(collision=collision):
                self.site = self.root / collision
                destination = self.site / PLUGIN_ID
                destination.mkdir(parents=True)
                archive_name = PLUGIN_ID + "-2.5.7.zip"
                if collision == "archive":
                    (destination / archive_name).write_bytes(b"different archive")
                else:
                    (destination / "resources").mkdir()
                    (destination / "resources/icon.png").write_bytes(b"different icon")
                (self.site / "keep.bin").write_bytes(b"preexisting sentinel")
                before = self.snapshot()
                with self.assertRaises(RepositoryError):
                    stage_archive(self.site, self.make_archive(collision + ".zip"), PLUGIN_ID, "2.5.7")
                self.assertEqual(before, self.snapshot())

    def test_stage_rejects_duplicate_planned_destination_without_partial_writes(self):
        archive_name = PLUGIN_ID + "-2.5.7.zip"
        archive = self.make_archive(
            "planned-duplicate.zip",
            manifest=manifest_bytes(assets=(archive_name,)),
            include_icon=False,
            extra_entries=((PLUGIN_ID + "/" + archive_name, b"declared asset", 0o100644),),
        )
        self.assert_rejected_without_changes(archive)

    def test_stage_rejects_ancestor_planned_destination_without_partial_writes(self):
        archive = self.root / "planned-ancestor.zip"
        with zipfile.ZipFile(str(archive), "w") as source:
            source.writestr(
                zip_info(PLUGIN_ID + "/addon.xml"),
                manifest_bytes(assets=("resources", "resources/icon.png")),
            )
            source.writestr(zip_info(PLUGIN_ID + "/main.py"), b"# synthetic addon\n")
            source.writestr(zip_info(PLUGIN_ID + "/resources"), b"declared ancestor file")
            source.writestr(
                zip_info(PLUGIN_ID + "/resources/icon.png"), self.icon.read_bytes()
            )
        self.assert_rejected_without_changes(archive)

    def test_init_rejects_different_existing_repository_bytes(self):
        self.site.mkdir()
        (self.site / "index.html").write_bytes(b"existing index")
        before = self.snapshot()
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                main([
                    "init", "--site", str(self.site),
                    "--template", str(ROOT / "distribution/repository.addon.xml"),
                    "--icon", str(self.icon), "--index", str(ROOT / "distribution/index.html"),
                    "--site-url", SITE_URL,
                ])
        self.assertNotEqual(0, raised.exception.code)
        self.assertEqual(before, self.snapshot())


if __name__ == "__main__":
    unittest.main()
