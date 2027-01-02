"""Read-only Victoria 3 log deduplication and incremental diff CLI (stdlib only).

Aggregates ``error.log`` / ``error.*.log`` and ``database_conflicts.log`` (plus
rotated volumes), strips runtime timestamps, merges multi-line diagnostics,
redacts local user/worktree paths, extracts structured triples
``(source_file, error_type, signature)``, and reports ``added``, ``common``, and
``removed`` entries as well as explicit ``database_conflicts.log`` overridden
objects.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Iterable

DEFAULT_WORKTREE = Path(__file__).resolve().parents[1]

# Matches leading runtime timestamps emitted by Clausewitz/Jomini logs:
#   [19:45:12][E][file.cpp:123]: ...
#   [2027-01-02 19:45:12][file.cpp:123]: ...
HEADER_RE = re.compile(
    r"^\[(?:\d{4}-\d{2}-\d{2}[ T])?\d{2}:\d{2}:\d{2}(?:\.\d+)?\](.*)$"
)
# Leading optional date/severity/source brackets inside a header body.
DATE_BRACKET_RE = re.compile(r"^\[(\d{4}\.\d{1,2}\.\d{1,2}(?:\.\d{1,2})?)\]")
SEVERITY_BRACKET_RE = re.compile(r"^\[([EWIDewid]|ERROR|WARNING|INFO|DEBUG)\]")
SOURCE_BRACKET_RE = re.compile(r"^\[([^\]]+)\]:?\s*(.*)$")

# Path redaction patterns (username segment redacted, suffix preserved).
WIN_USER_RE = re.compile(
    r"(?i)(?<![A-Za-z0-9_])[A-Za-z]:(?:\\\\|\\|/)+Users(?:\\\\|\\|/)+[^\\/\s\"'<>|:,;\)\]]+"
)
MAC_USER_RE = re.compile(r"(?<![A-Za-z0-9_])/Users/[^/\s\"'<>|:,;\)\]]+")
LINUX_USER_RE = re.compile(r"(?<![A-Za-z0-9_])/home/[^/\s\"'<>|:,;\)\]]+")

# Continuation line heuristics for headerless database_conflicts.log blocks.
CONFLICT_CONT_RE = re.compile(
    r"^(?:\s+|(?:file|location|stack|near|at|source|overridden by|defined in|error|script location)\b)",
    re.IGNORECASE,
)

# File references inside database_conflicts.log entries.
FILE_EXT_RE = re.compile(
    r"(?:<USER_DIR>|<WORKTREE>|[\w./\\-]+)"
    r"\.(?:txt|gui|yml|yaml|dds|png|tga|json|dlc|asset|gfx|bk2|shader|fxh)",
    re.IGNORECASE,
)

QUOTED_RE = re.compile(r"""['"]([^'"]+)['"]""")
CONFLICT_OBJ_RE = re.compile(
    r"\b(?:object|entry|key|definition|database entry|conflict for(?:\s+\w+)?)"
    r"\s+['\"]?([A-Za-z0-9_.:-]+)['\"]?",
    re.IGNORECASE,
)

ERROR_TYPE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("assertion_failed", re.compile(r"\bassertion failed\b|NGameState::GameStateAccess", re.IGNORECASE)),
    ("script_system_error", re.compile(r"\bscript system error\b", re.IGNORECASE)),
    ("database_conflict", re.compile(r"\boverridden\b|\bconflict\b|\bmultiple files\b", re.IGNORECASE)),
    (
        "redundant_loc",
        re.compile(
            r"\bredundant\b.{0,40}\b(?:locali[sz]ation|loc key)\b"
            r"|\b(?:locali[sz]ation|loc key)\b.{0,60}\b(?:redundant|duplicate|already defined|overrides)\b"
            r"|\b(?:duplicate|overriding existing) locali[sz]ation\b"
            r"|\bduplicate loc(?:alization)? key\b"
            r"|\bredundant key\b|\bkey\s+['\"]?[^'\"\s]+['\"]?\s+is redundant\b",
            re.IGNORECASE,
        ),
    ),
    ("missing_localization", re.compile(r"\bmissing localization\b|\blocalization key\b|\bfailed to localize\b", re.IGNORECASE)),
    (
        "eventtarget_error",
        re.compile(
            r"\bfeeding data into an event target link\b"
            r"|\bevent target(?: link)?\b.{0,80}\b(?:not found|unknown|invalid|doesn't require data|not set|expected|failed|cannot|error)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "unused_variable",
        re.compile(
            r"\bunused(?: global)? variable\b"
            r"|\b(?:global )?variable\b.{0,120}\b(?:never (?:set|used|read|written|initialized)|not initialized|has never been set)\b"
            r"|\b(?:set|written) but (?:is )?never (?:used|read)\b"
            r"|\b(?:used|read) but (?:is )?never (?:set|written)\b"
            r"|\bis referenced but never set\b|\bis set but never used\b",
            re.IGNORECASE,
        ),
    ),
    (
        "orphaned_event",
        re.compile(
            r"\borphaned\b"
            r"|\bevent\b.{0,80}\b(?:never|not) (?:triggered|called|fired|referenced)\b"
            r"|\bevent\b.{0,80}\bunreachable\b"
            r"|\bunreferenced event\b",
            re.IGNORECASE,
        ),
    ),
    (
        "missing_media",
        re.compile(
            r"\bmissing media\b|\bmedia alias\b"
            r"|\bmedia\b.{0,40}\b(?:not found|missing|unknown|failed)\b"
            r"|\bfailed to (?:load|open|find)\b.{0,40}\b(?:video|media|movie|\.bk2)\b"
            r"|\b(?:video|movie)\b.{0,40}\b(?:not found|missing|unknown)\b"
            r"|\.bk2\b",
            re.IGNORECASE,
        ),
    ),
    ("duplicate_definition", re.compile(r"\bduplicate\b|\balready exists\b|\bredefined\b", re.IGNORECASE)),
    ("undefined_key", re.compile(r"\bundefined\b|\bunknown\b|\bnot found\b|\bcould not find\b", re.IGNORECASE)),
    ("invalid_scope", re.compile(r"\binvalid scope\b|\bwrong scope\b|\bempty scope\b|\bNULL_OBJ\b", re.IGNORECASE)),
    ("gui_error", re.compile(r"\bwidget\b|\bgui\b", re.IGNORECASE)),
    ("missing_asset", re.compile(r"\btexture\b|\bvideo\b|\.dds\b|\.bk2\b", re.IGNORECASE)),
    ("warning", re.compile(r"\bwarning\b", re.IGNORECASE)),
    ("error", re.compile(r"\berror\b|\bfailed\b|\binvalid\b", re.IGNORECASE)),
)


@dataclass(frozen=True)
class DiagnosticKey:
    source_file: str
    error_type: str
    signature: str


@dataclass
class ParsedLogSet:
    included_files: list[str] = field(default_factory=list)
    skipped_files: list[str] = field(default_factory=list)
    raw_count: int = 0
    counts: dict[DiagnosticKey, int] = field(default_factory=lambda: defaultdict(int))


def _build_prefix_pattern(prefix: str) -> re.Pattern[str]:
    parts = [re.escape(part) for part in re.split(r"[\\/]+", prefix.rstrip("\\/")) if part]
    if not parts:
        return re.compile(r"(?!x)x")
    joined = r"(?:\\\\|\\|/)+".join(parts)
    leading = r"(?:\\\\|\\|/)+" if prefix.startswith(("\\", "/")) else r"(?<![A-Za-z0-9_])"
    return re.compile(
        rf"(?i){leading}{joined}(?=$|[\\/:\s\"'<>|,\)\]])"
    )


def parse_extra_redactions(items: Iterable[str] | None) -> list[tuple[str, str]]:
    """Parse repeatable ``<prefix>=<TOKEN>`` redaction rules."""
    rules: list[tuple[str, str]] = []
    if not items:
        return rules
    for raw in items:
        if "=" not in raw:
            raise ValueError(
                f"Invalid --extra-redact rule {raw!r}; expected '<prefix>=<TOKEN>'."
            )
        prefix, token = raw.split("=", 1)
        prefix = prefix.strip()
        token = token.strip()
        if not prefix or not token:
            raise ValueError(
                f"Invalid --extra-redact rule {raw!r}; both prefix and TOKEN must be non-empty."
            )
        rules.append((prefix, token))
    return rules


class PathRedactor:
    """Redacts explicit prefixes, worktree roots, and local user home paths from strings."""

    def __init__(
        self,
        worktree: Path | str | None = None,
        extra_user_homes: Iterable[str] = (),
        extra_redactions: Iterable[tuple[str, str]] = (),
    ):
        self._extra_patterns: list[tuple[re.Pattern[str], str]] = []
        self._worktree_patterns: list[re.Pattern[str]] = []
        self._user_patterns: list[re.Pattern[str]] = []

        # Apply explicit longest prefixes first so nested paths keep their specific token.
        sorted_extras = sorted(
            extra_redactions,
            key=lambda item: len(item[0].rstrip("\\/")),
            reverse=True,
        )
        for prefix, token in sorted_extras:
            if prefix and prefix not in ("/", "\\"):
                self._extra_patterns.append((_build_prefix_pattern(prefix), token))

        if worktree is not None:
            wt_str = str(worktree)
            if wt_str and wt_str not in ("/", "\\"):
                self._worktree_patterns.append(_build_prefix_pattern(wt_str))

        seen_homes: set[str] = set()
        candidates = list(extra_user_homes)
        try:
            home_str = str(Path.home())
            if home_str and len(home_str.strip("\\/")) > 2:
                candidates.append(home_str)
        except (OSError, RuntimeError):
            pass

        for home in candidates:
            normalized = home.rstrip("\\/")
            if not normalized or normalized.lower() in seen_homes:
                continue
            seen_homes.add(normalized.lower())
            self._user_patterns.append(_build_prefix_pattern(normalized))

    def redact(self, text: str) -> str:
        result = text
        for pattern, token in self._extra_patterns:
            result = pattern.sub(lambda _match, tok=token: tok, result)
        for pattern in self._worktree_patterns:
            result = pattern.sub("<WORKTREE>", result)
        for pattern in self._user_patterns:
            result = pattern.sub("<USER_DIR>", result)
        result = WIN_USER_RE.sub("<USER_DIR>", result)
        result = MAC_USER_RE.sub("<USER_DIR>", result)
        result = LINUX_USER_RE.sub("<USER_DIR>", result)
        return result


def parse_min_mtime(value: str | float | int | None) -> float | None:
    """Parse an epoch number or ISO-8601 date/datetime string into epoch seconds."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    raw = value.strip()
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        pass
    iso_candidate = raw[:-1] + "+00:00" if raw.endswith(("Z", "z")) else raw
    try:
        dt = datetime.fromisoformat(iso_candidate)
    except ValueError as exc:
        raise ValueError(
            f"Invalid --min-mtime value {value!r}; expected Unix epoch or ISO-8601 string."
        ) from exc
    return dt.timestamp()


