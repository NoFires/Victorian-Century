"""Isolated QA-001 verification harness (stdlib only).

Generates a minimal overlay mod in an external temporary directory for
controlled Victoria 3 1.15.3 verification, and parses QA001_CHECK markers
from logs with user-path redaction.
"""

from __future__ import annotations

import argparse
import codecs
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
HARNESS_MOD_ID = "vc_qa001_harness"
DEFAULT_REQUIRED_CASES = (
    "usa_initial_authority",
    "usa_prohibition_repeal",
    "frankfurt_4b_no_crossdeutsche",
    "frankfurt_leave_guard",
)
EXTENDED_REQUIRED_CASES = DEFAULT_REQUIRED_CASES + (
    "usa_je_prohibition_terminated",
    "frankfurt_4b_monarchy_48_50",
    "frankfurt_4b_republic_515_4625",
    "frankfurt_war_19_to_20",
)
FRANKFURT_EVENT_VARS = tuple(f"frankfurter_event_{n}_var" for n in range(2, 16))
CHECK_LINE_RE = re.compile(
    r"QA001_CHECK\|(?P<case>[a-z0-9_]+)\|(?P<status>PASS|FAIL|INFO)\|(?P<detail>[^\r\n]*)"
)
ERROR_SCOPE_RE = re.compile(
    r"(?:joi_flavor_expand|joi_flavor_usa|united_states\.txt|supreme_court|"
    r"01_prohibition_laws\.txt|expand_journal\.txt|qa001_harness|"
    r"used_leave_nationalversammlung_button_var|"
    r"supreme_court_initial_authority_applied_var)",
    re.IGNORECASE,
)
ABS_USER_PATH_RE = re.compile(
    r"(?:[A-Za-z]:[\\/]+Users[\\/]+[^\\/\s:\"']+|/(?:home|Users)/[^/\s:\"']+)",
    re.IGNORECASE,
)


def redact_text(value: str) -> str:
    """Redact local user home and repository absolute paths from output."""
    text = str(value)
    home_variants = {str(Path.home()), Path.home().as_posix()}
    repo_variants = {str(REPO_ROOT), REPO_ROOT.as_posix()}
    for token in sorted(repo_variants, key=len, reverse=True):
        text = text.replace(token, "<REPO>")
    for token in sorted(home_variants, key=len, reverse=True):
        text = text.replace(token, "<USER_HOME>")
    text = ABS_USER_PATH_RE.sub("<USER_HOME>", text)
    return text


