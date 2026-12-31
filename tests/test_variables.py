import re
import unittest

from test_mod import MOD, definition, script


class VariableTests(unittest.TestCase):
    def test_country_progress(self):
        journal = MOD / "common/journal_entries"
        china = definition(script(journal / "china_dynasty.txt"), "xinhai_revolution")
        self.assertIn('je:beijing_and_state = { "scripted_bar_progress(beijing_and_state_var_progress_bar)" >= 400 }',
                      " ".join(china.split()))
        japan = script(MOD / "common/scripted_effects/joi_jap_scripted_effects.txt")
        effects = definition(japan, "seikanron_korean_adm_effect")
        self.assertEqual(set(re.findall(r"change_variable = \{ name = (\w+)", effects)), {"seikanron_korean_adm_var"})
        debt = definition(script(journal / "ottoman_empire.txt"), "ottoman_public_debt")
        self.assertIn("NOT = { has_global_variable = ottoman_public_debt_amount }", debt)
        self.assertIn("set_global_variable = { name = ottoman_public_debt_amount value = 0 }", debt)

    def test_boshin_events_update_distinct_progress_terms(self):
        events = script(MOD / "events/joi_flavor_jap.txt")
        bar = script(MOD / "common/scripted_progress_bars/joi_jap_scripted_progress_bars.txt")
        for number, event in enumerate((22, 24, 25), 1):
            body = definition(events, f"joi_flavor_jap.{event}")
            for result in ("lose", "winning"):
                flag = f"boshin_war_{result}_{number}_var"
                self.assertIn(f"set_variable = {{ name = {flag} months = 6 }}", body)
                self.assertIn(f"has_variable = {flag}", bar)

    def test_european_proposer(self):
        events = script(MOD / "events/joi_flavor_ger.txt")
        buttons = script(MOD / "common/scripted_buttons/joi_deutschland_buttons.txt")
        for event, city in ((30, "paris"), (31, "rome")):
            flag = f"treaty_of_{city}_vaild_var"
            button = definition(buttons, f"european_reconciliation_treaty_of_{city}_button")
            self.assertLess(button.index(f"set_variable = {flag}"), button.index(f"id = joi_flavor_ger.{event}"))
            self.assertEqual(definition(events, f"joi_flavor_ger.{event}").count(f"has_variable = {flag}"), 3)
        self.assertIn("has_variable = eu_union_proposer", definition(events, "joi_flavor_ger.33"))

    def test_indian_independence_outcomes(self):
        body = definition(script(MOD / "common/journal_entries/british_raj.txt"), "raj_towards_independence")
        self.assertIn("has_variable = selected_federal_solution_var", body)
        for reward in ("united_in_diversity_modifier", "marching_as_one_modifier"):
            self.assertIn(f"has_modifier = {reward}", body)
        self.assertRegex(" ".join(body.split()), r"id = joi_flavor_raj\.21 \} \} else = \{ trigger_event = \{ id = joi_flavor_raj\.22 ")