def collect_log_files(
    log_dir: Path,
    prefix: str,
    min_mtime: float | None = None,
) -> tuple[list[Path], list[str]]:
    """Discover ``<prefix>.log`` and rotated ``<prefix>.<N>.log`` volumes.

    Returns ``(included_paths_oldest_first, skipped_filenames)``.
    """
    if not log_dir.is_dir():
        raise FileNotFoundError(f"Log directory not found: {log_dir}")

    pattern = re.compile(rf"^{re.escape(prefix)}(?:\.(\d+))?\.log$", re.IGNORECASE)
    matched: list[tuple[int, Path]] = []
    for child in log_dir.iterdir():
        if not child.is_file():
            continue
        m = pattern.match(child.name)
        if not m:
            continue
        # Rotated volumes have numeric suffixes; larger suffix is older.
        volume_index = int(m.group(1)) if m.group(1) is not None else 0
        matched.append((volume_index, child))

    # Chronological order: error.2.log -> error.1.log -> error.log
    matched.sort(key=lambda item: (-item[0], item[1].name.lower()))

    included: list[Path] = []
    skipped: list[str] = []
    for _, path in matched:
        if min_mtime is not None and path.stat().st_mtime < min_mtime:
            skipped.append(path.name)
            continue
        included.append(path)
    return included, skipped


