"""Synthetic unit tests for tools/save_hash_check.py (zero local paths required)."""

from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "save_hash_check.py"

sys.path.insert(0, str(ROOT / "tools"))
import save_hash_check as shc  # noqa: E402


def _run_cli_subprocess(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(TOOL), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def _run_main(*args: str) -> tuple[int, str, str]:
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
        code = shc.main(list(args))
    return code, stdout_buf.getvalue(), stderr_buf.getvalue()


def _write_plaintext_save(path: Path) -> None:
    content = (
        "SAV0100\n"
        "meta_data={\n"
        '\tversion="1.15.3"\n'
        "\tgame_date=1836.2.1\n"
        '\tname="Prussia"\n'
        "\tmods={\n"
        '\t\t"Victorian Century"\n'
        "\t}\n"
        "}\n"
        "gamestate={\n"
        "\tdate=1836.2.1\n"
        "\tpayload=synthetic_plaintext_state\n"
        "}\n"
    )
    path.write_bytes(content.encode("utf-8"))


def _write_zip_save(path: Path, *, include_meta: bool = True) -> None:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        if include_meta:
            binary_meta = (
                b"SAV0102\x00\x01\x02"
                b"meta_data\x00version\x001.13.11\x00"
                b"game_date\x001885.7.7\x00"
                b"mods\x00\x00Victorian Century\x00\x00"
            )
            archive.writestr("meta", binary_meta)
        archive.writestr("gamestate", b"SAV0102\x00gamestate_synthetic_payload")


class SaveHashCheckTests(unittest.TestCase):
    def test_snapshot_and_verify_preserve_sources_and_parse_headers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            plain_save = base / "plain_1836.v3"
            zip_save = base / "zip_1885.v3"
            no_meta_save = base / "autosave_exit.v3"

            _write_plaintext_save(plain_save)
            _write_zip_save(zip_save, include_meta=True)
            _write_zip_save(no_meta_save, include_meta=False)

            before = {
                p.name: (p.stat().st_size, p.stat().st_mtime_ns, hashlib.sha256(p.read_bytes()).hexdigest())
                for p in (plain_save, zip_save, no_meta_save)
            }

            snap = shc.build_snapshot([base], base_dir=base)
            snap_text = json.dumps(snap, ensure_ascii=False)
            self.assertNotIn(str(base), snap_text)
            self.assertNotIn(str(base).replace("\\", "/"), snap_text)
            if len(Path.home().name) >= 4:
                self.assertNotIn(Path.home().name, snap_text)

            self.assertEqual(snap["file_count"], 3)
            by_name = {entry["name"]: entry for entry in snap["entries"]}

            plain_meta = by_name["plain_1836.v3"]["metadata"]
            self.assertEqual(plain_meta["format"], "plaintext")
            self.assertEqual(plain_meta["meta_parse_mode"], "plaintext_header")
            self.assertEqual(plain_meta["header_magic"], "SAV0100")
            self.assertEqual(plain_meta["version"], "1.15.3")
            self.assertEqual(plain_meta["game_date"], "1836.2.1")
            self.assertEqual(plain_meta["mods"], ["Victorian Century"])

            zip_meta = by_name["zip_1885.v3"]["metadata"]
            self.assertEqual(zip_meta["format"], "zip")
            self.assertEqual(zip_meta["meta_parse_mode"], "heuristic_binary_scan")
            self.assertEqual(zip_meta["version"], "1.13.11")
            self.assertEqual(zip_meta["game_date"], "1885.7.7")
            self.assertIn("Victorian Century", zip_meta["mods"])

            nometa_meta = by_name["autosave_exit.v3"]["metadata"]
            self.assertEqual(nometa_meta["format"], "zip")
            self.assertEqual(nometa_meta["meta_parse_mode"], "missing_meta")
            self.assertIsNone(nometa_meta["version"])

            verify_data = shc.verify_snapshot(snap, [base], base_dir=base)
            self.assertTrue(verify_data["ok"])
            self.assertEqual(verify_data["unchanged_count"], 3)
            self.assertEqual(verify_data["modified"], [])
            self.assertEqual(verify_data["missing"], [])

            after = {
                p.name: (p.stat().st_size, p.stat().st_mtime_ns, hashlib.sha256(p.read_bytes()).hexdigest())
                for p in (plain_save, zip_save, no_meta_save)
            }
            self.assertEqual(before, after)

    def test_verify_detects_single_byte_tamper_and_supports_baseline_alias(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            plain_save = base / "plain_1836.v3"
            zip_save = base / "zip_1885.v3"
            snap_file = base / "snapshot.json"

            _write_plaintext_save(plain_save)
            _write_zip_save(zip_save, include_meta=True)

            code, _, err = _run_main(
                "snapshot", str(base), "--base-dir", str(base), "--output", str(snap_file)
            )
            self.assertEqual(code, 0, err)

            # Confirm --baseline alias passes identically on untouched files.
            ok_code, ok_out, ok_err = _run_main(
                "verify", "--baseline", str(snap_file), "--base-dir", str(base), str(base)
            )
            self.assertEqual(ok_code, 0, ok_err)
            self.assertTrue(json.loads(ok_out)["ok"])

            original_stat = plain_save.stat()
            payload = bytearray(plain_save.read_bytes())
            payload[-5] ^= 0x01
            plain_save.write_bytes(payload)
            os.utime(plain_save, ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns))

            bad_code, bad_out, bad_err = _run_main(
                "verify", "--baseline", str(snap_file), "--base-dir", str(base), str(base)
            )
            self.assertNotEqual(bad_code, 0)
            result = json.loads(bad_out)
            self.assertFalse(result["ok"])
            self.assertEqual(len(result["modified"]), 1)
            self.assertEqual(result["modified"][0]["name"], "plain_1836.v3")
            self.assertEqual(result["modified"][0]["path"], "<BASE>/plain_1836.v3")
            self.assertIn("sha256_mismatch", result["modified"][0]["reasons"])
            self.assertNotIn("size_mismatch", result["modified"][0]["reasons"])
            self.assertIn("<BASE>/plain_1836.v3", bad_err)

    def test_verify_rejects_missing_file_and_refuses_overwrite_v3(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            save = base / "target.v3"
            snap_file = base / "snapshot.json"
            _write_plaintext_save(save)

            bad_code, _, _ = _run_main("snapshot", str(save), "--output", str(save))
            self.assertNotEqual(bad_code, 0)

            ok_code, _, ok_err = _run_main("snapshot", str(save), "--output", str(snap_file))
            self.assertEqual(ok_code, 0, ok_err)

            save.unlink()
            miss_code, miss_out, _ = _run_main("verify", "--snapshot", str(snap_file), str(base))
            self.assertNotEqual(miss_code, 0)
            result = json.loads(miss_out)
            self.assertEqual(len(result["missing"]), 1)

    def test_reports_cannot_replace_saves_or_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            save = base / "demo.V3"
            _write_plaintext_save(save)
            snapshot = base / "baseline.json"
            snapshot.write_text(json.dumps(shc.build_snapshot([save])), encoding="utf-8")
            log = base / "dedicated_server.2.log"
            log.write_text("synthetic log", encoding="utf-8")
            records = base / "runs.json"
            runs = [{"wall_seconds": n, "log_dir": tmp} for n in (10, 11, 12)]
            records.write_text(json.dumps(runs), encoding="utf-8")
            alias = base / "alias.json"
            alias.hardlink_to(save)
            bench = ["benchmark-summary", "--records", str(records)]
            wall = ["benchmark-summary", "--wall-seconds", "10", "11", "12"]
            for args, target in (
                (wall, save),
                (wall, alias),
                (["verify", "-s", str(snapshot), str(save)], snapshot),
                (bench, records),
                (bench, log),
                (wall + ["--run-logs", str(log)] * 3, log),
            ):
                with self.subTest(args=args, target=target):
                    original = target.read_bytes()
                    code, _, _ = _run_main(*args, "-o", str(target))
                    after = target.read_bytes()
                    if after != original:
                        target.write_bytes(original)
                    self.assertEqual(after, original)
                    self.assertNotEqual(code, 0)
            report = base / "report.md"
            report.write_text("old", encoding="utf-8")
            self.assertEqual(_run_main(*bench, "-o", str(report))[0], 0)
            self.assertIn("Tick", report.read_text(encoding="utf-8"))

    def test_verify_reserves_exact_matches_before_unique_fallbacks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            a, b, moved = [Path(tmp) / folder / "copy.v3" for folder in ("a", "b", "new")]
            for path in (a, b, moved):
                path.parent.mkdir()
                _write_plaintext_save(path)
                os.utime(path, (1000000000, 1000000000))
            snap = shc.build_snapshot([a, b])
            for _ in range(2):
                result = shc.verify_snapshot(snap, [b], check_mtime=True, strict_extra=True)
                self.assertFalse(result["ok"])
                self.assertEqual(result["unchanged_count"], 1)
                self.assertEqual(result["missing"][0]["path"], shc.sanitize_path(a))
                self.assertTrue(shc.verify_snapshot(snap, [b], allow_subset=True)["ok"])
                self.assertTrue(shc.verify_snapshot(snap, [b, moved])["ok"])
                self.assertFalse(shc.verify_snapshot(snap, [moved], allow_subset=True)["ok"])
                snap["entries"].reverse()

    def test_no_evidence_cannot_pass_verification(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            self.assertNotEqual(_run_main("snapshot", tmp)[0], 0)
            with self.assertRaises(ValueError):
                shc.verify_snapshot({"entries": []}, [base])
            save = base / "sample.v3"
            _write_plaintext_save(save)
            snap = shc.build_snapshot([save])
            save.rename(base / "unrelated.v3")
            self.assertFalse(shc.verify_snapshot(snap, [base], allow_subset=True)["ok"])

    def test_tick_interval_requires_two_timestamped_records(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "dedicated_server.log"
            tick = "[12:00:00] Processing Tick: 1836.1.1.6\n"
            log.write_text(tick, encoding="utf-8")
            self.assertIsNone(shc.parse_dedicated_server_logs([log, log])["tick_elapsed_seconds"])
            runs = [{"wall_seconds": n, "tick_count": 1, "tick_elapsed_seconds": 0} for n in (1, 2, 3)]
            self.assertIsNone(shc.summarize_benchmarks(runs)["tick_elapsed_seconds_stats"])
            log.write_text(tick + "Processing Tick: 1836.1.1.12\n", encoding="utf-8")
            args = ["benchmark-summary", "--wall-seconds", "10", "11", "12",
                    "--format", "json"] + ["--run-log-dir", tmp] * 3
            self.assertNotEqual(_run_main(*args, "--require-ticks")[0], 0)
            self.assertIsNone(json.loads(_run_main(*args)[1])["tick_elapsed_seconds_stats"])
            log.write_text(tick + tick.replace(".6", ".12"), encoding="utf-8")
            code, out, err = _run_main(*args, "--require-ticks")
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(out)["tick_elapsed_seconds_stats"]["median"], 0)

    def test_benchmark_summary_rejects_fewer_than_three_runs(self) -> None:
        with self.assertRaisesRegex(ValueError, "至少要求 3 次"):
            shc.summarize_benchmarks(
                [
                    {"label": "运行 1", "wall_seconds": 46.5},
                    {"label": "运行 2", "wall_seconds": 47.5},
                ]
            )

        code, _, err = _run_main("benchmark-summary", "--wall-seconds", "45", "46")
        self.assertNotEqual(code, 0)
        self.assertIn("至少要求 3 次", err)

    def test_benchmark_summary_rotated_logs_cross_midnight_median_and_sanitization(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            run1_dir = base / "run1"
            run2_dir = base / "run2"
            run3_dir = base / "run3"
            for folder in (run1_dir, run2_dir, run3_dir):
                folder.mkdir()

            # Run 1: rotated log + current log, cross-midnight (23:59:58 -> 00:00:05 = 7.0s)
            (run1_dir / "dedicated_server.1.log").write_text(
                "[23:59:58][server.cpp:10] Processing Tick: 1836.2.1.6\n"
                "[23:59:59][server.cpp:10] Processing Tick: 1836.2.1.12\n",
                encoding="utf-8",
            )
            (run1_dir / "dedicated_server.log").write_text(
                "[00:00:02][server.cpp:10] Processing Tick: 1836.2.5.0\n"
                "[00:00:05][server.cpp:10] Processing Tick: 1836.2.10.0\n",
                encoding="utf-8",
            )

            # Run 2: single log (10.0s)
            (run2_dir / "dedicated_server.log").write_text(
                "[12:00:00][server.cpp:10] Processing Tick: 1836.2.1.6\n"
                "[12:00:04][server.cpp:10] Processing Tick: 1836.2.5.12\n"
                "[12:00:10][server.cpp:10] Processing Tick: 1836.2.10.0\n",
                encoding="utf-8",
            )

            # Run 3: full timestamp log (4.0s)
            (run3_dir / "dedicated_server.log").write_text(
                "[2027-01-02 18:10:00][server.cpp:10] Processing Tick: 1836.2.1.6\n"
                "[2027-01-02 18:10:04][server.cpp:10] Processing Tick: 1836.2.10.0\n",
                encoding="utf-8",
            )

            summary = shc.summarize_benchmarks(
                [
                    {"label": "第 1 次", "wall_seconds": 45.0, "log_dir": str(run1_dir)},
                    {"label": "第 2 次", "wall_seconds": 48.0, "log_dir": str(run2_dir)},
                    {"label": "第 3 次", "wall_seconds": 90.0, "log_dir": str(run3_dir)},
                ],
                metadata={
                    "game_version": "1.15.3",
                    "build": "95a042d0b25",
                    "command_line": (
                        '-gdpr-compliant -handsoff -noaudio -nofilewatcher '
                        '-logdir="C:\\Users\\SecretTester\\Documents\\Vic3"'
                    ),
                    "save_path_note": "/home/secrettester/saves/base.v3",
                },
                base_dir=base,
            )
            md = shc.render_benchmark_markdown(summary)
            self.assertIn("1836.2.1.6 -> 1836.2.10.0", md)
            self.assertIn("| 进程墙钟耗时 | 3 | 45.00 | 90.00 | 61.00 | **48.00** |", md)
            self.assertIn("| Processing Tick 秒差 | 3 | 4.00 | 10.00 | 7.00 | **7.00** |", md)
            self.assertNotIn("SecretTester", md)
            self.assertNotIn("secrettester", md)
            self.assertNotIn(str(base), md)
            self.assertIn("<USER_DIR>", md)
            self.assertEqual(summary["wall_seconds_stats"]["median"], 48.0)
            self.assertEqual(summary["wall_seconds_stats"]["mean"], 61.0)
            self.assertEqual(summary["tick_elapsed_seconds_stats"]["median"], 7.0)
            self.assertTrue(summary["runs"][0]["cross_midnight_adjusted"])

    def test_benchmark_summary_min_mtime_filters_stale_rotated_logs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            dirs = [base / "r1", base / "r2", base / "r3"]
            for folder in dirs:
                folder.mkdir()

            stale_ts = datetime(2027, 1, 1, 8, 0, 0, tzinfo=timezone.utc).timestamp()
            cutoff_iso = "2027-01-02T12:00:00Z"
            fresh_ts = datetime(2027, 1, 2, 12, 5, 0, tzinfo=timezone.utc).timestamp()

            stale_log = dirs[0] / "dedicated_server.1.log"
            stale_log.write_text(
                "[2027-01-01 08:00:00][server.cpp:10] Processing Tick: 1836.1.1.0\n"
                "[2027-01-01 08:00:05][server.cpp:10] Processing Tick: 1836.1.2.0\n",
                encoding="utf-8",
            )
            os.utime(stale_log, (stale_ts, stale_ts))

            fresh_specs = [
                (dirs[0] / "dedicated_server.log", "12:05:00", "12:05:03"),
                (dirs[1] / "dedicated_server.log", "12:10:00", "12:10:05"),
                (dirs[2] / "dedicated_server.log", "12:15:00", "12:15:07"),
            ]
            for log_path, start_t, end_t in fresh_specs:
                log_path.write_text(
                    f"[2027-01-02 {start_t}][server.cpp:10] Processing Tick: 1836.2.1.6\n"
                    f"[2027-01-02 {end_t}][server.cpp:10] Processing Tick: 1836.2.10.0\n",
                    encoding="utf-8",
                )
                os.utime(log_path, (fresh_ts, fresh_ts))

            # Without --min-mtime, the stale rotated volume pollutes run 1 into >100k seconds.
            unfiltered = shc.parse_dedicated_server_logs([stale_log, fresh_specs[0][0]])
            self.assertGreater(unfiltered["tick_elapsed_seconds"], 100000.0)

            # With --min-mtime (explicit file list), stale volume is dropped cleanly.
            filtered = shc.parse_dedicated_server_logs(
                [stale_log, fresh_specs[0][0]],
                min_mtime=shc.parse_min_mtime(cutoff_iso),
            )
            self.assertEqual(filtered["skipped_stale_logs"], ["dedicated_server.1.log"])
            self.assertEqual(filtered["tick_elapsed_seconds"], 3.0)
            self.assertEqual(filtered["tick_start_date"], "1836.2.1.6")

            # Via main() with directory discovery + ISO --min-mtime.
            code, out, err = _run_main(
                "benchmark-summary",
                "--run-log-dir", str(dirs[0]),
                "--run-log-dir", str(dirs[1]),
                "--run-log-dir", str(dirs[2]),
                "--wall-seconds", "45", "48", "51",
                "--min-mtime", cutoff_iso,
                "--format", "json",
                "--base-dir", str(base),
                "--require-ticks",
            )
            self.assertEqual(code, 0, err)
            parsed = json.loads(out)
            self.assertEqual(parsed["skipped_stale_log_count"], 1)
            self.assertEqual(parsed["runs"][0]["skipped_stale_logs"], ["dedicated_server.1.log"])
            self.assertEqual(parsed["runs"][0]["tick_elapsed_seconds"], 3.0)
            self.assertEqual(parsed["tick_elapsed_seconds_stats"]["median"], 5.0)
            self.assertIn("已跳过 1 份", err)

            # If cutoff is newer than all logs, --require-ticks must exit non-zero.
            future_cutoff = str(int(fresh_ts) + 3600)
            fail_code, _, fail_err = _run_main(
                "benchmark-summary",
                "--run-log-dir", str(dirs[0]),
                "--run-log-dir", str(dirs[1]),
                "--run-log-dir", str(dirs[2]),
                "--wall-seconds", "45", "48", "51",
                "--min-mtime", future_cutoff,
                "--require-ticks",
            )
            self.assertEqual(fail_code, 1)
            self.assertIn("未能提取 Processing Tick", fail_err)

            for bad_value in ("not-a-timestamp", "-10", "nan"):
                with self.assertRaises(ValueError):
                    shc.parse_min_mtime(bad_value)

    def test_sanitize_text_handles_windows_and_posix_paths(self) -> None:
        raw = (
            "win=C:\\Users\\AliceSmith\\Documents\\Paradox Interactive\\Victoria 3\\save games\\a.v3 "
            "posix=/home/bob_dev/vc/logs/dedicated_server.log "
            "mac=/Users/Carol/Downloads/test.v3"
        )
        cleaned = shc.sanitize_text(raw)
        self.assertNotIn("AliceSmith", cleaned)
        self.assertNotIn("bob_dev", cleaned)
        self.assertNotIn("Carol", cleaned)
        self.assertEqual(cleaned.count("<USER_DIR>"), 3)

    def test_cli_smoke_snapshot_verify_baseline_and_benchmark(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            save = base / "smoke.v3"
            snap_file = base / "snap.json"
            _write_plaintext_save(save)

            snap_res = _run_cli_subprocess(
                "snapshot", str(save), "--base-dir", str(base), "-o", str(snap_file)
            )
            self.assertEqual(snap_res.returncode, 0, snap_res.stderr)

            verify_res = _run_cli_subprocess(
                "verify", "--baseline", str(snap_file), "--base-dir", str(base), str(save)
            )
            self.assertEqual(verify_res.returncode, 0, verify_res.stderr)
            self.assertTrue(json.loads(verify_res.stdout)["ok"])

            run_dirs = [base / f"run{i}" for i in range(1, 4)]
            fresh_ts = datetime(2027, 1, 2, 13, 0, 0, tzinfo=timezone.utc).timestamp()
            for idx, folder in enumerate(run_dirs, start=1):
                folder.mkdir()
                log_file = folder / "dedicated_server.log"
                log_file.write_text(
                    f"[2027-01-02 13:00:00][server.cpp:10] Processing Tick: 1836.2.1.6\n"
                    f"[2027-01-02 13:00:0{idx + 2}][server.cpp:10] Processing Tick: 1836.2.10.0\n",
                    encoding="utf-8",
                )
                os.utime(log_file, (fresh_ts, fresh_ts))

            bench_res = _run_cli_subprocess(
                "benchmark-summary",
                "--run-log-dir", str(run_dirs[0]),
                "--run-log-dir", str(run_dirs[1]),
                "--run-log-dir", str(run_dirs[2]),
                "--wall-seconds", "40", "42", "50",
                "--min-mtime", "2027-01-02T12:59:00Z",
                "--require-ticks",
            )
            self.assertEqual(bench_res.returncode, 0, bench_res.stderr)
            self.assertIn("**42.00**", bench_res.stdout)


if __name__ == "__main__":
    unittest.main()
