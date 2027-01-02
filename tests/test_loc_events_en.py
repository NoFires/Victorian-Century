import os
import re
import tempfile
import unittest
from pathlib import Path

try:
    from test_mod import MOD, check_localization
except ModuleNotFoundError:
    from tests.test_mod import MOD, check_localization

TOKEN_RE = re.compile(r'"(?:\\.|[^"\\])*"|[{}]|[<>=!]+|[^\s{}<>=!"]+')
SCOPE_REF_RE = re.compile(r"SCOPE\.s\w+\('([^']+)'\)")
MACRO_VAR_RE = re.compile(r"\$([^$]+)\$")
CONCEPT_FLAG_MACRO_RE = re.compile(
    r"(Concept\(\s*'[^']+'\s*,\s*'\$([^'$|]+))\|[A-Za-z_]+(\$'\s*\))"
)
CONCEPT_DISPLAY_MACRO_RE = re.compile(
    r"\[Concept\(\s*'(concept_[A-Za-z0-9_]+)'\s*,\s*'\$concept_[A-Za-z0-9_]+\|q\$'\s*\)\]"
)
VANILLA_LINE_HEAD_RE = re.compile(r'^\s*([^\s:#]+)\s*:\s*\d*\s*"(.*)')
VALID_MACRO_KEY_RE = re.compile(r"^[A-Za-z0-9_.:-]+$")

DESC_KEYS = frozenset({"title", "desc", "flavor", "triggered_desc", "first_valid", "random_valid"})
MODIFIER_EFFECT_KEYS = frozenset({
    "add_modifier",
    "remove_modifier",
    "has_modifier",
    "add_enactment_modifier",
    "remove_enactment_modifier",
    "has_enactment_modifier",
})
SAVE_SCOPE_KEYS = frozenset({
    "save_scope_as",
    "save_temporary_scope_as",
    "save_scope_value_as",
    "save_temporary_scope_value_as",
})
TRIGGER_SOURCE_DIRS = (
    "common/journal_entries",
    "common/scripted_buttons",
    "common/decisions",
    "common/on_actions",
    "common/scripted_effects",
)

# Historical dangling scopes in simp_chinese or sparse slots that must never reappear in English.
# Note: joi_flavor_ger.13 now saves GER_scope in its immediate block, so ger.13.f is no longer forbidden.
FORBIDDEN_EN_SCOPES = (
    ("joi_flavor_expand.32.f", "PRU_scope"),
    *(("joi_flavor_colony.2.d", f"berlin_conference_{i}_power") for i in range(1, 10)),
)

# Verified unreferenced simp_chinese keys (0 hits outside localization) awaiting separate cleanup.
DEAD_KEY_WHITELIST_33 = frozenset({
    "FRENCH_COLONIAL_EMPIRE",
    "Hesketh_Lever",
    "MONROE_DOCTRINE",
    "SPANISH_EMPIRE",
    "algeria_advance_status",
    "algeria_razzia",
    "algeria_razzia_status",
    "conservative_order_prussia_lobby",
    "defensive_line_in_alsace_lorraine_lobby",
    "deutsche_gemeindeordnung_lobby",
    "finsih_meiji_military_dip_tt",
    "finsih_shogunate_reform_tt",
    "guide_event_tt",
    "ideology_interventionlism",
    "ideology_interventionlism_desc",
    "je_circassian_expulsions_filter_tt",
    "je_group_aus_imperial_affairs",
    "je_joi_avert_sepoy_mutiny_tt_1",
    "je_joi_avert_sepoy_mutiny_tt_2",
    "joi_flavor_fra.75.b",
    "joi_flavor_ger.18.b",
    "joi_wood",
    "meiji_restoration_effect_tt",
    "memories_of_the_old_lobby",
    "rheinische_homerule_lobby",
    "russia_monarchy.1.b",
    "scotland_industrialize_lobby",
    "ship_prefix_imphms",
    "treaty_of_xjp",
    "unit_combat_unit_type_ironclad_offense_mult",
    "unit_combat_unit_type_ironclad_offense_mult_desc",
    "usa_united_fruit_company_lobby",
    "victoria.1.b",
})