def _collapse_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _infer_error_type(
    severity: str,
    message: str,
    is_conflict_log: bool,
) -> str:
    if is_conflict_log:
        if re.search(r"\boverridden\b|\boverrides\b", message, re.IGNORECASE):
            return "conflict_override"
        if re.search(r"\bduplicate\b|\bmultiple files\b", message, re.IGNORECASE):
            return "conflict_duplicate"
        return "database_conflict"

    for label, pattern in ERROR_TYPE_PATTERNS:
        if pattern.search(message):
            return label

    sev_map = {"E": "error", "W": "warning", "I": "info", "D": "debug"}
    sev_key = severity.upper()[:1] if severity else ""
    return sev_map.get(sev_key, "log_entry")


def _extract_key(
    lines: list[str],
    redactor: PathRedactor,
    is_conflict_log: bool,
) -> DiagnosticKey:
    redacted_lines = [redactor.redact(line) for line in lines]
    first_raw = redacted_lines[0].strip()
    rest_lines = [_collapse_ws(line) for line in redacted_lines[1:] if line.strip()]

    source_file = "unknown"
    severity = ""
    header_message = first_raw

    header_match = HEADER_RE.match(first_raw)
    body = header_match.group(1).strip() if header_match else first_raw

    # Strip optional leading game date or severity brackets, then capture source.
    while body:
        dm = DATE_BRACKET_RE.match(body)
        if dm:
            body = body[dm.end():].strip()
            continue
        sm = SEVERITY_BRACKET_RE.match(body)
        if sm:
            severity = sm.group(1)
            body = body[sm.end():].strip()
            continue
        break

    src_match = SOURCE_BRACKET_RE.match(body)
    if src_match and (":" in src_match.group(1) or "." in src_match.group(1)):
        source_file = _collapse_ws(src_match.group(1))
        header_message = src_match.group(2).strip()
    elif header_match:
        header_message = body.lstrip(":").strip()

    error_type = _infer_error_type(
        severity,
        f"{header_message} {' '.join(rest_lines)}".strip(),
        is_conflict_log=is_conflict_log,
    )

    signature_parts = []
    if header_message:
        signature_parts.append(_collapse_ws(header_message))
    signature_parts.extend(rest_lines)
    signature = " | ".join(part for part in signature_parts if part)
    if not signature:
        signature = "<empty>"

    return DiagnosticKey(
        source_file=source_file,
        error_type=error_type,
        signature=signature,
    )


