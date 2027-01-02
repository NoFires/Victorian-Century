import operator
import re
import unittest

from test_mod import MOD, definition, script


EFFECTS = script(MOD / "common/scripted_effects/joi_colony_scripted_effects.txt")
SLOTS = re.findall(r"joi_consider_berlin_proposal\s*=\s*\{\s*SLOT\s*=\s*(\w+)\s+COUNTRY\s*=\s*(\S+)\s*\}", EFFECTS)
RANKS = [slot for slot, _ in SLOTS if slot.isdigit()]


class BerlinConferenceTests(unittest.TestCase):
    def test_ranked_seats_allow_absent_named_countries(self):
        seats = definition(EFFECTS, "set_berilin_conference_player_scope_effect")
        self.assertNotIn("THIS ?= c:", seats)
        for slot, country in SLOTS:
            if not slot.isdigit():
                self.assertIn(f"{country} ?= THIS", seats)
        self.assertTrue(RANKS)
        for rank in RANKS:
            self.assertRegex(seats, rf"global_country_ranking = {rank}\s*\}}\s*save_scope_as = berlin_conference_{rank}_power")

    def test_tooltip_does_not_read_uninitialized_tally(self):
        # Journal previews evaluate limits without executing set_global_variable.
        for key in ("joi_consider_berlin_proposal", "joi_settle_berlin_round"):
            effect = definition(EFFECTS, key)
            self.assertIn("has_global_variable = joi_berlin_best_votes",
                          effect.split("global_var:joi_berlin_best_votes", 1)[0], key)

    def test_vote_then_current_rank(self):
        buttons = script(MOD / "common/scripted_buttons/joi_colony_buttons.txt")
        for slot, country in SLOTS:
            target = f"scope:berlin_conference_{slot}_power" if slot.isdigit() else f"c:{slot.upper()}"
            self.assertEqual(country, target)
        self.assertCountEqual([s for s, _ in SLOTS],
                              set(re.findall(r"berilin_conference_support_(\w+)_proposal", buttons)))
        candidate = " ".join(definition(EFFECTS, "joi_consider_berlin_proposal").split())
        votes = "global_var:berilin_conference_support_$SLOT$_proposal"
        self.assertIn("$COUNTRY$ ?= { if = { limit = { has_journal_entry = berlin_conference", candidate)
        self.assertIn(f"{votes} > 0 OR = {{ {votes} > global_var:joi_berlin_best_votes "
                      f"AND = {{ {votes} = global_var:joi_berlin_best_votes", candidate)
        rank = re.search(r"global_country_ranking ([<>]) scope:joi_berlin_leader.global_country_ranking", candidate)
        self.assertIsNotNone(rank)
        better = {"<": operator.lt, ">": operator.gt}[rank[1]]
        # Reversing the vote-time ranks must not redirect the ballots to a different country.
        first, second = RANKS[:2]
        named = next(slot for slot, _ in SLOTS if not slot.isdigit())
        for ballots, expected in [({first: (3, 1), second: (4, 8)}, second),
                                  ({named: (4, 5), first: (4, 3), second: (4, 1)}, second),
                                  ({first: (5, 2), second: (5, 7)}, first), ({}, None)]:
            winner, high = None, 0
            for slot, _ in SLOTS:
                if slot in ballots:
                    count, current = ballots[slot]
                    if count > high or count == high and better(current, ballots[winner][1]):
                        winner, high = slot, count
            self.assertEqual(winner, expected)

    def test_round_settles_once_before_national_events(self):
        journal = script(MOD / "common/journal_entries/berlin_conference.txt")
        events = script(MOD / "events/joi_flavor_colony.txt")
        rounds = re.findall(r"(?m)^(berlin_conference_\w+)\s*=\s*\{", journal)
        self.assertTrue(rounds)
        numbers = set()
        for key in rounds:
            body = " ".join(definition(journal, key).split())
            opening = re.findall(r"joi_open_berlin_round = \{ ROUND = (\d+) \}", body)
            self.assertEqual(len(opening), 1, key)
            number = opening[0]
            self.assertNotIn(number, numbers, key)
            numbers.add(number)
            call = f"joi_settle_berlin_round = {{ ROUND = {number} }}"
            triggers = re.findall(re.escape(call) + r" \} trigger_event = \{ id = ([\w.]+) \}", body)
            self.assertEqual(len(triggers), 2, key)
            self.assertEqual(triggers[0], triggers[1], key)
            self.assertIn("flags = { timeout }", body)
            choices = definition(events, triggers[0])
            winner = f"has_variable = berlin_conference_{number}_winner"
            self.assertEqual(choices.count(winner), 2)
            self.assertIn(f"NOT = {{ {winner} }}", choices)
            self.assertNotIn("remove_berilin_conference_proposal_scope_effect", choices)
        settle = definition(EFFECTS, "joi_settle_berlin_round")
        order = ["has_global_variable = berlin_conference_$ROUND$_var",
                 "set_global_variable = berlin_conference_$ROUND$_var", "joi_consider_berlin_proposal",
                 "set_variable = berlin_conference_$ROUND$_winner", "remove_berilin_conference_proposal_scope_effect"]
        indices = [settle.index(item) for item in order]
        self.assertEqual(indices, sorted(indices))
        self.assertNotIn("change_global_variable", settle)

    def test_late_joiners_use_the_same_ballot(self):
        opening = " ".join(definition(EFFECTS, "joi_open_berlin_round").split())
        self.assertIn("NOR = { has_global_variable = berlin_conference_$ROUND$_timer "
                      "has_global_variable = berlin_conference_$ROUND$_var "
                      "has_global_variable = all_berlin_conference_has_finished", opening)
        self.assertEqual(opening.count("set_berilin_conference_proposal_scope_effect = yes"), 1)
        for number in RANKS:
            seat = f"berlin_conference_{number}_power"
            stored = f"joi_berlin_$ROUND$_seat_{number}"
            self.assertIn(f"scope:{seat} ?= {{ set_global_variable = {{ name = {stored} value = this", opening)
            self.assertIn(f"global_var:{stored} ?= {{ save_scope_as = {seat} }}", opening)

    def test_final_libya_closing_sequence_and_deadlock_guard(self):
        journal = script(MOD / "common/journal_entries/berlin_conference.txt")
        events = script(MOD / "events/joi_flavor_colony.txt")

        libya = definition(journal, "berlin_conference_libya")
        libya_flat = " ".join(libya.split())
        self.assertIn("joi_open_berlin_round = { ROUND = 15 }", libya_flat)
        self.assertEqual(libya_flat.count("joi_settle_berlin_round = { ROUND = 15 }"), 2)
        self.assertEqual(libya_flat.count("trigger_event = { id = joi_flavor_colony.17 }"), 2)
        self.assertNotIn("add_journal_entry", libya_flat)

        event_17 = definition(events, "joi_flavor_colony.17")
        options = _extract_blocks(event_17, "option")
        self.assertEqual(len(options), 2)
        opt_a = next(body for body in options if "name = joi_flavor_colony.17.a" in body)
        opt_b = next(body for body in options if "name = joi_flavor_colony.17.b" in body)
        parsed_17 = _parse_event_17_policy(opt_a, opt_b)
        self.assertFalse(parsed_17["opt_a_sets_finished"])
        self.assertTrue(parsed_17["opt_a_has_default"])
        self.assertTrue(parsed_17["opt_a_guards_non_winner"])
        self.assertTrue(parsed_17["opt_b_has_default"])
        self.assertTrue(parsed_17["opt_b_guards_winner"])
        self.assertEqual(parsed_17["opt_b_states"], {"STATE_LIBYA", "STATE_TRIPOLI", "STATE_LIBYAN_DESERT"})
        self.assertTrue(parsed_17["opt_b_transfers_to_root"])
        self.assertTrue(parsed_17["opt_b_removes_winner_after_transfer"])
        self.assertTrue(parsed_17["opt_b_sets_finished_after_remove"])
        self.assertTrue(parsed_17["opt_b_after_every_state"])

        main_je = definition(journal, "berlin_conference")
        parsed_main = _parse_main_journal_policy(main_je)
        self.assertTrue(parsed_main["tooltip_wraps_or"])
        self.assertTrue(parsed_main["or_checks_finished"])
        self.assertTrue(parsed_main["or_checks_deadlock"])
        self.assertTrue(parsed_main["effect_sets_finished_before_event_2"])
        self.assertTrue(parsed_main["effect_starts_with_finished"])

    def test_final_round_state_machine_and_counterexamples(self):
        candidate = " ".join(definition(EFFECTS, "joi_consider_berlin_proposal").split())
        rank_op = re.search(
            r"global_country_ranking ([<>]) scope:joi_berlin_leader.global_country_ranking",
            candidate,
        )
        self.assertIsNotNone(rank_op)
        better = {"<": operator.lt, ">": operator.gt}[rank_op[1]]

        journal = script(MOD / "common/journal_entries/berlin_conference.txt")
        events = script(MOD / "events/joi_flavor_colony.txt")
        options = _extract_blocks(definition(events, "joi_flavor_colony.17"), "option")
        opt_a = next(body for body in options if "name = joi_flavor_colony.17.a" in body)
        opt_b = next(body for body in options if "name = joi_flavor_colony.17.b" in body)
        event_policy = _parse_event_17_policy(opt_a, opt_b)
        main_policy = _parse_main_journal_policy(definition(journal, "berlin_conference"))

        libya_states = {"STATE_LIBYA", "STATE_TRIPOLI", "STATE_LIBYAN_DESERT"}
        first, second = RANKS[:2]
        named_gbr = "gbr"
        named_fra = "fra"

        # 场景 1：唯一领先方；非胜方先点 17.a 绝不抢跑闭幕，胜方点 17.b 割地后立即闭幕。
        sim1 = _simulate_final_round(
            participants=[named_gbr, named_fra, first],
            ballots={named_gbr: 1, named_fra: 4, first: 2},
            rankings={named_gbr: 1, named_fra: 2, first: 3},
            settle_order=[named_gbr, named_fra, first],
            better=better,
            event_policy=event_policy,
            main_policy=main_policy,
        )
        self.assertEqual(sim1["settle_count"], 1)
        self.assertEqual(sim1["winner"], named_fra)
        self.assertFalse(sim1["click_17a"](named_gbr)["main_completed"])
        self.assertFalse(sim1["state"]["all_berlin_conference_has_finished"])
        self.assertEqual(sim1["state"]["state_owners"], {})
        after_first_a = sim1["click_17a"](first)
        self.assertFalse(after_first_a["main_completed"])
        after_b = sim1["click_17b"](named_fra)
        self.assertTrue(after_b["main_completed"])
        self.assertTrue(sim1["state"]["all_berlin_conference_has_finished"])
        self.assertNotIn(named_fra, sim1["state"]["winners"])
        self.assertEqual(sim1["state"]["state_owners"], {s: named_fra for s in libya_states})
        self.assertEqual(sim1["state"]["closed_events"], {named_gbr: 1, named_fra: 1, first: 1})

        # 场景 2：多国最高票平票（投票期排名与结算当刻排名反转），只选唯一排名最高者。
        sim2 = _simulate_final_round(
            participants=[named_gbr, named_fra, first, second],
            ballots={named_gbr: 4, named_fra: 4, first: 4, second: 2},
            rankings={named_gbr: 5, named_fra: 3, first: 1, second: 2},
            settle_order=[named_gbr, named_fra, first, second],
            better=better,
            event_policy=event_policy,
            main_policy=main_policy,
        )
        self.assertEqual(sim2["settle_count"], 1)
        self.assertEqual(sim2["winner"], first)
        self.assertEqual(sim2["state"]["winners"], {first})
        self.assertFalse(sim2["click_17a"](named_gbr)["main_completed"])
        self.assertFalse(sim2["click_17a"](named_fra)["main_completed"])
        self.assertTrue(sim2["click_17b"](first)["main_completed"])
        self.assertEqual(sim2["state"]["state_owners"], {s: first for s in libya_states})

        # 场景 2b：仅反转结算当刻 global_country_ranking，平票胜方随之切换至新排名最高者。
        sim2_rev = _simulate_final_round(
            participants=[named_gbr, named_fra, first, second],
            ballots={named_gbr: 4, named_fra: 4, first: 4, second: 2},
            rankings={named_gbr: 1, named_fra: 3, first: 5, second: 2},
            settle_order=[first, named_fra, named_gbr, second],
            better=better,
            event_policy=event_policy,
            main_policy=main_policy,
        )
        self.assertEqual(sim2_rev["settle_count"], 1)
        self.assertEqual(sim2_rev["winner"], named_gbr)
        self.assertFalse(sim2_rev["click_17a"](first)["main_completed"])
        self.assertTrue(sim2_rev["click_17b"](named_gbr)["main_completed"])
        self.assertEqual(sim2_rev["state"]["state_owners"], {s: named_gbr for s in libya_states})

        # 场景 3：全员零票；17.a 不写锁，由主日志 OR 兜底自动闭幕并幂等置位全局锁。
        sim3 = _simulate_final_round(
            participants=[named_gbr, named_fra],
            ballots={},
            rankings={named_gbr: 1, named_fra: 2},
            settle_order=[named_gbr, named_fra],
            better=better,
            event_policy=event_policy,
            main_policy=main_policy,
        )
        self.assertIsNone(sim3["winner"])
        self.assertTrue(sim3["state"]["berlin_conference_15_var"])
        self.assertEqual(sim3["state"]["winners"], set())
        res3 = sim3["click_17a"](named_gbr)
        self.assertTrue(res3["main_completed"])
        self.assertTrue(sim3["state"]["all_berlin_conference_has_finished"])
        self.assertEqual(sim3["state"]["state_owners"], {})

        # 场景 4：胜方未点 17.b 即意外灭亡；any_country 仅遍历存活国，主日志自动解锁不死锁。
        sim4 = _simulate_final_round(
            participants=[named_gbr, named_fra, first],
            ballots={named_fra: 5, named_gbr: 1},
            rankings={named_gbr: 1, named_fra: 2, first: 3},
            settle_order=[named_gbr, named_fra, first],
            better=better,
            event_policy=event_policy,
            main_policy=main_policy,
        )
        self.assertFalse(sim4["click_17a"](named_gbr)["main_completed"])
        self.assertFalse(sim4["click_17a"](first)["main_completed"])
        dead_eval = sim4["annex_country"](named_fra)
        self.assertTrue(dead_eval["main_completed"])
        self.assertTrue(sim4["state"]["all_berlin_conference_has_finished"])
        self.assertEqual(sim4["state"]["state_owners"], {})
        self.assertEqual(sim4["state"]["closed_events"], {named_gbr: 1, first: 1})

        # 最小反例 A：旧 17.a 写入 all_berlin_conference_has_finished -> 非胜方抢跑闭幕。
        bad_a_policy = _parse_event_17_policy(
            opt_a + "\nset_global_variable = all_berlin_conference_has_finished",
            opt_b,
        )
        self.assertTrue(bad_a_policy["opt_a_sets_finished"])
        bad_sim_a = _simulate_final_round(
            participants=[named_gbr, named_fra],
            ballots={named_fra: 4},
            rankings={named_gbr: 1, named_fra: 2},
            settle_order=[named_gbr, named_fra],
            better=better,
            event_policy=bad_a_policy,
            main_policy=main_policy,
        )
        self.assertTrue(bad_sim_a["click_17a"](named_gbr)["main_completed"])
        self.assertEqual(bad_sim_a["state"]["state_owners"], {})

        # 最小反例 B：旧主日志缺少 OR 死锁兜底 -> 胜方灭亡与全员零票均永久卡死。
        bad_main_je = """
        outcome = {
            trigger = {
                custom_tooltip = {
                    text = berlin_conference_complete_tt
                    has_global_variable = all_berlin_conference_has_finished
                }
            }
            effect = {
                trigger_event = { id = joi_flavor_colony.2 }
            }
        }
        """
        bad_main_policy = _parse_main_journal_policy(bad_main_je)
        self.assertFalse(bad_main_policy["or_checks_deadlock"])
        self.assertFalse(bad_main_policy["effect_sets_finished_before_event_2"])
        bad_sim_b_dead = _simulate_final_round(
            participants=[named_gbr, named_fra],
            ballots={named_fra: 4},
            rankings={named_gbr: 1, named_fra: 2},
            settle_order=[named_gbr, named_fra],
            better=better,
            event_policy=event_policy,
            main_policy=bad_main_policy,
        )
        self.assertFalse(bad_sim_b_dead["click_17a"](named_gbr)["main_completed"])
        self.assertFalse(bad_sim_b_dead["annex_country"](named_fra)["main_completed"])
        bad_sim_b_zero = _simulate_final_round(
            participants=[named_gbr, named_fra],
            ballots={},
            rankings={named_gbr: 1, named_fra: 2},
            settle_order=[named_gbr, named_fra],
            better=better,
            event_policy=event_policy,
            main_policy=bad_main_policy,
        )
        self.assertFalse(bad_sim_b_zero["click_17a"](named_gbr)["main_completed"])

        # 最小反例 C：旧 17.b 在割地前写 all_berlin_conference_has_finished -> 时序检查失败。
        bad_opt_b = """
        trigger = { has_variable = berlin_conference_15_winner }
        name = joi_flavor_colony.17.b
        set_global_variable = all_berlin_conference_has_finished
        every_state = {
            limit = { OR = { state_region = s:STATE_LIBYA state_region = s:STATE_TRIPOLI state_region = s:STATE_LIBYAN_DESERT } }
            set_state_owner = root
        }
        """
        bad_c_policy = _parse_event_17_policy(opt_a, bad_opt_b)
        self.assertFalse(bad_c_policy["opt_b_has_default"])
        self.assertFalse(bad_c_policy["opt_b_removes_winner_after_transfer"])
        self.assertFalse(bad_c_policy["opt_b_sets_finished_after_remove"])
        bad_opt_b_with_remove = """
        trigger = { has_variable = berlin_conference_15_winner }
        name = joi_flavor_colony.17.b
        default_option = yes
        set_global_variable = all_berlin_conference_has_finished
        every_state = {
            limit = { OR = { state_region = s:STATE_LIBYA state_region = s:STATE_TRIPOLI state_region = s:STATE_LIBYAN_DESERT } }
            set_state_owner = root
        }
        remove_variable = berlin_conference_15_winner
        """
        bad_c2_policy = _parse_event_17_policy(opt_a, bad_opt_b_with_remove)
        self.assertTrue(bad_c2_policy["opt_b_removes_winner_after_transfer"])
        self.assertFalse(bad_c2_policy["opt_b_sets_finished_after_remove"])
        self.assertFalse(bad_c2_policy["opt_b_after_every_state"])


