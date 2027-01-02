import re
import unittest

from test_mod import MOD, check_localization, check_script, script


def extract_block(text, key):
    match = re.search(rf"\b{re.escape(key)}\s*=\s*\{{", text)
    if not match:
        raise ValueError(f"Missing block: {key}")
    depth = 1
    pos = match.end()
    while pos < len(text) and depth > 0:
        char = text[pos]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        pos += 1
    if depth != 0:
        raise ValueError(f"Unclosed block: {key}")
    return text[match.end():pos - 1]


def validate_fleet_article_metadata(article_text):
    check_script(article_text)
    flags = " ".join(extract_block(article_text, "flags").split())
    for required_flag in ("giftable", "is_ship_transfer", "is_one_time"):
        if not re.search(rf"\b{re.escape(required_flag)}\b", flags):
            raise ValueError(f"Missing flag: {required_flag}")
    visible = " ".join(extract_block(article_text, "visible").split())
    for required_cond in (
        "is_revolutionary = no",
        "has_dlc_feature = ep2_content",
        "has_port_country = yes",
        "scope:other_country = { has_port_country = yes }",
    ):
        if required_cond not in visible:
            raise ValueError(f"Missing visible guard: {required_cond}")


def validate_delivery_guard(delivery_text):
    normalized = " ".join(delivery_text.split())
    for required in (
        "exists = input_ship.ship_fleet",
        "input_ship = { owner = scope:article_options.source_country }",
        "target_country = { has_port_country = yes }",
        "input_ship.ship_fleet = { NOT = { any_scope_ship = { is_in_battle = yes } } }",
    ):
        if required not in normalized:
            raise ValueError(f"Missing delivery guard: {required}")
    transfer_pos = normalized.find("every_scope_ship = { set_ship_owner_multiple = scope:ship_taker }")
    clear_pos = normalized.find("target_country = { clear_ownership_transfer_fleet = yes }")
    if transfer_pos == -1 or clear_pos == -1 or clear_pos < transfer_pos:
        raise ValueError("Missing clear_ownership_transfer_fleet after set_ship_owner_multiple")


def validate_effect_loc_and_texts(effect_loc_text, loc_by_lang):
    check_script(effect_loc_text)
    body = extract_block(effect_loc_text, "transfer_fleet_effect")
    declared = dict(re.findall(r"(?m)^\s*(global|first|third)\s*=\s*(\w+)\s*$", body))
    if "global" not in declared or "third" not in declared:
        raise ValueError("effect_localization must declare global and third")
    if "first" in declared:
        for lang, keys in loc_by_lang.items():
            if not keys.get(declared["first"], "").strip():
                raise ValueError(f"{lang}: missing key for enabled first: {declared['first']}")
    skip_words = {
        "english": ("skipped", "port"),
        "simp_chinese": ("跳过", "港"),
    }
    for lang, keys in loc_by_lang.items():
        for role in ("global", "third"):
            key_name = declared[role]
            value = keys.get(key_name, "").strip()
            if not value:
                raise ValueError(f"{lang}: missing or empty {key_name}")
            if "[concept_battle]" not in value:
                raise ValueError(f"{lang}: {key_name} missing [concept_battle]")
            for word in skip_words[lang]:
                if word not in value.lower():
                    raise ValueError(f"{lang}: {key_name} missing skip hint '{word}'")
            if role == "third":
                for macro in ("[MILITARY_FORMATION.GetName]", "[TARGET_COUNTRY.GetName]"):
                    if macro not in value:
                        raise ValueError(f"{lang}: {key_name} missing {macro}")
        for desc_key in ("transfer_fleet_by_select_ship_desc", "transfer_fleet_by_select_ship_effects_desc"):
            value = keys.get(desc_key, "").strip()
            if not value or "[concept_battle]" not in value:
                raise ValueError(f"{lang}: {desc_key} missing [concept_battle]")
            for word in skip_words[lang]:
                if word not in value.lower():
                    raise ValueError(f"{lang}: {desc_key} missing skip hint '{word}'")


