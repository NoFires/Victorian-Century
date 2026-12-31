import re
import unittest
from pathlib import Path

from tools.music_catalog import CATALOG, render
from test_mod import check_localization, check_script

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
        for language in ("english", "simp_chinese"):
            loc_files = sorted((PACK / "localization" / language).rglob("*.yml"))
            self.assertTrue(loc_files, f"Missing localization files for {language}")
            keys = set()
            for path in loc_files:
                check_localization(path.read_bytes(), language)
                keys.update(re.findall(r"(?m)^\s*([^\s:]+):", path.read_text(encoding="utf-8-sig")))
            self.assertFalse(names - keys, names - keys)
