import unittest

from test_mod import MOD, check_localization, definition, script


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

    def test_reincorporation_tooltips_follow_civil_war_branch(self):
        values = script(MOD / "common/script_values/joi_flavor_values.txt")
        yankee_fraction = " ".join(definition(values, "joi_yankee_loyalist_fraction").split())
        self.assertIn('add = "loyalist_fraction(cu:yankee)"', yankee_fraction)

        sgui = " ".join(definition(
            script(MOD / "common/scripted_guis/joi_acw_reincorporate_sgui.txt"),
            "joi_acw_reincoprorate_states_sgui",
        ).split())
        self.assertIn(
            'if = { limit = { has_variable = csa_will_spawn_var } '
            'every_in_list = { variable = acw_dixie_states '
            'custom_tooltip = "JOI_ACW_DIXIE_STATES_LIST_ENTRY" } } '
            'else = { every_in_list = { variable = acw_dixie_states '
            'custom_tooltip = "JOI_ACW_YANKEE_STATES_LIST_ENTRY" } }',
            sgui,
        )

        entry = " ".join(definition(
            script(MOD / "common/journal_entries/united_states.txt"),
            "REPLACE:je_acw_reincorporate",
        ).split())
        for state_key in (
            "joi_acw_reincorporate_state_completed",
            "joi_acw_reincorporate_state_partial",
            "joi_acw_reincorporate_state_not_completed",
        ):
            self.assertIn(
                f'if = {{ limit = {{ owner = {{ has_variable = csa_will_spawn_var }} }} '
                f'custom_tooltip_no_bullet = "{state_key}" }} '
                f'else = {{ custom_tooltip_no_bullet = "{state_key}_yankee" }}',
                entry,
            )

        for language, rel in (
            ("english", "localization/english/usa/usa_journal_entries_l_english.yml"),
            ("simp_chinese", "localization/simp_chinese/usa/usa_journal_entries_l_simp_chinese.yml"),
        ):
            keys = check_localization((MOD / rel).read_bytes(), language)
            tt = keys["JOI_ACW_REINCORPORATE_TT"]
            self.assertIn(
                "SelectLocalization(ROOT.GetCountry.MakeScope.Var('csa_will_spawn_var').IsSet,"
                "'JOI_ACW_DIXIE_STATES_HEADER','JOI_ACW_YANKEE_STATES_HEADER')",
                tt,
            )
            self.assertIn("joi_acw_reincoprorate_states_sgui", tt)

            # Southern (CSA) branch keeps original Dixie header, list entry, and map tooltips.
            self.assertIn("GetCulture('dixie').GetName", keys["JOI_ACW_DIXIE_STATES_HEADER"])
            dixie_entry = keys["JOI_ACW_DIXIE_STATES_LIST_ENTRY"]
            self.assertIn("$dixie$", dixie_entry)
            self.assertIn("THIS.ScriptValue('dixie_loyalist_fraction')", dixie_entry)
            self.assertIn("THIS.ScriptValue('joi_acw_reincorporate_dixie_loyalist_min')", dixie_entry)
            self.assertNotIn("joi_yankee_loyalist_fraction", dixie_entry)

            # Northern (FSA) branch switches header, culture label, checkbox, and percentage to Yankee.
            self.assertIn("GetCulture('yankee').GetName", keys["JOI_ACW_YANKEE_STATES_HEADER"])
            self.assertNotIn("GetCulture('dixie')", keys["JOI_ACW_YANKEE_STATES_HEADER"])
            yankee_entry = keys["JOI_ACW_YANKEE_STATES_LIST_ENTRY"]
            self.assertIn("$yankee$", yankee_entry)
            self.assertNotIn("$dixie$", yankee_entry)
            self.assertEqual(yankee_entry.count("THIS.ScriptValue('joi_yankee_loyalist_fraction')"), 2)
            self.assertIn("THIS.ScriptValue('joi_acw_reincorporate_dixie_loyalist_min')", yankee_entry)
            self.assertNotIn("dixie_loyalist_fraction", yankee_entry)

            for base_key in (
                "joi_acw_reincorporate_state_completed",
                "joi_acw_reincorporate_state_partial",
                "joi_acw_reincorporate_state_not_completed",
            ):
                self.assertIn("$JOI_ACW_DIXIE_STATES_LIST_ENTRY$", keys[base_key])
                self.assertIn("$JOI_ACW_YANKEE_STATES_LIST_ENTRY$", keys[base_key + "_yankee"])
