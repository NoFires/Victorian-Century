"""Synthetic unit tests for tools/compat_log_diff.py (stdlib only, no local paths)."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "compat_log_diff.py"

sys.path.insert(0, str(ROOT / "tools"))
import compat_log_diff as cld  # noqa: E402


def _write_log(path: Path, content: str, mtime: float | None = None) -> Path:
    path.write_text(content, encoding="utf-8")
    if mtime is not None:
        os.utime(path, (mtime, mtime))
    return path


def _snapshot_tree(folder: Path) -> dict[str, tuple[int, int]]:
    return {
        p.relative_to(folder).as_posix(): (p.stat().st_size, p.stat().st_mtime_ns)
        for p in sorted(folder.rglob("*"))
        if p.is_file()
    }


def _invoke_main(*args: str) -> tuple[int, str, str]:
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
        code = cld.main(list(args))
    return code, stdout_buf.getvalue(), stderr_buf.getvalue()


class CompatLogDiffTests(unittest.TestCase):
    def test_rotated_volumes_multiline_and_classification(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            vanilla = base / "vanilla"
            vc = base / "vc"
            vanilla.mkdir()
            vc.mkdir()

            _write_log(
                vanilla / "error.1.log",
                "[10:00:01][E][jomini_script_system.cpp:278]: Script system error!\n"
                "  Error: Unknown trigger 'foo_shared'\n"
                "  Script location: file: common/shared.txt line: 12\n"
                "[10:00:02][W][gui_manager.cpp:99]: Shared single warning\n",
            )
            _write_log(
                vanilla / "error.log",
                "[10:01:00][E][old_sys.cpp:42]: Only in vanilla baseline\n",
            )

            _write_log(
                vc / "error.1.log",
                "[21:10:00][W][gui_manager.cpp:99]: Shared single warning\n"
                "[21:10:05][E][jomini_effect.cpp:501]: Script system error!\n"
                "  Error: Undefined modifier 'joi_new_mod'\n"
                "  Script location: file: common/vc_new.txt line: 88\n",
            )
            _write_log(
                vc / "error.log",
                "[21:11:00][E][jomini_script_system.cpp:278]: Script system error!\n"
                "  Error: Unknown trigger 'foo_shared'\n"
                "  Script location: file: common/shared.txt line: 12\n"
                "[21:11:30][W][gui_manager.cpp:99]: Shared single warning\n"
                "[21:12:00][W][vc_only.cpp:7]: VC rotated extra warning\n",
            )

            before_v = _snapshot_tree(vanilla)
            before_c = _snapshot_tree(vc)

            report = cld.diff_log_dirs(vanilla, vc, worktree=None)
            err = report["error_logs"]

            self.assertEqual(err["vanilla_files"], ["error.1.log", "error.log"])
            self.assertEqual(err["vc_files"], ["error.1.log", "error.log"])
            self.assertEqual(err["vanilla_raw_count"], 3)
            self.assertEqual(err["vc_raw_count"], 5)
            self.assertEqual(err["vanilla_unique_count"], 3)
            self.assertEqual(err["vc_unique_count"], 4)

            summary = err["summary"]
            self.assertEqual(summary["added_unique"], 2)
            self.assertEqual(summary["added_occurrences"], 2)
            self.assertEqual(summary["common_unique"], 2)
            self.assertEqual(summary["common_vanilla_occurrences"], 2)
            self.assertEqual(summary["common_vc_occurrences"], 3)
            self.assertEqual(summary["removed_unique"], 1)
            self.assertEqual(summary["removed_occurrences"], 1)

            added_sources = [item["source_file"] for item in err["added"]]
            self.assertEqual(added_sources, ["jomini_effect.cpp:501", "vc_only.cpp:7"])
            self.assertIn("joi_new_mod", err["added"][0]["signature"])
            self.assertIn("line: 88", err["added"][0]["signature"])

            removed_sources = [item["source_file"] for item in err["removed"]]
            self.assertEqual(removed_sources, ["old_sys.cpp:42"])

            # Verify read-only: no files created or modified.
            self.assertEqual(_snapshot_tree(vanilla), before_v)
            self.assertEqual(_snapshot_tree(vc), before_c)

    def test_min_mtime_filters_stale_rotated_volumes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            vanilla = base / "vanilla"
            vc = base / "vc"
            vanilla.mkdir()
            vc.mkdir()

            threshold = datetime(2027, 1, 2, 12, 0, 0, tzinfo=timezone.utc).timestamp()
            stale = threshold - 3600
            fresh = threshold + 60

            _write_log(vanilla / "error.2.log", "[08:00:00][E][stale.cpp:1]: Old vanilla stale\n", mtime=stale)
            _write_log(vanilla / "error.1.log", "[12:00:10][E][keep.cpp:2]: Fresh shared\n", mtime=fresh)
            _write_log(vanilla / "error.log", "[12:00:20][E][keep.cpp:3]: Fresh vanilla only\n", mtime=fresh)

            _write_log(vc / "error.2.log", "[08:00:00][E][stale.cpp:9]: Old VC stale\n", mtime=stale)
            _write_log(vc / "error.1.log", "[12:00:15][E][keep.cpp:2]: Fresh shared\n", mtime=fresh)
            _write_log(vc / "error.log", "[12:00:25][E][keep.cpp:4]: Fresh VC only\n", mtime=fresh)

            for min_mtime_arg in (str(threshold), "2027-01-02T12:00:00Z"):
                parsed_mtime = cld.parse_min_mtime(min_mtime_arg)
                err = cld.diff_log_dirs(vanilla, vc, min_mtime=parsed_mtime, worktree=None)["error_logs"]
                self.assertEqual(err["vanilla_skipped_files"], ["error.2.log"])
                self.assertEqual(err["vc_skipped_files"], ["error.2.log"])
                self.assertEqual(err["summary"]["added_unique"], 1)
                self.assertEqual(err["summary"]["common_unique"], 1)
                self.assertEqual(err["summary"]["removed_unique"], 1)
                all_sigs = " ".join(
                    item["signature"]
                    for bucket in ("added", "common", "removed")
                    for item in err[bucket]
                )
                self.assertNotIn("stale", all_sigs.lower())

    def test_vic3_1153_error_type_classification(self) -> None:
        redactor = cld.PathRedactor(worktree=None)
        cases = (
            (
                "[12:00:01][jomini_script_system.cpp:100]: Variable 'achieve_erbfeind_goal_var' is used but is never set\n",
                "unused_variable",
            ),
            (
                "[12:00:02][jomini_script_system.cpp:101]: Global variable 'old_flag' is set but never used\n",
                "unused_variable",
            ),
            (
                "[12:00:03][jomini_eventmanager.cpp:55]: Event 'can_aus.5' is orphaned\n",
                "orphaned_event",
            ),
            (
                "[12:00:04][jomini_eventmanager.cpp:56]: Event meiji.1 is never triggered\n",
                "orphaned_event",
            ),
            (
                "[12:00:05][jomini_eventtarget.cpp:704]: Feeding data into an event target link that doesn't require data. Link replace\n",
                "eventtarget_error",
            ),
            (
                "[12:00:06][jomini_eventtarget.cpp:708]: Event target link 'bad_scope' not found\n",
                "eventtarget_error",
            ),
            (
                "[12:00:07][pdx_data_localize.cpp:88]: Localization key 'je_acw_keep_dixie' is redundant\n",
                "redundant_loc",
            ),
            (
                "[12:00:08][pdx_data_localize.cpp:89]: Duplicate localization key 'foo_dup'\n",
                "redundant_loc",
            ),
            (
                "[12:00:09][media_manager.cpp:44]: Unknown media alias 'votp_barricade'\n",
                "missing_media",
            ),
            (
                "[12:00:10][media_manager.cpp:45]: Failed to open video 'dlc014_ip3/ip3_policeraid.bk2'\n",
                "missing_media",
            ),
            # Non-collision checks with existing categories
            (
                "[12:00:11][pdx_data_localize.cpp:90]: Localization key 'missing_foo' not found\n",
                "missing_localization",
            ),
            (
                "[12:00:12][jomini_effect.cpp:12]: Attacker 'NULL_OBJ'\n",
                "invalid_scope",
            ),
            (
                "[12:00:13][jomini_trigger.cpp:19]: Unknown trigger 'nope_trig'\n",
                "undefined_key",
            ),
            (
                "[12:00:14][graphics.cpp:77]: Missing texture 'gfx/icons/missing.dds'\n",
                "missing_asset",
            ),
        )
        for line, expected_type in cases:
            with self.subTest(expected_type=expected_type, line=line.strip()):
                entry = cld.parse_log_entries(line, redactor)[0]
                self.assertEqual(entry.error_type, expected_type)

    def test_path_redaction_windows_posix_worktree_and_extra_redact(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_worktree = base / "synth_worktree"
            vanilla = base / "vanilla"
            vc = base / "vc"
            fake_worktree.mkdir()
            vanilla.mkdir()
            vc.mkdir()

            win_path = r"C:\Users\LeakWinUser\Documents\Paradox Interactive\Victoria 3\mod\test.txt"
            nested_game_path = r"C:\Users\NestedAlice\Games\Vic3Custom\game\events\a.txt"
            custom_game_posix = "D:/SynthGameDir/Victoria3/common/foo.txt"
            esc_path = r"C:\\Users\\LeakEscUser\\Documents\\logs\\error.log"
            linux_path = "/home/leaklinuxuser/vic3/common/foo.txt"
            mac_path = "/Users/leakmacuser/Library/Victoria3/bar.txt"
            wt_path_posix = fake_worktree.as_posix() + "/vc/events/joi_test.txt"

            _write_log(vanilla / "error.log", "[10:00:00][W][io.cpp:1]: Baseline clean\n")
            _write_log(
                vc / "error.log",
                f"[11:00:00][E][io.cpp:2]: Failed reading {win_path}\n"
                f"  Mirror: {esc_path}\n"
                f"[11:00:01][E][io.cpp:3]: Missing {linux_path} and {mac_path}\n"
                f"[11:00:02][E][io.cpp:4]: Script error in {wt_path_posix}\n"
                f"[11:00:03][E][io.cpp:5]: Loaded {custom_game_posix} and {nested_game_path}\n",
            )
            _write_log(
                vc / "database_conflicts.log",
                f"[11:01:00][database.cpp:55]: Object 'joi_secret_obj' in {win_path} overridden by {wt_path_posix}\n",
            )

            extra_rules = cld.parse_extra_redactions(
                [
                    "D:/SynthGameDir/Victoria3=<GAME_DIR>",
                    r"C:\Users\NestedAlice\Games\Vic3Custom=<NESTED_GAME>",
                ]
            )
            report = cld.diff_log_dirs(
                vanilla,
                vc,
                worktree=fake_worktree,
                extra_redactions=extra_rules,
            )
            for out in (json.dumps(report, ensure_ascii=False), cld.format_markdown(report)):
                self.assertIn("<USER_DIR>", out)
                self.assertIn("<WORKTREE>", out)
                self.assertIn("<GAME_DIR>", out)
                self.assertIn("<NESTED_GAME>", out)
                for secret in (
                    "LeakWinUser",
                    "NestedAlice",
                    "SynthGameDir",
                    "Vic3Custom",
                    "LeakEscUser",
                    "leaklinuxuser",
                    "leakmacuser",
                    "synth_worktree",
                ):
                    self.assertNotIn(secret, out)

    def test_database_conflicts_lists_overridden_objects(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            vanilla = base / "vanilla"
            vc = base / "vc"
            vanilla.mkdir()
            vc.mkdir()

            _write_log(
                vanilla / "database_conflicts.1.log",
                "[09:00:00][db.cpp:10]: Object 'je_shared_override' in common/a.txt overridden by common/b.txt\n",
            )
            _write_log(
                vanilla / "database_conflicts.log",
                "[09:01:00][db.cpp:10]: Object 'old_vanilla_obj' in common/old1.txt overridden by common/old2.txt\n",
            )
            _write_log(
                vc / "database_conflicts.log",
                "[10:00:00][db.cpp:10]: Object 'je_shared_override' in common/a.txt overridden by common/b.txt\n"
                "[10:00:05][db.cpp:10]: Object 'joi_new_override' in common/journal_entries/01_x.txt overridden by common/journal_entries/02_x.txt\n",
            )

            report = cld.diff_log_dirs(vanilla, vc, worktree=None)
            conf = report["database_conflicts"]
            self.assertEqual(conf["summary"]["added_unique"], 1)
            self.assertEqual(conf["summary"]["common_unique"], 1)
            self.assertEqual(conf["summary"]["removed_unique"], 1)

            by_obj = {row["object_id"]: row for row in conf["overridden_objects"]}
            self.assertEqual(set(by_obj), {"je_shared_override", "old_vanilla_obj", "joi_new_override"})
            self.assertEqual(by_obj["joi_new_override"]["status"], "added")
            self.assertEqual(
                by_obj["joi_new_override"]["files"],
                ["common/journal_entries/01_x.txt", "common/journal_entries/02_x.txt"],
            )
            self.assertEqual(by_obj["je_shared_override"]["status"], "common")
            self.assertEqual(by_obj["old_vanilla_obj"]["status"], "removed")

            md_out = cld.format_markdown(report)
            for obj_id in ("je_shared_override", "old_vanilla_obj", "joi_new_override"):
                self.assertIn(obj_id, md_out)
            self.assertIn("database_conflicts.log", md_out)

    def test_minimal_counterexamples(self) -> None:
        redactor = cld.PathRedactor(worktree=None)

        # Counterexample 1: Equal total counts MUST still flag added/removed.
        v_set = cld.ParsedLogSet(included_files=["error.log"], raw_count=1)
        c_set = cld.ParsedLogSet(included_files=["error.log"], raw_count=1)
        v_key = cld.parse_log_entries("[00:00:01][E][sys.cpp:1]: Error A\n", redactor)[0]
        c_key = cld.parse_log_entries("[00:00:02][E][sys.cpp:1]: Error B\n", redactor)[0]
        v_set.counts[v_key] = 1
        c_set.counts[c_key] = 1
        diff = cld._diff_log_sets(v_set, c_set)
        self.assertEqual(diff["vanilla_unique_count"], diff["vc_unique_count"])
        self.assertEqual(diff["summary"]["added_unique"], 1)
        self.assertEqual(diff["summary"]["removed_unique"], 1)
        self.assertEqual(diff["summary"]["common_unique"], 0)

        # Counterexample 2: Different continuation line MUST NOT collapse to common.
        k1 = cld.parse_log_entries(
            "[00:00:01][E][jomini_effect.cpp:9]: Script system error!\n  Error: obj_one\n",
            redactor,
        )[0]
        k2 = cld.parse_log_entries(
            "[00:00:02][E][jomini_effect.cpp:9]: Script system error!\n  Error: obj_two\n",
            redactor,
        )[0]
        self.assertNotEqual(k1, k2)

        # Counterexample 3: Missing dir, bad --min-mtime, malformed --extra-redact exit non-zero.
        with tempfile.TemporaryDirectory() as tmp:
            existing = Path(tmp) / "ok"
            existing.mkdir()
            missing = Path(tmp) / "does_not_exist"

            bad_dir_code, _, bad_dir_err = _invoke_main(
                "--vanilla-logs", str(missing), "--vc-logs", str(existing)
            )
            self.assertNotEqual(bad_dir_code, 0)
            self.assertTrue(bad_dir_err)

            bad_mtime_code, _, bad_mtime_err = _invoke_main(
                "--vanilla-logs",
                str(existing),
                "--vc-logs",
                str(existing),
                "--min-mtime",
                "not-a-timestamp",
            )
            self.assertNotEqual(bad_mtime_code, 0)
            self.assertTrue(bad_mtime_err)

            for bad_rule in ("missing_equals", "=TOKEN", "PREFIX="):
                bad_redact_code, _, bad_redact_err = _invoke_main(
                    "--vanilla-logs",
                    str(existing),
                    "--vc-logs",
                    str(existing),
                    "--extra-redact",
                    bad_rule,
                )
                self.assertNotEqual(bad_redact_code, 0)
                self.assertTrue(bad_redact_err)

            # No error logs means there is no evidence for a comparison.
            empty_code, empty_out, empty_err = _invoke_main(
                "--vanilla-logs",
                str(existing),
                "--vc-logs",
                str(existing),
                "--format",
                "json",
            )
            self.assertNotEqual(empty_code, 0, empty_err)
            empty_report = json.loads(empty_out)
            self.assertEqual(empty_report["error_logs"]["vanilla_unique_count"], 0)
            self.assertEqual(empty_report["database_conflicts"]["overridden_objects"], [])

    def test_missing_or_filtered_volumes_are_not_empty_logs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            left, right = Path(tmp) / "left", Path(tmp) / "right"
            left.mkdir()
            right.mkdir()
            for prefix in ("error", "database_conflicts"):
                _write_log(left / f"{prefix}.1.log", "[12:00:01][db.cpp:3]: Example\n", mtime=200)
                _write_log(right / f"{prefix}.log", "old\n", mtime=100)
            for vanilla, vc in ((left, right), (right, left)):
                args = ["--vanilla-logs", str(vanilla), "--vc-logs", str(vc), "--min-mtime", "150"]
                code, out, _ = _invoke_main(*args, "--format", "json")
                self.assertNotEqual(code, 0)
                for key in ("error_logs", "database_conflicts"):
                    section = json.loads(out)[key]
                    self.assertIsNone(section["summary"])
                    self.assertEqual(section["added"] + section["removed"], [])
                self.assertIn("无法比较", _invoke_main(*args)[1])

            _write_log(right / "error.log", "", mtime=200)
            code, out, err = _invoke_main(
                "--vanilla-logs", str(left), "--vc-logs", str(right),
                "--min-mtime", "150", "--format", "json",
            )
            self.assertEqual(code, 0, err)
            report = json.loads(out)
            self.assertEqual(report["error_logs"]["summary"]["removed_unique"], 1)
            self.assertIsNone(report["database_conflicts"]["summary"])

    def test_cli_subprocess_smoke(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            vanilla = base / "vanilla"
            vc = base / "vc"
            vanilla.mkdir()
            vc.mkdir()

            threshold = datetime(2027, 1, 2, 12, 0, 0, tzinfo=timezone.utc).timestamp()
            _write_log(vanilla / "error.log", "[12:00:01][W][base.cpp:1]: Base warning\n", mtime=threshold + 5)
            _write_log(
                vc / "error.log",
                "[12:00:02][W][base.cpp:1]: Base warning\n"
                "[12:00:03][jomini_eventtarget.cpp:704]: Feeding data into an event target link that doesn't require data. Link replace at D:/SecretGameRoot/common/x.txt\n",
                mtime=threshold + 5,
            )

            before_v = _snapshot_tree(vanilla)
            before_c = _snapshot_tree(vc)

            proc = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-X",
                    "utf8",
                    str(TOOL),
                    "--vanilla-logs",
                    str(vanilla),
                    "--vc-logs",
                    str(vc),
                    "--min-mtime",
                    "2027-01-02T12:00:00Z",
                    "--extra-redact",
                    "D:/SecretGameRoot=<GAME_DIR>",
                    "--format",
                    "json",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(proc.stdout)
            added = report["error_logs"]["added"]
            self.assertEqual(len(added), 1)
            self.assertEqual(added[0]["error_type"], "eventtarget_error")
            self.assertIn("<GAME_DIR>", added[0]["signature"])
            self.assertNotIn("SecretGameRoot", proc.stdout)
            self.assertEqual(_snapshot_tree(vanilla), before_v)
            self.assertEqual(_snapshot_tree(vc), before_c)


if __name__ == "__main__":
    unittest.main()
