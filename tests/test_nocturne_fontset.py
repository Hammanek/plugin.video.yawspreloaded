import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

from yawsp_app.nocturne_fontset import NocturneFontScope


class Addon:
    def __init__(self, profile):
        self.profile = profile

    def getAddonInfo(self, key):
        if key == "profile":
            return self.profile
        raise KeyError(key)


class Kodi:
    def __init__(self, skin):
        self.skin = skin
        self.font = "Default"
        self.calls = []

    def getSkinDir(self):
        return str(self.skin)

    def translatePath(self, value):
        return str(value)

    def executeJSONRPC(self, command):
        self.calls.append(command)
        request = json.loads(command)
        if request["method"] == "Settings.GetSettingValue":
            return json.dumps({"id": request["id"], "jsonrpc": "2.0", "result": {"value": self.font}})
        if request["method"] == "Settings.SetSettingValue":
            self.font = request["params"]["value"]
            return json.dumps({"id": request["id"], "jsonrpc": "2.0", "result": True})
        raise ValueError("Unexpected Kodi RPC method")

    def executebuiltin(self, command):
        self.calls.append(command)
        self.font = command.rsplit(",", 1)[1].strip().strip('"').rstrip(")")


class FontScopeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.skin = self.root / "skin.estuary"
        self.skin_xml = self.skin / "xml" / "Font.xml"
        self.skin_xml.parent.mkdir(parents=True)
        self.original = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<fonts><fontset id="Default"><font><name>font13</name>'
            '<filename>NotoSans-Regular.ttf</filename><size>30</size></font></fontset></fonts>'
        )
        self.skin_xml.write_text(self.original, encoding="utf-8")
        self.font_dir = self.root / "Fonts"
        self.font_dir.mkdir()
        for name in ("segoeui.ttf", "segoeuib.ttf", "seguisb.ttf"):
            (self.font_dir / name).write_bytes(b"test-only font placeholder")
        self.profile = self.root / "addon-profile"
        self.addon = Addon(str(self.profile))
        self.kodi = Kodi(self.skin)

    def tearDown(self):
        self.temp.cleanup()

    def scope(self, **kwargs):
        return NocturneFontScope(
            self.addon, kodi=self.kodi, skin_path=self.skin,
            windir=kwargs.pop("windir", self.root),
            platform_name=kwargs.pop("platform_name", "nt"), **kwargs
        )

    def test_kodi_21_relative_estuary_path_resolves_via_xbmcvfs(self):
        class Kodi21(Kodi):
            translatePath = None

            def getSkinDir(self):
                return "skin.estuary"

        self.kodi = Kodi21(self.skin)
        vfs = mock.Mock()
        vfs.translatePath.return_value = str(self.skin)
        with mock.patch.dict(sys.modules, {"xbmcvfs": vfs}):
            with NocturneFontScope(self.addon, kodi=self.kodi, windir=self.root, platform_name="nt") as scope:
                self.assertEqual(scope.layout_filename, "NetflixFontsetHome.xml")
                self.assertTrue(self.skin_xml.is_file())
        self.assertEqual(self.kodi.font, "Default")

    def test_special_profile_path_is_resolved_before_backup(self):
        self.addon.profile = "special://profile/addon_data/plugin.video.yawspreloaded"
        vfs = mock.Mock()
        vfs.translatePath.return_value = str(self.profile)
        with mock.patch.dict(sys.modules, {"xbmcvfs": vfs}):
            with self.scope() as scope:
                self.assertEqual(scope.layout_filename, "NetflixFontsetHome.xml")
                backup = self.profile / "netflix_font_backup.xml"
                self.assertEqual(backup.read_text(encoding="utf-8"), self.original)
        self.assertEqual(self.kodi.font, "Default")

    def test_jsonrpc_setting_switch_restores_the_exact_previous_value(self):
        class Kodi21(Kodi):
            def getInfoLabel(self, label):
                raise AssertionError("System.Setting is empty in Kodi 21")

            def executebuiltin(self, command):
                raise AssertionError("SetSetting does not change lookandfeel.font")

        self.kodi = Kodi21(self.skin)
        self.kodi.font = "Arial"
        with self.scope() as scope:
            self.assertEqual(scope.layout_filename, "NetflixFontsetHome.xml")
            self.assertEqual(self.kodi.font, "Nocturne")
        self.assertEqual(self.kodi.font, "Arial")
        methods = [json.loads(call)["method"] for call in self.kodi.calls]
        self.assertEqual(methods, [
            "Settings.GetSettingValue", "Settings.SetSettingValue",
            "Settings.SetSettingValue",
        ])

    def test_unsupported_platform_does_not_change_files_or_font(self):
        with self.scope(platform_name="posix") as scope:
            self.assertEqual(scope.layout_filename, "NetflixHome.xml")
        self.assertEqual(self.kodi.font, "Default")
        self.assertEqual(self.kodi.calls, [])
        self.assertEqual(self.skin_xml.read_text(encoding="utf-8"), self.original)

    def test_windows_store_skin_never_attempts_protected_font_registration(self):
        self.skin = (
            self.root / "Program Files" / "WindowsApps" / "XBMCFoundation.Kodi_test"
            / "addons" / "skin.estuary"
        )
        self.skin_xml = self.skin / "xml" / "Font.xml"
        self.skin_xml.parent.mkdir(parents=True)
        self.skin_xml.write_text(self.original, encoding="utf-8")
        self.kodi = Kodi(self.skin)

        with mock.patch.object(NocturneFontScope, "_atomic_write") as atomic_write:
            with self.scope() as scope:
                self.assertEqual(scope.layout_filename, "NetflixHome.xml")

        atomic_write.assert_not_called()
        self.assertEqual(self.kodi.calls, [])
        self.assertEqual(self.kodi.font, "Default")
        self.assertEqual(self.skin_xml.read_text(encoding="utf-8"), self.original)
        self.assertFalse((self.profile / "netflix_font_backup.xml").exists())

    def test_activation_is_atomic_and_existing_user_value_is_restored(self):
        before = self.scope()
        with before as scope:
            self.assertEqual(scope.layout_filename, "NetflixFontsetHome.xml")
            self.assertEqual(self.kodi.font, "Nocturne")
            raw = self.skin_xml.read_text(encoding="utf-8")
            self.assertEqual(raw.count("<fontset id=\"Nocturne\""), 1)
            backup = self.profile / "netflix_font_backup.xml"
            self.assertEqual(backup.read_text(encoding="utf-8"), self.original)
        self.assertEqual(self.kodi.font, "Default")

        digest = hashlib.sha256(self.skin_xml.read_bytes()).hexdigest()
        with self.scope():
            pass
        self.assertEqual(hashlib.sha256(self.skin_xml.read_bytes()).hexdigest(), digest)
        self.assertEqual(self.skin_xml.read_text(encoding="utf-8").count("<fontset id=\"Nocturne\""), 1)
        self.assertEqual(self.kodi.font, "Default")

    def test_malformed_or_mixed_marker_blocks_are_rejected_without_writes(self):
        with self.scope():
            pass
        managed = self.skin_xml.read_text(encoding="utf-8")
        begin = "<!-- YAWSP_NOCTURNE_BEGIN -->"
        end = "<!-- YAWSP_NOCTURNE_END -->"
        cases = {
            "duplicate": managed.replace("</fonts>", self.scope()._block() + "\n</fonts>"),
            "reversed": self.original.replace("</fonts>", end + "\n" + begin + "\n</fonts>"),
            "foreign_marked": managed.replace('<fontset id="Nocturne"', '<fontset id="Nocturne" data-owner="foreign"'),
        }
        for name, content in cases.items():
            with self.subTest(case=name):
                self.skin_xml.write_text(content, encoding="utf-8")
                self.profile = self.root / ("new-profile-" + name)
                self.addon = Addon(str(self.profile))
                self.kodi.calls = []
                with self.scope() as scope:
                    self.assertEqual(scope.layout_filename, "NetflixHome.xml")
                self.assertEqual(self.skin_xml.read_text(encoding="utf-8"), content)
                self.assertEqual(self.kodi.calls, [])
                self.assertFalse((self.profile / "netflix_font_backup.xml").exists())

    def test_activation_rpc_exception_restores_previous_font_and_uses_fallback(self):
        class UnstableKodi(Kodi):
            def executeJSONRPC(self, command):
                request = json.loads(command)
                if request["method"] == "Settings.SetSettingValue" and request["params"]["value"] == "Nocturne":
                    self.calls.append(command)
                    self.font = "Nocturne"
                    raise RuntimeError("RPC wrote the setting and then failed")
                return super().executeJSONRPC(command)

        self.kodi = UnstableKodi(self.skin)
        with self.scope() as scope:
            self.assertEqual(scope.layout_filename, "NetflixHome.xml")
            self.assertEqual(self.kodi.font, "Default")
        self.assertEqual(scope.layout_filename, "NetflixHome.xml")
        self.assertEqual([json.loads(call)["params"]["value"] for call in self.kodi.calls if json.loads(call)["method"] == "Settings.SetSettingValue"], ["Nocturne", "Default"])

    def test_font_path_is_xml_escaped_and_unrelated_crlf_bytes_survive(self):
        crlf = '<?xml version="1.0" encoding="UTF-8"?>\r\n<fonts><fontset id="Default"><font><name>font13</name><filename>NotoSans-Regular.ttf</filename></font></fontset></fonts>\r\n'
        self.skin_xml.write_bytes(crlf.encode("utf-8"))
        new_root = Path(self.temp.name) / "Čeština & fonty"
        (new_root / "Fonts").mkdir(parents=True)
        for source in self.font_dir.iterdir():
            (new_root / "Fonts" / source.name).write_bytes(source.read_bytes())
        with self.scope(windir=new_root) as scope:
            self.assertEqual(scope.layout_filename, "NetflixFontsetHome.xml")
            payload = self.skin_xml.read_bytes()
            self.assertIn(b"&amp;", payload)
            import xml.etree.ElementTree as ET
            ET.fromstring(payload.decode("utf-8"))
            marker = b"<!-- YAWSP_NOCTURNE_BEGIN -->"
            before = payload.split(marker, 1)[0]
            self.assertEqual(before, crlf.split("</fonts>", 1)[0].encode("utf-8"))
            self.assertTrue(payload.endswith(b"\r\n</fonts>\r\n"))

    def test_reuse_does_not_rewrite_xml_or_replace_original_backup(self):
        with self.scope():
            pass
        original_backup = (self.profile / "netflix_font_backup.xml").read_bytes()
        xml_before = self.skin_xml.read_bytes()
        with mock.patch.object(NocturneFontScope, "_atomic_write", wraps=NocturneFontScope._atomic_write) as atomic_write:
            with self.scope():
                pass
            atomic_write.assert_not_called()
        self.assertEqual(self.skin_xml.read_bytes(), xml_before)
        self.assertEqual((self.profile / "netflix_font_backup.xml").read_bytes(), original_backup)

    def test_previous_custom_font_is_not_forced_to_default(self):
        self.kodi.font = "Arial"
        with self.scope():
            self.assertEqual(self.kodi.font, "Nocturne")
        self.assertEqual(self.kodi.font, "Arial")

    def test_foreign_fontset_is_not_overwritten(self):
        foreign = self.original.replace("</fonts>", '<fontset id="Nocturne"><font><name>external</name></font></fontset></fonts>')
        self.skin_xml.write_text(foreign, encoding="utf-8")
        with self.scope() as scope:
            self.assertEqual(scope.layout_filename, "NetflixHome.xml")
        self.assertEqual(self.kodi.calls, [])
        self.assertEqual(self.kodi.font, "Default")
        self.assertEqual(self.skin_xml.read_text(encoding="utf-8"), foreign)
        self.assertFalse((self.profile / "netflix_font_backup.xml").exists())

    def test_invalid_xml_is_skipped_without_backup_or_state_change(self):
        self.skin_xml.write_text("invalid", encoding="utf-8")
        with self.scope() as scope:
            self.assertEqual(scope.layout_filename, "NetflixHome.xml")
        self.assertFalse((self.profile / "netflix_font_backup.xml").exists())
        self.assertEqual(self.kodi.calls, [])
        self.assertEqual(self.skin_xml.read_text(encoding="utf-8"), "invalid")

    def test_title_alias_follows_verified_dom_metric_font(self):
        with self.scope():
            import xml.etree.ElementTree as ET
            root = ET.fromstring(self.skin_xml.read_text(encoding="utf-8"))
            title = root.find("fontset[@id='Nocturne']/font[name='font52_title']")
            self.assertIn("segoeuib.ttf", title.findtext("filename"))
            self.assertEqual(title.findtext("size"), "55")

    def test_nocturne_plot_line_spacing_matches_reference_row_step(self):
        with self.scope():
            import xml.etree.ElementTree as ET
            root = ET.fromstring(self.skin_xml.read_text(encoding="utf-8"))
            plot = root.find("fontset[@id='Nocturne']/font[name='nocturne_plot']")
            self.assertEqual(plot.findtext("linespacing"), "1.136")

    def test_existing_owned_semi_bold_52_definition_is_upgraded_atomically(self):
        profile_xml = self.skin_xml.read_text(encoding="utf-8")
        with mock.patch("yawsp_app.nocturne_fontset._FONT_ALIASES", (
            ("font13", "segoeui.ttf", 30, None),
            ("font52_title", "seguisb.ttf", 52, None),
            ("font30_title", "segoeuib.ttf", 28, None),
            ("font20_title", "seguisb.ttf", 22, None),
            ("font_flag", "seguisb.ttf", 17, None),
            ("font10", "segoeui.ttf", 17, None),
            ("font12", "segoeui.ttf", 12, None),
            ("nocturne_body", "segoeui.ttf", 18, None),
            ("nocturne_plot", "segoeui.ttf", 18, "1.22"),
            ("nocturne_caption", "segoeui.ttf", 14, None),
            ("nocturne_action", "seguisb.ttf", 18, None),
        )):
            with self.scope() as first:
                self.assertEqual(first.layout_filename, "NetflixFontsetHome.xml")
        self.assertEqual(self.kodi.font, "Default")
        legacy_source = self.skin_xml.read_text(encoding="utf-8")
        legacy_backup = (self.profile / "netflix_font_backup.xml").read_bytes()
        with self.scope() as updated:
            self.assertEqual(updated.layout_filename, "NetflixFontsetHome.xml")
            migrated = self.skin_xml.read_text(encoding="utf-8")
            self.assertEqual(migrated.count('fontset id="Nocturne"'), 1)
            self.assertEqual(migrated.count("segoeuib.ttf"), 2)
            self.assertIn("<size>55</size>", migrated)
            self.assertIn("<linespacing>1.136</linespacing>", migrated)
        self.assertEqual(self.kodi.font, "Default")
        backup = self.profile / "netflix_font_backup.xml"
        self.assertEqual(backup.read_bytes(), legacy_backup)
        self.assertTrue(migrated.startswith(legacy_source[:legacy_source.index("<!-- YAWSP_NOCTURNE_BEGIN -->")]))
        self.assertTrue(migrated.endswith("</fonts>"))

    def test_missing_system_ttf_keeps_nocturne_available_with_original_layout(self):
        (self.font_dir / "seguisb.ttf").unlink()
        with self.scope() as scope:
            self.assertEqual(scope.layout_filename, "NetflixHome.xml")
        self.assertEqual(self.kodi.font, "Default")
        self.assertEqual(self.kodi.calls, [])
        self.assertEqual(self.skin_xml.read_text(encoding="utf-8"), self.original)


if __name__ == "__main__":
    unittest.main()
