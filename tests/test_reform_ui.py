import re
import unittest

from test_mod import MOD, definition, script


class ReformUiTests(unittest.TestCase):
    def test_portrait_uses_mutable_character_context(self):
        gui = script(MOD / "gui/journal_entry_widgets/joi_reforms.gui")
        self.assertIn('datacontext = "[AccessPlayer.AccessRuler]"', gui)
        self.assertNotIn("JournalEntry.GetCountry.AccessRuler", gui)

    def test_reform_steps_follow_real_objectives(self):
        path = "gui/journal_entry_widgets/joi_reforms.gui"
        for country, key, goal in (
            ("russia_mother", "alexander_reform", 4),
            ("china_dynasty", "western_affairs_movement", 6),
            ("china_dynasty", "hundred_days_reform", 3),
        ):
            with self.subTest(key=key):
                journals = script(MOD / f"common/journal_entries/{country}.txt")
                entry = " ".join(definition(journals, key).split())
                name = f"widget_joi_{key}_progress"
                self.assertIn(f'gui = "{path}" name = "{name}" container = "custom_widget_container_je_icon"', entry)
                self.assertIn(f"current_value = {{ value = var:{key}_var }}", entry)
                self.assertIn(f"goal_add_value = {{ add = {goal} }}", entry)
                self.assertEqual(len(re.findall(rf"name = {key}_var\s+add = 1\b", journals)), goal)
                gui = (MOD / path).read_text(encoding="utf-8-sig")
                widget = gui.split(f'name = "{name}"')[1].split("\n}", 1)[0]
                self.assertIn(f"DataModelRepeatedItem('(int32){goal}')", widget)
                self.assertIn(f"Var('{key}_var').GetValue|0]#! / {goal}", widget)
                self.assertIn(f"FixedPointToInt(JournalEntry.GetCountry.MakeScope.Var('{key}_var').GetValue)", widget)
                self.assertIn("PdxGuiWidget.AccessParent.GetIndexInDataModel", widget)
