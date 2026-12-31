import re
import unittest

from test_mod import MOD, definition, script


ENTRIES = {key: " ".join(body.split())
           for path in (MOD / "common/journal_entries").glob("*.txt")
           for key, body in re.findall(r"(?ms)^(\w+)\s*=\s*\{(.*?)^\}", script(path))}


class StartupTests(unittest.TestCase):
    def test_startup_does_not_readd_automatic_entries(self):
        automatic = {key for key, body in ENTRIES.items()
                     if re.search(r"\bis_shown_when_inactive\s*=\s*\{\s*[^}\s]", body)}
        for path in (MOD / "common/history/countries").glob("*.txt"):
            added = re.findall(r"add_journal_entry\s*=\s*\{\s*type\s*=\s*(\w+)", script(path))
            self.assertFalse(automatic.intersection(added), path.name)
        actions = script(MOD / "common/on_actions/joi_code_on_actions.txt")
        startup = definition(actions, "joi_compat_game_started")
        self.assertFalse(automatic.intersection(re.findall(r"\b(?:type|JE)\s*=\s*(\w+)", startup)))

    def test_starting_countries_can_see_their_entries(self):
        expected = {
            "GBR": "uk_parliament_westminster poor_law_act stabilize_british_empire "
                   "gbr_corn_law company_equity law_of_railway",
            "RUS": "russia_company_vodka_monopoly_character moscow_patriarchate peter_instruction",
            "FRA": "paris_politic france_company_cgv_character",
            "PRU": "conservative_order_prussia peussia_education",
            "USA": "supreme_court united_states_congress",
            "JAP": "edo_period",
            "TUR": "tur_sublime_porte",
            "CHI": "isolationist_policies chinsese_royal_court beijing_and_state "
                   "way_of_neisheng china_company_jingdezhen_character",
            "BIC": "company_equity strengthening_colonial_rule bic_company_debts",
        }
        shared = {"law_of_railway": "has_technology_researched = railways",
                  "peussia_education": "has_modifier = prussia_education_system"}
        for tag, keys in expected.items():
            for key in keys.split():
                with self.subTest(tag=tag, key=key):
                    shown = ENTRIES[key].partition("is_shown_when_inactive = { ")[2]
                    shown = shown.partition(" possible = {")[0].partition(" immediate = {")[0]
                    self.assertIn(shared.get(key, f"c:{tag} ?= THIS"), shown)

    def test_pending_entries_keep_their_prerequisites(self):
        equity = ENTRIES["company_equity"]
        self.assertIn("OR = { c:BIC ?= THIS c:GBR ?= THIS } c:BIC = { is_subject_of = c:GBR }", equity)
        self.assertIn("has_diplomatic_pact = { who = c:BIC type = chartered_company }", equity)
        self.assertIn("has_journal_entry = uk_parliament_westminster", ENTRIES["poor_law_act"])
        self.assertIn("market_goods_pricier > 0.25", ENTRIES["gbr_corn_law"])
        self.assertIn("add_company = company_type:company_vodka_monopoly", ENTRIES["moscow_patriarchate"])
        self.assertIn("has_company = company_type:company_vodka_monopoly",
                      ENTRIES["russia_company_vodka_monopoly_character"])

    def test_french_company_exists_before_its_entry(self):
        history = script(MOD / "common/history/countries/fra - france.txt")
        journal = ENTRIES["france_company_cgv_character"]
        self.assertEqual(history.count("add_company = company_type:company_cgv"), 1)
        self.assertNotIn("add_company = company_type:company_cgv", journal)
        self.assertIn("has_company = company_type:company_cgv", journal.split("immediate =")[0])
        self.assertIn('building = "building_vineyard"', journal)
        self.assertIn("template = FRA_manager_nicole_clicquot", journal)