def _extract_blocks(text, key):
    blocks = []
    pattern = re.compile(rf"\b{re.escape(key)}\s*=\s*\{{")
    pos = 0
    while True:
        match = pattern.search(text, pos)
        if not match:
            break
        start = match.end()
        depth = 1
        cursor = start
        in_string = False
        while cursor < len(text) and depth > 0:
            ch = text[cursor]
            if ch == '"' and (cursor == 0 or text[cursor - 1] != "\\"):
                in_string = not in_string
            elif not in_string:
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
            cursor += 1
        if depth != 0:
            raise ValueError(f"Unclosed block: {key}")
        blocks.append(text[start:cursor - 1])
        pos = cursor
    return blocks


def _extract_first_block(text, key):
    blocks = _extract_blocks(text, key)
    if not blocks:
        raise ValueError(f"Missing block: {key}")
    return blocks[0]


def _parse_event_17_policy(opt_a, opt_b):
    opt_a_flat = " ".join(opt_a.split())
    opt_b_flat = " ".join(opt_b.split())
    opt_a_trigger = " ".join(_extract_first_block(opt_a, "trigger").split())
    opt_b_trigger = " ".join(_extract_first_block(opt_b, "trigger").split())
    every_state_match = re.search(r"\bevery_state\s*=\s*\{", opt_b)
    every_state_end = -1
    if every_state_match:
        depth = 1
        cursor = every_state_match.end()
        while cursor < len(opt_b) and depth > 0:
            if opt_b[cursor] == "{":
                depth += 1
            elif opt_b[cursor] == "}":
                depth -= 1
            cursor += 1
        every_state_end = cursor

    owner_idx = opt_b.find("set_state_owner = root")
    remove_idx = opt_b.find("remove_variable = berlin_conference_15_winner")
    finished_idx = opt_b.find("set_global_variable = all_berlin_conference_has_finished")
    return {
        "opt_a_sets_finished": "set_global_variable = all_berlin_conference_has_finished" in opt_a_flat,
        "opt_a_has_default": "default_option = yes" in opt_a_flat,
        "opt_a_guards_non_winner": "NOT = { has_variable = berlin_conference_15_winner }" in opt_a_trigger,
        "opt_b_has_default": "default_option = yes" in opt_b_flat,
        "opt_b_guards_winner": "has_variable = berlin_conference_15_winner" in opt_b_trigger,
        "opt_b_states": set(re.findall(r"state_region = s:(\w+)", opt_b_flat)),
        "opt_b_transfers_to_root": owner_idx != -1,
        "opt_b_removes_winner_after_transfer": owner_idx != -1 and remove_idx > owner_idx,
        "opt_b_sets_finished_after_remove": remove_idx != -1 and finished_idx > remove_idx,
        "opt_b_after_every_state": (
            every_state_end != -1 and remove_idx >= every_state_end and finished_idx >= every_state_end
        ),
    }