def parse_log_entries(
    text: str,
    redactor: PathRedactor,
    is_conflict_log: bool = False,
) -> list[DiagnosticKey]:
    """Parse raw log text into grouped diagnostic keys."""
    entries: list[list[str]] = []
    current: list[str] = []

    for raw_line in text.splitlines():
        line = raw_line.rstrip("\r\n")
        if not line.strip():
            if current:
                entries.append(current)
                current = []
            continue

        if HEADER_RE.match(line):
            if current:
                entries.append(current)
            current = [line]
        elif is_conflict_log and current and not CONFLICT_CONT_RE.match(line):
            entries.append(current)
            current = [line]
        elif is_conflict_log and not current:
            current = [line]
        elif current:
            current.append(line)
        else:
            # Headerless leading line (keep until next header or blank line).
            current = [line]

    if current:
        entries.append(current)

    return [
        _extract_key(block, redactor=redactor, is_conflict_log=is_conflict_log)
        for block in entries
    ]


def load_log_set(
    log_dir: Path,
    prefix: str,
    redactor: PathRedactor,
    min_mtime: float | None = None,
) -> ParsedLogSet:
    is_conflict = prefix.lower() == "database_conflicts"
    included, skipped = collect_log_files(log_dir, prefix=prefix, min_mtime=min_mtime)
    result = ParsedLogSet(
        included_files=[p.name for p in included],
        skipped_files=skipped,
    )
    for path in included:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        keys = parse_log_entries(text, redactor=redactor, is_conflict_log=is_conflict)
        result.raw_count += len(keys)
        for key in keys:
            result.counts[key] += 1
    return result