EVENT_JE_MACRO_ALLOWED = frozenset({"EFFECT"})
LEGACY_GLOBAL_MACRO_ALLOWED = frozenset({
    "EFFECT",
    "combat_unit_type_battleship",
    "combat_unit_type_dreadnought",
})


def strip_comments(text):
    out = []
    for line in text.splitlines():
        in_str = False
        escaped = False
        buf = []
        for ch in line:
            if escaped:
                buf.append(ch)
                escaped = False
            elif ch == "\\" and in_str:
                buf.append(ch)
                escaped = True
            elif ch == '"':
                in_str = not in_str
                buf.append(ch)
            elif ch == "#" and not in_str:
                break
            else:
                buf.append(ch)
        out.append("".join(buf))
    return "\n".join(out)


def tokenize_script(text):
    tokens = []
    for match in TOKEN_RE.finditer(strip_comments(text)):
        tok = match.group()
        if len(tok) >= 2 and tok.startswith('"') and tok.endswith('"'):
            tokens.append(("STR", tok[1:-1]))
        elif tok in ("{", "}"):
            tokens.append((tok, tok))
        elif tok in ("=", "?=", "==", "!=", "<", ">", "<=", ">="):
            tokens.append(("OP", tok))
        else:
            tokens.append(("ID", tok))
    return tokens


def parse_script_block(tokens, idx=0):
    items = []
    count = len(tokens)
    while idx < count:
        kind, val = tokens[idx]
        if kind == "}":
            return items, idx + 1
        if kind == "{":
            sub, idx = parse_script_block(tokens, idx + 1)
            items.append((None, None, sub))
        elif idx + 2 < count and tokens[idx + 1][0] == "OP":
            op = tokens[idx + 1][1]
            vkind, vval = tokens[idx + 2]
            if vkind == "{":
                sub, idx = parse_script_block(tokens, idx + 3)
                items.append((val, op, sub))
            else:
                items.append((val, op, vval))
                idx += 3
        else:
            items.append((None, None, val))
            idx += 1
    return items, idx


def parse_script_file(path):
    tokens = tokenize_script(path.read_text(encoding="utf-8-sig"))
    ast, idx = parse_script_block(tokens, 0)
    if idx != len(tokens):
        raise ValueError(f"{path}: unexpected closing brace at token {idx}/{len(tokens)}")
    return ast


def _add_ref(target, key, event_id, field):
    if not isinstance(key, str) or not key:
        return
    if key.startswith(("scope:", "var:", "global_var:")) or key in ("yes", "no"):
        return
    if any(ch.isspace() for ch in key):
        return
    target.setdefault(key, set()).add((event_id, field))


def _walk_desc(node, event_id, field, direct_refs):
    if isinstance(node, str):
        _add_ref(direct_refs, node, event_id, field)
    elif isinstance(node, list):
        for key, _, val in node:
            if key in DESC_KEYS:
                _walk_desc(val, event_id, field, direct_refs)
            elif key == "text" and isinstance(val, str):
                _add_ref(direct_refs, val, event_id, field)


def _walk_effects(node, event_id, direct_refs, linked_refs):
    if not isinstance(node, list):
        return
    for key, _, val in node:
        if key in ("custom_tooltip", "custom_label"):
            if isinstance(val, str):
                _add_ref(direct_refs, val, event_id, key)
            elif isinstance(val, list):
                for skey, sop, sval in val:
                    if skey == "text" and isinstance(sval, str):
                        _add_ref(direct_refs, sval, event_id, key)
                    else:
                        _walk_effects([(skey, sop, sval)], event_id, direct_refs, linked_refs)
        elif key in MODIFIER_EFFECT_KEYS:
            if isinstance(val, str):
                _add_ref(linked_refs, val, event_id, key)
            elif isinstance(val, list):
                for skey, _, sval in val:
                    if skey == "name" and isinstance(sval, str):
                        _add_ref(linked_refs, sval, event_id, key)
        elif key in ("add_amendment", "has_amendment"):
            if isinstance(val, str):
                amend = val.split(":", 1)[1] if val.startswith("amendment_type:") else val
                _add_ref(linked_refs, amend, event_id, key)
                _add_ref(linked_refs, f"{amend}_desc", event_id, f"{key}_desc")
            elif isinstance(val, list):
                for skey, _, sval in val:
                    if skey == "type" and isinstance(sval, str):
                        _add_ref(linked_refs, sval, event_id, key)
                        _add_ref(linked_refs, f"{sval}_desc", event_id, f"{key}_desc")
        elif key == "create_power_bloc" and isinstance(val, list):
            for skey, _, sval in val:
                if skey == "name" and isinstance(sval, str):
                    _add_ref(linked_refs, sval, event_id, key)
        elif isinstance(val, list):
            _walk_effects(val, event_id, direct_refs, linked_refs)


