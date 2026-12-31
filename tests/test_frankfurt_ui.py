import re
import unittest

from test_mod import MOD, definition, script


GUI = "gui/journal_entry_widgets/joi_frankfurt.gui"
JE = "deutsch_frankfurter_nationalversammlung"


class FrankfurtUiTests(unittest.TestCase):
    def test_mounts_and_native_controls(self):
        journal = definition(script(MOD / "common/journal_entries/expand_journal.txt"), JE)
        for name, slot in (("support", "je_icon"), ("actions", "buttons")):
            mount = f'gui = "{GUI}" name = "widget_joi_frankfurt_{name}" container = "custom_widget_container_{slot}"'
            self.assertIn(mount, " ".join(journal.split()))
        gui = (MOD / GUI).read_text(encoding="utf-8-sig")
        self.assertEqual(re.findall(r'scripted_button = (\w+)', journal), [f"{JE}_{i}_button" for i in (1, 2)])
        self.assertEqual(gui.count('datamodel = "[JournalEntry.GetScriptedButtons]"'), 1)
        self.assertIn("scripted_journal_entry_button = {", gui)
        self.assertNotIn("ExecuteEffect", gui)
        for flag in ("great_power_leave_frankfurter", "great_power_refuse_all_crown_var"):
            self.assertIn(f"global_var:{flag} >= 2", journal)
            self.assertIn(f"GetGlobalVariable('{flag}').GetValue|0]#!/2", gui)

    def test_support_is_by_rank_and_faction(self):
        gui = (MOD / GUI).read_text(encoding="utf-8-sig")
        bars = script(MOD / "common/scripted_progress_bars/joi_ger_scripted_progress_bars.txt")
        events = script(MOD / "events/joi_flavor_expand.txt")
        flags = re.findall(r"GetGlobalVariable\('(\w+)'\)\.IsSet", gui)
        self.assertEqual(len(flags), 12)
        self.assertEqual(set(flags), set(re.findall(r"has_global_variable = (\w+_power_support_\w+)", bars)))
        for flag in flags:
            self.assertIn(f"name = {flag} months = 1", events)
        self.assertIn("ScriptedProgressBar.IsDynamic", gui)
        self.assertIn("JournalEntry.GetCurrentBarValue(ScriptedProgressBar.Self)", gui)
        self.assertIn("ScriptedProgressBar.GetPeriodicProgressBreakdown", gui)
