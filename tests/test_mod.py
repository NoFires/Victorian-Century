import codecs
import re
import unittest
from pathlib import Path

MOD = Path(__file__).resolve().parents[1] / "vc"


def script(path):
    return re.sub(r"#.*", "", path.read_text(encoding="utf-8-sig"))


def definition(text, key):
    # shortcut: VC blocks here close at the left margin, use brace matching for nested definitions.
    match = re.search(rf"(?ms)^{re.escape(key)}\s*=\s*\{{(.*?)^\}}", text)
    if not match:
        raise ValueError(f"Missing definition: {key}")
    return match[1]


def check_script(text):
    if "\ufeff" in text:
        raise ValueError("Unexpected BOM inside script")
    braces = []
    for number, line in enumerate(text.splitlines(), 1):
        for token in re.finditer(r'"(?:\\.|[^"\\])*"|#.*|[{}"]', line):
            value = token.group()
            if value == "{":
                braces.append(number)
            elif value == "}":
                if not braces:
                    raise ValueError(f"line {number}: unexpected closing brace")
                braces.pop()
            elif value == '"':
                raise ValueError(f"line {number}: unclosed string")
    if braces:
        raise ValueError(f"line {braces[-1]}: unclosed brace")


def check_localization(data, language):
    if not data.startswith(codecs.BOM_UTF8):
        raise ValueError("Missing UTF-8 BOM")
    if data.count(codecs.BOM_UTF8) != 1:
        raise ValueError("Unexpected BOM inside localization")
    lines = [(n, s.strip()) for n, s in enumerate(data.decode("utf-8-sig").splitlines(), 1)
             if s.strip() and not s.lstrip().startswith("#")]
    if not lines or lines[0][1].partition("#")[0].strip() != f"l_{language}:":
        raise ValueError(f"Expected l_{language}:")
    keys = {}
    for number, line in lines[1:]:
        match = re.fullmatch(r'([^\s:#]+)\s*:\s*\d*\s*"((?:\\.|[^"\\])*)"\s*(?:#.*)?', line)
        if not match:
            raise ValueError(f"line {number}: malformed localization")
        key = match[1]
        if key in keys:
            raise ValueError(f"line {number}: duplicate {key}")
        keys[key] = match[2]
    return keys


class ModTests(unittest.TestCase):
    def test_scripts(self):
        check_script('a = { text = "} # \\"quote\\"" # }\n}')
        for bad in ('{', '}{', 'a = "oops', 'a = {}\n\ufeffa = {}'):
            with self.assertRaises(ValueError):
                check_script(bad)

    def test_localization(self):
        valid = 'l_simp_chinese:\n key:0 "文本 #bold 字#!" # ok\n'
        check_localization(valid.encode("utf-8-sig"), "simp_chinese")
        for bad in (valid.encode(), valid.encode("utf-8-sig") * 2,
                    valid.replace("key:", "k#ey:").encode("utf-8-sig"),
                    valid.replace("simp_chinese", "english").encode("utf-8-sig"),
                    (valid + ' key: "重复"').encode("utf-8-sig"),
                    (valid + ' bad: "未闭合').encode("utf-8-sig")):
            with self.assertRaises(ValueError):
                check_localization(bad, "simp_chinese")

    def test_mod_sources(self):
        self.check_sources(MOD)

    def test_real_resources(self):
        root = MOD.parent / "real-resources"
        self.check_sources(root)
        self.assertNotRegex(script(root / "common/defines/joi_defines.txt"),
                            r"\b(?:BOMBARDMENT_BUILDING_DAMAGE_BASE_CHANCE|BLOCKADE_\w+_IMPACT_SCALING)\s*=")
        states = []
        for path in (root / "map_data/state_regions").glob("*.txt"):
            states.extend(re.findall(r"(?m)^\s*(STATE_\w+)\s*=\s*\{",
                                     path.read_text(encoding="utf-8-sig")))
        self.assertTrue(states)
        self.assertEqual(len(set(states)), len(states), "Duplicate state definition")

    def check_sources(self, root):
        checked = 0
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            rel = path.relative_to(root)
            with self.subTest(file=str(rel)):
                if rel.parts[0] == "localization" and path.suffix == ".yml":
                    language = next((name for name in rel.parts[1:-1] if name != "replace"), None)
                    if not language:
                        self.fail("Missing language folder")
                    check_localization(path.read_bytes(), language)
                elif path.suffix == ".gui" or (path.suffix == ".txt" and
                        rel.parts[0] in {"common", "events", "history", "map_data"}):
                    check_script(path.read_text(encoding="utf-8-sig"))
                else:
                    continue
                checked += 1
        self.assertGreater(checked, 0, "No mod sources available")
