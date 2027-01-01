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
