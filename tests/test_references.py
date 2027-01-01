import re
import tempfile
import unittest
from pathlib import Path

from test_mod import MOD, localization


def blocks(text):
    """Read literal assignments regardless of indentation. Ignore strings and comments."""
    text = re.sub(r'"(?:\\.|[^"\\])*"|#.*', " ", text)
    stack = []
    for token in re.finditer(r"(?:(\w+)\s*\??=\s*)?\{|\}", text):
        if token[0] != "}":
            stack.append(token)
        else:
            start = stack.pop()
            yield start[1], len(stack), text[start.end():token.start()]


REFERENCE = re.compile(r"\b(GetGlobalVariable|Var|ScriptValue|GetCulture)\(\s*'([\w.:-]+)'\s*\)")


def translations(root):
    result, seen = {}, {}
    for folder in sorted((root / "localization").iterdir()):
        if not folder.is_dir() or folder.name == "replace":
            continue
        result[folder.name] = localization(folder)
        for key, text in result[folder.name].items():
            refs = set(REFERENCE.findall(text))
            other, expected = seen.setdefault(key, (folder.name, refs))
            if refs != expected:
                raise ValueError(f"{root.name}/{key}: {folder.name} {refs} vs {other} {expected}")
    return result


def button_counters(body, label):
    writes = re.findall(r"\bchange_(global_)?variable\s*=\s*\{[^{}]*?\bname\s*=\s*(\w+)", body)
    for scope, getter in (("global_", "GetGlobalVariable"), ("", "Var")):
        changed = {name for kind, name in writes if kind == scope}
        shown = {name for method, name in REFERENCE.findall(label) if method == getter}
        if changed and shown and changed.isdisjoint(shown):
            raise ValueError(f"changes {sorted(changed)} but displays {sorted(shown)}")


def amendment_flags(body):
    checks = set(re.findall(r"\bhas_amendment\s*=\s*amendment_type:(\w+)", body))
    flags = set(re.findall(r"\b(?:has|set)_variable\s*=\s*(amendment_\w+)_var\b", body))
    if len(checks) == 1 and flags:
        added = set(re.findall(r"\badd_amendment\s*=\s*\{[^{}]*?\btype\s*=\s*(\w+)", body))
        if flags != checks or (added and added != checks):
            raise ValueError(f"checks {checks}, uses flags for {flags}, adds {added}")


class ReferenceTests(unittest.TestCase):
    def test_translations_and_button_counters(self):
        for root in (MOD, MOD.parent / "real-resources", MOD.parent / "music-pack"):
            labels = translations(root)
            self.assertTrue(labels, root)
            for path in (root / "common/scripted_buttons").rglob("*.txt"):
                for key, depth, body in blocks(path.read_text(encoding="utf-8-sig")):
                    if depth or not key:
                        continue
                    for language, entries in labels.items():
                        with self.subTest(file=path.name, button=key, language=language):
                            button_counters(body, entries.get(key, ""))

    def test_amendment_flags_match_the_checked_amendment(self):
        for path in (MOD / "common/scripted_effects").rglob("*.txt"):
            text = path.read_text(encoding="utf-8-sig")
            if "has_amendment" not in text:
                continue
            for key, _, body in blocks(text):
                if key in ("if", "else_if") and "has_amendment" in body:
                    with self.subTest(file=path.name):
                        amendment_flags(body)

    def test_mismatched_references(self):
        for scope, getter in (("global_", "GetGlobalVariable"), ("", "Var")):
            body = f"change_{scope}variable = {{ name = votes_new add = 1 }}"
            button_counters(body, f"[{getter}('votes_new')] [{getter}('next_goal')]")
            with self.assertRaises(ValueError):
                button_counters(body, f"[{getter}('votes_other')]")
        check = "has_amendment = amendment_type:amendment_sample "
        amendment_flags(check + "set_variable = amendment_sample_var")
        with self.assertRaises(ValueError):
            amendment_flags(check + "has_variable = amendment_other_var")
        with self.assertRaises(ValueError):
            amendment_flags(check + "has_variable = amendment_sample_var add_amendment = { type = amendment_other }")

    def test_new_language_and_split_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for language in ("english", "french"):
                folder = root / "localization" / language
                folder.mkdir(parents=True)
                text = f'l_{language}:\n score: "[ROOT.ScriptValue(\'points\')]"\n'
                (folder / "score.yml").write_text(text, encoding="utf-8-sig")
            translations(root)
            (folder / "score.yml").write_text(text.replace("points", "cost"), encoding="utf-8-sig")
            with self.assertRaisesRegex(ValueError, "score"):
                translations(root)
            (folder / "other.yml").write_text(text, encoding="utf-8-sig")
            with self.assertRaisesRegex(ValueError, "Duplicate score"):
                translations(root)
