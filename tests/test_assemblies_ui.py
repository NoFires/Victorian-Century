import re
import unittest

from test_mod import MOD, check_localization, definition, script


GUI = "gui/journal_entry_widgets/joi_assemblies.gui"
CHAMBERS = {
    "united_states_congress": ("united_states", {
        "democratic_party": "party_us_democrats", "republican_party": "party_republicans",
    }),
    "franch_national_assembly": ("french republic", {
        "radicals_seat": "joi_radical_alliance", "conservative_seat": "joi_order_front",
        "socialist_seat": "joi_peoples_alliance", "communist_seat": "joi_communist_bloc",
    }),
    "der_reichstag": ("deutsch_vaterland", {
        "liberalism_progress": "party_liberal", "conservatism_progress": "party_conservative",
        "socialism_progress": "party_social_democrats",
    }),
    "imperial_diet": ("austrian_empire", {
        "aus_imperial_diet": "AUS", "hun_imperial_diet": "HUN", "boh_imperial_diet": "BOH",
        "pol_imperial_diet": "STATE_GALICIA", "ita_imperial_diet": "ITA", "yug_imperial_diet": "dyn_c_illyria",
    }),
}


class AssemblyUiTests(unittest.TestCase):
    def test_seat_counts_match_journal_and_faction(self):
        gui = (MOD / GUI).read_text(encoding="utf-8-sig")
        for key, (file, seats) in CHAMBERS.items():
            with self.subTest(journal=key):
                entry = definition(script(MOD / f"common/journal_entries/{file}.txt"), key)
                name = f"widget_joi_{key}"
                self.assertIn(f'gui = "{GUI}" name = "{name}" container = "custom_widget_container_je_icon"',
                              " ".join(entry.split()))
                self.assertIn("progressbar = yes", entry)
                body = gui.split(f'name = "{name}"')[1].split("\n}")[0]
                rows = re.findall(r"JournalEntry\.GetCountry\.MakeScope\.Var\('(\w+)'\).*?text = \"(\w+)\"", body, re.S)
                self.assertCountEqual(rows, seats.items())
                for var in seats:
                    self.assertRegex(entry, rf"\bname\s*=\s*{var}\b")

    def test_scale_comes_from_journal_and_zero_is_not_missing(self):
        gui = (MOD / GUI).read_text(encoding="utf-8-sig")
        self.assertIn("JournalEntry.GetTotalGoalValue", gui)
        self.assertIn("[Scope.IsSet]", gui)
        self.assertIn("[Not(Scope.IsSet)]", gui)
        self.assertIn("[Scope.GetValue|0]", gui)
        self.assertNotIn("onclick", gui)

    def test_labels_clear_the_dlc_badge(self):
        gui = (MOD / GUI).read_text(encoding="utf-8-sig")
        margin = re.search(r"margin_left = (\d+)", gui)
        self.assertIsNotNone(margin)
        self.assertGreaterEqual(int(margin[1]), 60)

    def test_french_labels(self):
        labels = CHAMBERS["franch_national_assembly"][1].values()
        for lang in ("english", "simp_chinese"):
            path = MOD / f"localization/{lang}/fra/joi_assembly_l_{lang}.yml"
            self.assertCountEqual(check_localization(path.read_bytes(), lang), labels)
