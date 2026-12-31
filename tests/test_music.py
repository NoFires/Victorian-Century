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
        # Only the mismatches already present in Workshop manifest 4015025741628696338.
        self.assertFalse(set(tracks) - listed - {"joi_eup_mood_tr_12"})
        manifest = (ROOT / "workshop/soundtrack.sha256").read_text(encoding="utf-8")
        files = set()
        for line in manifest.splitlines():
            digest, name = line.split("  ", 1)
            self.assertRegex(digest, r"^[0-9a-f]{64}$")
            self.assertNotIn(name, files)
            files.add(name)
        self.assertFalse(audio - files - {"soundtrack/joi_ita_music/Ta_pum.mp3"})
        self.assertFalse(files - audio - {
            "soundtrack/joi_eup_music/Through_the_Steppes_and_Marshes_of_Russia.mp3",
            "soundtrack/joi_eup_music/Vilniaus_marsas.mp3",
        })
        for category in re.findall(r'\bname\s*=\s*"([^"]+)"', categories):
            names.add(category)
            self.assertTrue((PACK / "gfx/interface/illustrations/music_player" /
                             (category + ".dds")).is_file(), category)
        for language in ("english", "simp_chinese"):
            path = PACK / "localization" / language / ("joi_music_l_" + language + ".yml")
            check_localization(path.read_bytes(), language)
            keys = set(re.findall(r"(?m)^\s*([^\s:]+):", path.read_text(encoding="utf-8-sig")))
            self.assertFalse(names - keys, names - keys)
