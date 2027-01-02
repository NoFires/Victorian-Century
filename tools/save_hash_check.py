"""Read-only Victoria 3 save snapshot, tamper verification, and benchmark summary CLI.

Uses only the Python 3.12+ standard library. Save files and log files are opened
read-only; outputs sanitize local user directories and workspace prefixes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import statistics
import sys
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

WORKTREE_ROOT = Path(__file__).resolve().parents[1]
CHUNK_SIZE = 1024 * 1024
PLAINTEXT_HEADER_READ_BYTES = 256 * 1024
ZIP_META_MAX_BYTES = 4 * 1024 * 1024

WIN_USER_RE = re.compile(r"(?i)(?<![A-Za-z0-9_])[A-Za-z]:[/\\]Users[/\\][^/\\]+")
POSIX_HOME_RE = re.compile(r"(?<![A-Za-z0-9_])/(?:home|Users)/[^/\s\"'<>|]+")
SAV_MAGIC_RE = re.compile(rb"^(?:\xef\xbb\xbf)?(SAV\d{4})")
VERSION_RE = re.compile(r"\b(\d+\.\d+\.\d+(?:\.\d+)?)\b")
DATE_RE = re.compile(r"\b((?:1[89]\d{2}|20\d{2})\.\d{1,2}\.\d{1,2})\b")
QUOTED_RE = re.compile(r'"((?:[^"\\]|\\.)*)"')
MOD_HINT_RE = re.compile(
    r"(?:[\x20-\x7e\u4e00-\u9fff]{2,80})"
)

LOG_TICK_RE = re.compile(
    r"^\s*"
    r"(?:\[(?P<full_ts>\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d+)?)\]"
    r"|\[(?P<time_ts>\d{2}:\d{2}:\d{2}(?:\.\d+)?)\])?"
    r".*?Processing Tick\b[^\r\n]*",
    re.IGNORECASE,
)
TICK_DATE_RE = re.compile(
    r"Processing Tick\b[^0-9\r\n]*((?:1[89]\d{2}|20\d{2})\.\d{1,2}\.\d{1,2}(?:\.\d{1,2})?)",
    re.IGNORECASE,
)
ROTATED_LOG_RE = re.compile(r"^dedicated_server(?:\.(\d+))?\.log$", re.IGNORECASE)


def sanitize_text(
    text: str,
    *,
    worktree_root: Path | None = WORKTREE_ROOT,
    base_dir: Path | None = None,
) -> str:
    """Replace local user directories, base_dir, and worktree prefixes with placeholders."""
    result = text
    replacements: list[tuple[str, str]] = []
    if base_dir is not None:
        resolved_base = str(base_dir.resolve())
        replacements.append((resolved_base, "<BASE>"))
        replacements.append((resolved_base.replace("\\", "/"), "<BASE>"))
    if worktree_root is not None:
        resolved_wt = str(worktree_root.resolve())
        replacements.append((resolved_wt, "<WORKTREE>"))
        replacements.append((resolved_wt.replace("\\", "/"), "<WORKTREE>"))
    home = str(Path.home())
    if home and home not in {"/", "\\"}:
        replacements.append((home, "<USER_DIR>"))
        replacements.append((home.replace("\\", "/"), "<USER_DIR>"))

    for needle, token in sorted(replacements, key=lambda item: len(item[0]), reverse=True):
        if needle:
            pattern = re.compile(re.escape(needle), re.IGNORECASE)
            result = pattern.sub(token, result)

    result = WIN_USER_RE.sub("<USER_DIR>", result)
    result = POSIX_HOME_RE.sub("<USER_DIR>", result)
    return result


def sanitize_path(
    path: Path,
    *,
    worktree_root: Path | None = WORKTREE_ROOT,
    base_dir: Path | None = None,
) -> str:
    """Format a path as sanitized forward-slash text without leaking local usernames."""
    resolved = path.resolve()
    if base_dir is not None:
        resolved_base = base_dir.resolve()
        try:
            rel = resolved.relative_to(resolved_base)
            return f"<BASE>/{rel.as_posix()}" if str(rel) != "." else "<BASE>"
        except ValueError:
            pass
    if worktree_root is not None:
        resolved_wt = worktree_root.resolve()
        try:
            rel = resolved.relative_to(resolved_wt)
            return f"<WORKTREE>/{rel.as_posix()}" if str(rel) != "." else "<WORKTREE>"
        except ValueError:
            pass
    text = resolved.as_posix()
    return sanitize_text(text, worktree_root=worktree_root, base_dir=base_dir)


def _path_digest(path: Path) -> str:
    normalized = str(path.resolve()).replace("\\", "/")
    if len(normalized) >= 2 and normalized[1] == ":":
        normalized = normalized[0].lower() + normalized[1:]
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(CHUNK_SIZE)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _is_mostly_plaintext(raw: bytes) -> bool:
    if not raw:
        return False
    if b"\x00" in raw[:4096]:
        return False
    sample = raw[:4096]
    printable = sum(1 for b in sample if b in (9, 10, 13) or 32 <= b <= 126 or b >= 128)
    try:
        sample.decode("utf-8-sig")
    except UnicodeDecodeError:
        return False
    return (printable / len(sample)) >= 0.95


def _extract_brace_block(text: str, key: str) -> str | None:
    match = re.search(rf"(?<!\w){re.escape(key)}\s*=\s*\{{", text)
    if not match:
        return None
    start = match.end()
    depth = 1
    in_quotes = False
    escaped = False
    idx = start
    while idx < len(text) and depth > 0:
        ch = text[idx]
        if in_quotes:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_quotes = False
        else:
            if ch == '"':
                in_quotes = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
        idx += 1
    if depth != 0:
        return text[start:]
    return text[start : idx - 1]


def _parse_plaintext_meta(raw: bytes) -> dict[str, Any]:
    text = raw.decode("utf-8-sig", errors="replace")
    header_magic_match = SAV_MAGIC_RE.match(raw)
    header_magic = (
        header_magic_match.group(1).decode("ascii") if header_magic_match else None
    )

    meta_block = _extract_brace_block(text, "meta_data")
    if meta_block is not None:
        scope = meta_block
    else:
        gamestate_pos = re.search(r"(?m)^\s*gamestate\s*=", text)
        scope = text[: gamestate_pos.start()] if gamestate_pos else text

    version_match = re.search(r'(?m)^\s*version\s*=\s*"?([^"\s\}]+)"?', scope)
    date_match = re.search(r'(?m)^\s*game_date\s*=\s*"?([^"\s\}]+)"?', scope)
    name_match = re.search(r'(?m)^\s*name\s*=\s*"((?:[^"\\]|\\.)*)"', scope)

    mods: list[str] = []
    for mod_key in ("mods", "enabled_mods"):
        mod_block = _extract_brace_block(scope, mod_key)
        if mod_block is not None:
            for item in QUOTED_RE.findall(mod_block):
                cleaned = item.strip()
                if cleaned and cleaned not in mods:
                    mods.append(cleaned)
            if not mods:
                for token in re.findall(r"[^\s\{\}=]+", mod_block):
                    if token not in mods:
                        mods.append(token)
            if mods:
                break

    return {
        "meta_parse_mode": "plaintext_header",
        "header_magic": header_magic,
        "version": version_match.group(1) if version_match else None,
        "game_date": date_match.group(1) if date_match else None,
        "save_label": name_match.group(1) if name_match else None,
        "mods": mods,
    }


def _heuristic_binary_scan(raw: bytes) -> dict[str, Any]:
    header_magic_match = SAV_MAGIC_RE.match(raw)
    if header_magic_match:
        header_magic = header_magic_match.group(1).decode("ascii")
    else:
        header_magic = raw[:8].hex() if raw else None

    ascii_chunks = [
        chunk.decode("utf-8", errors="ignore").strip()
        for chunk in re.findall(rb"[\x20-\x7e\xc2-\xf4][\x20-\x7e\x80-\xbf]{2,120}", raw)
    ]
    joined = " | ".join(chunk for chunk in ascii_chunks if chunk)

    version: str | None = None
    version_near = re.search(
        r"(?i)version[^0-9]{0,24}(\d+\.\d+\.\d+(?:\.\d+)?)", joined
    )
    if version_near:
        version = version_near.group(1)
    else:
        version_any = VERSION_RE.search(joined)
        if version_any:
            version = version_any.group(1)

    game_date: str | None = None
    date_near = re.search(
        r"(?i)game_date[^0-9]{0,24}((?:1[89]\d{2}|20\d{2})\.\d{1,2}\.\d{1,2})", joined
    )
    if date_near:
        game_date = date_near.group(1)
    else:
        date_any = DATE_RE.search(joined)
        if date_any:
            game_date = date_any.group(1)

    mods: list[str] = []
    skip_tokens = {
        "version",
        "game_date",
        "meta_data",
        "mods",
        "enabled_mods",
        "save_game_version",
        "name",
        "ironman",
    }
    in_mods_window = False
    window_left = 0
    for chunk in ascii_chunks:
        lower = chunk.lower()
        if "mods" in lower and len(lower) <= 24:
            in_mods_window = True
            window_left = 20
            continue
        if in_mods_window:
            window_left -= 1
            if window_left <= 0:
                in_mods_window = False
            candidate = chunk.strip(" \"'|\t\r\n")
            if (
                candidate
                and candidate.lower() not in skip_tokens
                and MOD_HINT_RE.fullmatch(candidate)
                and not VERSION_RE.fullmatch(candidate)
                and not DATE_RE.fullmatch(candidate)
                and not re.fullmatch(r"SAV\d{4}", candidate)
                and not re.fullmatch(r"[0-9a-fA-F]{16,}", candidate)
            ):
                if candidate not in mods:
                    mods.append(candidate)
                if len(mods) >= 32:
                    break

    return {
        "meta_parse_mode": "heuristic_binary_scan",
        "header_magic": header_magic,
        "version": version,
        "game_date": game_date,
        "save_label": None,
        "mods": mods,
    }


def parse_save_metadata(path: Path) -> dict[str, Any]:
    """Read-only inspection of a .v3 save header (plaintext SAV0100 or ZIP meta)."""
    with path.open("rb") as handle:
        head = handle.read(PLAINTEXT_HEADER_READ_BYTES)

    if head.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
        try:
            with zipfile.ZipFile(path, "r") as archive:
                entries = archive.namelist()
                if "meta" not in entries:
                    return {
                        "format": "zip",
                        "zip_entries": entries,
                        "meta_parse_mode": "missing_meta",
                        "header_magic": None,
                        "version": None,
                        "game_date": None,
                        "save_label": None,
                        "mods": [],
                    }
                with archive.open("meta", "r") as meta_stream:
                    meta_bytes = meta_stream.read(ZIP_META_MAX_BYTES)
                if meta_bytes.startswith((b"SAV0100", b"\xef\xbb\xbfSAV0100")) or _is_mostly_plaintext(
                    meta_bytes
                ):
                    parsed = _parse_plaintext_meta(meta_bytes)
                else:
                    parsed = _heuristic_binary_scan(meta_bytes)
                parsed["format"] = "zip"
                parsed["zip_entries"] = entries
                return parsed
        except zipfile.BadZipFile as exc:
            return {
                "format": "zip_invalid",
                "zip_entries": [],
                "meta_parse_mode": "error",
                "header_magic": None,
                "version": None,
                "game_date": None,
                "save_label": None,
                "mods": [],
                "parse_error": str(exc),
            }

    if head.startswith((b"SAV0100", b"\xef\xbb\xbfSAV0100")):
        parsed = _parse_plaintext_meta(head)
        parsed["format"] = "plaintext"
        return parsed

    if SAV_MAGIC_RE.match(head):
        parsed = _heuristic_binary_scan(head)
        parsed["format"] = "binary_raw"
        return parsed

    if _is_mostly_plaintext(head):
        parsed = _parse_plaintext_meta(head)
        parsed["format"] = "plaintext"
        return parsed

    return {
        "format": "unknown",
        "meta_parse_mode": "unrecognized",
        "header_magic": head[:8].hex() if head else None,
        "version": None,
        "game_date": None,
        "save_label": None,
        "mods": [],
    }


def collect_save_files(inputs: list[Path]) -> list[Path]:
    """Expand file/directory arguments into sorted unique .v3 save paths."""
    found: dict[Path, Path] = {}
    for item in inputs:
        if not item.exists():
            raise FileNotFoundError(f"路径不存在：{sanitize_path(item)}")
        if item.is_file():
            resolved = item.resolve()
            found[resolved] = item
        elif item.is_dir():
            for child in sorted(item.rglob("*.v3")):
                if child.is_file():
                    resolved = child.resolve()
                    found[resolved] = child
        else:
            raise ValueError(f"不支持的路径类型：{sanitize_path(item)}")
    return sorted(found.values(), key=lambda p: str(p.resolve()).lower())


def _guard_output_not_source(output_path: Path, source_paths: list[Path]) -> None:
    resolved_out = output_path.resolve()
    if any(p.suffix.lower() == ".v3" for p in (output_path, resolved_out)):
        raise ValueError("输出路径严禁使用 .v3 后缀以免覆盖存档。")
    if resolved_out.exists() and resolved_out.stat().st_nlink > 1:
        raise ValueError("输出目标有多个硬链接，无法保证源文件安全。")
    if any(resolved_out == src.resolve() for src in source_paths):
        raise ValueError("输出路径不能与输入文件相同。")


def build_snapshot(
    inputs: list[Path],
    *,
    base_dir: Path | None = None,
    worktree_root: Path | None = WORKTREE_ROOT,
) -> dict[str, Any]:
    """Build a read-only hash and header metadata snapshot for one or more saves."""
    files = collect_save_files(inputs)
    if not files:
        raise ValueError("未找到存档，无法创建快照。")
    entries: list[dict[str, Any]] = []
    for path in files:
        stat = path.stat()
        metadata = parse_save_metadata(path)
        entries.append(
            {
                "path": sanitize_path(path, worktree_root=worktree_root, base_dir=base_dir),
                "name": path.name,
                "path_sha256": _path_digest(path),
                "size_bytes": stat.st_size,
                "mtime_ns": stat.st_mtime_ns,
                "mtime_utc": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
                "sha256": _sha256_file(path),
                "metadata": metadata,
            }
        )
    entries.sort(key=lambda item: (item["path"].lower(), item["name"].lower()))
    return {
        "schema_version": 1,
        "generated_at_utc": datetime.now(tz=timezone.utc).isoformat(),
        "file_count": len(entries),
        "entries": entries,
    }


def verify_snapshot(
    snapshot: dict[str, Any],
    inputs: list[Path],
    *,
    base_dir: Path | None = None,
    worktree_root: Path | None = WORKTREE_ROOT,
    allow_subset: bool = False,
    strict_extra: bool = False,
    check_mtime: bool = False,
) -> dict[str, Any]:
    """Verify current save files against a previously generated snapshot."""
    baseline_entries = snapshot.get("entries")
    if not isinstance(baseline_entries, list) or not baseline_entries:
        raise ValueError("快照 JSON 需要非空的 entries 列表。")

    current_files = collect_save_files(inputs)
    current_by_digest: dict[str, dict[str, Any]] = {}

    for path in current_files:
        stat = path.stat()
        record = {
            "path": sanitize_path(path, worktree_root=worktree_root, base_dir=base_dir),
            "name": path.name,
            "path_sha256": _path_digest(path),
            "size_bytes": stat.st_size,
            "mtime_ns": stat.st_mtime_ns,
            "sha256": _sha256_file(path),
        }
        current_by_digest[record["path_sha256"]] = record

    # Reserve exact matches first. A fallback must be unique on both sides.
    matches = {}
    for field in ("path_sha256", "path", "name"):
        pending = {
            i: entry.get(field) for i, entry in enumerate(baseline_entries) if i not in matches
        }
        expected_counts = Counter(pending.values())
        current_counts = Counter(record[field] for record in current_by_digest.values())
        unique = {
            record[field]: digest for digest, record in current_by_digest.items()
            if current_counts[record[field]] == 1
        }
        for i, key in pending.items():
            if key in unique and expected_counts[key] == 1:
                matches[i] = current_by_digest.pop(unique[key])

    modified: list[dict[str, Any]] = []
    missing: list[dict[str, Any]] = []
    mtime_changed: list[dict[str, Any]] = []
    unchanged_count = 0

    for i, expected in enumerate(baseline_entries):
        exp_path = str(expected.get("path", ""))
        exp_name = str(expected.get("name", ""))
        candidate = matches.get(i)

        if candidate is None:
            missing.append(
                {
                    "path": sanitize_text(exp_path, worktree_root=worktree_root, base_dir=base_dir),
                    "name": exp_name,
                    "expected_sha256": expected.get("sha256"),
                    "expected_size_bytes": expected.get("size_bytes"),
                }
            )
            continue

        reasons: list[str] = []
        if candidate["sha256"] != expected.get("sha256"):
            reasons.append("sha256_mismatch")
        if candidate["size_bytes"] != expected.get("size_bytes"):
            reasons.append("size_mismatch")
        if reasons:
            modified.append(
                {
                    "path": candidate["path"],
                    "name": candidate["name"],
                    "reasons": reasons,
                    "expected_sha256": expected.get("sha256"),
                    "actual_sha256": candidate["sha256"],
                    "expected_size_bytes": expected.get("size_bytes"),
                    "actual_size_bytes": candidate["size_bytes"],
                }
            )
        else:
            unchanged_count += 1
            if (
                expected.get("mtime_ns") is not None
                and candidate["mtime_ns"] != expected.get("mtime_ns")
            ):
                mtime_changed.append(
                    {
                        "path": candidate["path"],
                        "name": candidate["name"],
                        "expected_mtime_ns": expected.get("mtime_ns"),
                        "actual_mtime_ns": candidate["mtime_ns"],
                    }
                )

    added = [
        {
            "path": rec["path"],
            "name": rec["name"],
            "size_bytes": rec["size_bytes"],
            "sha256": rec["sha256"],
        }
        for rec in sorted(current_by_digest.values(), key=lambda item: item["path"].lower())
    ]

    ok = (
        bool(matches)
        and not modified
        and (allow_subset or not missing)
        and (not strict_extra or not added)
        and (not check_mtime or not mtime_changed)
    )
    return {
        "ok": ok,
        "baseline_count": len(baseline_entries),
        "scanned_count": len(current_files),
        "unchanged_count": unchanged_count,
        "modified": modified,
        "missing": missing,
        "added": added,
        "mtime_changed": mtime_changed,
    }


def _parse_log_timestamp(full_ts: str | None, time_ts: str | None) -> tuple[bool, float | None]:
    """Return (has_full_date, seconds_value) for a parsed log line timestamp."""
    if full_ts:
        normalized = full_ts.replace("T", " ")
        for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
            try:
                dt = datetime.strptime(normalized, fmt)
                return True, dt.timestamp()
            except ValueError:
                continue
    if time_ts:
        parts = time_ts.split(":")
        hours = int(parts[0])
        minutes = int(parts[1])
        seconds = float(parts[2])
        return False, hours * 3600 + minutes * 60 + seconds
    return False, None


def _log_sort_key(path: Path) -> tuple[int, int, str]:
    match = ROTATED_LOG_RE.match(path.name)
    if match:
        if match.group(1) is None:
            return (1, 0, path.name.lower())
        return (0, -int(match.group(1)), path.name.lower())
    return (2, 0, path.name.lower())


def parse_min_mtime(value: str | float | int | None) -> float | None:
    """Parse a Unix epoch number or ISO-8601 date/datetime string into epoch seconds."""
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError(f"非法的 --min-mtime 值：{value!r}")
    if isinstance(value, (int, float)):
        epoch = float(value)
        if not math.isfinite(epoch) or epoch < 0:
            raise ValueError(f"非法的 --min-mtime 数值：{value!r}（须为非负有限数）。")
        return epoch
    raw = value.strip()
    if not raw:
        return None
    try:
        epoch = float(raw)
    except ValueError:
        epoch = None
    if epoch is not None:
        if not math.isfinite(epoch) or epoch < 0:
            raise ValueError(f"非法的 --min-mtime 数值：{value!r}（须为非负有限数）。")
        return epoch
    iso_candidate = raw[:-1] + "+00:00" if raw.endswith(("Z", "z")) else raw
    try:
        dt = datetime.fromisoformat(iso_candidate)
    except ValueError as exc:
        raise ValueError(
            f"非法的 --min-mtime 值：{value!r}（支持 Unix epoch 秒数或 ISO-8601 时间字符串）。"
        ) from exc
    return dt.timestamp()


def parse_dedicated_server_logs(
    log_files: list[Path], *, min_mtime: float | None = None
) -> dict[str, Any]:
    """Extract first/last Processing Tick dates and elapsed real seconds across rotated logs."""
    for path in log_files:
        if not path.is_file():
            raise FileNotFoundError(f"日志文件不存在：{sanitize_path(path)}")

    ordered_all = sorted({p.resolve(): p for p in log_files}.values(), key=_log_sort_key)
    ordered_files: list[Path] = []
    skipped_stale_logs: list[str] = []
    for path in ordered_all:
        if min_mtime is not None and path.stat().st_mtime < min_mtime:
            skipped_stale_logs.append(path.name)
            continue
        ordered_files.append(path)

    if not ordered_files:
        return {
            "log_file_count": 0,
            "included_log_files": [],
            "skipped_stale_logs": skipped_stale_logs,
            "tick_count": 0,
            "tick_start_date": None,
            "tick_end_date": None,
            "tick_elapsed_seconds": None,
            "cross_midnight_adjusted": False,
        }

    events: list[tuple[bool, float | None, str | None]] = []
    file_first_ts: list[tuple[float, Path]] = []
    all_have_full = True

    for path in ordered_files:
        first_in_file: float | None = None
        text = path.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            tick_match = LOG_TICK_RE.match(line)
            if not tick_match:
                continue
            has_full, ts_val = _parse_log_timestamp(
                tick_match.group("full_ts"), tick_match.group("time_ts")
            )
            if not has_full:
                all_have_full = False
            date_match = TICK_DATE_RE.search(line)
            game_date = date_match.group(1) if date_match else None
            events.append((has_full, ts_val, game_date))
            if first_in_file is None and ts_val is not None:
                first_in_file = ts_val
        if first_in_file is not None:
            file_first_ts.append((first_in_file, path))

    if not events:
        return {
            "log_file_count": len(ordered_files),
            "included_log_files": ordered_files,
            "skipped_stale_logs": skipped_stale_logs,
            "tick_count": 0,
            "tick_start_date": None,
            "tick_end_date": None,
            "tick_elapsed_seconds": None,
            "cross_midnight_adjusted": False,
        }

    # Re-read in chronological order when every file carries full timestamps.
    if all_have_full and len(file_first_ts) == len(ordered_files) and len(ordered_files) > 1:
        chrono_files = [pair[1] for pair in sorted(file_first_ts, key=lambda item: item[0])]
        if chrono_files != ordered_files:
            ordered_files = chrono_files
            events = []
            for path in chrono_files:
                text = path.read_text(encoding="utf-8", errors="replace")
                for line in text.splitlines():
                    tick_match = LOG_TICK_RE.match(line)
                    if not tick_match:
                        continue
                    has_full, ts_val = _parse_log_timestamp(
                        tick_match.group("full_ts"), tick_match.group("time_ts")
                    )
                    date_match = TICK_DATE_RE.search(line)
                    game_date = date_match.group(1) if date_match else None
                    events.append((has_full, ts_val, game_date))

    timestamps: list[tuple[bool, float]] = [
        (has_full, ts_val) for has_full, ts_val, _ in events if ts_val is not None
    ]
    tick_elapsed_seconds: float | None = None
    cross_midnight_adjusted = False

    if len(timestamps) >= 2:
        if all(has_full for has_full, _ in timestamps):
            tick_elapsed_seconds = round(timestamps[-1][1] - timestamps[0][1], 3)
        else:
            day_offset = 0.0
            prev = timestamps[0][1]
            unwrapped = [prev]
            for _, val in timestamps[1:]:
                adjusted = val + day_offset
                while adjusted < prev - 1e-6:
                    day_offset += 86400.0
                    adjusted = val + day_offset
                    cross_midnight_adjusted = True
                unwrapped.append(adjusted)
                prev = adjusted
            tick_elapsed_seconds = round(unwrapped[-1] - unwrapped[0], 3)

    start_date = next((d for _, _, d in events if d is not None), None)
    end_date = next((d for _, _, d in reversed(events) if d is not None), None)

    return {
        "log_file_count": len(ordered_files),
        "included_log_files": ordered_files,
        "skipped_stale_logs": skipped_stale_logs,
        "tick_count": len(events),
        "tick_start_date": start_date,
        "tick_end_date": end_date,
        "tick_elapsed_seconds": tick_elapsed_seconds,
        "cross_midnight_adjusted": cross_midnight_adjusted,
    }


def _discover_dedicated_logs(
    log_dir: Path, *, min_mtime: float | None = None
) -> tuple[list[Path], list[str]]:
    if not log_dir.is_dir():
        raise FileNotFoundError(f"日志目录不存在：{sanitize_path(log_dir)}")
    matched = sorted(
        (
            child
            for child in log_dir.iterdir()
            if child.is_file() and ROTATED_LOG_RE.match(child.name)
        ),
        key=_log_sort_key,
    )
    included: list[Path] = []
    skipped: list[str] = []
    for child in matched:
        if min_mtime is not None and child.stat().st_mtime < min_mtime:
            skipped.append(child.name)
            continue
        included.append(child)
    return included, skipped


def _compute_stats(values: list[float]) -> dict[str, float] | None:
    if not values:
        return None
    return {
        "count": len(values),
        "min": round(min(values), 3),
        "max": round(max(values), 3),
        "mean": round(statistics.mean(values), 3),
        "median": round(statistics.median(values), 3),
    }


def summarize_benchmarks(
    runs: list[dict[str, Any]],
    *,
    metadata: dict[str, Any] | None = None,
    min_runs: int = 3,
    min_mtime: float | None = None,
    worktree_root: Path | None = WORKTREE_ROOT,
    base_dir: Path | None = None,
) -> dict[str, Any]:
    """Validate >=3 runs and aggregate wall-clock and Processing Tick timing stats."""
    if len(runs) < min_runs:
        raise ValueError(f"重复计时运行次数不足：当前 {len(runs)} 次，至少要求 {min_runs} 次。")

    processed: list[dict[str, Any]] = []
    wall_values: list[float] = []
    tick_values: list[float] = []
    total_skipped_stale = 0

    for index, run in enumerate(runs, start=1):
        label = sanitize_text(
            str(run.get("label") or f"第 {index} 次"),
            worktree_root=worktree_root,
            base_dir=base_dir,
        )
        raw_wall = run.get("wall_seconds")
        if raw_wall is None or isinstance(raw_wall, bool):
            raise ValueError(f"{label} 缺少合法的 wall_seconds 数值。")
        wall_seconds = float(raw_wall)
        if wall_seconds < 0:
            raise ValueError(f"{label} 的 wall_seconds 不能为负数。")
        wall_values.append(wall_seconds)

        run_min_mtime = (
            parse_min_mtime(run["min_mtime"]) if run.get("min_mtime") is not None else min_mtime
        )
        log_paths: list[Path] = []
        skipped_stale: list[str] = []
        has_log_source = bool(run.get("log_files") or run.get("log_dir"))

        if run.get("log_files"):
            log_paths.extend(Path(p) for p in run["log_files"])
        if run.get("log_dir"):
            discovered, dir_skipped = _discover_dedicated_logs(
                Path(run["log_dir"]), min_mtime=run_min_mtime
            )
            log_paths.extend(discovered)
            skipped_stale.extend(dir_skipped)

        if has_log_source:
            tick_info = parse_dedicated_server_logs(log_paths, min_mtime=run_min_mtime)
            for name in tick_info["skipped_stale_logs"]:
                if name not in skipped_stale:
                    skipped_stale.append(name)
            total_skipped_stale += len(skipped_stale)
            tick_elapsed = tick_info["tick_elapsed_seconds"]
            tick_start = tick_info["tick_start_date"]
            tick_end = tick_info["tick_end_date"]
            tick_count = tick_info["tick_count"]
            cross_midnight = tick_info["cross_midnight_adjusted"]
            sanitized_logs = [
                sanitize_path(p, worktree_root=worktree_root, base_dir=base_dir)
                for p in tick_info["included_log_files"]
            ]
        else:
            raw_tick = run.get("tick_elapsed_seconds")
            tick_start = run.get("tick_start_date")
            tick_end = run.get("tick_end_date")
            tick_count = run.get("tick_count")
            tick_elapsed = float(raw_tick) if raw_tick is not None else None
            if tick_count is not None and int(tick_count) < 2:
                tick_elapsed = None
            cross_midnight = False
            sanitized_logs = []

        if tick_elapsed is not None:
            tick_values.append(tick_elapsed)

        processed.append(
            {
                "index": index,
                "label": label,
                "wall_seconds": round(wall_seconds, 3),
                "tick_start_date": tick_start,
                "tick_end_date": tick_end,
                "tick_elapsed_seconds": tick_elapsed,
                "tick_count": tick_count,
                "cross_midnight_adjusted": cross_midnight,
                "log_files": sanitized_logs,
                "skipped_stale_logs": skipped_stale,
            }
        )

    clean_meta: dict[str, Any] = {}
    if metadata:
        for key, value in metadata.items():
            if isinstance(value, str):
                clean_meta[key] = sanitize_text(
                    value, worktree_root=worktree_root, base_dir=base_dir
                )
            else:
                clean_meta[key] = value

    return {
        "run_count": len(processed),
        "min_mtime_epoch": min_mtime,
        "skipped_stale_log_count": total_skipped_stale,
        "metadata": clean_meta,
        "runs": processed,
        "wall_seconds_stats": _compute_stats(wall_values),
        "tick_elapsed_seconds_stats": _compute_stats(tick_values),
    }


def _fmt_num(value: float | None) -> str:
    return "待核" if value is None else f"{value:.2f}"


def render_benchmark_markdown(summary: dict[str, Any]) -> str:
    """Render benchmark summary dict as a sanitized Markdown table."""
    lines: list[str] = ["### 同档重复计时汇总（已脱敏）", ""]
    meta = summary.get("metadata") or {}
    if meta:
        meta_labels = {
            "game_version": "游戏版本",
            "build": "构建号",
            "commit": "候选提交",
            "save_sha256": "源档 SHA-256",
            "autosave_disabled": "禁用自动存档",
            "command_line": "启动参数",
        }
        for key, value in meta.items():
            label = meta_labels.get(key, key)
            lines.append(f"- **{label}**：`{value}`")
        lines.append("")

    skipped_total = summary.get("skipped_stale_log_count", 0)
    if skipped_total:
        lines.append(f"- **已跳过旧分卷**：{skipped_total} 份（mtime 早于 `--min-mtime`）")
        lines.append("")

    lines.append(
        "| 运行 | 启动至退出（秒） | Tick 起止日期 | Tick 数量 | Processing Tick 秒差 |"
    )
    lines.append("| --- | ---: | --- | ---: | ---: |")
    for item in summary["runs"]:
        start = item["tick_start_date"] or "待核"
        end = item["tick_end_date"] or "待核"
        date_span = f"{start} -> {end}" if (item["tick_start_date"] or item["tick_end_date"]) else "待核"
        tick_count = str(item["tick_count"]) if item["tick_count"] is not None else "待核"
        lines.append(
            f"| {item['label']} | {_fmt_num(item['wall_seconds'])} | {date_span} | "
            f"{tick_count} | {_fmt_num(item['tick_elapsed_seconds'])} |"
        )

    lines.append("")
    lines.append("| 统计口径 | 样本数 | 最小值（秒） | 最大值（秒） | 算术均值（秒） | 中位数（秒） |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: |")

    wall_stats = summary.get("wall_seconds_stats")
    if wall_stats:
        lines.append(
            f"| 进程墙钟耗时 | {wall_stats['count']} | {_fmt_num(wall_stats['min'])} | "
            f"{_fmt_num(wall_stats['max'])} | {_fmt_num(wall_stats['mean'])} | "
            f"**{_fmt_num(wall_stats['median'])}** |"
        )
    tick_stats = summary.get("tick_elapsed_seconds_stats")
    if tick_stats:
        lines.append(
            f"| Processing Tick 秒差 | {tick_stats['count']} | {_fmt_num(tick_stats['min'])} | "
            f"{_fmt_num(tick_stats['max'])} | {_fmt_num(tick_stats['mean'])} | "
            f"**{_fmt_num(tick_stats['median'])}** |"
        )
    else:
        lines.append("| Processing Tick 秒差 | 0 | 待核 | 待核 | 待核 | **待核** |")

    return "\n".join(lines) + "\n"


def _write_output(text: str, output_path: Path | None, source_paths: list[Path]) -> None:
    if output_path is None:
        sys.stdout.write(text)
        return
    _guard_output_not_source(output_path, source_paths)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(text, encoding="utf-8", newline="\n")


def _cmd_snapshot(args: argparse.Namespace) -> int:
    inputs = [Path(p) for p in args.paths]
    base_dir = Path(args.base_dir) if args.base_dir else None
    source_files = collect_save_files(inputs)
    snapshot = build_snapshot(inputs, base_dir=base_dir)
    payload = json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n"
    _write_output(payload, Path(args.output) if args.output else None, source_files)
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    snapshot_path = Path(args.snapshot)
    if not snapshot_path.is_file():
        print(f"错误：快照文件不存在：{sanitize_path(snapshot_path)}", file=sys.stderr)
        return 2
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    inputs = [Path(p) for p in args.paths]
    base_dir = Path(args.base_dir) if args.base_dir else None
    result = verify_snapshot(
        snapshot,
        inputs,
        base_dir=base_dir,
        allow_subset=args.allow_subset,
        strict_extra=args.strict_extra,
        check_mtime=args.check_mtime,
    )
    payload = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        source_files = collect_save_files(inputs)
        _write_output(payload, Path(args.output), [snapshot_path, *source_files])
    else:
        sys.stdout.write(payload)

    if not result["ok"]:
        for item in result["modified"]:
            print(
                f"篡改告警：{item['path']} ({', '.join(item['reasons'])}) "
                f"expected={item['expected_sha256']} actual={item['actual_sha256']}",
                file=sys.stderr,
            )
        for item in result["missing"]:
            print(f"缺失告警：{item['path']}", file=sys.stderr)
        if args.strict_extra:
            for item in result["added"]:
                print(f"新增告警：{item['path']}", file=sys.stderr)
        if args.check_mtime:
            for item in result["mtime_changed"]:
                print(f"mtime 变动告警：{item['path']}", file=sys.stderr)
        return 1
    return 0


def _cmd_benchmark_summary(args: argparse.Namespace) -> int:
    base_dir = Path(args.base_dir) if args.base_dir else None
    runs: list[dict[str, Any]] = []
    meta: dict[str, Any] = {}

    if args.records:
        records_path = Path(args.records)
        if not records_path.is_file():
            print(f"错误：计时记录 JSON 不存在：{sanitize_path(records_path)}", file=sys.stderr)
            return 2
        raw_obj = json.loads(records_path.read_text(encoding="utf-8"))
        if isinstance(raw_obj, list):
            runs = raw_obj
        elif isinstance(raw_obj, dict) and isinstance(raw_obj.get("runs"), list):
            runs = raw_obj["runs"]
            raw_meta = raw_obj.get("metadata")
            if isinstance(raw_meta, dict):
                meta = raw_meta
        else:
            print("错误：计时记录 JSON 须为数组或包含 runs 数组的对象。", file=sys.stderr)
            return 2
    else:
        wall_values = args.wall_seconds or []
        run_logs_groups = args.run_logs or []
        run_log_dirs = args.run_log_dir or []
        if run_logs_groups and run_log_dirs:
            print("错误：--run-logs 与 --run-log-dir 不能混用。", file=sys.stderr)
            return 2
        if run_logs_groups:
            if len(run_logs_groups) != len(wall_values):
                print(
                    f"错误：--run-logs 组数（{len(run_logs_groups)}）与 "
                    f"--wall-seconds 数量（{len(wall_values)}）不一致。",
                    file=sys.stderr,
                )
                return 2
            for idx, (group, wall) in enumerate(zip(run_logs_groups, wall_values), start=1):
                split_logs = [part.strip() for part in group.split(",") if part.strip()]
                runs.append({"label": f"第 {idx} 次", "wall_seconds": wall, "log_files": split_logs})
        elif run_log_dirs:
            if len(run_log_dirs) != len(wall_values):
                print(
                    f"错误：--run-log-dir 数量（{len(run_log_dirs)}）与 "
                    f"--wall-seconds 数量（{len(wall_values)}）不一致。",
                    file=sys.stderr,
                )
                return 2
            for idx, (folder, wall) in enumerate(zip(run_log_dirs, wall_values), start=1):
                runs.append({"label": f"第 {idx} 次", "wall_seconds": wall, "log_dir": folder})
        else:
            for idx, wall in enumerate(wall_values, start=1):
                runs.append({"label": f"第 {idx} 次", "wall_seconds": wall})

    try:
        min_mtime = parse_min_mtime(args.min_mtime)
        summary = summarize_benchmarks(
            runs,
            metadata=meta,
            min_runs=3,
            min_mtime=min_mtime,
            base_dir=base_dir,
        )
    except (ValueError, FileNotFoundError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2

    if summary.get("skipped_stale_log_count"):
        print(
            f"提示：已跳过 {summary['skipped_stale_log_count']} 份早于 --min-mtime 的旧日志分卷。",
            file=sys.stderr,
        )

    if args.require_ticks and any(
        item["tick_elapsed_seconds"] is None for item in summary["runs"]
    ):
        print("错误：存在未能提取 Processing Tick 秒差的运行记录。", file=sys.stderr)
        return 1

    if args.format == "json":
        text = json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
    else:
        text = render_benchmark_markdown(summary)
    sources = [Path(args.records)] if args.records else []
    if args.output:
        for run in runs:
            sources.extend(Path(p) for p in run.get("log_files") or [])
            if run.get("log_dir"):
                logs, _ = _discover_dedicated_logs(Path(run["log_dir"]))
                sources.extend(logs)
    _write_output(text, Path(args.output) if args.output else None, sources)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Victoria 3 只读存档哈希快照、防篡改校验与同档重复计时统计工具"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    snap_parser = subparsers.add_parser(
        "snapshot", help="只读生成 .v3 存档 SHA-256 与头部元数据快照 JSON"
    )
    snap_parser.add_argument("paths", nargs="+", help="一个或多个 .v3 文件或目录")
    snap_parser.add_argument("--output", "-o", help="快照 JSON 输出路径（省略则输出至 stdout）")
    snap_parser.add_argument("--base-dir", help="脱敏路径时用于替换为 <BASE> 的根目录")
    snap_parser.set_defaults(func=_cmd_snapshot)

    verify_parser = subparsers.add_parser(
        "verify", help="只读校验现有 .v3 存档与快照 JSON 是否零变化"
    )
    verify_parser.add_argument(
        "--snapshot",
        "--baseline",
        "-s",
        dest="snapshot",
        required=True,
        help="基线快照 JSON 路径（--baseline 为等价别名）",
    )
    verify_parser.add_argument("paths", nargs="+", help="待校验的一个或多个 .v3 文件或目录")
    verify_parser.add_argument("--output", "-o", help="校验结果 JSON 输出路径")
    verify_parser.add_argument("--base-dir", help="脱敏路径时用于替换为 <BASE> 的根目录")
    verify_parser.add_argument(
        "--allow-subset", action="store_true", help="仅校验传入子集，不将未传入快照项视为缺失"
    )
    verify_parser.add_argument(
        "--strict-extra", action="store_true", help="扫描目录出现未在快照登记的新 .v3 时返回非零"
    )
    verify_parser.add_argument(
        "--check-mtime", action="store_true", help="mtime 变化也视为校验失败"
    )
    verify_parser.set_defaults(func=_cmd_verify)

    bench_parser = subparsers.add_parser(
        "benchmark-summary", help="聚合 >=3 次同档冷启动计时与 dedicated_server.log Tick 秒差"
    )
    bench_parser.add_argument("--records", help="计时记录 JSON 文件路径")
    bench_parser.add_argument(
        "--run-logs",
        action="append",
        help="单次运行的 dedicated_server.log 分卷列表（逗号分隔），可重复传 >=3 次",
    )
    bench_parser.add_argument(
        "--run-log-dir",
        action="append",
        help="单次运行的日志目录（自动汇总 dedicated_server*.log），可重复传 >=3 次",
    )
    bench_parser.add_argument(
        "--wall-seconds",
        type=float,
        nargs="+",
        help="与各次运行对应的进程墙钟耗时（秒），至少 3 个值",
    )
    bench_parser.add_argument(
        "--format", choices=("markdown", "json"), default="markdown", help="输出格式"
    )
    bench_parser.add_argument("--output", "-o", help="汇总报告输出路径（省略则输出至 stdout）")
    bench_parser.add_argument("--base-dir", help="脱敏路径时用于替换为 <BASE> 的根目录")
    bench_parser.add_argument(
        "--min-mtime",
        help="仅采集 mtime >= 此值（Unix epoch 秒数或 ISO-8601 字符串）的 dedicated_server*.log 分卷",
    )
    bench_parser.add_argument(
        "--require-ticks", action="store_true", help="若任一运行未提取到 Tick 秒差则返回非零"
    )
    bench_parser.set_defaults(func=_cmd_benchmark_summary)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (ValueError, FileNotFoundError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
