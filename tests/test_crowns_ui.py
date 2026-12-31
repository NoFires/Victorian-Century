import re
import unittest

from test_mod import MOD, definition, script


GUI = "gui/journal_entry_widgets/joi_crowns.gui"
JOURNALS = script(MOD / "common/journal_entries/austrian_empire.txt")


class CrownUiTests(unittest.TestCase):
    def test_crown_autonomy_and_imperial_tally_are_distinct(self):
        court = " ".join(definition(JOURNALS, "austrian_crown").split())
        self.assertIn(f'gui = "{GUI}" name = "widget_joi_crowns" container = "custom_widget_container_je_icon"', court)
        self.assertIn("current_value = { value = var:austrian_crown_var }", court)
        self.assertIn("goal_add_value = { add = 6 }", court)
        event = definition(script(MOD / "events/joi_flavor_aus.txt"), "joi_flavor_aus.2")
        crowns = re.findall(r"type = (\w+_crown)\b", event)
        self.assertEqual(len(crowns), 6)

        gui = (MOD / GUI).read_text(encoding="utf-8-sig")
        overview = gui.split('name = "widget_joi_crowns"')[1].split("\n}", 1)[0]
        self.assertCountEqual(re.findall(r"JournalEntry.GetType.GetKey, '(\w+)'", overview), crowns)
        self.assertIn("Var('austrian_crown_var').GetValue|0]#! / 6", overview)
        self.assertIn("JournalEntry.GetGoalProgressValue|1", gui)
        margin = re.search(r"margin_left = (\d+)", overview)
        self.assertIsNotNone(margin)
        self.assertGreaterEqual(int(margin[1]), 60)
        self.assertIn('text = "habsburg_territory_autonomy"', gui)
        self.assertNotIn("green_checkmark", gui)
        for key in crowns:
            with self.subTest(key=key):
                child = " ".join(definition(JOURNALS, key).split())
                self.assertIn(f'gui = "{GUI}" name = "widget_joi_crown_detail"', child)
                self.assertIn(f"current_value = {{ value = var:{key}_var }}", child)
                self.assertIn(f"var:{key}_var <= 0", child)
                self.assertIn("change_variable = { name = austrian_crown_var add = 1 }", child)
                self.assertEqual(child.count("scripted_button = "), 4)

    def test_hungarian_crown_starts_nobles_problem_once(self):
        event = definition(script(MOD / "events/joi_flavor_aus.txt"), "joi_flavor_aus.2")
        crown = definition(JOURNALS, "hungarian_crown")
        self.assertIn("type = hungarian_crown", event)
        self.assertEqual(len(re.findall(r"add_journal_entry\s*=\s*\{\s*type\s*=\s*hungarian_nobles_problem\b",
                                        event + crown)), 1)

    def test_navigation_uses_active_journals_only(self):
        self.assertTrue((MOD / GUI).is_file())
        gui = script(MOD / GUI)
        for key in re.findall(r"JournalEntry.GetType.GetKey, '(\w+)'", gui):
            self.assertIn("group = je_group_aus_empire", definition(JOURNALS, key))
        self.assertIn("GetJournalEntryGroup('je_group_aus_empire')", gui)
        self.assertIn("JournalEntryGroup.GetActiveJournalEntryTypes(GetPlayer.Self)", gui)
        self.assertIn("AccessPlayer.GetJournalEntry(JournalEntryType.Self)", gui)
        self.assertIn('enabled = "[JournalEntry.IsActive]"', gui)
        self.assertEqual(set(re.findall(r'onclick = "([^"]+)"', gui)),
                         {"[InformationPanelBar.OpenJournalEntryPanel(JournalEntry.AccessSelf)]"})
        self.assertNotIn("ExecuteEffect", gui)
        for key in ("austrian_crown", "hungarian_nobles_problem", "marching_through_budapest"):
            self.assertIn(f"JournalEntry.GetType.GetKey, '{key}'", gui)
        self.assertIn('name = "widget_joi_hungarian_prerequisites"', definition(JOURNALS, "hungarian_crown"))
