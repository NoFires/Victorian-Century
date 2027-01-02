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


LOCALIZATION_ENTRY = re.compile(
    r'([^\s:#]+)\s*:\s*\d*\s*"((?:\\.|[^"\\])*)"\s*(?:#.*)?'
)
FORMAT_TAG = re.compile(r'#!|#[A-Za-z_][A-Za-z0-9_;:\.\-]*')
BAD_NEWLINE = re.compile(r'\\N|/n/n|(?<![A-Za-z0-9])/n(?![A-Za-z0-9])')
RADICAL_OR_COMPAT = re.compile(r'[\u2E80-\u2EFF\u2F00-\u2FDF\uF900-\uFAFF]')
EN_CJK = re.compile(r'[\u3400-\u4DBF\u4E00-\u9FFF]')
EN_RTL = re.compile(r'[\u0590-\u05FF\u0600-\u06FF]')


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
        match = LOCALIZATION_ENTRY.fullmatch(line)
        if not match:
            raise ValueError(f"line {number}: malformed localization")
        key, value = match[1], match[2]
        if key in keys:
            raise ValueError(f"line {number}: duplicate {key}")
        if "§" in value:
            raise ValueError(f"line {number}: legacy section sign in {key}")
        if BAD_NEWLINE.search(value):
            raise ValueError(f"line {number}: malformed newline in {key}")
        if RADICAL_OR_COMPAT.search(value):
            raise ValueError(f"line {number}: Kangxi radical or CJK compatibility char in {key}")
        if language == "english":
            if EN_CJK.search(value):
                raise ValueError(f"line {number}: unexpected CJK character in {key}")
            if EN_RTL.search(value):
                raise ValueError(f"line {number}: unexpected RTL character in {key}")
        if "#！" in value or "#'" in value:
            raise ValueError(f"line {number}: malformed format closing tag in {key}")
        depth = 0
        for token in FORMAT_TAG.findall(value):
            if token == "#!":
                depth -= 1
                if depth < 0:
                    raise ValueError(f"line {number}: unmatched #! in {key}")
            else:
                depth += 1
        if depth != 0:
            raise ValueError(f"line {number}: unclosed format tag in {key}")
        keys[key] = value
    return keys


_LOCALIZATION_CACHE = {}


def localization(folder):
    folder = Path(folder)
    resolved = folder.resolve()
    cacheable = resolved.is_relative_to(MOD.resolve())
    cache_key = (str(resolved), folder.name)
    if cacheable and cache_key in _LOCALIZATION_CACHE:
        return dict(_LOCALIZATION_CACHE[cache_key])
    labels, sources = {}, {}
    for path in sorted(folder.rglob("*.yml")):
        entries = check_localization(path.read_bytes(), folder.name)
        for key in entries:
            if key in sources:
                raise ValueError(f"Duplicate {key}: {sources[key]} and {path}")
            sources[key] = path
        labels.update(entries)
    if cacheable:
        _LOCALIZATION_CACHE[cache_key] = dict(labels)
    return labels