def validate_mutual_exclusion(ship_article_text, fleet_article_text, loc_by_lang):
    ship_ratify = " ".join(extract_block(ship_article_text, "can_ratify").split())
    fleet_ratify = " ".join(extract_block(fleet_article_text, "can_ratify").split())
    ship_pair = ("DUPLICATE_ARTICLE_TRANSFER_FLEET", "has_type = transfer_fleet_by_select_ship")
    fleet_pair = ("DUPLICATE_ARTICLE_SHIP_TRANSFER", "has_type = ship_transfer")
    for text, (key, check) in ((ship_ratify, ship_pair), (fleet_ratify, fleet_pair)):
        if f"text = {key}" not in text or check not in text:
            raise ValueError(f"Missing mutual exclusion {key} / {check}")
        for lang, keys in loc_by_lang.items():
            if not keys.get(key, "").strip():
                raise ValueError(f"{lang}: missing or empty {key}")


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

    def test_article_flags_visible_and_delivery_guards(self):
        article = script(MOD / "common/treaty_articles/transfer_fleet_by_select_ship.txt")
        validate_fleet_article_metadata(article)
        delivery = article.split("on_entry_into_force = {")[1].split("on_withdrawal = {")[0]
        validate_delivery_guard(delivery)

    def test_effect_localization_and_mutual_exclusion(self):
        effect_loc_path = MOD / "common/effect_localization/transfer_fleet_effect_loc.txt"
        self.assertTrue(effect_loc_path.is_file())
        effect_loc_text = script(effect_loc_path)
        self.assertNotRegex(effect_loc_text, r"(?m)^\s*first\s*=")
        loc_by_lang = {
            lang: check_localization(
                (MOD / "localization" / lang / f"transfer_fleet_l_{lang}.yml").read_bytes(), lang
            )
            for lang in ("english", "simp_chinese")
        }
        validate_effect_loc_and_texts(effect_loc_text, loc_by_lang)
        ship_article = script(MOD / "common/treaty_articles/31_ship_transfer.txt")
        fleet_article = script(MOD / "common/treaty_articles/transfer_fleet_by_select_ship.txt")
        validate_mutual_exclusion(ship_article, fleet_article, loc_by_lang)

    def test_minimal_counterexamples(self):
        base_article = (
            "flags = { giftable is_ship_transfer is_one_time }\n"
            "visible = { is_revolutionary = no has_dlc_feature = ep2_content "
            "has_port_country = yes scope:other_country = { has_port_country = yes } }\n"
        )
        validate_fleet_article_metadata(base_article)
        for bad_article in (
            base_article.replace("is_one_time", ""),
            base_article.replace("has_dlc_feature = ep2_content", ""),
            base_article.replace("scope:other_country = { has_port_country = yes }", ""),
        ):
            with self.assertRaises(ValueError):
                validate_fleet_article_metadata(bad_article)

        base_delivery = (
            "if = { limit = { exists = input_ship.ship_fleet "
            "input_ship = { owner = scope:article_options.source_country } "
            "target_country = { has_port_country = yes } "
            "input_ship.ship_fleet = { NOT = { any_scope_ship = { is_in_battle = yes } } } } "
            "every_scope_ship = { set_ship_owner_multiple = scope:ship_taker } "
            "target_country = { clear_ownership_transfer_fleet = yes } }"
        )
        validate_delivery_guard(base_delivery)
        for bad_delivery in (
            base_delivery.replace("input_ship = { owner = scope:article_options.source_country }", ""),
            base_delivery.replace("target_country = { has_port_country = yes }", ""),
            base_delivery.replace("is_in_battle = yes", "is_in_battle = no"),
            base_delivery.replace("target_country = { clear_ownership_transfer_fleet = yes }", ""),
        ):
            with self.assertRaises(ValueError):
                validate_delivery_guard(bad_delivery)

        base_effect_loc = (
            "transfer_fleet_effect = {\n"
            "\tglobal = TRANSFER_FLEET_EFFECT_GLOBAL\n"
            "\t# first = TRANSFER_FLEET_EFFECT_FIRST\n"
            "\tthird = TRANSFER_FLEET_EFFECT_THIRD\n"
            "}\n"
        )
        base_loc = {
            "english": {
                "TRANSFER_FLEET_EFFECT_GLOBAL": "Transfer [concept_fleet], skipped if [concept_battle] or no port",
                "TRANSFER_FLEET_EFFECT_THIRD": "[MILITARY_FORMATION.GetName] to [TARGET_COUNTRY.GetName], skipped if [concept_battle] or no port",
                "transfer_fleet_by_select_ship_desc": "Skipped if [concept_battle] or no port",
                "transfer_fleet_by_select_ship_effects_desc": "Skipped if [concept_battle] or no port",
                "DUPLICATE_ARTICLE_TRANSFER_FLEET": "no",
                "DUPLICATE_ARTICLE_SHIP_TRANSFER": "no",
            },
            "simp_chinese": {
                "TRANSFER_FLEET_EFFECT_GLOBAL": "移交[concept_fleet]，若[concept_battle]或无港口则跳过",
                "TRANSFER_FLEET_EFFECT_THIRD": "[MILITARY_FORMATION.GetName]至[TARGET_COUNTRY.GetName]，若[concept_battle]或无港口则跳过",
                "transfer_fleet_by_select_ship_desc": "若[concept_battle]或无港口则跳过",
                "transfer_fleet_by_select_ship_effects_desc": "若[concept_battle]或无港口则跳过",
                "DUPLICATE_ARTICLE_TRANSFER_FLEET": "否",
                "DUPLICATE_ARTICLE_SHIP_TRANSFER": "否",
            },
        }
        validate_effect_loc_and_texts(base_effect_loc, base_loc)
        with self.assertRaises(ValueError):
            validate_effect_loc_and_texts(
                base_effect_loc.replace("# first =", "first ="), base_loc
            )
        missing_battle = {
            "english": dict(base_loc["english"], TRANSFER_FLEET_EFFECT_GLOBAL="Transfer [concept_fleet], skipped if no port"),
            "simp_chinese": base_loc["simp_chinese"],
        }
        with self.assertRaises(ValueError):
            validate_effect_loc_and_texts(base_effect_loc, missing_battle)
        missing_skip = {
            "english": base_loc["english"],
            "simp_chinese": dict(base_loc["simp_chinese"], TRANSFER_FLEET_EFFECT_THIRD="[MILITARY_FORMATION.GetName]至[TARGET_COUNTRY.GetName] [concept_battle]"),
        }
        with self.assertRaises(ValueError):
            validate_effect_loc_and_texts(base_effect_loc, missing_skip)

        base_ship = "can_ratify = { text = DUPLICATE_ARTICLE_TRANSFER_FLEET has_type = transfer_fleet_by_select_ship }"
        base_fleet = "can_ratify = { text = DUPLICATE_ARTICLE_SHIP_TRANSFER has_type = ship_transfer }"
        validate_mutual_exclusion(base_ship, base_fleet, base_loc)
        with self.assertRaises(ValueError):
            validate_mutual_exclusion("can_ratify = {}", base_fleet, base_loc)
        missing_dup_key = {
            "english": dict(base_loc["english"], DUPLICATE_ARTICLE_SHIP_TRANSFER=" "),
            "simp_chinese": base_loc["simp_chinese"],
        }
        with self.assertRaises(ValueError):
            validate_mutual_exclusion(base_ship, base_fleet, missing_dup_key)
