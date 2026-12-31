import unittest

from test_mod import MOD, definition, script


class JournalTests(unittest.TestCase):
    def test_reincorporation_invalidation(self):
        entries = script(MOD / "common/journal_entries/united_states.txt")
        entry = definition(entries, "REPLACE:je_acw_reincorporate")
        self.assertEqual(entry.count("invalid_outcome"), 1)
        invalid = " ".join(entry.split("invalid_outcome")[1].split("effect =")[0].split())
        self.assertIn("trigger = { OR = {", invalid)
        self.assertIn("NOT = { any_scope_state = { state_region = { is_homeland = cu:dixie", invalid)
        self.assertIn("has_variable = joi_usa_reconstruction_finished", invalid)
        self.assertIn("NOR = { has_journal_entry = american_reconstraction "
                      "has_journal_entry = je_acw_reconstruction }", invalid)
        self.assertEqual(entry.count("je_acw_reincorporate_cleanup = yes"), 3)

    def test_reincorporation_progress(self):
        entries = script(MOD / "common/journal_entries/united_states.txt")
        entry = " ".join(definition(entries, "REPLACE:je_acw_reincorporate").split())
        self.assertNotIn("acw_keep_dixie", entry)
        self.assertNotIn("dont_lose_dixie_culture", entry)
        self.assertIn("change_variable = { name = reconstruction_var add = 1 }", entry)
        legacy = definition(entries, "REPLACE:je_acw_reconstruction")
        self.assertIn("add_journal_entry = { type = american_reconstraction }", legacy)
        self.assertIn("flags = { hidden invalid_outcome }", legacy)
        self.assertIn("NOT = { has_journal_entry = american_reconstraction }", legacy)
        self.assertIn("NOT = { has_variable = joi_usa_reconstruction_finished }", legacy)
        self.assertIn("set_variable = joi_usa_reconstruction_imported", legacy)

    def test_import_removes_retired_dixie_flag_only(self):
        entries = script(MOD / "common/journal_entries/united_states.txt")
        legacy = " ".join(definition(entries, "REPLACE:je_acw_reconstruction").split())
        self.assertIn("if = { limit = { has_variable = acw_keep_dixie } remove_variable = acw_keep_dixie }", legacy)
        self.assertNotIn("remove_primary_culture", legacy)
        self.assertNotIn("remove_variable = reconstruction_var", legacy)
        self.assertNotIn("remove_variable = acw_gain_african_american", legacy)

    def test_nursing_journal_activation(self):
        entries = script(MOD / "common/journal_entries/french republic.txt")
        entry = definition(entries, "standardizing_nursing_mother_industry")
        self.assertIn("activation_description = { always = yes }", " ".join(entry.split()))

    def test_russian_succession_fallback(self):
        effects = script(MOD / "common/scripted_effects/joi_rus_scripted_effects.txt")
        chain = definition(effects, "REPLACE:character_russia_ruler_succession_chain_effect")
        self.assertTrue(" ".join(chain.split()).endswith(
            "else = { owner ?= { trigger_event = { id = russia_monarchy.12 popup = yes } } }"))
