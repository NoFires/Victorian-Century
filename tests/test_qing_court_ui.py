import re
import unittest

from test_mod import MOD, definition, script


class QingCourtUiTests(unittest.TestCase):
    def test_court_displays_independent_influence_and_keeps_native_actions(self):
        path = "gui/journal_entry_widgets/joi_qing_court.gui"
        key = "chinsese_royal_court"
        court = definition(script(MOD / "common/journal_entries/china_dynasty.txt"), key)
        self.assertIn(f'gui = "{path}" name = "widget_joi_qing_court" container = "custom_widget_container_je_icon"',
                      " ".join(court.split()))
        self.assertIn(f"desc = status_{key}_always", court)
        self.assertIn("progressbar = yes", court)
        gui = (MOD / path).read_text(encoding="utf-8-sig")
        self.assertIn('name = "widget_joi_qing_court"', gui)
        self.assertIn("AccessPlayer.AccessRuler", gui)
        self.assertNotIn("ExecuteEffect", gui)
        self.assertNotIn(f"Var('{key}_var')", gui)
        self.assertIn("Scope.IsSet", gui)
        self.assertIn("Not(Scope.IsSet)", gui)
        self.assertIn("FixedPointToFloat(", gui)
        self.assertIn("max = 1000", gui)
        buttons = script(MOD / "common/scripted_buttons/joi_china_buttons.txt")
        rows = gui.split("joi_qing_influence_row = {")[1:]
        self.assertEqual(len(rows), 4)
        for i, (row, faction) in enumerate(zip(rows, ("bureaucrat", "emperor", "eunuch", "woman")), 1):
            var = f"{key}_{faction}_var"
            button = f"{key}_{i}_button"
            self.assertIn(f"scripted_button = {button}", court)
            self.assertIn(f"var:{var} >= 300", definition(buttons, button))
            self.assertIn(f"JournalEntry.GetCountry.MakeScope.Var('{var}')", row)
            self.assertIn(f'text = "{button}_tt"', row)
        self.assertEqual(len(re.findall(rf"var:{key}_\w+_var > var:{key}_\w+_var", court)), 12)
