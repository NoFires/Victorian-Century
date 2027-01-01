import re
import unittest

from test_mod import MOD, check_localization, definition, script


GUI = "gui/journal_entry_widgets/tsarpoints_widgets.gui"


class JournalUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gui = (MOD / GUI).read_text(encoding="utf-8-sig")
        cls.widgets = dict(re.findall(
            r'(?ms)^flowcontainer = \{\s*name = "(widget_joi_\w+)"(.*?)^\}', cls.gui))

    def test_journal_widget_mounts(self):
        journals = "\n".join(script(p) for p in (MOD / "common/journal_entries").glob("*.txt"))
        journals = re.sub(r"(?m)^REPLACE(?:_OR_CREATE)?:", "", journals)
        mounts = re.findall(r'gui\s*=\s*"' + re.escape(GUI) + r'"\s+name\s*=\s*"(widget_joi_\w+)"', journals)
        self.assertCountEqual(mounts, self.widgets.keys())
        for name, body in self.widgets.items():
            groups = re.findall(r"GetJournalEntryGroup\('(\w+)'\)", body)
            for key in re.findall(r"GetType.GetKey, '(\w+)'", body):
                with self.subTest(widget=name, entry=key):
                    group = re.search(r"\bgroup\s*=\s*(\w+)", definition(journals, key))[1]
                    self.assertIn(group, groups)

    def test_journal_group_and_court_tooltip_labels(self):
        required = ("je_group_aus_empire", "je_group_erbfeind", "je_group_global_erbfeind",
                    "chinsese_royal_court_collapes")
        unique_en = ("chinsese_royal_court_collapes", "chinese_royal_court_collapse")
        for language in ("english", "simp_chinese"):
            labels = {}
            definitions = {key: [] for key in unique_en}
            for path in sorted((MOD / "localization" / language).rglob("*.yml")):
                entries = check_localization(path.read_bytes(), language)
                if language == "english":
                    for key in unique_en:
                        if key in entries:
                            definitions[key].append(path.relative_to(MOD).as_posix())
                labels.update(entries)
            for key in required:
                with self.subTest(language=language, key=key):
                    value = labels.get(key, "").strip()
                    if alias := re.fullmatch(r"\$(\w+)\$", value):
                        value = labels.get(alias[1], "").strip()
                    self.assertTrue(value)
                    self.assertNotIn(value, (key, f"${key}$"))
            if language == "english":
                for key in unique_en:
                    with self.subTest(language=language, unique_key=key):
                        self.assertEqual(len(definitions[key]), 1, f"{key}: {definitions[key]}")
                alias = re.fullmatch(r"\$(\w+)\$", labels["chinsese_royal_court_collapes"].strip())
                self.assertIsNotNone(alias)
                self.assertEqual(alias[1], "chinese_royal_court_collapse")
                self.assertIn(alias[1], labels)
                self.assertTrue(labels[alias[1]].strip())

    def test_agendas(self):
        agendas = {key: body for key, body in self.widgets.items() if key.endswith("_agendas")}
        self.assertEqual(len(agendas), 23)
        for name, body in agendas.items():
            self.assertIn("joi_agenda_list = {", body, name)
            self.assertIn('blockoverride "agenda_title"', body, name)
            self.assertIn("GetJournalEntryGroup(", body, name)
            self.assertIn("JournalEntry.GetType.GetKey", body, name)
        self.assertIn("Concatenate('joi_agenda_collapsed_', JournalEntry.GetType.GetKey)", self.gui)
        self.assertIn("Not(StringIsEmpty(JournalEntry.GetStatusDesc))", self.gui)
        self.assertIn("GreaterThan_int32(JournalEntry.GetNumPossibleScriptedButtons, '(int32)0')", self.gui)

    def test_empty_agenda_header_uses_the_same_children_as_the_list(self):
        # Global journals such as the German Confederation have no country owner.
        self.assertIn("GetScriptedGui(Concatenate('joi_has_agendas_', JournalEntry.GetType.GetKey))"
                      ".IsValid(GuiScope.SetRoot(GetPlayer.MakeScope).End)", self.gui)
        checks = script(MOD / "common/scripted_guis/joi_agendas.txt")
        for path in (MOD / "common/journal_entries").glob("*.txt"):
            for key, entry in re.findall(r"(?ms)^(?:\w+:)?(\w+)\s*=\s*\{(.*?)^\}", script(path)):
                for name in re.findall(r'name = "(widget_joi_\w+_agendas)"', entry):
                    check = definition(checks, "joi_has_agendas_" + key)
                    self.assertCountEqual(re.findall(r"has_journal_entry = (\w+)", check),
                                          re.findall(r"GetType.GetKey, '(\w+)'", self.widgets[name]), key)

    def test_peter_agenda_includes_far_east_followups(self):
        body = self.widgets["widget_joi_peter_instruction_agendas"]
        event = definition(script(MOD / "events/joi_flavor_rus.txt"), "joi_flavor_rus.10")
        for key in ("peter_instruction_vladivostok", "peter_instruction_conqueror_mongolia"):
            self.assertIn("type = " + key, event)
            self.assertEqual(body.count(f"'{key}'"), 1)

    def test_officeholders(self):
        for name, role in (("westminster_prime_minister", "prime_minister"),
                           ("supreme_court_chief_justice", "chief_justice"),
                           ("sublime_porte_grand_vizier", "grand_vizier")):
            body = self.widgets["widget_joi_" + name]
            self.assertIn(f"GetHighestProminenceCharacterOfRole('character_role_joi_{role}')", body)
            self.assertIn("joi_officeholder = {", body)
        self.assertIn("joi_westminster_is_caretaker", self.gui)
        self.assertIn("character_interactions_button = {", self.gui)
        self.assertIn("character_portrait_xl_torso_tsarpoint_historical_info_link = {", self.gui)

    def test_amendments_use_native_controls(self):
        court = definition(script(MOD / "common/journal_entries/united_states.txt"), "supreme_court")
        self.assertEqual(re.findall(r"scripted_button = supreme_court_(\d+)_button", court),
                         [str(i) for i in range(1, 21)])
        self.assertIn(f'gui = "{GUI}" name = "widget_joi_amendments" '
                      'container = "custom_widget_container_buttons"', " ".join(court.split()))
        body = self.widgets["widget_joi_amendments"]
        self.assertIn("JournalEntry.GetScriptedButtons", body)
        self.assertIn('text = "JOURNAL_ENTRY_POSSIBLE_ACTIONS"', body)
        self.assertIn("scripted_journal_entry_button = {", body)
        self.assertIn("scripted_journal_entry_goal = {", body)
        self.assertNotIn("ExecuteEffect", body)