def _parse_main_journal_policy(main_je):
    outcome = _extract_first_block(main_je, "outcome")
    trigger = _extract_first_block(outcome, "trigger")
    tooltip = " ".join(_extract_first_block(trigger, "custom_tooltip").split())
    or_blocks = _extract_blocks(tooltip, "OR")
    or_body = " ".join(or_blocks[0].split()) if or_blocks else ""
    effect = " ".join(_extract_first_block(outcome, "effect").split())
    set_pos = effect.find("set_global_variable = all_berlin_conference_has_finished")
    ev_pos = effect.find("trigger_event = { id = joi_flavor_colony.2 }")
    return {
        "tooltip_wraps_or": "text = berlin_conference_complete_tt" in tooltip and bool(or_blocks),
        "or_checks_finished": "has_global_variable = all_berlin_conference_has_finished" in or_body,
        "or_checks_deadlock": (
            "AND = { has_global_variable = berlin_conference_15_var "
            "NOT = { any_country = { has_variable = berlin_conference_15_winner } } }"
        ) in or_body,
        "effect_sets_finished_before_event_2": set_pos != -1 and ev_pos != -1 and set_pos < ev_pos,
        "effect_starts_with_finished": effect.startswith("set_global_variable = all_berlin_conference_has_finished"),
    }


