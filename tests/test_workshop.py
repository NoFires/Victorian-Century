import filecmp
import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from unittest.mock import Mock, patch

from tools.workshop import (
    ITEM_ID,
    MUSIC_PACK_ID,
    collect_music_pack_candidate,
    collect_music_track_audio,
    export_commit,
    main,
    parse_soundtrack_manifest,
    stage,
    stage_content,
    stage_files,
    verify_music_pack_content,
)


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

    def build_music_pack_fixture(self):
        ws = self.root / "workshop/music-pack"
        ws.mkdir(parents=True, exist_ok=True)
        (ws / "description_en.bbcode").write_text("[b]English desc[/b]\n", encoding="utf-8")
        (ws / "description_zh_CN.bbcode").write_text("[b]中文介绍[/b]\n", encoding="utf-8")
        (ws / "locales.json").write_text(json.dumps([
            {"steam_language": "english", "title": "VC Music", "file": "description_en.bbcode"},
            {"steam_language": "schinese", "title": "维多利亚世纪音乐包", "file": "description_zh_CN.bbcode"},
        ]), encoding="utf-8")

        audio_bytes = b"OggS-mock-audio-01"
        audio_sha = hashlib.sha256(audio_bytes).hexdigest()
        rel_audio = "soundtrack/joi_gbr_music/joi_gbr_01.ogg"
        (self.root / "workshop/soundtrack.sha256").write_text(
            f"{audio_sha}  {rel_audio}\n", encoding="utf-8")

        repo_pack = self.root / "music-pack"
        if repo_pack.exists():
            shutil.rmtree(repo_pack)
        (repo_pack / ".metadata").mkdir(parents=True)
        (repo_pack / ".metadata/metadata.json").write_text(json.dumps({
            "name": "Victorian Century Music Pack",
            "id": "vc_music_pack_merged",
            "version": "2.0.0",
        }), encoding="utf-8")
        (repo_pack / "CREDITS.md").write_text("# Credits\n", encoding="utf-8")
        (repo_pack / "dlc/dlc_vc_music").mkdir(parents=True)
        (repo_pack / "dlc/dlc_vc_music/dlc_vc_music.dlc").write_text("name = dlc_vc_music\n", encoding="utf-8")
        (repo_pack / "gfx/interface/icons/dlc_icons").mkdir(parents=True)
        (repo_pack / "gfx/interface/icons/dlc_icons/dlc_vc_music.dds").write_bytes(b"DDS \x7c\x00\x00\x00")
        (repo_pack / "localization/english/replace").mkdir(parents=True)
        (repo_pack / "localization/english/replace/vc_music_pack_l_english.yml").write_text(
            "\ufeffl_english:\n dlc_vc_music: \"VC Music\"\n", encoding="utf-8")
        (repo_pack / "music").mkdir(parents=True)
        (repo_pack / "music/joi_gbr_bgm.txt").write_text(
            f'joi_gbr_mood_tr_01 = {{\n\tmusic = "file:/{rel_audio}"\n\tname = "joi_gbr_tr_01"\n}}\n',
            encoding="utf-8",
        )
        (repo_pack / "thumbnail.png").write_bytes(b"\x89PNG\r\n\x1a\n1234")

        local_pack = self.root / "local_music_build"
        if local_pack.exists():
            shutil.rmtree(local_pack)
        shutil.copytree(repo_pack, local_pack)
        (local_pack / "soundtrack/joi_gbr_music").mkdir(parents=True)
        (local_pack / rel_audio).write_bytes(audio_bytes)
        return repo_pack, local_pack, audio_bytes, audio_sha, rel_audio

    def test_music_pack_repository_candidate(self):
        root = Path(__file__).resolve().parents[1]
        sha = export_commit(root, "HEAD", ["music-pack", "workshop/soundtrack.sha256"], self.root)
        non_audio = collect_music_pack_candidate(self.root / "music-pack")
        defined_audio = collect_music_track_audio(self.root / "music-pack/music")
        manifest = parse_soundtrack_manifest(self.root / "workshop/soundtrack.sha256")
        self.assertIn("CREDITS.md", non_audio)
        tracked = subprocess.check_output(
            ["git", "ls-tree", "-rz", "--name-only", f"{sha}:music-pack"], cwd=root
        ).decode("utf-8").split("\0")
        self.assertEqual(set(non_audio), {p for p in tracked if p and not p.endswith("/.gitkeep")})
        self.assertEqual(defined_audio, set(manifest))

    @patch("tools.workshop.steam_api")
    def test_music_pack_locales_and_assets(self, connect):
        repo_pack, local_pack, audio_bytes, _audio_sha, rel_audio = self.build_music_pack_fixture()
        commit1 = self.commit()

        thumb = self.root / "thumb.png"
        thumb.write_bytes(b"\x89PNG\r\n\x1a\n1234")
        previews = self.root / "previews"
        previews.mkdir()
        (previews / "01.jpg").write_bytes(b"\xff\xd8\xff\xd9")

        # Offline dry-run must never contact Steam
        main(self.root, ["--music-pack", "--locales", "--content", str(local_pack),
                         "--preview", str(thumb), "--add-previews", str(previews)])
        connect.assert_not_called()

        # Uncommitted workspace edits must not affect HEAD candidate verification
        (repo_pack / "CREDITS.md").write_text("# Dirty uncommitted edit\n", encoding="utf-8")
        (self.root / "workshop/music-pack/description_en.bbcode").write_text("[b]Dirty[/b]\n", encoding="utf-8")
        main(self.root, ["--music-pack", "--locales", "--content", str(local_pack)])
        connect.assert_not_called()

        # Committing a new candidate lets --commit target the previous approved commit
        commit2 = self.commit()
        with self.assertRaisesRegex(ValueError, "Content mismatch"):
            main(self.root, ["--music-pack", "--content", str(local_pack)])
        main(self.root, ["--music-pack", "--locales", "--content", str(local_pack), "--commit", commit1])
        self.assertNotEqual(commit1, commit2)
        connect.assert_not_called()

        # --commit without --content or --locales is rejected
        with self.assertRaises(SystemExit):
            main(self.root, ["--music-pack", "--preview", str(thumb), "--commit", commit1])

        # Repo music-pack/ directory itself must not be passed as --content
        with self.assertRaisesRegex(ValueError, "local build folder"):
            main(self.root, ["--music-pack", "--content", str(repo_pack), "--commit", commit1])

        # Thumbnail > 1MB must be rejected
        big_thumb = self.root / "big_thumb.png"
        big_thumb.write_bytes(b"\x89PNG" + b"0" * (1024 * 1024 + 10))
        with self.assertRaisesRegex(ValueError, "size out of range"):
            main(self.root, ["--music-pack", "--preview", str(big_thumb)])

        # Wrong confirmation aborts offline
        with patch("builtins.input", return_value="no"), self.assertRaises(SystemExit):
            main(self.root, ["--music-pack", "--locales", "--commit", commit1, "--upload"])
        connect.assert_not_called()

        # Upload executes 2 language submissions; content/preview attached only on the first
        def complete(utils, call, ptr, size, event, failed):
            ptr._obj.result = 1
            ptr._obj.item = MUSIC_PACK_ID
            return True

        api = connect.return_value
        api.SteamAPI_ISteamUtils_GetAPICallResult.side_effect = complete
        with patch("builtins.input", return_value=str(MUSIC_PACK_ID)):
            main(self.root, ["--music-pack", "--locales", "--content", str(local_pack),
                             "--commit", commit1, "--preview", str(thumb), "--add-previews", str(previews),
                             "--changenote", "v2.0.0 sync", "--upload"])
        self.assertEqual(api.SteamAPI_ISteamUGC_StartItemUpdate.call_count, 2)
        self.assertEqual(api.SteamAPI_ISteamUGC_SetItemContent.call_count, 1)
        self.assertEqual(api.SteamAPI_ISteamUGC_SetItemPreview.call_count, 1)
        self.assertEqual(api.SteamAPI_ISteamUGC_AddItemPreviewFile.call_count, 1)
        langs = [c.args[-1] for c in api.SteamAPI_ISteamUGC_SetItemUpdateLanguage.call_args_list]
        self.assertEqual(langs, [b"english", b"schinese"])
        titles = [c.args[-1] for c in api.SteamAPI_ISteamUGC_SetItemTitle.call_args_list]
        self.assertEqual(titles, [b"VC Music", "维多利亚世纪音乐包".encode("utf-8")])
        notes = [c.args[-1] for c in api.SteamAPI_ISteamUGC_SubmitItemUpdate.call_args_list]
        self.assertEqual(notes, [b"v2.0.0 sync", b""])
        api.SteamAPI_Shutdown.assert_called_once()
        self.assertEqual((local_pack / rel_audio).read_bytes(), audio_bytes)

    @patch("tools.workshop.steam_api")
    def test_music_pack_rejects_unapproved_missing_or_mismatched_files(self, connect):
        _repo_pack, local_pack, audio_bytes, _audio_sha, rel_audio = self.build_music_pack_fixture()
        self.commit()

        # Combined review counterexample: matching audio + wrong mod id + empty music/demo.txt
        # + extra logs/error.log + missing dlc/localization/CREDITS.md
        bad_combo = self.root / "bad_combo_build"
        (bad_combo / ".metadata").mkdir(parents=True)
        (bad_combo / ".metadata/metadata.json").write_text(json.dumps({
            "name": "Victorian Century Music Pack",
            "id": "wrong_mod_id",
            "version": "2.0.0",
        }), encoding="utf-8")
        (bad_combo / "music").mkdir()
        (bad_combo / "music/demo.txt").write_text("", encoding="utf-8")
        (bad_combo / "logs").mkdir()
        (bad_combo / "logs/error.log").write_text("boom", encoding="utf-8")
        (bad_combo / "soundtrack/joi_gbr_music").mkdir(parents=True)
        (bad_combo / rel_audio).write_bytes(audio_bytes)
        with self.assertRaisesRegex(ValueError, "non-audio release file"):
            main(self.root, ["--music-pack", "--content", str(bad_combo), "--upload"])

        # Wrong mod ID / mismatched metadata.json content
        meta_file = local_pack / ".metadata/metadata.json"
        orig_meta = meta_file.read_bytes()
        meta_file.write_text(json.dumps({
            "name": "Victorian Century Music Pack",
            "id": "wrong_mod_id",
            "version": "2.0.0",
        }), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Content mismatch"):
            main(self.root, ["--music-pack", "--content", str(local_pack), "--upload"])
        meta_file.write_bytes(orig_meta)

        # Emptied music/*.txt content
        bgm_file = local_pack / "music/joi_gbr_bgm.txt"
        orig_bgm = bgm_file.read_bytes()
        bgm_file.write_text("", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Content mismatch"):
            main(self.root, ["--music-pack", "--content", str(local_pack), "--upload"])
        bgm_file.write_bytes(orig_bgm)

        # Extra unapproved file (logs/error.log)
        (local_pack / "logs").mkdir()
        (local_pack / "logs/error.log").write_text("trace", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "unapproved file"):
            main(self.root, ["--music-pack", "--content", str(local_pack), "--upload"])
        (local_pack / "logs/error.log").unlink()

        # Extra empty unapproved directory (logs/)
        with self.assertRaisesRegex(ValueError, "Unexpected directory"):
            main(self.root, ["--music-pack", "--content", str(local_pack), "--upload"])
        (local_pack / "logs").rmdir()

        # Missing required non-audio assets (CREDITS.md, DLC badge, localization)
        for rel_missing in (
            "CREDITS.md",
            "dlc/dlc_vc_music/dlc_vc_music.dlc",
            "gfx/interface/icons/dlc_icons/dlc_vc_music.dds",
            "localization/english/replace/vc_music_pack_l_english.yml",
        ):
            target = local_pack / rel_missing
            backup = target.read_bytes()
            target.unlink()
            with self.assertRaisesRegex(ValueError, "Missing .* non-audio"):
                main(self.root, ["--music-pack", "--content", str(local_pack), "--upload"])
            target.write_bytes(backup)

        # gui/ directory must be rejected
        (local_pack / "gui").mkdir()
        with self.assertRaisesRegex(ValueError, "gui/"):
            main(self.root, ["--music-pack", "--content", str(local_pack), "--upload"])
        (local_pack / "gui").rmdir()

        # Audio SHA-256 mismatch and extra audio file must be rejected
        (local_pack / rel_audio).write_bytes(b"corrupted")
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            main(self.root, ["--music-pack", "--content", str(local_pack), "--upload"])
        (local_pack / rel_audio).write_bytes(audio_bytes)

        extra_audio = local_pack / "soundtrack/joi_gbr_music/extra.ogg"
        extra_audio.write_bytes(b"OggS-extra")
        with self.assertRaisesRegex(ValueError, "extra audio"):
            main(self.root, ["--music-pack", "--content", str(local_pack), "--upload"])
        extra_audio.unlink()

        # Clean directory still passes offline dry-run
        main(self.root, ["--music-pack", "--content", str(local_pack)])
        connect.assert_not_called()

    @patch("tools.workshop.steam_api")
    def test_music_pack_rejects_empty_duplicate_or_mismatched_manifest(self, connect):
        repo_pack, local_pack, audio_bytes, audio_sha, rel_audio = self.build_music_pack_fixture()
        manifest = self.root / "workshop/soundtrack.sha256"

        # 1. Empty manifest paired with empty soundtrack/ must fail
        manifest.write_text("", encoding="utf-8")
        self.commit()
        empty_audio_pack = self.root / "empty_audio_pack"
        shutil.copytree(repo_pack, empty_audio_pack)
        (empty_audio_pack / "soundtrack").mkdir()
        with self.assertRaisesRegex(ValueError, "empty"):
            main(self.root, ["--music-pack", "--content", str(empty_audio_pack), "--upload"])
        with self.assertRaisesRegex(ValueError, "empty"):
            verify_music_pack_content(self.root, empty_audio_pack)

        # 2. Duplicate manifest entry must fail
        manifest.write_text(f"{audio_sha}  {rel_audio}\n{audio_sha}  {rel_audio}\n", encoding="utf-8")
        self.commit()
        with self.assertRaisesRegex(ValueError, "Duplicate path"):
            main(self.root, ["--music-pack", "--content", str(local_pack), "--upload"])

        # 3. Invalid digest format must fail
        manifest.write_text(f"not-a-sha256  {rel_audio}\n", encoding="utf-8")
        self.commit()
        with self.assertRaisesRegex(ValueError, "Invalid SHA-256"):
            main(self.root, ["--music-pack", "--content", str(local_pack), "--upload"])

        # 4. Track defined in music/*.txt missing from BOTH manifest and soundtrack/ must fail
        rel_audio2 = "soundtrack/joi_gbr_music/joi_gbr_02.ogg"
        bgm_two_tracks = (
            f'joi_gbr_mood_tr_01 = {{\n\tmusic = "file:/{rel_audio}"\n\tname = "joi_gbr_tr_01"\n}}\n'
            f'joi_gbr_mood_tr_02 = {{\n\tmusic = "file:/{rel_audio2}"\n\tname = "joi_gbr_tr_02"\n}}\n'
        )
        (repo_pack / "music/joi_gbr_bgm.txt").write_text(bgm_two_tracks, encoding="utf-8")
        (local_pack / "music/joi_gbr_bgm.txt").write_text(bgm_two_tracks, encoding="utf-8")
        manifest.write_text(f"{audio_sha}  {rel_audio}\n", encoding="utf-8")
        self.commit()
        with self.assertRaisesRegex(ValueError, "missing 1 track"):
            main(self.root, ["--music-pack", "--content", str(local_pack), "--upload"])

        # 5. Extra track present in BOTH manifest and soundtrack/ but unreferenced in music/*.txt must fail
        bgm_one_track = (
            f'joi_gbr_mood_tr_01 = {{\n\tmusic = "file:/{rel_audio}"\n\tname = "joi_gbr_tr_01"\n}}\n'
        )
        (repo_pack / "music/joi_gbr_bgm.txt").write_text(bgm_one_track, encoding="utf-8")
        (local_pack / "music/joi_gbr_bgm.txt").write_text(bgm_one_track, encoding="utf-8")
        audio2_bytes = b"OggS-mock-audio-02"
        audio2_sha = hashlib.sha256(audio2_bytes).hexdigest()
        (local_pack / rel_audio2).write_bytes(audio2_bytes)
        manifest.write_text(
            f"{audio_sha}  {rel_audio}\n{audio2_sha}  {rel_audio2}\n", encoding="utf-8")
        self.commit()
        with self.assertRaisesRegex(ValueError, "unreferenced track"):
            main(self.root, ["--music-pack", "--content", str(local_pack), "--upload"])

        # 6. Candidate music/*.txt with no track audio definitions must fail
        (local_pack / rel_audio2).unlink()
        (repo_pack / "music/joi_gbr_bgm.txt").write_text("# empty\n", encoding="utf-8")
        (local_pack / "music/joi_gbr_bgm.txt").write_text("# empty\n", encoding="utf-8")
        manifest.write_text(f"{audio_sha}  {rel_audio}\n", encoding="utf-8")
        self.commit()
        with self.assertRaisesRegex(ValueError, "No track audio definitions"):
            main(self.root, ["--music-pack", "--content", str(local_pack), "--upload"])

        connect.assert_not_called()