def _is_file_like(token: str) -> bool:
    return bool(FILE_EXT_RE.fullmatch(token.strip()))


def extract_conflict_metadata(signature: str) -> tuple[str, list[str]]:
    """Extract overridden object identifier and referenced files from a conflict entry."""
    files: list[str] = []
    seen_files: set[str] = set()
    for match in FILE_EXT_RE.finditer(signature):
        value = match.group(0)
        key = value.lower()
        if key not in seen_files:
            seen_files.add(key)
            files.append(value)

    object_id = ""
    for quoted in QUOTED_RE.findall(signature):
        candidate = quoted.strip()
        if candidate and not _is_file_like(candidate):
            object_id = candidate
            break

    if not object_id:
        obj_match = CONFLICT_OBJ_RE.search(signature)
        if obj_match and not _is_file_like(obj_match.group(1)):
            object_id = obj_match.group(1)

    if not object_id:
        object_id = signature[:80] if len(signature) > 80 else signature

    return object_id, files


def _diff_log_sets(
    vanilla: ParsedLogSet,
    vc: ParsedLogSet,
    is_conflict_log: bool = False,
) -> dict:
    comparable = bool(vanilla.included_files and vc.included_files)
    all_keys = sorted(
        set(vanilla.counts) | set(vc.counts),
        key=lambda k: (k.source_file, k.error_type, k.signature),
    ) if comparable else []

    added: list[dict] = []
    common: list[dict] = []
    removed: list[dict] = []
    overridden_objects: list[dict] = []

    for key in all_keys:
        v_count = vanilla.counts.get(key, 0)
        c_count = vc.counts.get(key, 0)
        item = {
            "source_file": key.source_file,
            "error_type": key.error_type,
            "signature": key.signature,
            "vanilla_count": v_count,
            "vc_count": c_count,
        }
        if is_conflict_log:
            obj_id, files = extract_conflict_metadata(key.signature)
            item["object_id"] = obj_id
            item["files"] = files

        if v_count == 0 and c_count > 0:
            status = "added"
            added.append(item)
        elif v_count > 0 and c_count == 0:
            status = "removed"
            removed.append(item)
        else:
            status = "common"
            common.append(item)

        if is_conflict_log:
            overridden_objects.append(
                {
                    "object_id": item["object_id"],
                    "status": status,
                    "files": item["files"],
                    "vanilla_count": v_count,
                    "vc_count": c_count,
                    "source_file": key.source_file,
                    "error_type": key.error_type,
                    "signature": key.signature,
                }
            )

    payload = {
        "vanilla_files": vanilla.included_files,
        "vanilla_skipped_files": vanilla.skipped_files,
        "vc_files": vc.included_files,
        "vc_skipped_files": vc.skipped_files,
        "vanilla_raw_count": vanilla.raw_count,
        "vc_raw_count": vc.raw_count,
        "vanilla_unique_count": len(vanilla.counts),
        "vc_unique_count": len(vc.counts),
        "summary": {
            "added_unique": len(added),
            "added_occurrences": sum(entry["vc_count"] for entry in added),
            "common_unique": len(common),
            "common_vanilla_occurrences": sum(entry["vanilla_count"] for entry in common),
            "common_vc_occurrences": sum(entry["vc_count"] for entry in common),
            "removed_unique": len(removed),
            "removed_occurrences": sum(entry["vanilla_count"] for entry in removed),
        } if comparable else None,
        "added": added,
        "common": common,
        "removed": removed,
    }
    if is_conflict_log:
        payload["overridden_objects"] = overridden_objects
    return payload


