import filecmp
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from unittest.mock import Mock, patch

from tools.workshop import ITEM_ID, main, stage, stage_content, stage_files


class WorkshopTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "LICENSE").write_text("Test license", encoding="utf-8")
        self.out = self.root / "bundle"
        self.mod = self.root / "vc"
        (self.mod / ".metadata").mkdir(parents=True)
        (self.mod / ".metadata/metadata.json").write_text(
            '{"version":"1.2.3","name":"VC"}', encoding="utf-8-sig")
        self.log = self.root / "CHANGELOG.md"
        self.log.write_text("## v1.2.3\n新内容\n## v1.2.2\n旧内容", encoding="utf-8")
        (self.mod / "events").mkdir()
        self.script = self.mod / "events/vc.txt"
        self.script.write_text("namespace = vc", encoding="utf-8")

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=VC Tests", "-c", "user.email=test@example.invalid",
             "-c", "core.autocrlf=false", "-c", "commit.gpgSign=false", *args],
            cwd=self.root).decode().strip()

    def commit(self):
        if not (self.root / ".git").exists():
            self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-qm", "candidate")
        return self.git("rev-parse", "HEAD")

    def test_content_and_notes(self):
        (self.mod / "events/.gitkeep").touch()
        (self.mod / ".env").touch()
        (self.mod / "test.py").touch()
        (self.mod / "scripted_tests").mkdir()
        (self.mod / "scripted_tests/test.txt").touch()
        (self.mod / "events/vc.txt.bak").touch()
        (self.root / "music-pack").mkdir()
        (self.root / "music-pack/track.txt").touch()
        commit = self.commit()
        self.script.write_text("local edit")
        self.git("add", "vc/events/vc.txt")
        (self.mod / "events/untracked.txt").touch()
        (self.mod / ".metadata/metadata.json").write_text("{}")
        (self.root / "LICENSE").write_text("local license")
        self.log.write_text("local log")
        stage(self.root, "v1.2.3", self.out)
        self.assertEqual({p.relative_to(self.out).as_posix()
                          for p in self.out.rglob("*") if p.is_file()},
                         {"content/.metadata/metadata.json", "content/events/vc.txt", "content/LICENSE",
                          "changenote.txt", "commit.txt"})
        self.assertEqual((self.out / "commit.txt").read_text().strip(), commit)
        self.assertEqual((self.out / "content/events/vc.txt").read_text(), "namespace = vc")
        self.assertEqual((self.out / "content/LICENSE").read_text(), "Test license")
        self.assertEqual((self.out / "changenote.txt").read_text(encoding="utf-8"),
                         "v1.2.3\n新内容")
        with self.assertRaises(FileExistsError):
            stage(self.root, "v1.2.3", self.out)

    def test_reject_committed_link(self):
        self.commit()
        blob = self.git("rev-parse", "HEAD:vc/events/vc.txt")
        self.git("update-index", "--add", "--cacheinfo", f"120000,{blob},vc/link")
        self.git("commit", "-qm", "link")
        with self.assertRaisesRegex(ValueError, "regular files"):
            stage(self.root, "v1.2.3", self.out)
        self.assertFalse(self.out.exists())

    def test_reject_invalid_candidates(self):
        for tag in ("v1.2.4", "v1.2.3-beta", "v1.2"):
            with self.assertRaises(ValueError):
                stage_files(self.root, tag, self.out)
        for data in ("", "version https://git-lfs.github.com/spec/v1\n"):
            self.script.write_text(data, encoding="utf-8")
            with self.assertRaises(ValueError):
                stage_files(self.root, "v1.2.3", self.out)
        self.script.write_text("namespace = vc", encoding="utf-8")
        for log in ("## v1.2.3\n", "## v1.2.2\nold", "## v1.2.3\na\n## v1.2.3\nb"):
            self.log.write_text(log, encoding="utf-8")
            with self.assertRaises(ValueError):
                stage_files(self.root, "v1.2.3", self.out)
        self.assertFalse(self.out.exists())

    @patch("tools.workshop.steam_api")
    def test_preview_and_cancellation_are_offline(self, connect):
        self.commit()
        main(self.root, ["v1.2.3"])
        self.assertTrue((self.root / "dist/v1.2.3/content/events/vc.txt").exists())
        with patch("builtins.input", return_value="no"), self.assertRaises(SystemExit):
            main(self.root, ["v1.2.3", "--upload"])
        with self.assertRaises(ValueError):
            main(self.root, ["v1.2.4", "--upload"])
        with self.assertRaisesRegex(ValueError, "outside"):
            main(self.root, ["v1.2.3", str(self.mod / "preview")])
        with self.assertRaises(ValueError):
            main(self.root, ["v1.2.3", "--commit", "unknown", "--upload"])
        connect.assert_not_called()

    def publish(self, api, *extra):
        with patch("tools.workshop.steam_api", return_value=api), \
                patch("builtins.input", return_value=str(ITEM_ID)):
            main(self.root, ["v1.2.3", "--upload", *extra])

    def test_submit_and_description(self):
        def complete(utils, call, ptr, size, event, failed):
            self.assertEqual((size, event), (16, 3404))
            ptr._obj.result = 1
            ptr._obj.item = ITEM_ID
            return True

        api = Mock()
        api.SteamAPI_ISteamUtils_GetAPICallResult.side_effect = complete
        (self.root / "workshop").mkdir()
        description = self.root / "workshop/description_zh_CN.bbcode"
        description.write_text("介绍", encoding="utf-8")
        commit = self.commit()
        self.publish(api)
        self.assertEqual(api.SteamAPI_ISteamUGC_StartItemUpdate.call_args.args[1:],
                         (529340, 3219394272))
        api.SteamAPI_ISteamUGC_SetItemDescription.assert_not_called()
        self.assertEqual(api.SteamAPI_ISteamUGC_SubmitItemUpdate.call_args.args[-1],
                         "v1.2.3\n新内容".encode())
        description.write_text("next description")
        self.script.write_text("next script")
        self.commit()

        def check_upload(ugc, handle, path):
            content = Path(path.decode())
            self.assertEqual((content / "events/vc.txt").read_text(), "namespace = vc")
            self.assertEqual((content.parent / "commit.txt").read_text().strip(), commit)
            return True

        api.SteamAPI_ISteamUGC_SetItemContent.side_effect = check_upload
        self.publish(api, "--description", "--commit", commit)
        self.assertEqual(api.SteamAPI_ISteamUGC_SetItemUpdateLanguage.call_args.args[-1],
                         b"schinese")
        self.assertEqual(api.SteamAPI_ISteamUGC_SetItemDescription.call_args.args[-1],
                         "介绍".encode())

    def test_steam_failures(self):
        self.commit()
        api = Mock()
        api.SteamAPI_ISteamUGC_SetItemContent.return_value = False
        with self.assertRaisesRegex(RuntimeError, "SetItemContent"):
            self.publish(api)
        api.SteamAPI_ISteamUGC_SubmitItemUpdate.assert_not_called()
        api.SteamAPI_Shutdown.assert_called_once()
        api = Mock()
        with self.assertRaisesRegex(RuntimeError, "EResult"):
            self.publish(api)
        api.SteamAPI_Shutdown.assert_called_once()
        with patch("tools.workshop.time.monotonic", side_effect=[0, 901]), \
                self.assertRaises(TimeoutError):
            self.publish(Mock())

    @patch("tools.workshop.steam_api")
    def test_resource_release(self, connect):
        resources = self.root / "real-resources"
        (resources / ".metadata").mkdir(parents=True)
        (resources / ".metadata/metadata.json").write_text(
            '{"version":"1.2.3","name":"Resources"}', encoding="utf-8")
        (resources / "common").mkdir()
        (resources / "common/rule.txt").write_text("rule = {}", encoding="utf-8")
        args = ["v1.2.3", "--resources"]
        (resources / "map_data/state_regions").mkdir(parents=True)
        (resources / "map_data/state_regions/.placeholder.txt").write_text("hidden")
        region = resources / "map_data/state_regions/test.txt"
        region.touch()
        (self.root / "workshop").mkdir()
        (self.root / "workshop/real-resources.md").write_text("## v1.2.3\nResources only")
        self.commit()
        region.write_text("STATE_TEST = {}")
        with self.assertRaisesRegex(ValueError, "maps"):
            main(self.root, args)
        self.commit()
        main(self.root, args)
        preview = self.root / "dist/real-resources/v1.2.3"
        self.assertTrue((preview / "content/common/rule.txt").is_file())
        self.assertFalse((preview / "content/events").exists())
        self.assertEqual((preview / "content/LICENSE").read_text(), "Test license")
        with self.assertRaises(SystemExit):
            main(self.root, args + ["--upload", "--description"])
        with patch("builtins.input", return_value=str(ITEM_ID)), self.assertRaises(SystemExit):
            main(self.root, args + ["--upload"])
        connect.assert_not_called()

        def complete(utils, call, ptr, size, event, failed):
            ptr._obj.result = 1
            ptr._obj.item = 3459869359
            return True

        api = connect.return_value
        api.SteamAPI_ISteamUtils_GetAPICallResult.side_effect = complete
        with patch("builtins.input", return_value="3459869359"):
            main(self.root, args + ["--upload"])
        self.assertEqual(api.SteamAPI_ISteamUGC_StartItemUpdate.call_args.args[1:],
                         (529340, 3459869359))
        self.assertEqual(api.SteamAPI_ISteamUGC_SubmitItemUpdate.call_args.args[-1],
                         b"v1.2.3\nResources only")
        api.SteamAPI_ISteamUGC_SetItemDescription.assert_not_called()

    def test_repository_candidate(self):
        self.check_candidate("vc")

    def test_resource_candidate(self):
        self.check_candidate("real-resources")

    def check_candidate(self, folder):
        root = Path(__file__).resolve().parents[1]
        mod = root / folder
        resources = folder == "real-resources"
        meta = json.loads((mod / ".metadata/metadata.json").read_text(encoding="utf-8-sig"))
        self.assertTrue(meta["name"].strip())
        if meta["version"] == "":
            # The original Workshop distribution has no release version.
            stage_content(mod, self.out, resources=resources)
            with self.assertRaisesRegex(ValueError, "mismatched metadata version"):
                stage_files(root, "v0.0.0", self.root / "invalid", resources=resources)
        else:
            stage_files(root, "v" + meta["version"], self.out, resources=resources)
        for source in mod.rglob("*"):
            if source.is_file() and source.name != ".gitkeep":
                target = self.out / "content" / source.relative_to(mod)
                self.assertTrue(filecmp.cmp(source, target, shallow=False), source)
