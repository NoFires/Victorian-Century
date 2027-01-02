import codecs
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_mod import MOD, check_localization, check_script, definition, script

ROOT = Path(__file__).resolve().parents[1]
HARNESS_PATH = ROOT / "tools" / "qa001_harness.py"


def _load_harness():
    spec = importlib.util.spec_from_file_location("qa001_harness", HARNESS_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _strip_comments_keep_strings(text):
    return re.sub(r'"(?:\\.|[^"\\])*"|#.*', lambda m: m.group() if m.group().startswith('"') else "", text)


def _parse_blocks(text):
    """Parse top-level `key = { ... }` blocks into (key, body, full_text) tuples."""
    cleaned = _strip_comments_keep_strings(text)
    blocks = []
    pos = 0
    length = len(cleaned)
    while pos < length:
        match = re.search(r"([A-Za-z0-9_.:?-]+)\s*=\s*\{", cleaned[pos:])
        if not match:
            break
        key = match.group(1)
        start = pos + match.start()
        brace_open = pos + match.end() - 1
        depth = 0
        end = None
        i = brace_open
        while i < length:
            ch = cleaned[i]
            if ch == '"':
                i += 1
                while i < length and cleaned[i] != '"':
                    if cleaned[i] == "\\":
                        i += 1
                    i += 1
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = i
                    break
            i += 1
        if end is None:
            raise ValueError(f"Unclosed block for {key}")
        body = cleaned[brace_open + 1:end]
        blocks.append((key, body, cleaned[start:end + 1]))
        pos = end + 1
    return blocks


def _direct_blocks(block_body, target_key):
    return [body for key, body, _ in _parse_blocks(block_body) if key == target_key]


def _has_direct_leave_guard(block_body):
    for key, body, _ in _parse_blocks(block_body):
        if key == "NOT" and re.fullmatch(
            r"\s*has_variable\s*=\s*used_leave_nationalversammlung_button_var\s*", body
        ):
            return True
    return False


def _option_b_missing_top_level(option_body):
    missing = []
    direct = _parse_blocks(option_body)
    has_modifier = any(
        key == "add_modifier" and re.search(r"\bname\s*=\s*paulskirchenverfassung_modifier\b", body)
        for key, body, _ in direct
    )
    if not has_modifier:
        missing.append("paulskirchenverfassung_modifier")
    has_reichstag_vars = any(
        key == "custom_tooltip" and re.search(r"\bger_set_der_reichstag_variables\s*=\s*yes\b", body)
        for key, body, _ in direct
    )
    if not has_reichstag_vars:
        missing.append("ger_set_der_reichstag_variables")
    has_incorporated = any(
        key in {"custom_tooltip", "hidden_effect"}
        and re.search(r"\bset_state_type\s*=\s*incorporated\b", body)
        for key, body, _ in direct
    )
    if not has_incorporated:
        missing.append("set_state_type=incorporated")
    has_je = any(
        key == "add_journal_entry" and re.search(r"\btype\s*=\s*der_reichstag\b", body)
        for key, body, _ in direct
    )
    if not has_je:
        missing.append("add_journal_entry:der_reichstag")
    has_ger2 = any(
        key == "trigger_event" and re.search(r"\bid\s*=\s*joi_flavor_ger\.2\b", body)
        for key, body, _ in direct
    )
    if not has_ger2:
        missing.append("trigger_event:joi_flavor_ger.2")
    return missing


def _iter_every_country_blocks(block_body):
    for key, body, full in _parse_blocks(block_body):
        if key == "every_country":
            yield body, full
        yield from _iter_every_country_blocks(body)


def _check_leave_guards(events_text):
    errors = []
    guarded_broadcasts = 0
    untouched_other = 0
    broadcast_ids = set(range(7, 20)) | {21}
    for ev_num in (*range(7, 20), 21):
        ev_body = definition(events_text, f"joi_flavor_expand.{ev_num}")
        triggers = _direct_blocks(ev_body, "trigger")
        if len(triggers) != 1:
            errors.append(f"joi_flavor_expand.{ev_num}: expected 1 top-level trigger")
            continue
        if not _has_direct_leave_guard(triggers[0]):
            errors.append(f"joi_flavor_expand.{ev_num}: missing top-level leave guard in trigger")
        for ec_body, _ in _iter_every_country_blocks(ev_body):
            targets = [
                int(num)
                for num in re.findall(
                    r"trigger_event\s*=\s*\{\s*id\s*=\s*joi_flavor_expand\.(\d+)\s*\}",
                    ec_body,
                )
            ]
            matched_broadcasts = [num for num in targets if num in broadcast_ids]
            limits = _direct_blocks(ec_body, "limit")
            has_guard = bool(limits) and _has_direct_leave_guard(limits[0])
            if matched_broadcasts:
                guarded_broadcasts += 1
                if not has_guard:
                    joined = ",".join(f".{num}" for num in matched_broadcasts)
                    errors.append(
                        f"joi_flavor_expand.{ev_num}: broadcast to {joined} missing leave guard"
                    )
            else:
                untouched_other += 1
                if "used_leave_nationalversammlung_button_var" in ec_body:
                    target = ",".join(f".{num}" for num in targets) if targets else "non-broadcast"
                    errors.append(
                        f"joi_flavor_expand.{ev_num}: unexpected leave guard on {target} every_country"
                    )
    return errors, guarded_broadcasts, untouched_other


def _check_prohibition_invalid_guard(je_body):
    for outcome in _direct_blocks(je_body, "outcome"):
        flags = _direct_blocks(outcome, "flags")
        if not any("invalid_outcome" in flag_body for flag_body in flags):
            continue
        triggers = _direct_blocks(outcome, "trigger")
        if len(triggers) != 1:
            return False
        ors = _direct_blocks(triggers[0], "OR")
        if len(ors) != 1:
            return False
        return bool(re.search(r"\bhas_variable\s*=\s*prohibition_removed_var\b", ors[0]))
    return False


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

    def test_expand_4_option_a_and_b_ast_symmetry(self):
        expand_path = MOD / "events/joi_flavor_expand.txt"
        raw = expand_path.read_bytes()
        self.assertTrue(raw.startswith(codecs.BOM_UTF8))
        self.assertEqual(raw.count(codecs.BOM_UTF8), 1)
        text = raw.decode("utf-8-sig")
        check_script(text)
        self.assertLessEqual(len(text.splitlines()), 10000)

        event4 = definition(script(expand_path), "joi_flavor_expand.4")
        options = _direct_blocks(event4, "option")
        self.assertEqual(len(options), 2)
        opt_a, opt_b = options
        self.assertIn("name = joi_flavor_expand.4.a", opt_a)
        self.assertIn("name = joi_flavor_expand.4.b", opt_b)
        self.assertEqual(_option_b_missing_top_level(opt_a), [])
        self.assertEqual(_option_b_missing_top_level(opt_b), [])

        # Confirm none of the shared post-unification effects sit inside the crossdeutsche if-block.
        cross_ifs = [
            body
            for key, body, _ in _parse_blocks(opt_b)
            if key == "if" and "someone_unify_crossdeutsche" in body
        ]
        self.assertEqual(len(cross_ifs), 1)
        for token in (
            "paulskirchenverfassung_modifier",
            "ger_set_der_reichstag_variables",
            "set_state_type = incorporated",
            "der_reichstag",
            "joi_flavor_ger.2",
        ):
            self.assertNotIn(token, cross_ifs[0])

        # Minimal negative fixture replicating the original mis-nested option b.
        broken_opt_b = """
        name = joi_flavor_expand.4.b
        if = {
            limit = { has_variable = someone_unify_crossdeutsche }
            add_modifier = { name = paulskirchenverfassung_modifier years = -1 }
            custom_tooltip = { text = ger_event_2_1_tt ger_set_der_reichstag_variables = yes }
            hidden_effect = { every_scope_state = { set_state_type = incorporated } }
            add_journal_entry = { type = der_reichstag }
            trigger_event = { id = joi_flavor_ger.2 }
        }
        """
        self.assertEqual(len(_option_b_missing_top_level(broken_opt_b)), 5)

    def test_leave_guard_triggers_and_whitelist_broadcasts(self):
        events_text = script(MOD / "events/joi_flavor_expand.txt")
        errors, guarded_broadcasts, untouched_other = _check_leave_guards(events_text)
        self.assertEqual(errors, [])
        self.assertEqual(guarded_broadcasts, 29)
        self.assertEqual(untouched_other, 10)

        # Ensure .4 annexation loops remain unguarded.
        event4 = definition(events_text, "joi_flavor_expand.4")
        ev4_ecs = list(_iter_every_country_blocks(event4))
        self.assertEqual(len(ev4_ecs), 3)
        for ec_body, _ in ev4_ecs:
            self.assertNotIn("used_leave_nationalversammlung_button_var", ec_body)

        # Verify negative detection if .19->.20 war dispatch gets guarded or a broadcast loses its guard.
        mutated_missing = events_text.replace(
            "NOT = { has_variable = used_leave_nationalversammlung_button_var }\n\t\t\t\t}\n\t\t\t\ttrigger_event = { id = joi_flavor_expand.7 }",
            "}\n\t\t\t\ttrigger_event = { id = joi_flavor_expand.7 }",
            1,
        )
        self.assertNotEqual(mutated_missing, events_text)
        mutated_errors, _, _ = _check_leave_guards(mutated_missing)
        self.assertTrue(any("broadcast to .7 missing leave guard" in err for err in mutated_errors))

        mutated_war = events_text.replace(
            "country_rank >= rank_value:great_power\n\t\t\t\t\t}\n\t\t\t\t}\n\t\t\t\ttrigger_event = { id = joi_flavor_expand.20 }",
            "country_rank >= rank_value:great_power\n\t\t\t\t\t}\n\t\t\t\t\tNOT = { has_variable = used_leave_nationalversammlung_button_var }\n\t\t\t\t}\n\t\t\t\ttrigger_event = { id = joi_flavor_expand.20 }",
            1,
        )
        self.assertNotEqual(mutated_war, events_text)
        war_errors, _, _ = _check_leave_guards(mutated_war)
        self.assertTrue(any("unexpected leave guard on .20" in err for err in war_errors))

    def test_expand_23_gbr_scope_ubd_opt_and_rank_5(self):
        expand_text = script(MOD / "events/joi_flavor_expand.txt")
        ev23 = definition(expand_text, "joi_flavor_expand.23")
        imm23 = _direct_blocks(ev23, "immediate")
        self.assertEqual(len(imm23), 1)
        self.assertRegex(imm23[0], r"\bsave_scope_as\s*=\s*GBR_scope\b")

        self.assertNotRegex(expand_text, r"c:UBD\s*=\s*THIS")
        self.assertEqual(len(re.findall(r"NOT\s*=\s*\{\s*c:UBD\s*\?=\s*THIS\s*\}", expand_text)), 38)
        self.assertNotIn("rank_value:minor_power", expand_text)
        self.assertEqual(len(re.findall(r"country_rank\s*<\s*rank_value:major_power", expand_text)), 15)

        journal_path = MOD / "common/journal_entries/expand_journal.txt"
        raw = journal_path.read_bytes()
        self.assertTrue(raw.startswith(codecs.BOM_UTF8))
        self.assertEqual(raw.count(codecs.BOM_UTF8), 1)
        check_script(raw.decode("utf-8-sig"))
        je = definition(script(journal_path), "deutsch_frankfurter_nationalversammlung")
        complete_outcome = [
            outcome
            for outcome in _direct_blocks(je, "outcome")
            if "joi_flavor_expand.4" in outcome
        ]
        self.assertEqual(len(complete_outcome), 1)
        effect = _direct_blocks(complete_outcome[0], "effect")[0]
        self.assertEqual(
            effect.count("set_variable = deutsch_frankfurter_nationalversammlung_journal_has_finish_var"),
            1,
        )


class SupremeCourtTests(unittest.TestCase):
    def test_initial_authority_idempotent_lock(self):
        usa_path = MOD / "common/journal_entries/united_states.txt"
        raw = usa_path.read_bytes()
        self.assertTrue(raw.startswith(codecs.BOM_UTF8))
        self.assertEqual(raw.count(codecs.BOM_UTF8), 1)
        text = raw.decode("utf-8-sig")
        check_script(text)

        je = definition(script(usa_path), "supreme_court")
        immediate = _direct_blocks(je, "immediate")
        self.assertEqual(len(immediate), 1)
        self.assertNotIn("real_supreme_court_authority add = var:supreme_court_authority", immediate[0])
        self.assertNotIn("supreme_court_initial_authority_applied_var", immediate[0])

        weekly = _direct_blocks(je, "on_weekly_pulse")
        self.assertEqual(len(weekly), 1)
        effects = _direct_blocks(weekly[0], "effect")
        self.assertEqual(len(effects), 1)
        ifs = _direct_blocks(effects[0], "if")
        self.assertEqual(len(ifs), 1)
        if_body = ifs[0]
        limits = _direct_blocks(if_body, "limit")
        self.assertEqual(len(limits), 1)
        limit_body = limits[0]
        self.assertRegex(limit_body, r"\bgame_date\s*<=\s*1836\.1\.8\b")
        self.assertRegex(limit_body, r"\bhas_variable\s*=\s*supreme_court_authority\b")
        self.assertRegex(
            limit_body,
            r"NOT\s*=\s*\{\s*has_variable\s*=\s*supreme_court_initial_authority_applied_var\s*\}",
        )
        self.assertRegex(
            if_body,
            r"change_variable\s*=\s*\{\s*name\s*=\s*real_supreme_court_authority\s+add\s*=\s*var:supreme_court_authority\s*\}",
        )
        self.assertRegex(if_body, r"\bset_variable\s*=\s*supreme_court_initial_authority_applied_var\b")

    def test_prohibition_invalidates_when_removed(self):
        prohib_path = MOD / "common/journal_entries/01_prohibition_laws.txt"
        raw = prohib_path.read_bytes()
        self.assertTrue(raw.startswith(codecs.BOM_UTF8))
        self.assertEqual(raw.count(codecs.BOM_UTF8), 1)
        check_script(raw.decode("utf-8-sig"))

        je = definition(script(prohib_path), "REPLACE_OR_CREATE:je_prohibition")
        self.assertTrue(_check_prohibition_invalid_guard(je))

        broken_je = """
        outcome = {
            flags = { hidden invalid_outcome }
            trigger = {
                OR = {
                    ig:ig_devout = { has_modifier = rejected_prohibition_modifier }
                    ig:ig_intelligentsia = { has_modifier = rejected_prohibition_modifier }
                }
            }
        }
        """
        self.assertFalse(_check_prohibition_invalid_guard(broken_je))


class Wave2HardeningTests(unittest.TestCase):
    def test_zaibatsu_script_value_uses_block_replace_or_create(self):
        path = MOD / "common/script_values/joi_flavor_values.txt"
        raw = path.read_bytes()
        self.assertTrue(raw.startswith(codecs.BOM_UTF8))
        self.assertEqual(raw.count(codecs.BOM_UTF8), 1)
        text = script(path)
        self.assertNotRegex(text, r"(?m)^REPLACE:je_zaibatsu_complete_fraction_threshold\s*=")
        block = definition(text, "REPLACE_OR_CREATE:je_zaibatsu_complete_fraction_threshold")
        self.assertRegex(block, r"\bvalue\s*=\s*0\.15\b")

    def test_ottoman_unused_vars_removed_and_eastern_crisis_tooltip_aligned(self):
        je_path = MOD / "common/journal_entries/ottoman_empire.txt"
        je_text = script(je_path)
        self.assertNotIn("completed_sick_man_economic_je", je_text)
        self.assertNotIn("completed_sick_man_railways_je", je_text)

        tur_events = script(MOD / "events/joi_flavor_tur_01_reform_conquest.txt")
        matched = False
        for _, if_body, _ in _iter_blocks(tur_events, "if"):
            if "show_as_tooltip" in if_body and "je_great_eastern_crisis" in if_body:
                limits = _direct_blocks(if_body, "limit")
                self.assertEqual(len(limits), 1)
                self.assertRegex(limits[0], r"\bc:TUR\s*\?=\s*this\b")
                self.assertRegex(limits[0], r"\bhas_dlc_feature\s*=\s*ip3_content\b")
                self.assertRegex(
                    limits[0],
                    r"NOT\s*=\s*\{\s*has_global_variable\s*=\s*eastern_crisis_happened\s*\}",
                )
                matched = True
        self.assertTrue(matched, "Missing show_as_tooltip guard for je_great_eastern_crisis")

    def test_eu_and_france_scope_and_guard_hardening(self):
        ger_events = script(MOD / "events/joi_flavor_ger.txt")
        ger13 = definition(ger_events, "joi_flavor_ger.13")
        imm13 = _direct_blocks(ger13, "immediate")
        self.assertEqual(len(imm13), 1)
        self.assertRegex(imm13[0], r"c:GER\s*\?=\s*\{\s*save_scope_as\s*=\s*GER_scope\s*\}")

        ger32 = definition(ger_events, "joi_flavor_ger.32")
        opts32 = _direct_blocks(ger32, "option")
        opt_e = [opt for opt in opts32 if "joi_flavor_ger.32.e" in opt]
        self.assertEqual(len(opt_e), 1)
        self.assertRegex(opt_e[0], r"\bdefault_option\s*=\s*yes\b")
        self.assertRegex(opt_e[0], r"exists\s*=\s*scope:eu_leader_scope")
        self.assertRegex(opt_e[0], r"scope:eu_union_leader_scope\s*\?=\s*\{\s*is_in_power_bloc\s*=\s*yes\s*\}")

        fra_events = script(MOD / "events/joi_flavor_fra.txt")
        fra64 = definition(fra_events, "joi_flavor_fra.64")
        imm64 = _direct_blocks(fra64, "immediate")
        self.assertEqual(len(imm64), 1)
        self.assertRegex(imm64[0], r"c:FRA\s*\?=\s*\{\s*save_scope_as\s*=\s*FRA_scope\s*\}")

        triggers = script(MOD / "common/scripted_triggers/joi_germany_triggers.txt")
        eu_trigger = definition(triggers, "joi_european_union_coa_trigger")
        self.assertRegex(eu_trigger, r"\bis_in_power_bloc\s*=\s*yes\b")
        self.assertRegex(
            eu_trigger,
            r"power_bloc_leader\s*\?=\s*\{\s*has_variable\s*=\s*eu_union_bloc_founder\s*\}",
        )


def _iter_blocks(block_body, target_key):
    for key, body, full in _parse_blocks(block_body):
        if key == target_key:
            yield key, body, full
        yield from _iter_blocks(body, target_key)


class HarnessTests(unittest.TestCase):
    def test_emit_temp_mod_and_path_guards(self):
        harness = _load_harness()
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "qa001_overlay"
            result = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(HARNESS_PATH), "--emit-temp-mod", str(out_dir), "--json"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual(payload["status"], "EMITTED")
            self.assertEqual(payload["mod_id"], "vc_qa001_harness")
            self.assertNotIn(str(Path.home()), result.stdout)

            meta = json.loads((out_dir / ".metadata/metadata.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["id"], "vc_qa001_harness")

            dec_raw = (out_dir / "common/decisions/qa001_harness_decisions.txt").read_bytes()
            self.assertTrue(dec_raw.startswith(codecs.BOM_UTF8))
            self.assertEqual(dec_raw.count(codecs.BOM_UTF8), 1)
            dec_text = dec_raw.decode("utf-8-sig")
            check_script(dec_text)
            for marker in (
                "usa_je_prohibition_terminated",
                "frankfurt_4b_monarchy_48_50",
                "frankfurt_4b_republic_515_4625",
                "frankfurt_war_19_to_20",
            ):
                self.assertIn(marker, dec_text)

            for lang in ("english", "simp_chinese"):
                loc_raw = (out_dir / f"localization/{lang}/qa001_harness_l_{lang}.yml").read_bytes()
                check_localization(loc_raw, lang)

            # Re-emitting into the same harness directory is allowed.
            again = harness.emit_temp_mod(out_dir)
            self.assertEqual(again["status"], "EMITTED")

            # Refusing non-empty unrelated directory.
            other_dir = Path(tmp) / "unrelated"
            other_dir.mkdir()
            (other_dir / "keep.txt").write_text("keep", encoding="utf-8")
            with self.assertRaises(ValueError):
                harness.emit_temp_mod(other_dir)

        # Refusing repository / vc directory via direct API.
        with self.assertRaises(ValueError):
            harness.emit_temp_mod(ROOT / "vc")

    def test_check_log_pass_fail_info_only_and_redaction(self):
        harness = _load_harness()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            pass_log = tmp_dir / "debug_pass.log"
            pass_log.write_text(
                "\n".join([
                    "QA001_CHECK|usa_initial_authority|PASS|authority=12_and_lock_set",
                    "QA001_CHECK|usa_prohibition_repeal|PASS|repealed_clean_je_closed_authority_20",
                    "QA001_CHECK|frankfurt_4b_no_crossdeutsche|PASS|modifier_reichstag_set_and_tie_no_flip",
                    "QA001_CHECK|frankfurt_leave_guard|PASS|no_new_expand_event_vars_on_left_countries",
                ]),
                encoding="utf-8",
            )
            clean_err = tmp_dir / "error_clean.log"
            clean_err.write_text("[12:00:00] unrelated warning", encoding="utf-8")
            code, report = harness.check_log(pass_log, error_log_path=clean_err)
            self.assertEqual(code, 0)
            self.assertEqual(report["status"], "PASS")
            self.assertEqual(report["scoped_error_hits"], 0)

            # Minimal counterexample: INFO-only log with empty --require must still exit non-zero.
            info_log = tmp_dir / "debug_info_only.log"
            info_log.write_text(
                "QA001_CHECK|usa_prohibition_setup|INFO|triggered_joi_flavor_usa_26\n",
                encoding="utf-8",
            )
            code, report = harness.check_log(info_log, required_cases=())
            self.assertEqual(code, 1)
            self.assertEqual(report["status"], "NO_PASS_MARKERS_FOUND")

            cli_info = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(HARNESS_PATH), "--check-log", str(info_log), "--require"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(cli_info.returncode, 1)
            self.assertIn("NO_PASS_MARKERS_FOUND", cli_info.stdout)

            # Minimal counterexample: FAIL overrides PASS on the same case.
            mixed_log = tmp_dir / "debug_mixed.log"
            mixed_log.write_text(
                "\n".join([
                    "QA001_CHECK|usa_initial_authority|PASS|first",
                    "QA001_CHECK|usa_initial_authority|FAIL|C:\\Users\\alice\\Documents\\debug.log double_pulse",
                    "QA001_CHECK|usa_prohibition_repeal|PASS|ok",
                    "QA001_CHECK|frankfurt_4b_no_crossdeutsche|PASS|ok",
                    "QA001_CHECK|frankfurt_leave_guard|PASS|ok",
                ]),
                encoding="utf-8",
            )
            code, report = harness.check_log(mixed_log)
            self.assertEqual(code, 1)
            self.assertEqual(report["status"], "FAIL")
            self.assertEqual(report["failed_cases"], ["usa_initial_authority"])
            self.assertNotIn("alice", json.dumps(report))
            self.assertIn("<USER_HOME>", json.dumps(report))

            # Minimal counterexample: empty log never passes silently.
            empty_log = tmp_dir / "debug_empty.log"
            empty_log.write_text("no harness markers here\n", encoding="utf-8")
            code, report = harness.check_log(empty_log)
            self.assertEqual(code, 1)
            self.assertEqual(report["status"], "NO_CHECK_MARKERS_FOUND")

            # Minimal counterexample: missing required case.
            partial_log = tmp_dir / "debug_partial.log"
            partial_log.write_text(
                "QA001_CHECK|usa_initial_authority|PASS|authority=12\n",
                encoding="utf-8",
            )
            code, report = harness.check_log(partial_log)
            self.assertEqual(code, 1)
            self.assertIn("frankfurt_leave_guard", report["missing_required"])

            # Minimal counterexample: scoped error.log hit fails even with passing debug markers.
            bad_err = tmp_dir / "error_bad.log"
            bad_err.write_text(
                "[12:01:00] Script error in joi_flavor_expand.txt at C:\\Users\\bob\\mod",
                encoding="utf-8",
            )
            code, report = harness.check_log(pass_log, error_log_path=bad_err)
            self.assertEqual(code, 1)
            self.assertEqual(report["scoped_error_hits"], 1)
            self.assertNotIn("bob", json.dumps(report))
