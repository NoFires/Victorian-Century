import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BLOCKED = re.compile(r"\b(?:claude|anthropic)\b", re.I)
COAUTHOR = re.compile(r"^[ \t]*co-authored-by\s*:[ \t]*(.*)$", re.I | re.M)


def blocked(author, committer, message):
    return any(BLOCKED.search(name) for name in
               (author, committer, *COAUTHOR.findall(message)))


class ContributorTests(unittest.TestCase):
    def test_identities(self):
        self.assertTrue(blocked("Claude <bot@example.org>", "", ""))
        self.assertTrue(blocked("", "bot <noreply@anthropic.com>", ""))
        self.assertTrue(blocked("", "", "fix\n\nCo-Authored-By: CLAUDE Code"))
        self.assertFalse(blocked("Claudette", "Contributor", "Document Claude policy"))

    def test_commit_history(self):
        history = subprocess.check_output(
            ["git", "log", "-z", "--format=%h%x00%an <%ae>%x00%cn <%ce>%x00%B"],
            cwd=ROOT).decode("utf-8", errors="replace")
        fields = iter(history.removesuffix("\0").split("\0"))
        for sha, author, committer, message in zip(fields, fields, fields, fields, strict=True):
            self.assertFalse(blocked(author, committer, message),
                             f"{sha}: prohibited contributor identity")
