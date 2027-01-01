import json
import re
import unittest
from pathlib import Path

from test_mod import check_script


ROOT = Path(__file__).resolve().parents[1]


def check_bbcode(text):
    stack = []
    for closing, tag in re.findall(r"\[(/?)(h[1-3]|b|i|u|strike|list|olist|hr|url|img|quote|spoiler)(?:=[^\]]+)?\]",
                                   text, re.I):
        if not closing:
            stack.append(tag.lower())
        elif not stack or stack.pop() != tag.lower():
            raise ValueError(f"Unexpected [/{tag}]")
    if stack:
        raise ValueError(f"Unclosed tags: {stack}")


class AssetTests(unittest.TestCase):
    def test_mod_assets(self):
        signatures = {".png": b"\x89PNG\r\n\x1a\n", ".dds": b"DDS "}
        for root in (ROOT / "vc", ROOT / "music-pack", ROOT / "real-resources"):
            for path in root.rglob("*"):
                suffix = path.suffix.lower()
                if suffix in signatures:
                    with self.subTest(file=path.relative_to(ROOT)), path.open("rb") as image:
                        self.assertTrue(image.read(8).startswith(signatures[suffix]), "Wrong image format")
                elif suffix == ".json":
                    with self.subTest(file=path.relative_to(ROOT)):
                        json.loads(path.read_text(encoding="utf-8-sig"))
                elif suffix == ".dlc" or (suffix == ".txt" and path.parent.name == "dlc_metadata"):
                    with self.subTest(file=path.relative_to(ROOT)):
                        check_script(path.read_text(encoding="utf-8-sig"))

    def test_workshop_descriptions(self):
        for path in (ROOT / "workshop").rglob("*.bbcode"):
            with self.subTest(file=path.relative_to(ROOT)):
                check_bbcode(path.read_text(encoding="utf-8-sig"))

    def test_tag_nesting(self):
        check_bbcode("[list][*][b]Text[/b][/list][hr][/hr]")
        for text in ("[hr]", "[b][i]Text[/b][/i]", "[/url]"):
            with self.assertRaises(ValueError):
                check_bbcode(text)
