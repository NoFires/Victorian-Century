import unittest

from test_mod import MOD, definition, script


class ScopeGuardTests(unittest.TestCase):
    def test_touggourt_waits_for_a_french_land_border(self):
        history = script(MOD / "common/history/diplomatic_plays/joi_france_invasion_of_algiers.txt")
        self.assertEqual(history.count("create_diplomatic_play = {"), 3)
        for target in ("CON", "AIT", "MAS"):
            self.assertIn(f"holder = c:{target}", history)
        self.assertNotIn("region_state:TUG", history)
        self.assertIn("set_variable = joi_fra_touggourt_pending", history)
        actions = script(MOD / "common/on_actions/joi_code_on_actions.txt")
        self.assertIn("joi_fra_touggourt_action", definition(actions, "on_monthly_pulse_country"))
        action = " ".join(definition(actions, "joi_fra_touggourt_action").split())
        self.assertIn("has_variable = joi_fra_touggourt_pending", action)
        self.assertIn("c:FRA ?= this", action)
        self.assertEqual(action.count("create_diplomatic_play = {"), 1)
        cancel, launch = action.split("else_if = {", 1)
        self.assertIn("NOT = { exists = s:STATE_EAST_SAHARA.region_state:TUG }", cancel)
        self.assertIn("is_subject = yes", cancel)
        self.assertIn("remove_variable = joi_fra_touggourt_pending", cancel)
        self.assertIn("c:TUG ?= { NOR = {", launch)
        for condition in ("has_war_with", "is_in_war_together", "has_truce_with",
                          "is_diplomatic_play_enemy_of", "is_diplomatic_play_ally_of"):
            self.assertIn(f"{condition} = c:FRA", launch)
        self.assertIn("s:STATE_EAST_SAHARA.region_state:TUG = { any_neighbouring_state = { "
                      "state_region = s:STATE_CONSTANTINE owner = c:FRA", action)
        self.assertIn("remove_variable = joi_fra_touggourt_pending create_diplomatic_play", action)
        self.assertIn("target_state = s:STATE_EAST_SAHARA.region_state:TUG", action)
        self.assertIn("war = no type = dp_annex_war", action)

    def test_cologne_waits_for_game_start_before_checking_the_economy(self):
        entries = script(MOD / "common/journal_entries/prussia_kingdom.txt")
        entry = definition(entries, "restore_cologne_cathedral")
        possible = " ".join(entry.split("possible =", 1)[1].split("immediate =", 1)[0].split())
        self.assertIn("owns_entire_state_region = STATE_NORTH_RHINE", possible)
        self.assertIn("has_game_started = yes has_healthy_economy = yes", possible)

    def test_civil_offices_compatible_with_command_have_an_explicit_type(self):
        for office in ("prime_minister", "premier", "grand_vizier"):
            with self.subTest(office=office):
                roles = script(MOD / f"common/character_roles/joi_{office}.txt")
                role = definition(roles, f"character_role_joi_{office}")
                self.assertRegex(role, r"(?m)^\s*type\s*=\s*other\s*$")

    def test_british_minister_event_checks_government_membership_first(self):
        event = definition(script(MOD / "events/joi_flavor_gbr_04_government.txt"), "joi_flavor_gbr.112")
        self.assertIn("random_interest_group = { limit = { is_in_government = yes "
                      "is_strongest_ig_in_government = yes", " ".join(event.split()))

    def test_weekly_court_progress_waits_for_monthly_values(self):
        effects = script(MOD / "common/scripted_effects/joi_china_scripted_effects.txt")
        weekly = definition(effects, "chi_change_chinsese_royal_court_progress")
        guard, _, changes = " ".join(weekly.split()).partition(" } ")
        self.assertTrue(guard.startswith("if = { limit = { "))
        for faction in ("bureaucrat", "emperor", "eunuch", "woman"):
            name = f"chinsese_royal_court_{faction}"
            self.assertIn(f"has_variable = {name}_progress", guard)
            self.assertIn(f"change_variable = {{ name = {name}_var add = var:{name}_progress }}", changes)

    def test_british_ensign_replaces_vanilla_trigger(self):
        triggers = script(MOD / "common/scripted_triggers/joi_gbr_triggers.txt")
        ensign = definition(triggers, "REPLACE:coa_def_british_ensign_trigger")
        for tag in ("GBR", "ENG", "IMP"):
            self.assertIn(f"c:{tag} ?= {{ save_temporary_scope_as = custom_overlord }}", ensign)