def _validate_external_dir(target: Path) -> Path:
    resolved = target.expanduser().resolve()
    repo_resolved = REPO_ROOT.resolve()
    if resolved == repo_resolved or repo_resolved in resolved.parents:
        raise ValueError(
            "Refusing to emit harness mod inside repository or vc/: "
            f"{redact_text(str(resolved))}"
        )
    if (resolved / "victoria3.exe").exists() or (
        (resolved / "game").is_dir() and (resolved / "launcher").is_dir()
    ):
        raise ValueError(
            "Refusing to emit harness mod into a Victoria 3 installation directory: "
            f"{redact_text(str(resolved))}"
        )
    if resolved.exists():
        if not resolved.is_dir():
            raise ValueError(f"Target path is not a directory: {redact_text(str(resolved))}")
        existing_entries = list(resolved.iterdir())
        if existing_entries:
            meta_file = resolved / ".metadata" / "metadata.json"
            if not meta_file.is_file():
                raise ValueError(
                    "Target directory is not empty and is not an existing QA-001 harness: "
                    f"{redact_text(str(resolved))}"
                )
            try:
                meta = json.loads(meta_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise ValueError(
                    f"Existing metadata.json is unreadable: {redact_text(str(exc))}"
                ) from exc
            if meta.get("id") != HARNESS_MOD_ID:
                raise ValueError(
                    "Refusing to overwrite non-harness directory with different mod id."
                )
    return resolved


def _build_decisions_script() -> str:
    snapshot_lines = []
    guard_clauses = []
    for var in FRANKFURT_EVENT_VARS:
        pre_var = f"qa001_pre_{var}"
        snapshot_lines.append(
            f"\t\t\tif = {{\n"
            f"\t\t\t\tlimit = {{ has_variable = {var} }}\n"
            f"\t\t\t\tset_variable = {pre_var}\n"
            f"\t\t\t}}"
        )
        guard_clauses.append(
            f"\t\t\t\t\tAND = {{\n"
            f"\t\t\t\t\t\thas_variable = {var}\n"
            f"\t\t\t\t\t\tNOT = {{ has_variable = {pre_var} }}\n"
            f"\t\t\t\t\t}}"
        )
    snapshots = "\n".join(snapshot_lines)
    guards = "\n".join(guard_clauses)
    return f"""qa001_check_usa_initial_authority = {{
\tis_shown = {{
\t\tis_player = yes
\t\tc:USA ?= THIS
\t}}
\tpossible = {{
\t\tgame_date >= 1836.1.15
\t\thas_journal_entry = supreme_court
\t}}
\twhen_taken = {{
\t\tif = {{
\t\t\tlimit = {{
\t\t\t\thas_variable = real_supreme_court_authority
\t\t\t\tvar:real_supreme_court_authority = 12
\t\t\t\thas_variable = supreme_court_initial_authority_applied_var
\t\t\t}}
\t\t\tdebug_log = "QA001_CHECK|usa_initial_authority|PASS|authority=12_and_lock_set"
\t\t}}
\t\telse = {{
\t\t\tif = {{
\t\t\t\tlimit = {{
\t\t\t\t\thas_variable = real_supreme_court_authority
\t\t\t\t\tvar:real_supreme_court_authority = 24
\t\t\t\t}}
\t\t\t\tdebug_log = "QA001_CHECK|usa_initial_authority|FAIL|double_pulse_authority_24"
\t\t\t}}
\t\t\telse = {{
\t\t\t\tdebug_log = "QA001_CHECK|usa_initial_authority|FAIL|unexpected_authority_or_missing_lock"
\t\t\t}}
\t\t}}
\t}}
\tai_chance = {{
\t\tvalue = 0
\t}}
}}

qa001_setup_usa_prohibition_chain = {{
\tis_shown = {{
\t\tis_player = yes
\t\tc:USA ?= THIS
\t}}
\tpossible = {{
\t\thas_journal_entry = supreme_court
\t\tNOT = {{ has_variable = prohibition_has_done }}
\t}}
\twhen_taken = {{
\t\tif = {{
\t\t\tlimit = {{ NOT = {{ has_technology_researched = anarchism }} }}
\t\t\tadd_technology_researched = anarchism
\t\t}}
\t\ttrigger_event = {{ id = joi_flavor_usa.26 }}
\t\tdebug_log = "QA001_CHECK|usa_prohibition_setup|INFO|triggered_joi_flavor_usa_26"
\t}}
\tai_chance = {{
\t\tvalue = 0
\t}}
}}

qa001_step_usa_fire_amendment_30 = {{
\tis_shown = {{
\t\tis_player = yes
\t\tc:USA ?= THIS
\t}}
\tpossible = {{
\t\thas_variable = set_prohibition_var
\t\tNOT = {{ has_variable = pass_19th_amendments }}
\t}}
\twhen_taken = {{
\t\ttrigger_event = {{ id = joi_flavor_usa.30 }}
\t\tdebug_log = "QA001_CHECK|usa_amendment_30|INFO|triggered_joi_flavor_usa_30"
\t}}
\tai_chance = {{
\t\tvalue = 0
\t}}
}}

qa001_step_usa_fire_amendment_31 = {{
\tis_shown = {{
\t\tis_player = yes
\t\tc:USA ?= THIS
\t}}
\tpossible = {{
\t\thas_variable = set_prohibition_var
\t\thas_variable = supreme_court_19_active
\t\tNOT = {{ has_variable = pass_20th_amendments }}
\t}}
\twhen_taken = {{
\t\ttrigger_event = {{ id = joi_flavor_usa.31 }}
\t\tdebug_log = "QA001_CHECK|usa_amendment_31|INFO|triggered_joi_flavor_usa_31"
\t}}
\tai_chance = {{
\t\tvalue = 0
\t}}
}}

qa001_check_usa_prohibition_repeal = {{
\tis_shown = {{
\t\tis_player = yes
\t\tc:USA ?= THIS
\t}}
\tpossible = {{
\t\thas_journal_entry = supreme_court
\t}}
\twhen_taken = {{
\t\tif = {{
\t\t\tlimit = {{
\t\t\t\thas_variable = prohibition_removed_var
\t\t\t\tNOT = {{ has_variable = set_prohibition_var }}
\t\t\t\tNOT = {{ is_banning_goods = g:liquor }}
\t\t\t\tNOT = {{ has_modifier = liqour_ban_authority }}
\t\t\t\tNOT = {{ has_journal_entry = je_prohibition }}
\t\t\t\thas_law_or_variant = law_type:law_womens_suffrage
\t\t\t\thas_variable = real_supreme_court_authority
\t\t\t\tvar:real_supreme_court_authority <= 20
\t\t\t}}
\t\t\tif = {{
\t\t\t\tlimit = {{ var:real_supreme_court_authority = 20 }}
\t\t\t\tdebug_log = "QA001_CHECK|usa_prohibition_repeal|PASS|repealed_clean_je_closed_authority_20"
\t\t\t}}
\t\t\telse = {{
\t\t\t\tdebug_log = "QA001_CHECK|usa_prohibition_repeal|PASS|repealed_clean_je_closed_authority_lte_20_partial_jump"
\t\t\t}}
\t\t}}
\t\telse = {{
\t\t\tif = {{
\t\t\t\tlimit = {{ has_journal_entry = je_prohibition }}
\t\t\t\tdebug_log = "QA001_CHECK|usa_prohibition_repeal|FAIL|je_prohibition_still_active"
\t\t\t}}
\t\t\telse = {{
\t\t\t\tdebug_log = "QA001_CHECK|usa_prohibition_repeal|FAIL|repeal_postcondition_or_authority_overflow"
\t\t\t}}
\t\t}}
\t}}
\tai_chance = {{
\t\tvalue = 0
\t}}
}}

qa001_check_usa_je_prohibition_terminated = {{
\tis_shown = {{
\t\tis_player = yes
\t\tc:USA ?= THIS
\t}}
\tpossible = {{
\t\thas_variable = prohibition_removed_var
\t}}
\twhen_taken = {{
\t\tif = {{
\t\t\tlimit = {{ NOT = {{ has_journal_entry = je_prohibition }} }}
\t\t\tdebug_log = "QA001_CHECK|usa_je_prohibition_terminated|PASS|je_prohibition_invalidated_after_repeal"
\t\t}}
\t\telse = {{
\t\t\tdebug_log = "QA001_CHECK|usa_je_prohibition_terminated|FAIL|je_prohibition_remained_active_after_repeal"
\t\t}}
\t}}
\tai_chance = {{
\t\tvalue = 0
\t}}
}}

qa001_setup_frankfurt_4b_no_crossdeutsche = {{
\tis_shown = {{
\t\tis_player = yes
\t\tOR = {{
\t\t\tcountry_has_primary_culture = cu:north_german
\t\t\tcountry_has_primary_culture = cu:south_german
\t\t}}
\t}}
\tpossible = {{
\t\tNOT = {{ exists = c:AUS }}
\t\towns_entire_state_region = STATE_AUSTRIA
\t}}
\twhen_taken = {{
\t\tremove_variable = someone_unify_crossdeutsche
\t\tset_variable = {{ name = frankfurter_republic_var value = 49 }}
\t\tset_variable = {{ name = frankfurter_monarchy_var value = 49 }}
\t\ttrigger_event = {{ id = joi_flavor_expand.4 }}
\t\tdebug_log = "QA001_CHECK|frankfurt_4b_setup|INFO|triggered_expand_4_tie_49_49_no_crossdeutsche"
\t}}
\tai_chance = {{
\t\tvalue = 0
\t}}
}}

qa001_check_frankfurt_4b_no_crossdeutsche = {{
\tis_shown = {{
\t\tis_player = yes
\t\thas_variable = paulskirchenverfassung_success_option_b_var
\t}}
\tpossible = {{
\t\thas_variable = paulskirchenverfassung_success_option_b_var
\t}}
\twhen_taken = {{
\t\tif = {{
\t\t\tlimit = {{
\t\t\t\tNOT = {{ has_variable = someone_unify_crossdeutsche }}
\t\t\t\thas_modifier = paulskirchenverfassung_modifier
\t\t\t\thas_journal_entry = der_reichstag
\t\t\t\tNOT = {{ has_law_or_variant = law_type:law_parliamentary_republic }}
\t\t\t}}
\t\t\tdebug_log = "QA001_CHECK|frankfurt_4b_no_crossdeutsche|PASS|modifier_reichstag_set_and_tie_no_flip"
\t\t}}
\t\telse = {{
\t\t\tdebug_log = "QA001_CHECK|frankfurt_4b_no_crossdeutsche|FAIL|missing_modifier_or_reichstag_or_unexpected_republic"
\t\t}}
\t}}
\tai_chance = {{
\t\tvalue = 0
\t}}
}}

qa001_setup_frankfurt_4b_monarchy_48_50 = {{
\tis_shown = {{
\t\tis_player = yes
\t\tOR = {{
\t\t\tcountry_has_primary_culture = cu:north_german
\t\t\tcountry_has_primary_culture = cu:south_german
\t\t}}
\t}}
\tpossible = {{
\t\tNOT = {{ exists = c:AUS }}
\t\towns_entire_state_region = STATE_AUSTRIA
\t}}
\twhen_taken = {{
\t\tremove_variable = someone_unify_crossdeutsche
\t\tset_variable = {{ name = frankfurter_republic_var value = 48 }}
\t\tset_variable = {{ name = frankfurter_monarchy_var value = 50 }}
\t\ttrigger_event = {{ id = joi_flavor_expand.4 }}
\t\tdebug_log = "QA001_CHECK|frankfurt_4b_monarchy_setup|INFO|triggered_expand_4_monarchy_48_50"
\t}}
\tai_chance = {{
\t\tvalue = 0
\t}}
}}

qa001_check_frankfurt_4b_monarchy_48_50 = {{
\tis_shown = {{
\t\tis_player = yes
\t\thas_variable = paulskirchenverfassung_success_option_b_var
\t}}
\tpossible = {{
\t\thas_variable = paulskirchenverfassung_success_option_b_var
\t}}
\twhen_taken = {{
\t\tif = {{
\t\t\tlimit = {{
\t\t\t\tNOT = {{ has_variable = someone_unify_crossdeutsche }}
\t\t\t\thas_modifier = paulskirchenverfassung_modifier
\t\t\t\thas_journal_entry = der_reichstag
\t\t\t\tNOT = {{ has_law_or_variant = law_type:law_parliamentary_republic }}
\t\t\t}}
\t\t\tdebug_log = "QA001_CHECK|frankfurt_4b_monarchy_48_50|PASS|monarchy_48_50_no_flip_with_reichstag"
\t\t}}
\t\telse = {{
\t\t\tdebug_log = "QA001_CHECK|frankfurt_4b_monarchy_48_50|FAIL|monarchy_48_50_unexpected_state"
\t\t}}
\t}}
\tai_chance = {{
\t\tvalue = 0
\t}}
}}

qa001_setup_frankfurt_4b_republic_515_4625 = {{
\tis_shown = {{
\t\tis_player = yes
\t\tOR = {{
\t\t\tcountry_has_primary_culture = cu:north_german
\t\t\tcountry_has_primary_culture = cu:south_german
\t\t}}
\t}}
\tpossible = {{
\t\tNOT = {{ exists = c:AUS }}
\t\towns_entire_state_region = STATE_AUSTRIA
\t}}
\twhen_taken = {{
\t\tremove_variable = someone_unify_crossdeutsche
\t\tset_variable = {{ name = frankfurter_republic_var value = 51.5 }}
\t\tset_variable = {{ name = frankfurter_monarchy_var value = 46.25 }}
\t\ttrigger_event = {{ id = joi_flavor_expand.4 }}
\t\tdebug_log = "QA001_CHECK|frankfurt_4b_republic_setup|INFO|triggered_expand_4_republic_51_5_46_25"
\t}}
\tai_chance = {{
\t\tvalue = 0
\t}}
}}

qa001_check_frankfurt_4b_republic_515_4625 = {{
\tis_shown = {{
\t\tis_player = yes
\t\thas_variable = paulskirchenverfassung_success_option_b_var
\t}}
\tpossible = {{
\t\thas_variable = paulskirchenverfassung_success_option_b_var
\t}}
\twhen_taken = {{
\t\tif = {{
\t\t\tlimit = {{
\t\t\t\tNOT = {{ has_variable = someone_unify_crossdeutsche }}
\t\t\t\thas_modifier = paulskirchenverfassung_modifier
\t\t\t\thas_journal_entry = der_reichstag
\t\t\t\thas_law_or_variant = law_type:law_parliamentary_republic
\t\t\t}}
\t\t\tdebug_log = "QA001_CHECK|frankfurt_4b_republic_515_4625|PASS|republic_flipped_with_reichstag"
\t\t}}
\t\telse = {{
\t\t\tdebug_log = "QA001_CHECK|frankfurt_4b_republic_515_4625|FAIL|republic_515_4625_missing_law_or_reichstag"
\t\t}}
\t}}
\tai_chance = {{
\t\tvalue = 0
\t}}
}}

qa001_snapshot_frankfurt_left_countries = {{
\tis_shown = {{
\t\tis_player = yes
\t\tOR = {{
\t\t\tcountry_has_primary_culture = cu:north_german
\t\t\tcountry_has_primary_culture = cu:south_german
\t\t}}
\t}}
\tpossible = {{
\t\tany_country = {{
\t\t\thas_variable = used_leave_nationalversammlung_button_var
\t\t}}
\t}}
\twhen_taken = {{
\t\tevery_country = {{
\t\t\tlimit = {{ has_variable = used_leave_nationalversammlung_button_var }}
\t\t\tset_variable = qa001_left_snapshot_var
{snapshots}
\t\t}}
\t\tdebug_log = "QA001_CHECK|frankfurt_leave_snapshot|INFO|captured_left_country_state"
\t}}
\tai_chance = {{
\t\tvalue = 0
\t}}
}}

qa001_check_frankfurt_leave_guard = {{
\tis_shown = {{
\t\tis_player = yes
\t\tOR = {{
\t\t\tcountry_has_primary_culture = cu:north_german
\t\t\tcountry_has_primary_culture = cu:south_german
\t\t}}
\t}}
\tpossible = {{
\t\tany_country = {{
\t\t\thas_variable = qa001_left_snapshot_var
\t\t}}
\t}}
\twhen_taken = {{
\t\tif = {{
\t\t\tlimit = {{
\t\t\t\tNOT = {{
\t\t\t\t\tany_country = {{
\t\t\t\t\t\thas_variable = qa001_left_snapshot_var
\t\t\t\t\t\tOR = {{
{guards}
\t\t\t\t\t\t}}
\t\t\t\t\t}}
\t\t\t\t}}
\t\t\t}}
\t\t\tdebug_log = "QA001_CHECK|frankfurt_leave_guard|PASS|no_new_expand_event_vars_on_left_countries"
\t\t}}
\t\telse = {{
\t\t\tdebug_log = "QA001_CHECK|frankfurt_leave_guard|FAIL|left_country_received_expand_event_var"
\t\t}}
\t}}
\tai_chance = {{
\t\tvalue = 0
\t}}
}}

qa001_setup_frankfurt_war_19_left_rival = {{
\tis_shown = {{
\t\tis_player = yes
\t\tOR = {{
\t\t\tcountry_has_primary_culture = cu:north_german
\t\t\tcountry_has_primary_culture = cu:south_german
\t\t}}
\t}}
\tpossible = {{
\t\tany_country = {{
\t\t\thas_variable = used_leave_nationalversammlung_button_var
\t\t\tNOT = {{ THIS = ROOT }}
\t\t\tany_primary_culture = {{
\t\t\t\tOR = {{
\t\t\t\t\tcu:south_german = this
\t\t\t\t\tcu:north_german = this
\t\t\t\t}}
\t\t\t}}
\t\t\tOR = {{
\t\t\t\tc:PRU ?= THIS
\t\t\t\tc:AUS ?= THIS
\t\t\t\tcountry_rank >= rank_value:great_power
\t\t\t}}
\t\t}}
\t}}
\twhen_taken = {{
\t\tevery_country = {{
\t\t\tlimit = {{
\t\t\t\thas_variable = used_leave_nationalversammlung_button_var
\t\t\t\tNOT = {{ THIS = ROOT }}
\t\t\t\tany_primary_culture = {{
\t\t\t\t\tOR = {{
\t\t\t\t\t\tcu:south_german = this
\t\t\t\t\t\tcu:north_german = this
\t\t\t\t\t}}
\t\t\t\t}}
\t\t\t\tOR = {{
\t\t\t\t\tc:PRU ?= THIS
\t\t\t\t\tc:AUS ?= THIS
\t\t\t\t\tcountry_rank >= rank_value:great_power
\t\t\t\t}}
\t\t\t}}
\t\t\tset_variable = qa001_war_rival_target_var
\t\t\tif = {{
\t\t\t\tlimit = {{ has_variable = je_german_unification_idea }}
\t\t\t\tset_variable = qa001_pre_uni_idea_var
\t\t\t}}
\t\t}}
\t\tset_variable = support_grossdeutsche
\t\ttrigger_event = {{ id = joi_flavor_expand.19 }}
\t\tdebug_log = "QA001_CHECK|frankfurt_war_19_setup|INFO|triggered_expand_19_with_left_rival"
\t}}
\tai_chance = {{
\t\tvalue = 0
\t}}
}}

qa001_check_frankfurt_war_19_to_20 = {{
\tis_shown = {{
\t\tis_player = yes
\t\thas_global_variable = some_country_accept_crossdeutsche_crown
\t}}
\tpossible = {{
\t\tany_country = {{
\t\t\thas_variable = qa001_war_rival_target_var
\t\t}}
\t}}
\twhen_taken = {{
\t\tif = {{
\t\t\tlimit = {{
\t\t\t\tany_country = {{
\t\t\t\t\thas_variable = qa001_war_rival_target_var
\t\t\t\t\tNOT = {{ has_variable = qa001_pre_uni_idea_var }}
\t\t\t\t\thas_variable = je_german_unification_idea
\t\t\t\t}}
\t\t\t}}
\t\t\tdebug_log = "QA001_CHECK|frankfurt_war_19_to_20|PASS|left_rival_received_expand_20"
\t\t}}
\t\telse = {{
\t\t\tif = {{
\t\t\t\tlimit = {{
\t\t\t\t\tany_country = {{
\t\t\t\t\t\thas_variable = qa001_war_rival_target_var
\t\t\t\t\t\thas_variable = qa001_pre_uni_idea_var
\t\t\t\t\t}}
\t\t\t\t}}
\t\t\t\tdebug_log = "QA001_CHECK|frankfurt_war_19_to_20|INFO|rival_already_had_je_german_unification_idea"
\t\t\t}}
\t\t\telse = {{
\t\t\t\tdebug_log = "QA001_CHECK|frankfurt_war_19_to_20|FAIL|left_rival_did_not_receive_expand_20"
\t\t\t}}
\t\t}}
\t}}
\tai_chance = {{
\t\tvalue = 0
\t}}
}}
"""


def _build_loc(language: str) -> str:
    if language == "simp_chinese":
        entries = (
            ("qa001_check_usa_initial_authority", "QA-001 核验：美国首周法院权威"),
            ("qa001_check_usa_initial_authority_desc", "验证 real_supreme_court_authority 等于 12 且幂等锁已设立，结果写入 debug.log。"),
            ("qa001_setup_usa_prohibition_chain", "QA-001 准备：美国禁酒前置与事件 .26"),
            ("qa001_setup_usa_prohibition_chain_desc", "解锁无政府主义并触发 joi_flavor_usa.26（不篡改 13-17 修正案权威值）。"),
            ("qa001_step_usa_fire_amendment_30", "QA-001 步进：触发 joi_flavor_usa.30"),
            ("qa001_step_usa_fire_amendment_30_desc", "在已禁酒后触发第 19 修正案事件。"),
            ("qa001_step_usa_fire_amendment_31", "QA-001 步进：触发 joi_flavor_usa.31"),
            ("qa001_step_usa_fire_amendment_31_desc", "在第 19 修正案生效后触发第 20 修正案废止事件。"),
            ("qa001_check_usa_prohibition_repeal", "QA-001 核验：禁酒废止、日志终止与权威上限"),
            ("qa001_check_usa_prohibition_repeal_desc", "核验废止后禁酒标记与修正已清除、je_prohibition 已终止且权威未超 20。"),
            ("qa001_check_usa_je_prohibition_terminated", "QA-001 核验：je_prohibition 自动终止"),
            ("qa001_check_usa_je_prohibition_terminated_desc", "验证废止禁酒后 je_prohibition 不再处于活跃状态。"),
            ("qa001_setup_frankfurt_4b_no_crossdeutsche", "QA-001 准备：灭奥无大德意志平局触发 .4"),
            ("qa001_setup_frankfurt_4b_no_crossdeutsche_desc", "清除 someone_unify_crossdeutsche 并设平局基准 49/49 后触发 joi_flavor_expand.4 供选 b。"),
            ("qa001_check_frankfurt_4b_no_crossdeutsche", "QA-001 核验：法兰克福 .4b 平局结果"),
            ("qa001_check_frankfurt_4b_no_crossdeutsche_desc", "验证 paulskirchenverfassung_modifier、der_reichstag 与平局不切政体。"),
            ("qa001_setup_frankfurt_4b_monarchy_48_50", "QA-001 准备：.4b 保皇领先 48/50"),
            ("qa001_setup_frankfurt_4b_monarchy_48_50_desc", "清除 someone_unify_crossdeutsche 并设 48/50 后触发 joi_flavor_expand.4 供选 b。"),
            ("qa001_check_frankfurt_4b_monarchy_48_50", "QA-001 核验：.4b 保皇领先不切政体"),
            ("qa001_check_frankfurt_4b_monarchy_48_50_desc", "验证 48/50 下具备 modifier 与 der_reichstag 且未切换为议会共和制。"),
            ("qa001_setup_frankfurt_4b_republic_515_4625", "QA-001 准备：.4b 共和领先 51.5/46.25"),
            ("qa001_setup_frankfurt_4b_republic_515_4625_desc", "清除 someone_unify_crossdeutsche 并设 51.5/46.25 后触发 joi_flavor_expand.4 供选 b。"),
            ("qa001_check_frankfurt_4b_republic_515_4625", "QA-001 核验：.4b 共和领先切换政体"),
            ("qa001_check_frankfurt_4b_republic_515_4625_desc", "验证 51.5/46.25 下切换为议会共和制且具备 modifier 与 der_reichstag。"),
            ("qa001_snapshot_frankfurt_left_countries", "QA-001 快照：记录已离席国家状态"),
            ("qa001_snapshot_frankfurt_left_countries_desc", "在小国离席后、后续议事广播前记录当前已触发事件变量。"),
            ("qa001_check_frankfurt_leave_guard", "QA-001 核验：离席国家未收广播"),
            ("qa001_check_frankfurt_leave_guard_desc", "验证快照后已离席国家未新增 .7-.19/.21 事件变量。"),
            ("qa001_setup_frankfurt_war_19_left_rival", "QA-001 准备：.19 加冕测离席列强战书"),
            ("qa001_setup_frankfurt_war_19_left_rival_desc", "标记已离席德意志列强对手并触发 joi_flavor_expand.19 供选 a 加冕。"),
            ("qa001_check_frankfurt_war_19_to_20", "QA-001 核验：离席列强收到 .20 战书"),
            ("qa001_check_frankfurt_war_19_to_20_desc", "验证已离席德意志列强对手在 .19.a 后仍收到 joi_flavor_expand.20。"),
        )
    else:
        entries = (
            ("qa001_check_usa_initial_authority", "QA-001 Check: USA Initial Court Authority"),
            ("qa001_check_usa_initial_authority_desc", "Checks that real_supreme_court_authority equals 12 and the idempotency lock is set; logs to debug.log."),
            ("qa001_setup_usa_prohibition_chain", "QA-001 Setup: USA Prohibition Event .26"),
            ("qa001_setup_usa_prohibition_chain_desc", "Unlocks anarchism and triggers joi_flavor_usa.26 without altering amendments 13-17."),
            ("qa001_step_usa_fire_amendment_30", "QA-001 Step: Fire joi_flavor_usa.30"),
            ("qa001_step_usa_fire_amendment_30_desc", "Triggers the 19th amendment event after prohibition is active."),
            ("qa001_step_usa_fire_amendment_31", "QA-001 Step: Fire joi_flavor_usa.31"),
            ("qa001_step_usa_fire_amendment_31_desc", "Triggers the 20th amendment repeal event after the 19th amendment is active."),
            ("qa001_check_usa_prohibition_repeal", "QA-001 Check: Repeal, JE Closure & Authority Cap"),
            ("qa001_check_usa_prohibition_repeal_desc", "Verifies prohibition flags/modifiers are cleared, je_prohibition closed, and authority does not exceed 20."),
            ("qa001_check_usa_je_prohibition_terminated", "QA-001 Check: je_prohibition Auto-Terminated"),
            ("qa001_check_usa_je_prohibition_terminated_desc", "Verifies je_prohibition is no longer active after prohibition repeal."),
            ("qa001_setup_frankfurt_4b_no_crossdeutsche", "QA-001 Setup: Trigger .4 Tie Without Crossdeutsche"),
            ("qa001_setup_frankfurt_4b_no_crossdeutsche_desc", "Clears someone_unify_crossdeutsche, sets 49/49 tie snapshot, and fires joi_flavor_expand.4 for option b."),
            ("qa001_check_frankfurt_4b_no_crossdeutsche", "QA-001 Check: Frankfurt .4b Tie Result"),
            ("qa001_check_frankfurt_4b_no_crossdeutsche_desc", "Verifies paulskirchenverfassung_modifier, der_reichstag, and no republic flip on a tie."),
            ("qa001_setup_frankfurt_4b_monarchy_48_50", "QA-001 Setup: .4b Monarchy 48/50"),
            ("qa001_setup_frankfurt_4b_monarchy_48_50_desc", "Clears someone_unify_crossdeutsche, sets 48/50 snapshot, and fires joi_flavor_expand.4 for option b."),
            ("qa001_check_frankfurt_4b_monarchy_48_50", "QA-001 Check: .4b Monarchy 48/50 Result"),
            ("qa001_check_frankfurt_4b_monarchy_48_50_desc", "Verifies modifier, der_reichstag, and no republic flip under 48/50."),
            ("qa001_setup_frankfurt_4b_republic_515_4625", "QA-001 Setup: .4b Republic 51.5/46.25"),
            ("qa001_setup_frankfurt_4b_republic_515_4625_desc", "Clears someone_unify_crossdeutsche, sets 51.5/46.25 snapshot, and fires joi_flavor_expand.4 for option b."),
            ("qa001_check_frankfurt_4b_republic_515_4625", "QA-001 Check: .4b Republic 51.5/46.25 Result"),
            ("qa001_check_frankfurt_4b_republic_515_4625_desc", "Verifies parliamentary republic flip plus modifier and der_reichstag under 51.5/46.25."),
            ("qa001_snapshot_frankfurt_left_countries", "QA-001 Snapshot: Left Frankfurt Countries"),
            ("qa001_snapshot_frankfurt_left_countries_desc", "Snapshots existing expand event variables on countries that already left the assembly."),
            ("qa001_check_frankfurt_leave_guard", "QA-001 Check: Left Countries Received No Broadcast"),
            ("qa001_check_frankfurt_leave_guard_desc", "Verifies left countries gained no new .7-.19/.21 event variables after the snapshot."),
            ("qa001_setup_frankfurt_war_19_left_rival", "QA-001 Setup: .19 Crown vs Left Rival"),
            ("qa001_setup_frankfurt_war_19_left_rival_desc", "Marks a left German great-power rival and fires joi_flavor_expand.19 for option a."),
            ("qa001_check_frankfurt_war_19_to_20", "QA-001 Check: Left Rival Received .20"),
            ("qa001_check_frankfurt_war_19_to_20_desc", "Verifies the left German rival still received joi_flavor_expand.20 after .19.a."),
        )
    body = "\n".join(f' {k}:0 "{v}"' for k, v in entries)
    return f"l_{language}:\n{body}\n"


def _write_bom_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(codecs.BOM_UTF8 + text.encode("utf-8"))


def emit_temp_mod(target_dir: Path) -> dict[str, object]:
    out = _validate_external_dir(target_dir)
    out.mkdir(parents=True, exist_ok=True)

    metadata = {
        "name": "VC QA-001 Isolated Verification Harness",
        "id": HARNESS_MOD_ID,
        "version": "0.2.0",
        "supported_game_version": "1.15.*",
        "short_description": "Isolated overlay decisions for QA-001 verification; never commit or publish.",
        "tags": ["Utilities"],
        "relationships": [],
        "game_custom_data": {"multiplayer_synchronized": False},
    }
    meta_path = out / ".metadata" / "metadata.json"
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    dec_path = out / "common" / "decisions" / "qa001_harness_decisions.txt"
    _write_bom_text(dec_path, _build_decisions_script())

    en_path = out / "localization" / "english" / "qa001_harness_l_english.yml"
    zh_path = out / "localization" / "simp_chinese" / "qa001_harness_l_simp_chinese.yml"
    _write_bom_text(en_path, _build_loc("english"))
    _write_bom_text(zh_path, _build_loc("simp_chinese"))

    readme = (
        "QA-001 Isolated Overlay Harness (DO NOT COMMIT OR PUBLISH)\n"
        "Load order: Victorian Century -> VC QA-001 Isolated Verification Harness.\n"
        "1. USA Initial: Advance to 1836.1.15, click qa001_check_usa_initial_authority.\n"
        "2. USA Prohibition: Click qa001_setup_usa_prohibition_chain, complete amendments\n"
        "   18 -> 19 -> 20 (using step decisions if accelerating dates), save/reload twice,\n"
        "   confirm 18 & 20 stay unclickable, then click qa001_check_usa_prohibition_repeal\n"
        "   and qa001_check_usa_je_prohibition_terminated.\n"
        "3. Frankfurt .4b (use separate isolated saves per branch): ensure AUS does not\n"
        "   exist and player owns STATE_AUSTRIA, run:\n"
        "   - tie 49/49: qa001_setup_frankfurt_4b_no_crossdeutsche -> b -> check\n"
        "   - monarchy 48/50: qa001_setup_frankfurt_4b_monarchy_48_50 -> b -> check\n"
        "   - republic 51.5/46.25: qa001_setup_frankfurt_4b_republic_515_4625 -> b -> check\n"
        "4. Frankfurt Leave Guard: have a German minor click leave button, click\n"
        "   qa001_snapshot_frankfurt_left_countries, fire/advance .7-.19/.21 broadcasts,\n"
        "   then click qa001_check_frankfurt_leave_guard.\n"
        "5. Frankfurt .19 -> .20 War Dispatch: have a rival German great power leave first\n"
        "   (ideally without je_german_unification_idea), run\n"
        "   qa001_setup_frankfurt_war_19_left_rival, pick option a, then run\n"
        "   qa001_check_frankfurt_war_19_to_20.\n"
        "Check debug.log with:\n"
        "  python -B -X utf8 tools/qa001_harness.py --check-log <path/to/debug.log>\n"
        f"Optional extended cases: {' '.join(EXTENDED_REQUIRED_CASES)}\n"
    )
    readme_path = out / "README.txt"
    readme_path.write_text(readme, encoding="utf-8")

    return {
        "status": "EMITTED",
        "mod_id": HARNESS_MOD_ID,
        "output_dir": redact_text(str(out)),
        "files": [
            ".metadata/metadata.json",
            "common/decisions/qa001_harness_decisions.txt",
            "localization/english/qa001_harness_l_english.yml",
            "localization/simp_chinese/qa001_harness_l_simp_chinese.yml",
            "README.txt",
        ],
    }


def check_log(
    log_path: Path,
    required_cases: tuple[str, ...] = DEFAULT_REQUIRED_CASES,
    error_log_path: Path | None = None,
) -> tuple[int, dict[str, object]]:
    resolved = log_path.expanduser().resolve()
    if not resolved.is_file():
        return 2, {
            "status": "ERROR",
            "reason": "LOG_FILE_NOT_FOUND",
            "log_path": redact_text(str(resolved)),
        }

    text = resolved.read_text(encoding="utf-8-sig", errors="replace")
    records: list[dict[str, str]] = []
    by_case: dict[str, list[dict[str, str]]] = {}
    for line_no, line in enumerate(text.splitlines(), 1):
        match = CHECK_LINE_RE.search(line)
        if not match:
            continue
        item = {
            "line": str(line_no),
            "case": match.group("case"),
            "status": match.group("status"),
            "detail": redact_text(match.group("detail").strip()),
        }
        records.append(item)
        by_case.setdefault(item["case"], []).append(item)

    case_results: dict[str, str] = {}
    for case_name, entries in sorted(by_case.items()):
        statuses = {entry["status"] for entry in entries}
        if "FAIL" in statuses:
            case_results[case_name] = "FAIL"
        elif "PASS" in statuses:
            case_results[case_name] = "PASS"
        else:
            case_results[case_name] = "INFO"

    missing_required = [c for c in required_cases if case_results.get(c) not in {"PASS", "FAIL"}]
    failed_cases = sorted(c for c, st in case_results.items() if st == "FAIL")
    pass_cases = sorted(c for c, st in case_results.items() if st == "PASS")

    scoped_errors: list[str] = []
    if error_log_path is not None:
        err_resolved = error_log_path.expanduser().resolve()
        if not err_resolved.is_file():
            return 2, {
                "status": "ERROR",
                "reason": "ERROR_LOG_NOT_FOUND",
                "error_log_path": redact_text(str(err_resolved)),
            }
        err_text = err_resolved.read_text(encoding="utf-8-sig", errors="replace")
        for line_no, line in enumerate(err_text.splitlines(), 1):
            if ERROR_SCOPE_RE.search(line):
                scoped_errors.append(f"L{line_no}: {redact_text(line.strip())}")

    if not records:
        overall = "NO_CHECK_MARKERS_FOUND"
        exit_code = 1
    elif failed_cases or missing_required or scoped_errors:
        overall = "FAIL"
        exit_code = 1
    elif not pass_cases:
        overall = "NO_PASS_MARKERS_FOUND"
        exit_code = 1
    else:
        overall = "PASS"
        exit_code = 0

    report: dict[str, object] = {
        "status": overall,
        "log_path": redact_text(str(resolved)),
        "total_markers": len(records),
        "case_results": case_results,
        "required_cases": list(required_cases),
        "missing_required": missing_required,
        "failed_cases": failed_cases,
        "pass_cases": pass_cases,
        "scoped_error_hits": len(scoped_errors),
        "scoped_errors": scoped_errors[:50],
        "records": records,
    }
    if error_log_path is not None:
        report["error_log_path"] = redact_text(str(error_log_path.expanduser().resolve()))
    return exit_code, report


def _format_report_text(report: dict[str, object]) -> str:
    lines = [
        f"status: {report['status']}",
        f"log_path: {report.get('log_path', '')}",
        f"total_markers: {report.get('total_markers', 0)}",
    ]
    for case_name, status in sorted((report.get("case_results") or {}).items()):
        lines.append(f"  case {case_name}: {status}")
    missing = report.get("missing_required") or []
    if missing:
        lines.append(f"missing_required: {', '.join(missing)}")
    failed = report.get("failed_cases") or []
    if failed:
        lines.append(f"failed_cases: {', '.join(failed)}")
    scoped_hits = report.get("scoped_error_hits", 0)
    if scoped_hits:
        lines.append(f"scoped_error_hits: {scoped_hits}")
        for err in report.get("scoped_errors") or []:
            lines.append(f"  error: {err}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="QA-001 isolated overlay mod generator and debug.log checker."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--emit-temp-mod",
        type=Path,
        metavar="EXTERNAL_TEMP_DIR",
        help="Emit the isolated verification overlay mod into an external temp directory.",
    )
    mode.add_argument(
        "--check-log",
        type=Path,
        metavar="LOG_PATH",
        help="Parse QA001_CHECK markers from debug.log and redact local paths.",
    )
    parser.add_argument(
        "--error-log",
        type=Path,
        metavar="ERROR_LOG_PATH",
        help="Optional error.log path to scan for QA-001 scoped errors with --check-log.",
    )
    parser.add_argument(
        "--require",
        nargs="*",
        default=list(DEFAULT_REQUIRED_CASES),
        help="Required QA001_CHECK case names (default: core 4 QA-001 cases).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print structured JSON output.",
    )
    args = parser.parse_args(argv)

    try:
        if args.emit_temp_mod is not None:
            if args.error_log is not None:
                parser.error("--error-log is only valid with --check-log.")
            payload = emit_temp_mod(args.emit_temp_mod)
            if args.json:
                print(json.dumps(payload, indent=2, ensure_ascii=False))
            else:
                print(f"status: {payload['status']}")
                print(f"mod_id: {payload['mod_id']}")
                print(f"output_dir: {payload['output_dir']}")
                for rel in payload["files"]:
                    print(f"  file: {rel}")
            return 0

        code, report = check_log(
            args.check_log,
            required_cases=tuple(args.require),
            error_log_path=args.error_log,
        )
        if args.json:
            print(json.dumps(report, indent=2, ensure_ascii=False))
        else:
            print(_format_report_text(report))
        return code
    except ValueError as exc:
        print(f"ERROR: {redact_text(str(exc))}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