def collect_event_references(events_dir):
    event_blocks = {}
    file_asts = {}
    direct_refs = {}
    linked_refs = {}
    for path in sorted(Path(events_dir).rglob("*.txt")):
        ast = parse_script_file(path)
        file_asts[path] = ast
        for key, _, val in ast:
            if not key or key == "namespace" or not isinstance(val, list):
                continue
            event_blocks[key] = (path, val)
            for skey, sop, sval in val:
                if skey in DESC_KEYS:
                    _walk_desc(sval, key, skey, direct_refs)
                elif skey == "option" and isinstance(sval, list):
                    rest = []
                    for okey, oop, oval in sval:
                        if okey == "name":
                            _walk_desc(oval, key, "option.name", direct_refs)
                        else:
                            rest.append((okey, oop, oval))
                    _walk_effects(rest, key, direct_refs, linked_refs)
                else:
                    _walk_effects([(skey, sop, sval)], key, direct_refs, linked_refs)
    return event_blocks, file_asts, direct_refs, linked_refs


def _collect_saves_and_calls(node, scripted_effects, saves, calls):
    if not isinstance(node, list):
        return
    for key, _, val in node:
        if key in SAVE_SCOPE_KEYS:
            if isinstance(val, str):
                saves.add(val)
            elif isinstance(val, list):
                for skey, _, sval in val:
                    if skey == "name" and isinstance(sval, str):
                        saves.add(sval)
        elif key in scripted_effects:
            calls.add(key)
        if isinstance(val, list):
            _collect_saves_and_calls(val, scripted_effects, saves, calls)


def _expand_saves(node, scripted_effects, visited=None):
    if visited is None:
        visited = set()
    saves, calls = set(), set()
    _collect_saves_and_calls(node, scripted_effects, saves, calls)
    for effect_name in calls:
        if effect_name not in visited:
            visited.add(effect_name)
            saves.update(_expand_saves(scripted_effects[effect_name], scripted_effects, visited))
    return saves


def _collect_triggered_events(node, called, scripted_effects=None, visited_fx=None):
    if not isinstance(node, list):
        return
    if visited_fx is None:
        visited_fx = set()
    for key, _, val in node:
        if key == "trigger_event":
            if isinstance(val, str):
                called.add(val)
            elif isinstance(val, list):
                for skey, _, sval in val:
                    if skey == "id" and isinstance(sval, str):
                        called.add(sval)
        elif scripted_effects and key in scripted_effects and key not in visited_fx:
            visited_fx.add(key)
            _collect_triggered_events(
                scripted_effects[key], called, scripted_effects, visited_fx
            )
        if isinstance(val, list):
            _collect_triggered_events(val, called, scripted_effects, visited_fx)


