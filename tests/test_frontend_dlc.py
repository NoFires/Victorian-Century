import re
import unittest

from test_mod import MOD, script


GUI = MOD / "gui/frontend/frontend_dlc.gui"


class FrontendDlcTests(unittest.TestCase):
    def test_dlc_types_override_the_vanilla_file_once(self):
        types = ("dlc_collection", "dlc_button", "vc_dlc_button")
        registrations = [(key, path) for path in (MOD / "gui").rglob("*.gui")
                         for key in re.findall(r"(?m)^\s*type\s+(\w+)\s*=", script(path)) if key in types]
        self.assertCountEqual(registrations, [(key, GUI) for key in types])
        self.assertFalse((MOD / "gui/00_MDF_frontend_dlc.gui").exists())

    def test_only_official_dlc_buttons_open_the_store(self):
        self.assertTrue(GUI.is_file())
        controls = dict(re.findall(r"(?ms)^\s*type\s+(\w+)\s*=(.*?)(?=^\s*type\s+\w+\s*=|\Z)", script(GUI)))
        collection = controls["dlc_collection"]
        vc = "EqualTo_string(Dlc.GetName, Localize('dlc_vc'))"
        self.assertIn("[GetDlcCollection]", collection)
        self.assertEqual(re.findall(r'visible = "\[(.*?)\]"', collection),
                         [f"And(Dlc.IsMajor, Not({vc}))", f"And(Not(Dlc.IsMajor), Not({vc}))", vc])
        self.assertEqual(re.findall(r"\b(\w*dlc_button)\s*=", collection),
                         ["dlc_button", "dlc_button", "vc_dlc_button"])
        for value in ("TransparentIfFalse( Dlc.IsEnabled )", "Dlc.ShowInStore", "Dlc.GetIcon", "DLC_BUTTON_TOOLTIP"):
            self.assertIn(value, controls["dlc_button"])
        icon = "gfx/interface/icons/dlc_icons/dlc_vc.png"
        self.assertTrue((MOD / icon).is_file())
        self.assertIn(icon, controls["vc_dlc_button"])
        self.assertIn("MDF_MOD_DLC_BUTTON_TOOLTIP", controls["vc_dlc_button"])
        self.assertNotIn("onclick", controls["vc_dlc_button"])

    def test_vc_name_and_tooltip_are_localized(self):
        for language in ("english", "simp_chinese"):
            keys = [key for path in (MOD / "localization" / language).rglob("*.yml")
                    for key in re.findall(r'(?m)^\s*(dlc_vc|MDF_MOD_DLC_BUTTON_TOOLTIP):\d*\s*"[^"]+"',
                                          path.read_text(encoding="utf-8-sig"))]
            self.assertCountEqual(keys, ["dlc_vc", "MDF_MOD_DLC_BUTTON_TOOLTIP"], language)