def _simulate_final_round(participants, ballots, rankings, settle_order, better, event_policy, main_policy):
    slot_order = [slot for slot, _ in SLOTS]
    state = {
        "alive": set(participants),
        "berlin_conference_15_var": False,
        "all_berlin_conference_has_finished": False,
        "winners": set(),
        "state_owners": {},
        "closed_events": {},
    }
    settle_count = 0
    winner = None
    for country in settle_order:
        if country not in state["alive"]:
            continue
        if state["berlin_conference_15_var"] or state["all_berlin_conference_has_finished"]:
            continue
        settle_count += 1
        state["berlin_conference_15_var"] = True
        best_votes = 0
        leader = country
        for slot in slot_order:
            if slot not in state["alive"]:
                continue
            votes = ballots.get(slot, 0)
            if votes > 0 and (
                votes > best_votes
                or (votes == best_votes and better(rankings[slot], rankings[leader]))
            ):
                leader = slot
                best_votes = votes
        if best_votes > 0:
            winner = leader
            state["winners"].add(leader)

    def evaluate_main():
        if main_policy["or_checks_deadlock"]:
            any_alive_winner = any(c in state["winners"] for c in state["alive"])
            completed = (
                state["all_berlin_conference_has_finished"]
                or (state["berlin_conference_15_var"] and not any_alive_winner)
            )
        else:
            completed = state["all_berlin_conference_has_finished"]
        if completed:
            if main_policy["effect_sets_finished_before_event_2"]:
                state["all_berlin_conference_has_finished"] = True
            for c in state["alive"]:
                state["closed_events"].setdefault(c, 0)
                state["closed_events"][c] += 1
        return {"main_completed": completed}

    def click_17a(country):
        if country not in state["alive"] or country in state["winners"]:
            raise AssertionError(f"{country} cannot click 17.a")
        if event_policy["opt_a_sets_finished"]:
            state["all_berlin_conference_has_finished"] = True
        return evaluate_main()

    def click_17b(country):
        if country not in state["alive"] or country not in state["winners"]:
            raise AssertionError(f"{country} cannot click 17.b")
        if event_policy["opt_b_transfers_to_root"]:
            for s in event_policy["opt_b_states"]:
                state["state_owners"][s] = country
        if event_policy["opt_b_removes_winner_after_transfer"]:
            state["winners"].discard(country)
        if event_policy["opt_b_sets_finished_after_remove"]:
            state["all_berlin_conference_has_finished"] = True
        return evaluate_main()

    def annex_country(country):
        state["alive"].discard(country)
        # 灭亡国的待选事件随国灭销毁，不触发 17.b。
        return evaluate_main()

    return {
        "state": state,
        "settle_count": settle_count,
        "winner": winner,
        "click_17a": click_17a,
        "click_17b": click_17b,
        "annex_country": annex_country,
    }
