import unittest

from test_mod import MOD, definition, script


class IndiaTests(unittest.TestCase):
    def test_british_home_rule_after_vc_negotiations(self):
        india = definition(script(MOD / "common/journal_entries/british_raj.txt"), "indian_home_rule")
        self.assertIn("set_variable = indian_home_rule_success_var", india)
        events = script(MOD / "events/joi_flavor_raj.txt")
        for number in (23, 24):
            event = definition(events, f"joi_flavor_raj.{number}")
            refusal, grant = event.split(f"name = joi_flavor_raj.{number}.b")
            self.assertNotIn("set_global_variable = india_home_rule", refusal)
            self.assertIn("set_global_variable = india_home_rule", grant)
        britain = definition(script(MOD / "common/journal_entries/04_india_home_rule.txt"),
                             "REPLACE_OR_CREATE:je_india_nationalism_britain")
        self.assertIn("c:BIC ?= { OR = { has_journal_entry = je_india_home_rule "
                      "has_variable = indian_home_rule_success_var } } } custom_tooltip = { "
                      "text = granted_india_home_rule_tt has_global_variable = india_home_rule }",
                      " ".join(britain.split()))


class FrankfurtTests(unittest.TestCase):
    def test_crown_priority(self):
        events = script(MOD / "events/joi_flavor_expand.txt")
        vote = definition(events, "joi_flavor_expand.18")
        greater = definition(events, "joi_flavor_expand.19")
        lesser = definition(events, "joi_flavor_expand.21").split("immediate")[0]
        self.assertIn("set_global_variable = someone_support_grossdeutsche", vote)
        self.assertIn("has_global_variable = someone_support_grossdeutsche", greater)
        self.assertIn("set_global_variable = frankfurter_event_14_happend_var", greater)
        # Another country can support Greater Germany before the local crown offer.
        self.assertIn("OR = { NOT = { has_global_variable = someone_support_grossdeutsche } "
                      "has_global_variable = frankfurter_event_14_happend_var }", " ".join(lesser.split()))
        self.assertIn("NOT = { has_global_variable = some_country_accept_crossdeutsche_crown }", lesser)

    def test_leave_once_per_country(self):
        buttons = script(MOD / "common/scripted_buttons/joi_expand_buttons.txt")
        for number in (1, 2):
            with self.subTest(button=number):
                button = definition(buttons, f"deutsch_frankfurter_nationalversammlung_{number}_button")
                self.assertIn("set_variable = used_leave_nationalversammlung_button_var", button)
                possible = button.split("possible = {")[1].split("ai_chance")[0]
                # The guard must cover both sides of the political eligibility OR.
                before = possible[:possible.index("NOT = { has_variable = used_leave_nationalversammlung_button_var }")]
                self.assertEqual(before.count("{"), before.count("}"))