def collect_scope_availability(mod_root, event_blocks, file_asts=None):
    """Compute per-event reachable saved scopes using a directed trigger closure.

    Includes: the event itself, its directly/transitively called scripted_effects,
    upstream events that trigger it, and trigger blocks in journal_entries,
    scripted_buttons, decisions, on_actions, and scripted_effects.
    Sibling events in the same file do NOT leak scopes to each other.
    """
    del file_asts  # Kept optional for backwards-compatible signature.
    root = Path(mod_root)
    scripted_effects = {}
    effects_dir = root / "common" / "scripted_effects"
    if effects_dir.is_dir():
        for path in sorted(effects_dir.rglob("*.txt")):
            for key, _, val in parse_script_file(path):
                if key and isinstance(val, list):
                    scripted_effects[key] = val

    event_own_saves = {}
    event_incoming = {}
    for event_id, (_, body) in event_blocks.items():
        event_own_saves[event_id] = _expand_saves(body, scripted_effects)
        called = set()
        _collect_triggered_events(body, called, scripted_effects)
        for target_id in called:
            event_incoming.setdefault(target_id, set()).add(event_id)

    external_saves = {}
    for rel_dir in TRIGGER_SOURCE_DIRS:
        source_dir = root / rel_dir
        if not source_dir.is_dir():
            continue
        for path in sorted(source_dir.rglob("*.txt")):
            for key, _, val in parse_script_file(path):
                if not key or not isinstance(val, list):
                    continue
                called = set()
                _collect_triggered_events(val, called, scripted_effects)
                if not called:
                    continue
                saves = _expand_saves(val, scripted_effects)
                for target_id in called:
                    external_saves.setdefault(target_id, set()).update(saves)

    availability = {}
    for event_id in event_blocks:
        reachable = set(event_own_saves.get(event_id, ()))
        reachable.update(external_saves.get(event_id, ()))
        visited = {event_id}
        stack = list(event_incoming.get(event_id, ()))
        while stack:
            caller_id = stack.pop()
            if caller_id in visited:
                continue
            visited.add(caller_id)
            reachable.update(event_own_saves.get(caller_id, ()))
            reachable.update(external_saves.get(caller_id, ()))
            stack.extend(event_incoming.get(caller_id, ()))
        availability[event_id] = reachable
    return availability


def load_mod_localization(folder, language, *, exclude_replace=False, with_sources=False):
    labels, sources = {}, {}
    root = Path(folder)
    for path in sorted(root.rglob("*.yml")):
        rel = path.relative_to(root)
        if exclude_replace and "replace" in rel.parts:
            continue
        entries = check_localization(path.read_bytes(), language)
        for key in entries:
            if key in sources:
                raise ValueError(f"Duplicate {key}: {sources[key]} and {path}")
            sources[key] = rel
        labels.update(entries)
    if with_sources:
        return labels, sources
    return labels


def parse_vanilla_localization_line(line):
    match = VANILLA_LINE_HEAD_RE.match(line)
    if not match:
        return None
    key, rest = match[1], match[2]
    # Vanilla files contain unescaped inner quotes; match the closing quote before any trailing comment.
    last_quote = rest.rfind('"')
    while last_quote != -1:
        tail = rest[last_quote + 1:].strip()
        if not tail or tail.startswith("#"):
            return key, rest[:last_quote]
        last_quote = rest.rfind('"', 0, last_quote)
    return None


def load_vanilla_english(vanilla_en_dir):
    labels = {}
    for path in sorted(Path(vanilla_en_dir).rglob("*.yml")):
        for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or re.match(r"^l_english\s*:", stripped):
                continue
            parsed = parse_vanilla_localization_line(line)
            if parsed:
                labels[parsed[0]] = parsed[1]
    return labels


def _strip_equivalent_en_concept_macros(en_text, cn_text):
    def _replace(match):
        concept_id = match[1]
        if f"[{concept_id}]" in cn_text:
            return f"[{concept_id}]"
        return match.group(0)

    return CONCEPT_DISPLAY_MACRO_RE.sub(_replace, en_text)


def extract_macro_vars(text, *, allow_concept_flags=False):
    normalized = CONCEPT_FLAG_MACRO_RE.sub(r"\1\3", text) if allow_concept_flags else text
    return set(MACRO_VAR_RE.findall(normalized))


def find_missing_english(check_keys, cn_labels, en_labels):
    missing = []
    for key in sorted(check_keys):
        if (cn_labels.get(key, "").strip() or key.startswith("joi_")) and not en_labels.get(key, "").strip():
            missing.append(key)
    return missing


