import re
import unittest

from test_mod import MOD, check_localization, definition, script


class OrganizationTests(unittest.TestCase):
    def test_character_templates_are_unique(self):
        owners = {}
        for path in sorted((MOD / "common/character_templates").glob("*.txt")):
            for key in re.findall(r"(?m)^(?:[A-Z_]+:)?([\w.-]+)\s*=\s*\{", script(path)):
                if key in owners:
                    self.fail(f"{key}: {owners[key]} and {path.name}")
                owners[key] = path.name

    def test_historical_commanders(self):
        folder = MOD / "common/character_templates"
        expected = (
            ("joi_fra_commander_templates", "fra_admiral_jaures", "Charles", "1808.12.5"),
            ("joi_commander_templates_02_fra", "fra_admiral_benjamin_jaures", "Benjamin", "1823.2.3"),
            ("joi_fra_commander_templates", "fra_general_mellinet", "Emile", "1798.6.1"),
            ("joi_commander_templates_09_jap", "jap_admiral_saito_makoto", "Makotojp", "1858.10.27"),
        )
        for file, key, name, birth in expected:
            with self.subTest(key=key):
                block = definition(script(folder / f"{file}.txt"), "REPLACE_OR_CREATE:" + key)
                self.assertIn(f"first_name = {name}\n", block)
                self.assertIn(f"birth_date = {birth}", block)
                self.assertIn("commander_usage = {", block)
        for lang, name in (("simp_chinese", "实"), ("english", "Makoto")):
            path = MOD / f"localization/{lang}/joi_names_l_{lang}.yml"
            self.assertEqual(check_localization(path.read_bytes(), lang)["Makotojp"], name)

    def test_event_file_lengths(self):
        for path in (MOD / "events").rglob("*.txt"):
            self.assertLessEqual(len(path.read_bytes().splitlines()), 10000, path.name)

    def test_split_event_chains(self):
        for tag, last in (("gbr", 130), ("tur", 101)):
            namespace = f"joi_flavor_{tag}"
            ids = []
            for path in sorted((MOD / "events").glob(f"{namespace}*.txt")):
                text = script(path)
                self.assertEqual(re.findall(r"(?m)^namespace\s*=\s*(\w+)", text), [namespace])
                numbers = re.findall(rf"(?m)^{namespace}\.(\d+)\s*=\s*\{{", text)
                self.assertTrue(numbers, path.name)
                ids.extend(map(int, numbers))
            self.assertEqual([n for n in ids if n <= last], list(range(1, last + 1)))