def diff_log_dirs(
    vanilla_dir: Path,
    vc_dir: Path,
    min_mtime: float | None = None,
    worktree: Path | str | None = DEFAULT_WORKTREE,
    extra_redactions: Iterable[tuple[str, str]] = (),
) -> dict:
    """Compare vanilla and VC log directories without modifying any file."""
    redactor = PathRedactor(worktree=worktree, extra_redactions=extra_redactions)
    vanilla_errors = load_log_set(vanilla_dir, "error", redactor=redactor, min_mtime=min_mtime)
    vc_errors = load_log_set(vc_dir, "error", redactor=redactor, min_mtime=min_mtime)
    vanilla_conflicts = load_log_set(
        vanilla_dir, "database_conflicts", redactor=redactor, min_mtime=min_mtime
    )
    vc_conflicts = load_log_set(
        vc_dir, "database_conflicts", redactor=redactor, min_mtime=min_mtime
    )

    return {
        "tool": "compat_log_diff",
        "vanilla_dir": redactor.redact(str(vanilla_dir)),
        "vc_dir": redactor.redact(str(vc_dir)),
        "min_mtime": min_mtime,
        "error_logs": _diff_log_sets(vanilla_errors, vc_errors, is_conflict_log=False),
        "database_conflicts": _diff_log_sets(
            vanilla_conflicts, vc_conflicts, is_conflict_log=True
        ),
    }


def _md_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def _render_error_table(items: list[dict], count_mode: str) -> list[str]:
    if not items:
        return ["（无）", ""]
    if count_mode == "common":
        lines = [
            "| 来源 | 类型 | 原版频次 | VC 频次 | 去重签名 |",
            "| --- | --- | ---: | ---: | --- |",
        ]
        for item in items:
            lines.append(
                f"| `{_md_cell(item['source_file'])}` "
                f"| `{_md_cell(item['error_type'])}` "
                f"| {item['vanilla_count']} | {item['vc_count']} "
                f"| {_md_cell(item['signature'])} |"
            )
    else:
        count_key = "vc_count" if count_mode == "added" else "vanilla_count"
        count_label = "VC 频次" if count_mode == "added" else "原版频次"
        lines = [
            f"| 来源 | 类型 | {count_label} | 去重签名 |",
            "| --- | --- | ---: | --- |",
        ]
        for item in items:
            lines.append(
                f"| `{_md_cell(item['source_file'])}` "
                f"| `{_md_cell(item['error_type'])}` "
                f"| {item[count_key]} "
                f"| {_md_cell(item['signature'])} |"
            )
    lines.append("")
    return lines