def find_macro_var_mismatches(check_keys, cn_labels, en_labels):
    mismatches = []
    for key in sorted(check_keys):
        cn_val = cn_labels.get(key, "").strip()
        en_val = en_labels.get(key, "").strip()
        if not cn_val or not en_val:
            continue
        en_aligned = _strip_equivalent_en_concept_macros(en_val, cn_val)
        cn_vars = extract_macro_vars(cn_val, allow_concept_flags=True)
        en_vars = extract_macro_vars(en_aligned, allow_concept_flags=True)
        if cn_vars != en_vars:
            mismatches.append((key, sorted(cn_vars), sorted(en_vars)))
    return mismatches


def find_unreachable_en_scopes(direct_refs, en_labels, scope_availability):
    unreachable = []
    for key in sorted(direct_refs):
        en_val = en_labels.get(key, "")
        used_scopes = set(SCOPE_REF_RE.findall(en_val))
        if not used_scopes:
            continue
        event_ids = sorted({event_id for event_id, _ in direct_refs[key]})
        available = set()
        for event_id in event_ids:
            available.update(scope_availability.get(event_id, ()))
        missing = sorted(used_scopes - available)
        if missing:
            unreachable.append((key, event_ids, missing))
    return unreachable


def find_scope_regressions(cn_labels, en_labels):
    issues = []
    for key, forbidden in FORBIDDEN_EN_SCOPES:
        if re.search(rf"\b{re.escape(forbidden)}\b", en_labels.get(key, "")):
            issues.append(f"EN {key} must not reference dangling/sparse scope {forbidden}")
    for lang, labels in (("simp_chinese", cn_labels), ("english", en_labels)):
        text = labels.get("joi_flavor_expand.22.d", "")
        if "kleindeutsche_crown_country" not in text:
            issues.append(f"{lang} joi_flavor_expand.22.d must reference kleindeutsche_crown_country")
        if "crossdeutsche_crown_country" in text:
            issues.append(f"{lang} joi_flavor_expand.22.d must not reference crossdeutsche_crown_country")
    return issues


def find_en_macro_targets_missing_from_vc_en(en_labels, cn_labels):
    """Find $key$ targets referenced in English that exist non-empty in CN but are missing/empty in EN."""
    cn_nonempty = {key for key, val in cn_labels.items() if val.strip()}
    en_nonempty = {key for key, val in en_labels.items() if val.strip()}
    missing = {}
    for loc_key, text in en_labels.items():
        for raw in MACRO_VAR_RE.findall(text):
            base = raw.split("|", 1)[0].split("=", 1)[0].strip()
            if not base or not VALID_MACRO_KEY_RE.match(base):
                continue
            if base in cn_nonempty and base not in en_nonempty:
                missing.setdefault(base, []).append(loc_key)
    return {k: sorted(v) for k, v in sorted(missing.items())}


def find_en_macro_targets_missing_from_union(
    en_labels, known_keys, *, target_keys=None, allowed=frozenset()
):
    keys_to_scan = en_labels.keys() if target_keys is None else target_keys
    missing = {}
    for loc_key in keys_to_scan:
        text = en_labels.get(loc_key, "")
        for raw in MACRO_VAR_RE.findall(text):
            base = raw.split("|", 1)[0].split("=", 1)[0].strip()
            if not base or not VALID_MACRO_KEY_RE.match(base):
                continue
            if base not in known_keys and base not in allowed:
                missing.setdefault(base, []).append(loc_key)
    return {k: sorted(v) for k, v in sorted(missing.items())}


def find_uncovered_active_cn_keys(cn_labels, en_labels, *, dead_whitelist=frozenset()):
    cn_nonempty = {key for key, val in cn_labels.items() if val.strip()}
    en_nonempty = {key for key, val in en_labels.items() if val.strip()}
    return sorted(cn_nonempty - dead_whitelist - en_nonempty)


def find_vanilla_collisions(vc_non_replace_labels, vanilla_en_labels):
    return sorted(set(vc_non_replace_labels) & set(vanilla_en_labels))


class EventEnglishLocalizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.event_blocks, cls.file_asts, cls.direct_refs, cls.linked_refs = (
            collect_event_references(MOD / "events")
        )
        cls.all_check_keys = set(cls.direct_refs) | set(cls.linked_refs)
        cls.scope_availability = collect_scope_availability(
            MOD, cls.event_blocks, cls.file_asts
        )
        cls.cn_labels = load_mod_localization(MOD / "localization" / "simp_chinese", "simp_chinese")
        cls.cn_non_replace = load_mod_localization(
            MOD / "localization" / "simp_chinese", "simp_chinese", exclude_replace=True
        )
        cls.en_labels, cls.en_sources = load_mod_localization(
            MOD / "localization" / "english", "english", with_sources=True
        )

    def test_event_keys_covered_in_english(self):
        self.assertGreaterEqual(len(self.file_asts), 30)
        self.assertTrue(self.event_blocks and self.direct_refs and self.linked_refs)
        missing = find_missing_english(self.all_check_keys, self.cn_labels, self.en_labels)
        self.assertEqual(missing, [], f"Missing English localization keys: {missing}")

    def test_non_event_active_cn_keys_covered_in_english(self):
        missing = find_uncovered_active_cn_keys(
            self.cn_non_replace, self.en_labels, dead_whitelist=DEAD_KEY_WHITELIST_33
        )
        self.assertEqual(missing, [], f"Active simp_chinese keys missing in English: {missing}")

    def test_en_macro_targets_defined_in_english(self):
        missing = find_en_macro_targets_missing_from_vc_en(self.en_labels, self.cn_labels)
        self.assertEqual(
            missing,
            {},
            f"English $macro$ targets defined in simp_chinese but missing in English: {missing}",
        )

    def test_event_macro_vars_match_bilingual(self):
        mismatches = find_macro_var_mismatches(self.all_check_keys, self.cn_labels, self.en_labels)
        self.assertEqual(mismatches, [], f"Bilingual $...$ mismatches: {mismatches}")

    def test_event_en_scopes_reachable_and_no_regressions(self):
        unreachable = find_unreachable_en_scopes(
            self.direct_refs, self.en_labels, self.scope_availability
        )
        self.assertEqual(unreachable, [], f"Unreachable English SCOPE references: {unreachable}")
        regressions = find_scope_regressions(self.cn_labels, self.en_labels)
        self.assertEqual(regressions, [], f"Scope regressions detected: {regressions}")

    def test_regression_validators_catch_minimal_counterexamples(self):
        # 1. Missing English key (CN non-empty or joi_* must fail; both-empty or vanilla-only pass)
        self.assertEqual(
            find_missing_english(
                {"sample_mod_key", "joi_sample.1.t", "empty_both", "vanilla_only"},
                {"sample_mod_key": "中文", "empty_both": ""},
                {"empty_both": ""},
            ),
            ["joi_sample.1.t", "sample_mod_key"],
        )
        self.assertEqual(
            find_uncovered_active_cn_keys(
                {"active_mod": "启用", "dead_mod": "废键", "empty_mod": ""},
                {"active_mod": ""},
                dead_whitelist={"dead_mod"},
            ),
            ["active_mod"],
        )

        # 2. Missing $var$ (fails), Concept |q plural/title macros (allowed), non-Concept |q mismatch (fails)
        self.assertEqual(
            find_macro_var_mismatches(
                {"k_miss", "k_concept", "k_concept_shorthand", "k_concept_unmatched", "k_plain_flag"},
                {
                    "k_miss": "$bureaucrats$ 支持",
                    "k_concept": "[Concept('concept_je', '$concept_je$')]",
                    "k_concept_shorthand": "移除 [concept_journal_entry]",
                    "k_concept_unmatched": "保留 $bureaucrats$",
                    "k_plain_flag": "$value$ 变动",
                },
                {
                    "k_miss": "Bureaucrats support",
                    "k_concept": "[Concept('concept_je', '$concept_je|q$')]",
                    "k_concept_shorthand": "Remove [Concept('concept_journal_entry', '$concept_journal_entries|q$')]",
                    "k_concept_unmatched": "Keep [Concept('concept_journal_entry', '$concept_journal_entries|q$')]",
                    "k_plain_flag": "$value|q$ shift",
                },
            ),
            [
                ("k_concept_unmatched", ["bureaucrats"], ["concept_journal_entries"]),
                ("k_miss", ["bureaucrats"], []),
                ("k_plain_flag", ["value"], ["value|q"]),
            ],
        )

        # 2b. Broken English $macro$ target (must fail in both Layer 1 and Layer 2; $EFFECT$ allowed)
        self.assertEqual(
            find_en_macro_targets_missing_from_vc_en(
                {"ev.1.d": "$RULER_TITLE_TEST|q$ and $EFFECT$", "RULER_TITLE_TEST": ""},
                {"RULER_TITLE_TEST": "测试头衔"},
            ),
            {"RULER_TITLE_TEST": ["ev.1.d"]},
        )
        self.assertEqual(
            find_en_macro_targets_missing_from_union(
                {"ev.1.d": "$BROKEN_MACRO|q$ and $EFFECT$"},
                {"EXISTING_KEY"},
                allowed=EVENT_JE_MACRO_ALLOWED,
            ),
            {"BROKEN_MACRO": ["ev.1.d"]},
        )

        # 3. Unreachable SCOPE.sCountry('ghost_scope') and dangling/renamed scope blacklists
        self.assertEqual(
            find_unreachable_en_scopes(
                {"ev.1.d": {("ev.1", "desc")}},
                {"ev.1.d": "[SCOPE.sCountry('ghost_scope').GetName]"},
                {"ev.1": {"real_scope"}},
            ),
            [("ev.1.d", ["ev.1"], ["ghost_scope"])],
        )
        self.assertEqual(
            find_unreachable_en_scopes(
                {"ev.1.d": {("ev.1", "desc")}},
                {"ev.1.d": "[SCOPE.sCountry('real_scope').GetName]"},
                {"ev.1": {"real_scope"}},
            ),
            [],
        )
        reg_cn = {"joi_flavor_expand.22.d": "[SCOPE.sCountry('crossdeutsche_crown_country').GetName]"}
        reg_en = {
            "joi_flavor_expand.32.f": "[SCOPE.sCountry('PRU_scope').GetName]",
            "joi_flavor_colony.2.d": "[SCOPE.sCountry('berlin_conference_3_power').GetName]",
            "joi_flavor_expand.22.d": "Missing expected scope",
        }
        issues = find_scope_regressions(reg_cn, reg_en)
        self.assertEqual(len(issues), 5, issues)

        # 3b. Directed closure prevents sibling scope leak while propagating caller scopes
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ev_dir = root / "events"
            ev_dir.mkdir()
            (ev_dir / "sample.txt").write_text(
                "namespace = sample\n"
                "sample.1 = {\n"
                "    desc = sample.1.d\n"
                "    option = { name = sample.1.a }\n"
                "}\n"
                "sample.2 = {\n"
                "    desc = sample.2.d\n"
                "    immediate = { save_scope_as = sibling_only_scope }\n"
                "    option = { name = sample.2.a }\n"
                "}\n"
                "sample.3 = {\n"
                "    immediate = { save_scope_as = caller_scope }\n"
                "    option = { trigger_event = { id = sample.4 } }\n"
                "}\n"
                "sample.4 = {\n"
                "    desc = sample.4.d\n"
                "    option = { name = sample.4.a }\n"
                "}\n",
                encoding="utf-8-sig",
            )
            ev_blocks, ev_asts, ev_direct, _ = collect_event_references(ev_dir)
            availability = collect_scope_availability(root, ev_blocks, ev_asts)
            self.assertEqual(
                find_unreachable_en_scopes(
                    ev_direct,
                    {
                        "sample.1.d": "[SCOPE.sCountry('sibling_only_scope').GetName]",
                        "sample.4.d": "[SCOPE.sCountry('caller_scope').GetName]",
                    },
                    availability,
                ),
                [("sample.1.d", ["sample.1"], ["sibling_only_scope"])],
            )

        # 4. Non-replace collision with vanilla, unindented mod key, and inner quotes in vanilla yml
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mod_en = root / "mod_en"
            (mod_en / "replace").mkdir(parents=True)
            (mod_en / "mod_l_english.yml").write_text(
                'l_english:\n'
                'dup_key: "Mod copy"\n'
                ' unique_key: "Unique"\n',
                encoding="utf-8-sig",
            )
            (mod_en / "replace" / "override_l_english.yml").write_text(
                'l_english:\n allowed_override: "Override"\n',
                encoding="utf-8-sig",
            )
            van_en = root / "van_en"
            van_en.mkdir()
            (van_en / "van_l_english.yml").write_text(
                'l_english:\n'
                ' dup_key: "Vanilla copy"\n'
                ' allowed_override: "Vanilla original"\n'
                ' quoted.1.f: ""Quoted line" with #bold tag#!" # trailing comment\n',
                encoding="utf-8-sig",
            )
            vc_non_replace = load_mod_localization(mod_en, "english", exclude_replace=True)
            vanilla = load_vanilla_english(van_en)
            self.assertEqual(vc_non_replace["dup_key"], "Mod copy")
            self.assertNotIn("allowed_override", vc_non_replace)
            self.assertEqual(vanilla["quoted.1.f"], '"Quoted line" with #bold tag#!')
            self.assertEqual(find_vanilla_collisions(vc_non_replace, vanilla), ["dup_key"])

    def test_event_coverage_and_collisions_against_vanilla(self):
        vic3_game = os.environ.get("VIC3_GAME")
        if not vic3_game:
            self.skipTest("VIC3_GAME environment variable is not set")
        vanilla_en_dir = Path(vic3_game) / "localization" / "english"
        if not vanilla_en_dir.is_dir():
            self.skipTest(f"Vanilla localization directory not found: {vanilla_en_dir}")

        vanilla_en = load_vanilla_english(vanilla_en_dir)
        self.assertTrue(vanilla_en, "Loaded empty vanilla English localization")

        covered_en = set(self.en_labels) | set(vanilla_en)
        uncovered = sorted(self.all_check_keys - covered_en)
        self.assertEqual(uncovered, [], f"Event/linked keys missing in vc_en and vanilla_en: {uncovered}")

        en_nonempty = {key for key, val in self.en_labels.items() if val.strip()}
        cn_nonempty = {key for key, val in self.cn_labels.items() if val.strip()}
        covered_nonempty = en_nonempty | set(vanilla_en)
        cn_uncovered = sorted(cn_nonempty - DEAD_KEY_WHITELIST_33 - covered_nonempty)
        self.assertEqual(cn_uncovered, [], f"CN non-empty keys missing in vc_en|vanilla_en: {cn_uncovered}")

        event_je_keys = set(self.all_check_keys)
        for loc_key, rel_path in self.en_sources.items():
            lower_parts = str(rel_path).lower()
            if "events" in lower_parts or "journal_entries" in lower_parts or "je_titles" in lower_parts:
                event_je_keys.add(loc_key)
        missing_ev_macros = find_en_macro_targets_missing_from_union(
            self.en_labels,
            covered_nonempty,
            target_keys=event_je_keys,
            allowed=EVENT_JE_MACRO_ALLOWED,
        )
        self.assertEqual(
            missing_ev_macros,
            {},
            f"Event/JE English $macro$ targets missing in vc_en|vanilla_en|EFFECT: {missing_ev_macros}",
        )
        missing_all_macros = find_en_macro_targets_missing_from_union(
            self.en_labels,
            covered_nonempty,
            allowed=LEGACY_GLOBAL_MACRO_ALLOWED,
        )
        self.assertEqual(
            missing_all_macros,
            {},
            f"Global English $macro$ targets missing in vc_en|vanilla_en (legacy allowed): {missing_all_macros}",
        )

        vc_non_replace = load_mod_localization(
            MOD / "localization" / "english", "english", exclude_replace=True
        )
        collisions = find_vanilla_collisions(vc_non_replace, vanilla_en)
        self.assertEqual(collisions, [], f"Non-replace VC keys colliding with vanilla: {collisions}")
