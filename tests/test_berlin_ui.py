import re
import unittest

from test_mod import MOD, definition, script


class BerlinUiTests(unittest.TestCase):
    def test_ballot_belongs_to_the_active_round(self):
        entries = script(MOD / "common/journal_entries/berlin_conference.txt")
        main = " ".join(definition(entries, "berlin_conference").split())
        path = "gui/journal_entry_widgets/joi_berlin.gui"
        self.assertIn(f'gui = "{path}" name = "widget_joi_berlin" '
                      'container = "custom_widget_container_1"', main)
        self.assertNotIn("scripted_button =", main)

        gui = (MOD / path).read_text(encoding="utf-8-sig")
        self.assertIn('name = "widget_joi_berlin"', gui)
        group = re.search(r"\bgroup = (\w+)", main)[1]
        self.assertIn(f"GetJournalEntryGroup('{group}')", gui)
        self.assertIn("JournalEntryGroup.GetActiveJournalEntryTypes(GetPlayer.Self)", gui)
        rounds = re.findall(r"(?m)^(berlin_conference_\w+) = \{", entries)
        self.assertCountEqual(re.findall(r"JournalEntry.GetType.GetKey, '(\w+)'", gui), rounds)
        buttons = script(MOD / "common/scripted_buttons/joi_colony_buttons.txt")
        proposals = re.findall(r"(?m)^(berlin_conference_proposal_\w+)\s*=\s*\{", buttons)
        self.assertTrue(proposals)
        for key in rounds:
            child = definition(entries, key)
            self.assertIn(f"group = {group}", child)
            self.assertCountEqual(re.findall(r"scripted_button\s*=\s*(berlin_conference_proposal_\w+)", child),
                                  proposals, key)

        self.assertRegex(gui, r'flowcontainer = \{\s*datacontext = '
                         r'"\[AccessPlayer.GetJournalEntry\(JournalEntryType.Self\)\]"')
        self.assertIn("joi_agenda_entry = {", gui)
        self.assertEqual(gui.count("JournalEntry.GetScriptedButtons"), 1)
        self.assertIn("scripted_journal_entry_button = {", gui)
        self.assertNotIn("ExecuteEffect", gui)
        self.assertNotIn("GetDataModelSize", gui)
