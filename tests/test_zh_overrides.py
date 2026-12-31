import unittest

from test_mod import MOD, check_localization


class ChineseOverrideTests(unittest.TestCase):
    def test_vanilla_overrides_keep_vc_text(self):
        expected = {
            "Joffre": "霞飞",
            "failed_sick_man_main_tt": "未能完成#V 坦齐马特改革#!或#V 坦齐马特：中央集权#![concept_journal_entry]",
            "general_staff": "总参谋部",
            "manifest_destiny": "昭昭天命",
            "prestige_good_java_coffee": "爪哇咖啡",
            "state_trait_amazon_river": "亚马逊河",
            "state_trait_douro_river": "杜罗河",
            "state_trait_missouri_river": "密苏里河",
            "state_trait_rio_grande_river": "里奥格兰德河",
        }
        folder = MOD / "localization/simp_chinese"
        found = {key: [] for key in expected}
        for path in folder.rglob("*.yml"):
            keys = check_localization(path.read_bytes(), "simp_chinese")
            for key in expected.keys() & keys.keys():
                found[key].append((path.relative_to(folder).as_posix(), keys[key]))
        for key, text in expected.items():
            with self.subTest(key=key):
                self.assertEqual(found[key], [("replace/joi_overrides_l_simp_chinese.yml", text)])