def format_markdown(report: dict) -> str:
    err = report["error_logs"]
    err_sum = err["summary"]
    conf = report["database_conflicts"]
    conf_sum = conf["summary"]

    lines = [
        "# VC 日志去重增量比对报告",
        "",
        f"- 原版日志目录：`{report['vanilla_dir']}`",
        f"- VC 日志目录：`{report['vc_dir']}`",
        f"- `min_mtime` 过滤：`{report['min_mtime']}`"
        if report["min_mtime"] is not None
        else "- `min_mtime` 过滤：未启用",
        f"- `error` 已纳入分卷：原版 `{', '.join(err['vanilla_files']) or '无'}`"
        f" / VC `{', '.join(err['vc_files']) or '无'}`",
        f"- `error` 已跳过过旧分卷：原版 `{', '.join(err['vanilla_skipped_files']) or '无'}`"
        f" / VC `{', '.join(err['vc_skipped_files']) or '无'}`",
        f"- `database_conflicts` 已纳入分卷：原版 `{', '.join(conf['vanilla_files']) or '无'}`"
        f" / VC `{', '.join(conf['vc_files']) or '无'}`",
        f"- `database_conflicts` 已跳过过旧分卷：原版 `{', '.join(conf['vanilla_skipped_files']) or '无'}`"
        f" / VC `{', '.join(conf['vc_skipped_files']) or '无'}`",
        "",
        "## 一、`error.log` 增量统计",
        "",
    ]
    unavailable = ["原版或 VC 缺少本轮日志，无法比较。", ""]
    lines += [
        "| 分类 | 去重条数 | 出现总频次 |",
        "| --- | ---: | ---: |",
        f"| 原版总计（含分卷） | {err['vanilla_unique_count']} | {err['vanilla_raw_count']} |",
        f"| VC 总计（含分卷） | {err['vc_unique_count']} | {err['vc_raw_count']} |",
        f"| 新增（added） | {err_sum['added_unique']} | {err_sum['added_occurrences']} |",
        f"| 既有（common） | {err_sum['common_unique']} | 原版 {err_sum['common_vanilla_occurrences']} / VC {err_sum['common_vc_occurrences']} |",
        f"| 消失（removed） | {err_sum['removed_unique']} | {err_sum['removed_occurrences']} |",
        "",
        "### 1.1 VC 新增（added）",
        "",
        *_render_error_table(err["added"], "added"),
        "### 1.2 相对基线消失（removed）",
        "",
        *_render_error_table(err["removed"], "removed"),
        "### 1.3 原版既有（common）",
        "",
        *_render_error_table(err["common"], "common"),
    ] if err_sum is not None else unavailable
    lines.extend(["## 二、`database_conflicts.log` 覆盖对象清单", ""])
    if conf_sum is None:
        return "\n".join(lines + unavailable)
    lines += [
        "| 分类 | 去重条数 | 出现总频次 |",
        "| --- | ---: | ---: |",
        f"| 原版总计（含分卷） | {conf['vanilla_unique_count']} | {conf['vanilla_raw_count']} |",
        f"| VC 总计（含分卷） | {conf['vc_unique_count']} | {conf['vc_raw_count']} |",
        f"| 新增（added） | {conf_sum['added_unique']} | {conf_sum['added_occurrences']} |",
        f"| 既有（common） | {conf_sum['common_unique']} | 原版 {conf_sum['common_vanilla_occurrences']} / VC {conf_sum['common_vc_occurrences']} |",
        f"| 消失（removed） | {conf_sum['removed_unique']} | {conf_sum['removed_occurrences']} |",
        "",
    ]

    objects = conf["overridden_objects"]
    if not objects:
        lines.extend(["（无覆盖冲突记录）", ""])
    else:
        lines.extend(
            [
                "| 状态 | 覆盖对象 | 关联文件 | 原版频次 | VC 频次 | 摘要 |",
                "| --- | --- | --- | ---: | ---: | --- |",
            ]
        )
        for obj in objects:
            files_str = ", ".join(f"`{_md_cell(f)}`" for f in obj["files"]) or "未标注"
            lines.append(
                f"| `{obj['status']}` "
                f"| `{_md_cell(obj['object_id'])}` "
                f"| {files_str} "
                f"| {obj['vanilla_count']} | {obj['vc_count']} "
                f"| {_md_cell(obj['signature'])} |"
            )
        lines.append("")

    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Read-only Victoria 3 error/conflict log deduplicator and incremental differ."
    )
    parser.add_argument(
        "--vanilla-logs",
        required=True,
        type=Path,
        help="Path to the vanilla baseline logs directory.",
    )
    parser.add_argument(
        "--vc-logs",
        required=True,
        type=Path,
        help="Path to the VC logs directory.",
    )
    parser.add_argument(
        "--min-mtime",
        default=None,
        help="Only read log files modified at or after this Unix epoch or ISO-8601 timestamp.",
    )
    parser.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        help="Output format (default: markdown).",
    )
    parser.add_argument(
        "--worktree",
        type=Path,
        default=DEFAULT_WORKTREE,
        help="Optional worktree root prefix to redact as <WORKTREE>.",
    )
    parser.add_argument(
        "--extra-redact",
        action="append",
        default=[],
        metavar="PREFIX=TOKEN",
        help="Repeatable custom path prefix redaction rule (e.g. D:/Games/Vic3=<GAME_DIR>).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        min_mtime = parse_min_mtime(args.min_mtime)
        extra_redactions = parse_extra_redactions(args.extra_redact)
        report = diff_log_dirs(
            vanilla_dir=args.vanilla_logs,
            vc_dir=args.vc_logs,
            min_mtime=min_mtime,
            worktree=args.worktree,
            extra_redactions=extra_redactions,
        )
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.format == "json":
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(format_markdown(report))
    return 1 if report["error_logs"]["summary"] is None else 0


if __name__ == "__main__":
    raise SystemExit(main())
