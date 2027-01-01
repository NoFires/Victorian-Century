import re
import subprocess
import unittest
from pathlib import Path

from tools.music_catalog import CATALOG, render
from tools.workshop import load_locales
from test_assets import check_bbcode
from test_mod import check_script, localization

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "music-pack"


class MusicPackTests(unittest.TestCase):
    def test_catalog(self):
        expected = render()
        self.assertEqual(CATALOG.read_text(encoding="utf-8"), expected,
                         "Regenerate with python tools/music_catalog.py")
        categories = (PACK / "music/music_player_categories/joi_categories.txt").read_text(
            encoding="utf-8-sig")
        self.assertEqual(re.findall(r'"(\w+_mood_tr_\d+)"', categories),
                         re.findall(r"`(\w+_mood_tr_\d+)`", expected.split("## 未列入")[0]))

    def test_music_pack(self):
        tracks, names, audio = [], set(), set()
        for path in (PACK / "music").glob("*.txt"):
            text = path.read_text(encoding="utf-8-sig")
            check_script(text)
            tracks.extend(re.findall(r"(?m)^(\w+)\s*=\s*\{", text))
            names.update(re.findall(r'\bname\s*=\s*"([^"]+)"', text))
            audio.update(re.findall(r'\bmusic\s*=\s*"file:/([^"]+)"', text))
        self.assertTrue(tracks)
        self.assertEqual(len(tracks), len(set(tracks)))
        categories = (PACK / "music/music_player_categories/joi_categories.txt").read_text(
            encoding="utf-8-sig")
        check_script(categories)
        listed = set(re.findall(r'"(\w+_mood_tr_\d+)"', categories))
        self.assertFalse(listed - set(tracks))
        self.assertFalse(set(tracks) - listed)
        manifest = (ROOT / "workshop/soundtrack.sha256").read_text(encoding="utf-8")
        files = set()
        for line in manifest.splitlines():
            digest, name = line.split("  ", 1)
            self.assertRegex(digest, r"^[0-9a-f]{64}$")
            self.assertNotIn(name, files)
            files.add(name)
        self.assertFalse(audio - files)
        self.assertFalse(files - audio)
        for category in re.findall(r'\bname\s*=\s*"([^"]+)"', categories):
            names.add(category)
            self.assertTrue((PACK / "gfx/interface/illustrations/music_player" /
                             (category + ".dds")).is_file(), category)
        self.assertFalse((PACK / "gui").exists(), "music-pack must not contain gui/")
        tracked = subprocess.check_output(["git", "ls-files", "-z", "--", "soundtrack"], cwd=PACK)
        self.assertFalse([p for p in tracked.split(b"\0") if p and not p.endswith(b"/.gitkeep")])
        for rel in (
            "dlc/dlc_vc_music/dlc_vc_music.dlc",
            "dlc/dlc_vc_music/dlc_vc_music.dlc.json",
            "dlc_metadata/vc_music_dlc_metadata.txt",
            "gfx/interface/icons/dlc_icons/dlc_vc_music.dds",
            "gfx/interface/icons/dlc_icons/dlc_vc_music.png",
            "thumbnail.png",
        ):
            self.assertTrue((PACK / rel).is_file(), rel)
        names.update({"dlc_vc_music", "dlc_vc_music_desc"})
        for language in ("english", "simp_chinese"):
            keys = localization(PACK / "localization" / language).keys()
            self.assertFalse(names - keys, names - keys)

    def test_workshop_locales(self):
        locales = load_locales(ROOT / "workshop/music-pack/locales.json")
        langs = {entry["steam_language"] for entry in locales}
        self.assertTrue({
            "english", "schinese", "tchinese", "japanese", "koreana",
            "french", "german", "spanish", "latam", "russian", "polish", "brazilian", "turkish",
        }.issubset(langs))
        for entry in locales:
            with self.subTest(language=entry["steam_language"]):
                check_bbcode(entry["description"])
