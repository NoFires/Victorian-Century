import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DocumentationTests(unittest.TestCase):
    def test_relative_links(self):
        for folder in (ROOT, ROOT / "docs", ROOT / ".github"):
            for page in folder.glob("*.md" if folder == ROOT else "**/*.md"):
                for link in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf-8")):
                    if link.startswith(("https://", "http://", "mailto:", "#")):
                        continue
                    target = page.parent / link.split("#")[0]
                    self.assertTrue(target.exists(), f"{page}: {link}")
