import re
import unittest

from test_mod import MOD, check_localization, script


class FleetTransferTests(unittest.TestCase):
    def test_whole_fleet_at_each_stage(self):
        article = script(MOD / "common/treaty_articles/transfer_fleet_by_select_ship.txt")
        ratify, rest = article.split("can_ratify = {")[1].split("ship_valid_trigger = {")
        select, rest = rest.split("on_entry_into_force = {")
        delivery = rest.split("on_withdrawal = {")[0]
        self.assertIn("text = joi_fleet_transfer_not_in_battle", ratify)
        approval = " ".join(ratify.split())
        self.assertIn("scope:article ?= { exists = input_ship input_ship = { owner = scope:source_country "
                      "exists = ship_fleet custom_tooltip = { text = joi_fleet_transfer_not_in_battle "
                      "ship_fleet = {", approval)
        self.assertIn("scope:target_country = { has_port_country = yes }", approval)
        for stage, block in (("select", select), ("ratify", ratify), ("delivery", delivery)):
            # Evaluate the article's ship predicate against two ships, including a late battle.
            guard = re.search(r"(NOT = \{ )?any_scope_ship = \{ is_in_battle = (yes|no) \}",
                              " ".join(block.split()))
            self.assertIsNotNone(guard, stage)
            negate, value = guard.groups()
            for ships, expected in (((False, False), True), ((True, True), False),
                                    ((True, False), False), ((False, True), False)):
                with self.subTest(stage=stage, ships=ships):
                    matches = (value == "yes") in ships
                    self.assertEqual(not matches if negate else matches, expected)

        effect = " ".join(delivery.split())
        self.assertIn("if = { limit = { exists = input_ship.ship_fleet", effect)
        self.assertIn("input_ship.ship_fleet = { NOT = { any_scope_ship = { is_in_battle = yes } } } "
                      "} custom_description = {", effect)
        self.assertIn("target_country = { save_scope_as = ship_taker }", effect)
        self.assertIn("every_scope_ship = { set_ship_owner_multiple = scope:ship_taker }", effect)
        self.assertTrue(effect.endswith("target_country = { clear_ownership_transfer_fleet = yes } } } } }"))

    def test_fleet_tooltips(self):
        for lang in ("english", "simp_chinese"):
            path = MOD / "localization" / lang / f"transfer_fleet_l_{lang}.yml"
            keys = check_localization(path.read_bytes(), lang)
            self.assertIn("[concept_fleet]", keys["joi_fleet_transfer_not_in_battle"])
            self.assertIn("TRANSFER_FLEET_EFFECT_GLOBAL", keys)
            if lang == "english":
                self.assertIn("'$concept_countries|q$'", keys["transfer_fleet_by_select_ship_effects_desc"])