class ModTests(unittest.TestCase):
    def test_scripts(self):
        check_script('a = { text = "} # \\"quote\\"" # }\n}')
        for bad in ('{', '}{', 'a = "oops', 'a = {}\n\ufeffa = {}'):
            with self.assertRaises(ValueError):
                check_script(bad)

    def test_localization(self):
        valid = 'l_simp_chinese:\n key:0 "文本 #bold 字#!" # ok\n'
        self.assertEqual(check_localization(valid.encode("utf-8-sig"), "simp_chinese"),
                         {"key": "文本 #bold 字#!"})
        valid_en = 'l_english:\n # 中文注释允许\n key:0 "Text #V value#! and #indent_newline:3 item#!"\n'
        self.assertEqual(check_localization(valid_en.encode("utf-8-sig"), "english"),
                         {"key": "Text #V value#! and #indent_newline:3 item#!"})
        for bad in (
            valid.encode(),
            valid.encode("utf-8-sig") * 2,
            valid.replace("key:", "k#ey:").encode("utf-8-sig"),
            valid.replace("simp_chinese", "english").encode("utf-8-sig"),
            (valid + ' key: "重复"').encode("utf-8-sig"),
            (valid + ' bad: "未闭合').encode("utf-8-sig"),
            (valid + ' p#bad: "坏键"').encode("utf-8-sig"),
            (valid + ' bad_sec: "§Y旧符号§!"').encode("utf-8-sig"),
            (valid + ' bad_nl: "换行\\N错误"').encode("utf-8-sig"),
            (valid + ' bad_nl2: "换行/n/n错误"').encode("utf-8-sig"),
            (valid + ' bad_rad: "⼈⺠"').encode("utf-8-sig"),
            (valid + ' bad_tag: "#bold 没闭合"').encode("utf-8-sig"),
            (valid + ' bad_tag2: "#V a#!#! #V b"').encode("utf-8-sig"),
            (valid + ' bad_fw: "#bold 全角#！"').encode("utf-8-sig"),
        ):
            with self.assertRaises(ValueError):
                check_localization(bad, "simp_chinese")
        for bad_en in (
            'l_english:\n k:0 "Great Powers of 欧洲"\n'.encode("utf-8-sig"),
            'l_english:\n k:0 "Leader الشريف"\n'.encode("utf-8-sig"),
        ):
            with self.assertRaises(ValueError):
                check_localization(bad_en, "english")

    def test_mod_sources(self):
        self.check_sources(MOD)
        for path in MOD.rglob("*.txt"):
            self.assertTrue(path.read_bytes().startswith(codecs.BOM_UTF8), path)

    def test_115_flag_and_subject_syntax(self):
        flags = script(MOD / "common/flag_definitions/joi_flag_definitions.txt")
        for name in ("coa_width", "coa_height", "canton_scale_cross_x", "canton_scale_cross_y"):
            self.assertIn(f"@{name} =", flags.split("REPLACE_OR_CREATE:IMP")[0])
        subjects = script(MOD / "common/subject_types/joi_subject_types.txt")
        self.assertNotIn("breaks_if_subject_not_protected", subjects)

    def test_british_governors_follow_their_transfer_effects(self):
        text = script(MOD / "common/government_types/joi_republics.txt")
        # British West Africa uses the vanilla governor-in-chief while it holds several regions.
        self.assertNotIn("gov_colonial_administration_gov_in_chief", text)
        for key in ("gov_crown_colony", "gov_british_presidential_dominion"):
            with self.subTest(key=key):
                block = definition(text, "REPLACE_OR_CREATE:" + key)
                self.assertIn("change_to_presidential_elective = yes", block)
                self.assertIn("post_change_to_presidential_elective = yes", block)
                self.assertIn("transfer_of_power = presidential_elective", block)

    def test_state_references(self):
        regions = set()
        for path in (MOD / "map_data/state_regions").glob("*.txt"):
            regions.update(re.findall(r"(?m)^\s*(STATE_\w+)\s*=\s*\{", script(path)))
        self.assertTrue(regions)
        for folder in ("common", "events"):
            for path in (MOD / folder).rglob("*.txt"):
                missing = set(re.findall(r"\bs:(\w+)", script(path))) - regions
                self.assertFalse(missing, f"{path}: {missing}")

    def test_vc_event_references(self):
        defined, referenced, labels = set(), set(), set()
        for folder in ("events", "common"):
            for path in (MOD / folder).rglob("*.txt"):
                text = script(path)
                if folder == "events":
                    namespaces = re.findall(r"(?m)^\s*namespace\s*=\s*(\w+)", text)
                    for key in re.findall(r"(?m)^\s*(?:[A-Z_]+:)?(joi_\w+\.\d+)\s*=\s*\{", text):
                        self.assertIn(key.partition(".")[0], namespaces, f"{path}: {key}")
                        self.assertNotIn(key, defined, f"{path}: duplicate {key}")
                        defined.add(key)
                referenced.update(re.findall(r"(?<![\w.])joi_\w+\.\d+(?![\w.])", text))
                labels.update(re.findall(
                    r'\b(?:name|title|flavor|desc|text)\s*=\s*"?(joi_\w+\.\d+\.\w+)', text))
        self.assertTrue(defined and labels)
        self.assertFalse(referenced - defined, referenced - defined)
        for language in ("english", "simp_chinese"):
            localized = localization(MOD / "localization" / language)
            empty = {key for key in labels if not localized.get(key, "").strip()}
            self.assertFalse(empty, f"{language}: {empty}")
            for file, key, label in (
                ("events/joi_flavor_gbr_01_empire.txt", "joi_flavor_gbr.37", "joi_flavor_gbr.37.d"),
                ("events/joi_flavor_gbr_04_government.txt", "joi_flavor_gbr.102", "joi_flavor_gbr.102.f"),
                ("common/journal_entries/british_empire.txt", "conqueror_punjab", "conqueror_punjab_reason"),
                ("common/journal_entries/ottoman_empire.txt", "ottoman_conqueror_syria",
                 "ottoman_conqueror_syria_reason"),
            ):
                block = definition(script(MOD / file), key)
                saved = set(re.findall(r"\bsave_scope_as\s*=\s*(\w+)", block))
                used = set(re.findall(r"SCOPE\.s\w+\('(\w+)'\)", localized[label]))
                self.assertFalse(used - saved, f"{language} {label}: {used - saved}")

    def test_supreme_court_prohibition(self):
        journal = script(MOD / "common/journal_entries/united_states.txt")
        events = script(MOD / "events/joi_flavor_usa.txt")
        buttons = script(MOD / "common/scripted_buttons/joi_usa_buttons.txt")
        for number in (18, 19, 20):
            self.assertIn(f"scripted_button = supreme_court_{number}_button", journal)
        ban = definition(buttons, "supreme_court_18_button")
        repeal = definition(buttons, "supreme_court_20_button")
        self.assertIn("set_variable = prohibition_has_done", definition(events, "joi_flavor_usa.26"))
        self.assertIn("has_variable = prohibition_has_done", ban)
        self.assertNotIn("has_cultural_obsession", ban)
        self.assertIn("set_variable = set_prohibition_var", ban)
        for number, event in ((19, 30), (20, 31)):
            block = definition(events, f"joi_flavor_usa.{event}")
            self.assertIn("has_variable = set_prohibition_var", block)
            self.assertIn(f"set_variable = pass_{number}th_amendments", block)
            self.assertIn(f"has_variable = pass_{number}th_amendments",
                          definition(buttons, f"supreme_court_{number}_button"))
        self.assertIn("remove_variable = set_prohibition_var", repeal)
        self.assertIn("set_variable = prohibition_removed_var", repeal)
        self.assertIn("NOT = { has_variable = prohibition_removed_var }", ban)

    def test_frankfurt_outcome(self):
        events = script(MOD / "events/joi_flavor_expand.txt")
        journal = script(MOD / "common/journal_entries/expand_journal.txt")
        bars = script(MOD / "common/scripted_progress_bars/joi_ger_scripted_progress_bars.txt")
        before_constitution = journal[:journal.index("trigger_event = { id = joi_flavor_expand.4 }")]
        # The original bars and existing saves use "mother" for minor republic supporters.
        for side, minor in (("republic", "mother"), ("monarchy", "other")):
            for rank in ("great", "major", minor):
                flag = f"{rank}_power_support_{side}"
                self.assertEqual(events.count(f"name = {flag} "), 2)
                self.assertEqual(bars.count(f"has_global_variable = {flag}"), 2)
            bar = f"deutsch_frankfurter_nationalversammlung_{side}_progress_bar"
            snapshot = f'name = frankfurter_{side}_var value = "scope:journal_entry.scripted_bar_progress({bar})"'
            self.assertIn(snapshot, before_constitution)
        self.assertIn("var:frankfurter_republic_var > var:frankfurter_monarchy_var", events)

    def test_scripted_buttons_unique(self):
        buttons = set()
        for path in (MOD / "common/scripted_buttons").glob("*.txt"):
            for key in re.findall(r"(?m)^(?:REPLACE_OR_CREATE:)?(\w+)\s*=\s*\{", script(path)):
                self.assertNotIn(key, buttons, f"{path}: {key}")
                buttons.add(key)

    def test_population_defines(self):
        pops = script(MOD / "common/defines/joi_defines.txt").split("NPops = {")[1].split("}")[0]
        keys = re.findall(r"(?m)^\s*(\w+)\s*=", pops)
        self.assertEqual(len(keys), len(set(keys)))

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
