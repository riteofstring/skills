#!/usr/bin/env python3
"""Systematic Check Runner — zero-dependency Python 3.11+ checklist runner.

Executes a user-editable TOML/JSON checklist one item at a time, launching a
fresh subagent CLI (claude, codex, agy, or custom) for each item and refusing
to advance until each item returns a valid, schema-checked completion JSON.
"""

from __future__ import annotations

import argparse
import datetime as dt
import difflib
import fnmatch
import glob
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import tomllib
import uuid
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

VALID_RUNNERS = ("claude", "codex", "agy", "custom", "shell")
VALID_MODES = ("read-only", "edit")
VALID_SESSIONS = ("fresh", "shared")
VALID_STATUSES = ("PASS", "FAIL", "FIXED", "NEEDS_USER")
VALID_SEVERITIES = ("high", "medium", "low")
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
DEFAULT_CLAUDE_READONLY_TOOLS = ("Read", "Grep", "Glob")
EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"
TEMPLATE_FILES = {
    "basic": "basic.toml",
    "audit": "audit.toml",
    "pdf": "pdf-proofread.toml",
    "edit": "batch-edit.toml",
}

# Kept compatible with strict JSON Schema subsets (e.g. OpenAI/Codex --output-schema).
# Exact constraints (done === true, item_id match, non-empty summary/evidence) are
# enforced strictly in validate_result().
RESULT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "item_id",
        "done",
        "status",
        "summary",
        "evidence",
        "findings",
        "actions_taken",
    ],
    "properties": {
        "item_id": {"type": "string"},
        "done": {"type": "boolean"},
        "status": {"type": "string", "enum": list(VALID_STATUSES)},
        "summary": {"type": "string"},
        "evidence": {"type": "string"},
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["location", "issue", "severity", "suggestion"],
                "properties": {
                    "location": {"type": "string"},
                    "issue": {"type": "string"},
                    "severity": {"type": "string", "enum": list(VALID_SEVERITIES)},
                    "suggestion": {"type": "string"},
                },
            },
        },
        "actions_taken": {"type": "array", "items": {"type": "string"}},
    },
}

CUSTOM_CMD_PLACEHOLDERS = {
    "prompt": "",
    "prompt_file": "",
    "schema_file": "",
    "output_file": "",
    "working_dir": "",
    "item_id": "",
    "model": "",
    "effort": "",
    "mode": "",
    "session_id": "",
    "session_resume": "",
}


VERIFY_CMD_PLACEHOLDERS = {
    "target": "",
    "working_dir": "",
    "item_id": "",
}


class ChecklistError(Exception):
    """Raised when a checklist file or CLI configuration is invalid."""


@dataclass
class Defaults:
    runner: str = "claude"
    model: str = ""
    effort: str = ""
    mode: str = "read-only"
    allowed_tools: list[str] = field(default_factory=list)
    retries: int = 1
    retries_explicit: bool = False
    timeout_seconds: int = 300
    stop_on_fail: bool = False
    stop_on_blocked: bool = False
    working_dir: str = ""
    custom_cmd: list[str] = field(default_factory=list)


@dataclass
class CheckItem:
    id: str
    title: str
    check: str
    action: str = "Report findings only. Do not modify files."
    target: str = ""
    evidence_required: str = "Cite exact file paths, page/line numbers, or observed command outputs."
    runner: str = ""
    model: str = ""
    effort: str = ""
    mode: str = ""
    allowed_tools: list[str] | None = None
    verify_cmd: list[str] = field(default_factory=list)
    is_post_item: bool = False
    task_id: str = ""
    task_title: str = ""
    task_context: str = ""
    session_mode: str = "fresh"


@dataclass
class Checklist:
    name: str
    defaults: Defaults
    items: list[CheckItem]
    source_path: Path
    working_dir: Path
    context: str = ""


ROOT_ALLOWED_KEYS = frozenset({"name", "context", "defaults", "items", "tasks", "generators", "post_items"})
TASK_ALLOWED_KEYS = frozenset({
    "id", "title", "session", "context",
    "runner", "model", "effort", "mode", "allowed_tools",
    "items", "generators",
})
DEFAULTS_ALLOWED_KEYS = frozenset({
    "runner", "model", "effort", "mode", "allowed_tools",
    "retries", "timeout_seconds", "stop_on_fail", "stop_on_blocked", "working_dir", "custom_cmd",
})
ITEM_ALLOWED_KEYS = frozenset({
    "id", "title", "check", "action", "target", "evidence_required",
    "runner", "model", "effort", "mode", "allowed_tools", "verify_cmd",
})
GEN_COMMON_KEYS = frozenset({
    "type", "check", "action", "evidence_required", "id_prefix", "title_template",
    "runner", "model", "effort", "mode", "allowed_tools", "verify_cmd",
})
GEN_TYPE_KEYS = {
    "glob": GEN_COMMON_KEYS | {"pattern", "exclude"},
    "pdf_pages": GEN_COMMON_KEYS | {"pdf", "page_count", "start_page", "end_page", "pages_per_chunk"},
    "lines": GEN_COMMON_KEYS | {"file"},
}


def _check_allowed_keys(table: dict[str, Any], allowed: frozenset[str], where: str) -> None:
    unknown = sorted(set(table) - allowed)
    if unknown:
        allowed_sorted = sorted(allowed)
        hints = []
        for key in unknown:
            matches = difflib.get_close_matches(key, allowed_sorted, n=1, cutoff=0.5)
            if matches:
                hints.append(f"{key!r} (did you mean {matches[0]!r}?)")
            else:
                hints.append(repr(key))
        raise ChecklistError(
            f"{where}: unrecognized key(s): {', '.join(hints)}. "
            f"Allowed keys: {', '.join(allowed_sorted)}"
        )


def _matches_exclude(rel_posix: str, patterns: list[str]) -> bool:
    p = PurePosixPath(rel_posix)
    for raw_pat in patterns:
        candidates = [raw_pat]
        pat = raw_pat
        while pat.startswith("**/"):
            pat = pat[3:]
            candidates.append(pat)
        for cand in candidates:
            if fnmatch.fnmatch(rel_posix, cand) or p.match(cand):
                return True
            if cand.endswith("/**"):
                prefix = cand[:-3].rstrip("/")
                if rel_posix == prefix or rel_posix.startswith(prefix + "/"):
                    return True
    return False


def _safe_format(template: str, variables: dict[str, Any], where: str) -> str:
    try:
        return template.format(**variables)
    except (KeyError, IndexError, ValueError) as exc:
        raise ChecklistError(f"{where}: invalid placeholder ({exc}) in {template!r}") from exc


def _validate_safe_id(value: str, where: str) -> str:
    if not value or ".." in value or not SAFE_ID_RE.match(value):
        raise ChecklistError(
            f"{where}: invalid identifier {value!r} "
            "(must match ^[A-Za-z0-9][A-Za-z0-9._-]*$ and must not contain '..')"
        )
    return value


def _parse_int(value: Any, where: str, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ChecklistError(f"{where}: expected an integer >= {minimum}, got {value!r}")
    if value < minimum:
        raise ChecklistError(f"{where}: expected an integer >= {minimum}, got {value}")
    return value


def _parse_str_list(value: Any, where: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(x, str) and x.strip() for x in value):
        raise ChecklistError(f"{where}: expected a list of non-empty strings")
    return [x.strip() for x in value]


def _validate_runner_and_mode(runner: str, mode: str, where: str) -> None:
    if runner and runner not in VALID_RUNNERS:
        raise ChecklistError(f"{where}.runner must be one of {VALID_RUNNERS}, got {runner!r}")
    if mode and mode not in VALID_MODES:
        raise ChecklistError(f"{where}.mode must be one of {VALID_MODES}, got {mode!r}")


def _validate_custom_cmd(custom_cmd: list[str]) -> None:
    if not custom_cmd:
        raise ChecklistError("defaults.custom_cmd is required when using runner='custom'")
    for idx, part in enumerate(custom_cmd):
        _safe_format(part, CUSTOM_CMD_PLACEHOLDERS, f"defaults.custom_cmd[{idx}]")


def detect_pdf_page_count(pdf_path: Path) -> int:
    """Detect page count via pdfinfo or macOS mdls; fail loudly rather than guessing."""
    if not pdf_path.is_file():
        raise ChecklistError(f"PDF file not found: {pdf_path}")

    if shutil.which("pdfinfo"):
        proc = subprocess.run(
            ["pdfinfo", str(pdf_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0:
            match = re.search(r"^Pages:\s*(\d+)\s*$", proc.stdout, re.MULTILINE)
            if match and int(match.group(1)) > 0:
                return int(match.group(1))

    if shutil.which("mdls"):
        proc = subprocess.run(
            ["mdls", "-name", "kMDItemNumberOfPages", "-raw", str(pdf_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip().isdigit():
            pages = int(proc.stdout.strip())
            if pages > 0:
                return pages

    raise ChecklistError(
        f"Could not reliably determine page count for {pdf_path}. "
        "Install poppler (`pdfinfo`) or set `page_count = N` explicitly in the generator."
    )


def _expand_generator(gen: dict[str, Any], index: int, base_dir: Path) -> list[CheckItem]:
    where = f"generators[{index}]"
    if not isinstance(gen, dict):
        raise ChecklistError(f"{where}: expected a table/object")
    gtype = gen.get("type")
    if gtype not in ("glob", "pdf_pages", "lines"):
        raise ChecklistError(f"{where}: unsupported generator type {gtype!r} (use glob, pdf_pages, or lines)")
    _check_allowed_keys(gen, GEN_TYPE_KEYS[gtype], where)

    check_tpl = gen.get("check", "")
    if not isinstance(check_tpl, str) or not check_tpl.strip():
        raise ChecklistError(f"{where}: missing non-empty 'check' instruction")

    action_tpl = str(gen.get("action", "Report findings only. Do not modify files."))
    evidence_tpl = str(
        gen.get(
            "evidence_required",
            "Cite exact file paths, page/line numbers, or observed outputs.",
        )
    )
    id_prefix = _validate_safe_id(str(gen.get("id_prefix", f"gen{index + 1}")).strip(), f"{where}.id_prefix")
    runner = str(gen.get("runner", "")).strip()
    model = str(gen.get("model", "")).strip()
    effort = str(gen.get("effort", "")).strip()
    mode = str(gen.get("mode", "")).strip()
    _validate_runner_and_mode(runner, mode, where)
    allowed_tools = (
        _parse_str_list(gen["allowed_tools"], f"{where}.allowed_tools")
        if "allowed_tools" in gen
        else None
    )
    verify_cmd_tpl = (
        _parse_str_list(gen["verify_cmd"], f"{where}.verify_cmd")
        if "verify_cmd" in gen
        else []
    )

    items: list[CheckItem] = []

    if gtype == "glob":
        pattern = gen.get("pattern", "")
        if not isinstance(pattern, str) or not pattern.strip():
            raise ChecklistError(f"{where}: glob generator requires non-empty 'pattern'")
        exclude_patterns = (
            _parse_str_list(gen["exclude"], f"{where}.exclude")
            if "exclude" in gen
            else []
        )
        if os.path.isabs(pattern):
            matches = sorted(glob.glob(pattern, recursive=True))
        else:
            matches = sorted(
                str((base_dir / m).resolve())
                for m in glob.glob(pattern, root_dir=str(base_dir), recursive=True)
            )
        filtered: list[tuple[Path, str]] = []
        for m in matches:
            if not os.path.isfile(m):
                continue
            p = Path(m).resolve()
            rel_posix = p.relative_to(base_dir).as_posix() if p.is_relative_to(base_dir) else p.as_posix()
            if exclude_patterns and _matches_exclude(rel_posix, exclude_patterns):
                continue
            filtered.append((p, rel_posix))
        if not filtered:
            raise ChecklistError(f"{where}: glob pattern {pattern!r} matched 0 files (working_dir={base_dir})")
        title_tpl = str(gen.get("title_template", "Check {name}"))
        used_ids: set[str] = set()
        for idx, (p, rel_posix) in enumerate(filtered, start=1):
            path_slug = re.sub(r"[^A-Za-z0-9_-]+", "-", rel_posix).strip("-") or "file"
            base_id = f"{id_prefix}-{path_slug}"
            cand_id = base_id
            suffix = 2
            while cand_id in used_ids:
                cand_id = f"{base_id}-{suffix}"
                suffix += 1
            used_ids.add(cand_id)
            vars_map = {
                "path": rel_posix,
                "abs_path": str(p),
                "name": p.name,
                "stem": p.stem,
                "index": idx,
                "target": str(p),
                "working_dir": str(base_dir),
                "item_id": cand_id,
            }
            items.append(
                CheckItem(
                    id=_validate_safe_id(cand_id, f"{where}[{idx}].id"),
                    title=_safe_format(title_tpl, vars_map, where),
                    target=str(p),
                    check=_safe_format(check_tpl, vars_map, where),
                    action=_safe_format(action_tpl, vars_map, where),
                    evidence_required=_safe_format(evidence_tpl, vars_map, where),
                    runner=runner,
                    model=model,
                    effort=effort,
                    mode=mode,
                    allowed_tools=allowed_tools,
                    verify_cmd=[_safe_format(part, vars_map, f"{where}.verify_cmd") for part in verify_cmd_tpl],
                )
            )
        return items

    if gtype == "pdf_pages":
        pdf_rel = gen.get("pdf", "")
        if not isinstance(pdf_rel, str) or not pdf_rel.strip():
            raise ChecklistError(f"{where}: pdf_pages generator requires non-empty 'pdf'")
        pdf_path = (Path(pdf_rel) if os.path.isabs(pdf_rel) else (base_dir / pdf_rel)).resolve()
        if not pdf_path.is_file():
            raise ChecklistError(f"{where}: PDF file not found: {pdf_path}")
        page_count = gen.get("page_count")
        if page_count is None:
            page_count = detect_pdf_page_count(pdf_path)
        else:
            page_count = _parse_int(page_count, f"{where}.page_count", 1)

        start_page = _parse_int(gen.get("start_page", 1), f"{where}.start_page", 1)
        end_page = _parse_int(gen.get("end_page", page_count), f"{where}.end_page", 1)
        chunk = _parse_int(gen.get("pages_per_chunk", 1), f"{where}.pages_per_chunk", 1)
        if end_page < start_page or end_page > page_count:
            raise ChecklistError(
                f"{where}: invalid page range {start_page}..{end_page} (page_count={page_count}, pages_per_chunk={chunk})"
            )

        title_tpl = str(gen.get("title_template", "{pdf_name} — {page_label}"))
        idx = 0
        for p_start in range(start_page, end_page + 1, chunk):
            idx += 1
            p_end = min(p_start + chunk - 1, end_page)
            page_label = f"page {p_start}" if p_start == p_end else f"pages {p_start}-{p_end}"
            item_id = f"{id_prefix}-p{p_start:03d}" if p_start == p_end else f"{id_prefix}-p{p_start:03d}-{p_end:03d}"
            target_str = f"{pdf_path} ({page_label})"
            vars_map = {
                "pdf": str(pdf_path),
                "pdf_name": pdf_path.name,
                "page_start": p_start,
                "page_end": p_end,
                "page_label": page_label,
                "index": idx,
                "target": target_str,
                "working_dir": str(base_dir),
                "item_id": item_id,
            }
            items.append(
                CheckItem(
                    id=_validate_safe_id(item_id, f"{where}[{idx}].id"),
                    title=_safe_format(title_tpl, vars_map, where),
                    target=target_str,
                    check=_safe_format(check_tpl, vars_map, where),
                    action=_safe_format(action_tpl, vars_map, where),
                    evidence_required=_safe_format(evidence_tpl, vars_map, where),
                    runner=runner,
                    model=model,
                    effort=effort,
                    mode=mode,
                    allowed_tools=allowed_tools,
                    verify_cmd=[_safe_format(part, vars_map, f"{where}.verify_cmd") for part in verify_cmd_tpl],
                )
            )
        return items

    # type == "lines"
    file_rel = gen.get("file", "")
    if not isinstance(file_rel, str) or not file_rel.strip():
        raise ChecklistError(f"{where}: lines generator requires non-empty 'file'")
    file_path = (Path(file_rel) if os.path.isabs(file_rel) else (base_dir / file_rel)).resolve()
    if not file_path.is_file():
        raise ChecklistError(f"{where}: lines file not found: {file_path}")
    lines = [
        ln.strip()
        for ln in file_path.read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    ]
    if not lines:
        raise ChecklistError(f"{where}: lines file {file_path} has no non-empty lines")
    title_tpl = str(gen.get("title_template", "Check {line}"))
    used_ids: set[str] = set()
    for idx, line in enumerate(lines, start=1):
        line_hash = hashlib.sha256(line.encode("utf-8")).hexdigest()[:8]
        line_slug = re.sub(r"[^A-Za-z0-9_-]+", "-", line).strip("-")[:24].strip("-")
        base_id = f"{id_prefix}-{line_slug}-{line_hash}" if line_slug else f"{id_prefix}-{line_hash}"
        cand_id = base_id
        suffix = 2
        while cand_id in used_ids:
            cand_id = f"{base_id}-{suffix}"
            suffix += 1
        used_ids.add(cand_id)
        vars_map = {
            "line": line,
            "index": idx,
            "target": line,
            "working_dir": str(base_dir),
            "item_id": cand_id,
        }
        items.append(
            CheckItem(
                id=_validate_safe_id(cand_id, f"{where}[{idx}].id"),
                title=_safe_format(title_tpl, vars_map, where),
                target=line,
                check=_safe_format(check_tpl, vars_map, where),
                action=_safe_format(action_tpl, vars_map, where),
                evidence_required=_safe_format(evidence_tpl, vars_map, where),
                runner=runner,
                model=model,
                effort=effort,
                mode=mode,
                allowed_tools=allowed_tools,
                verify_cmd=[_safe_format(part, vars_map, f"{where}.verify_cmd") for part in verify_cmd_tpl],
            )
        )
    return items


def load_checklist(path: Path, *, working_dir_override: str | None = None) -> Checklist:
    resolved_path = path.resolve()
    if not resolved_path.is_file():
        raise ChecklistError(f"Checklist file not found: {path}")

    raw_text = resolved_path.read_text(encoding="utf-8")
    if resolved_path.suffix.lower() == ".json":
        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise ChecklistError(f"Invalid JSON in {path}: {exc}") from exc
    else:
        try:
            data = tomllib.loads(raw_text)
        except tomllib.TOMLDecodeError as exc:
            raise ChecklistError(f"Invalid TOML in {path}: {exc}") from exc

    if not isinstance(data, dict):
        raise ChecklistError(f"{path}: root document must be an object/table")
    _check_allowed_keys(data, ROOT_ALLOWED_KEYS, str(path))

    name = str(data.get("name") or resolved_path.stem)
    raw_context = data.get("context", "")
    if not isinstance(raw_context, str):
        raise ChecklistError("context: expected a string")
    context = raw_context.strip()

    d = data.get("defaults") or {}
    if not isinstance(d, dict):
        raise ChecklistError("defaults: expected a table/object")
    _check_allowed_keys(d, DEFAULTS_ALLOWED_KEYS, "defaults")

    runner = str(d.get("runner", "claude")).strip()
    mode = str(d.get("mode", "read-only")).strip()
    _validate_runner_and_mode(runner, mode, "defaults")
    if not runner:
        raise ChecklistError(f"defaults.runner must be one of {VALID_RUNNERS}")
    if not mode:
        raise ChecklistError(f"defaults.mode must be one of {VALID_MODES}")

    retries_explicit = "retries" in d
    retries = _parse_int(d.get("retries", 0 if mode == "edit" else 1), "defaults.retries", 0)
    timeout_seconds = _parse_int(d.get("timeout_seconds", 300), "defaults.timeout_seconds", 1)
    stop_on_fail = d.get("stop_on_fail", False)
    if not isinstance(stop_on_fail, bool):
        raise ChecklistError("defaults.stop_on_fail must be a boolean")
    stop_on_blocked = d.get("stop_on_blocked", False)
    if not isinstance(stop_on_blocked, bool):
        raise ChecklistError("defaults.stop_on_blocked must be a boolean")

    custom_cmd = _parse_str_list(d["custom_cmd"], "defaults.custom_cmd") if "custom_cmd" in d else []
    allowed_tools = _parse_str_list(d["allowed_tools"], "defaults.allowed_tools") if "allowed_tools" in d else []

    defaults = Defaults(
        runner=runner,
        model=str(d.get("model", "")).strip(),
        effort=str(d.get("effort", "")).strip(),
        mode=mode,
        allowed_tools=allowed_tools,
        retries=retries,
        retries_explicit=retries_explicit,
        timeout_seconds=timeout_seconds,
        stop_on_fail=stop_on_fail,
        stop_on_blocked=stop_on_blocked,
        working_dir=str(d.get("working_dir", "")).strip(),
        custom_cmd=custom_cmd,
    )

    if working_dir_override:
        effective_working_dir = Path(working_dir_override).resolve()
    elif defaults.working_dir:
        wd = Path(defaults.working_dir)
        effective_working_dir = wd.resolve() if wd.is_absolute() else (resolved_path.parent / wd).resolve()
    else:
        effective_working_dir = resolved_path.parent

    if not effective_working_dir.is_dir():
        raise ChecklistError(f"working_dir does not exist or is not a directory: {effective_working_dir}")

    def parse_explicit_items(raw_list: Any, section: str, *, is_post: bool) -> list[CheckItem]:
        if raw_list is None:
            return []
        if not isinstance(raw_list, list):
            raise ChecklistError(f"{section}: expected a list of item tables")
        parsed: list[CheckItem] = []
        for idx, entry in enumerate(raw_list):
            where = f"{section}[{idx}]"
            if not isinstance(entry, dict):
                raise ChecklistError(f"{where}: expected a table/object")
            _check_allowed_keys(entry, ITEM_ALLOWED_KEYS, where)
            item_id = _validate_safe_id(str(entry.get("id", "")).strip(), f"{where}.id")
            title = str(entry.get("title", "")).strip()
            item_runner = str(entry.get("runner", "")).strip()
            item_mode = str(entry.get("mode", "")).strip()
            _validate_runner_and_mode(item_runner, item_mode, where)
            check = str(entry.get("check", "")).strip()
            eff_item_runner = item_runner or defaults.runner
            if not title or (not check and eff_item_runner != "shell"):
                raise ChecklistError(f"{where}: 'title' and 'check' are required and must be non-empty")
            item_allowed = (
                _parse_str_list(entry["allowed_tools"], f"{where}.allowed_tools")
                if "allowed_tools" in entry
                else None
            )
            target_str = str(entry.get("target", ""))
            raw_verify = _parse_str_list(entry["verify_cmd"], f"{where}.verify_cmd") if "verify_cmd" in entry else []
            v_vars = {"target": target_str, "working_dir": str(effective_working_dir), "item_id": item_id}
            verify_cmd = [_safe_format(part, v_vars, f"{where}.verify_cmd") for part in raw_verify]
            parsed.append(
                CheckItem(
                    id=item_id,
                    title=title,
                    check=check,
                    action=str(entry.get("action", "Report findings only. Do not modify files.")),
                    target=target_str,
                    evidence_required=str(
                        entry.get(
                            "evidence_required",
                            "Cite exact file paths, page/line numbers, or observed command outputs.",
                        )
                    ),
                    runner=item_runner,
                    model=str(entry.get("model", "")).strip(),
                    effort=str(entry.get("effort", "")).strip(),
                    mode=item_mode,
                    allowed_tools=item_allowed,
                    verify_cmd=verify_cmd,
                    is_post_item=is_post,
                )
            )
        return parsed

    items: list[CheckItem] = parse_explicit_items(data.get("items"), "items", is_post=False)

    raw_tasks = data.get("tasks") or []
    if not isinstance(raw_tasks, list):
        raise ChecklistError("tasks: expected a list of task tables")
    seen_tasks: set[str] = set()
    for t_idx, task_tbl in enumerate(raw_tasks):
        t_where = f"tasks[{t_idx}]"
        if not isinstance(task_tbl, dict):
            raise ChecklistError(f"{t_where}: expected a table/object")
        _check_allowed_keys(task_tbl, TASK_ALLOWED_KEYS, t_where)
        t_id = _validate_safe_id(str(task_tbl.get("id", "")).strip(), f"{t_where}.id")
        if t_id in seen_tasks:
            raise ChecklistError(f"{path}: duplicate task id {t_id!r}")
        seen_tasks.add(t_id)
        t_title = str(task_tbl.get("title", "")).strip() or t_id
        t_session = str(task_tbl.get("session", "shared")).strip()
        if t_session not in VALID_SESSIONS:
            raise ChecklistError(f"{t_where}.session must be one of {VALID_SESSIONS}, got {t_session!r}")
        raw_t_ctx = task_tbl.get("context", "")
        if not isinstance(raw_t_ctx, str):
            raise ChecklistError(f"{t_where}.context: expected a string")
        t_context = raw_t_ctx.strip()
        t_runner = str(task_tbl.get("runner", "")).strip()
        t_model = str(task_tbl.get("model", "")).strip()
        t_effort = str(task_tbl.get("effort", "")).strip()
        t_mode = str(task_tbl.get("mode", "")).strip()
        _validate_runner_and_mode(t_runner, t_mode, t_where)
        t_allowed = (
            _parse_str_list(task_tbl["allowed_tools"], f"{t_where}.allowed_tools")
            if "allowed_tools" in task_tbl
            else None
        )
        t_items: list[CheckItem] = parse_explicit_items(task_tbl.get("items"), f"{t_where}.items", is_post=False)
        t_gens = task_tbl.get("generators") or []
        if not isinstance(t_gens, list):
            raise ChecklistError(f"{t_where}.generators: expected a list of generator tables")
        for g_idx, gen in enumerate(t_gens):
            t_items.extend(_expand_generator(gen, g_idx, effective_working_dir))
        if not t_items:
            raise ChecklistError(f"{t_where}: task {t_id!r} defines 0 items")
        for it in t_items:
            it.task_id = t_id
            it.task_title = t_title
            it.task_context = t_context
            it.session_mode = t_session
            if not it.runner and t_runner:
                it.runner = t_runner
            if not it.model and t_model:
                it.model = t_model
            if not it.effort and t_effort:
                it.effort = t_effort
            if not it.mode and t_mode:
                it.mode = t_mode
            if it.allowed_tools is None and t_allowed is not None:
                it.allowed_tools = t_allowed
        items.extend(t_items)

    raw_generators = data.get("generators") or []
    if not isinstance(raw_generators, list):
        raise ChecklistError("generators: expected a list of generator tables")
    for idx, gen in enumerate(raw_generators):
        items.extend(_expand_generator(gen, idx, effective_working_dir))

    items.extend(parse_explicit_items(data.get("post_items"), "post_items", is_post=True))

    if not items:
        raise ChecklistError(f"{path}: checklist defines 0 items (add [[items]], [[tasks]], [[generators]], or [[post_items]])")

    seen: set[str] = set()
    uses_custom = defaults.runner == "custom"
    for item in items:
        if item.id in seen:
            raise ChecklistError(f"{path}: duplicate item id {item.id!r}")
        seen.add(item.id)
        eff_runner = item.runner or defaults.runner
        if eff_runner == "custom":
            uses_custom = True
        if eff_runner == "shell" and not item.verify_cmd:
            raise ChecklistError(f"{path}: item {item.id!r} uses runner='shell' and requires a non-empty verify_cmd")

    if uses_custom or defaults.custom_cmd:
        _validate_custom_cmd(defaults.custom_cmd)

    return Checklist(
        name=name,
        defaults=defaults,
        items=items,
        source_path=resolved_path,
        working_dir=effective_working_dir,
        context=context,
    )


def build_item_prompt(
    checklist: Checklist,
    item: CheckItem,
    index: int,
    total: int,
    mode: str,
    *,
    run_dir: Path | None = None,
) -> str:
    mode_rule = (
        "READ-ONLY MODE: Do NOT edit, create, or delete any project files, and do NOT modify external accounts."
        if mode == "read-only"
        else "EDIT MODE: Perform only the exact requested action for this item, verify your change, and leave unrelated files untouched."
    )
    target_line = f"Target: {item.target}\n" if item.target else ""
    task_line = f"Task: {item.task_title} ({item.task_id}, session={item.session_mode})\n" if item.task_id else ""
    context_block = f"## Shared checklist context\n{checklist.context}\n\n" if checklist.context else ""
    task_context_block = f"## Task context\n{item.task_context}\n\n" if item.task_context else ""
    post_block = ""
    if item.is_post_item and run_dir is not None:
        post_block = (
            f"## Prior run artifacts\n"
            f"This is a post-batch item running after earlier checklist items.\n"
            f"- Report so far: `{run_dir / 'report.md'}`\n"
            f"- State JSON so far: `{run_dir / 'state.json'}`\n\n"
        )
    return (
        f"You are executing item {index} of {total} in the systematic checklist \"{checklist.name}\".\n"
        f"Focus ONLY on this single item. Do not skip it, do not batch other items, and do not guess.\n\n"
        f"{task_line}"
        f"Item ID: {item.id}\n"
        f"Title: {item.title}\n"
        f"{target_line}"
        f"Mode: {mode_rule}\n\n"
        f"{context_block}"
        f"{task_context_block}"
        f"{post_block}"
        f"## What to check\n{item.check}\n\n"
        f"## What to do\n{item.action}\n\n"
        f"## Required evidence\n{item.evidence_required}\n\n"
        f"## Completion contract\n"
        f"Status meanings:\n"
        f"- PASS: checked cleanly and no unfixed issues remain.\n"
        f"- FAIL: one or more unfixed issues/defects were found (record each in findings).\n"
        f"- FIXED: issue(s) were found and fixed in edit mode, and no unfixed issues remain.\n"
        f"- NEEDS_USER: blocked or requires a human decision before proceeding.\n\n"
        f"When finished, output ONLY a single valid JSON object (no markdown prose before or after) matching this exact structure:\n"
        f"{{\n"
        f'  "item_id": "{item.id}",\n'
        f'  "done": true,\n'
        f'  "status": "PASS | FAIL | FIXED | NEEDS_USER",\n'
        f'  "summary": "Concise 1-3 sentence result for this item",\n'
        f'  "evidence": "Concrete proof: exact quotes, file/page/line references, or command outputs you actually observed",\n'
        f'  "findings": [{{"location": "...", "issue": "...", "severity": "high|medium|low", "suggestion": "..."}}],\n'
        f'  "actions_taken": ["..."]\n'
        f"}}\n"
    )


def item_definition_hash(
    item: CheckItem,
    *,
    defaults: Defaults,
    working_dir: Path,
    effective_runner: str,
    context: str = "",
) -> str:
    """Hash of the checklist-defined item + TOML defaults (independent of CLI overrides)."""
    payload = {
        "id": item.id,
        "title": item.title,
        "target": item.target,
        "check": item.check,
        "action": item.action,
        "evidence_required": item.evidence_required,
        "context": context,
        "task_id": item.task_id,
        "task_context": item.task_context,
        "session_mode": item.session_mode,
        "verify_cmd": item.verify_cmd,
        "is_post_item": item.is_post_item,
        "runner": item.runner or defaults.runner,
        "model": item.model or defaults.model,
        "effort": item.effort or defaults.effort,
        "mode": item.mode or defaults.mode,
        "allowed_tools": item.allowed_tools if item.allowed_tools is not None else defaults.allowed_tools,
        "working_dir": str(working_dir),
        "custom_cmd": defaults.custom_cmd if effective_runner == "custom" else [],
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()[:16]


def item_fingerprint(
    item: CheckItem,
    *,
    defaults: Defaults,
    runner: str,
    model: str,
    effort: str,
    mode: str,
    allowed_tools: list[str],
    working_dir: Path,
    context: str = "",
) -> str:
    """Stable hash of an item's effective definition + runtime settings."""
    payload = {
        "def": item_definition_hash(
            item,
            defaults=defaults,
            working_dir=working_dir,
            effective_runner=runner,
            context=context,
        ),
        "runner": runner,
        "model": model,
        "effort": effort,
        "mode": mode,
        "allowed_tools": allowed_tools,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()[:16]


def build_runner_command(
    runner: str,
    *,
    prompt: str,
    prompt_file: Path,
    schema_file: Path,
    output_file: Path,
    working_dir: Path,
    model: str,
    effort: str,
    mode: str,
    allowed_tools: list[str],
    item_id: str,
    custom_cmd: list[str],
    session_id: str = "",
    session_resume: bool = False,
) -> tuple[list[str], str | None]:
    """Return (argv, stdin_text) for the chosen subagent CLI."""
    if mode not in VALID_MODES:
        raise ChecklistError(f"Unsupported mode: {mode!r}")

    if runner == "claude":
        # Pass prompt via stdin so variadic --allowedTools can never consume it.
        cmd = [
            "claude",
            "-p",
            "--output-format",
            "json",
            "--json-schema",
            json.dumps(RESULT_SCHEMA, separators=(",", ":")),
        ]
        if session_id:
            if session_resume:
                cmd.extend(["--resume", session_id])
            else:
                cmd.extend(["--session-id", session_id])
        else:
            cmd.append("--no-session-persistence")
        if mode == "read-only":
            tools = allowed_tools if allowed_tools else list(DEFAULT_CLAUDE_READONLY_TOOLS)
            cmd.extend([
                "--permission-mode",
                "dontAsk",
                "--allowedTools",
                ",".join(tools),
                "--disallowedTools",
                "Edit,Write,NotebookEdit",
            ])
        else:
            cmd.extend(["--permission-mode", "acceptEdits"])
            if allowed_tools:
                cmd.extend(["--allowedTools", ",".join(allowed_tools)])
        if model:
            cmd.extend(["--model", model])
        if effort:
            cmd.extend(["--effort", effort])
        return cmd, prompt

    if runner == "codex":
        if session_id:
            raise ChecklistError("session='shared' is currently supported for runner='claude' and 'custom'")
        cmd = [
            "codex",
            "exec",
            "--skip-git-repo-check",
            "--output-schema",
            str(schema_file),
            "-o",
            str(output_file),
            "-C",
            str(working_dir),
            "-s",
            "read-only" if mode == "read-only" else "workspace-write",
        ]
        if model:
            cmd.extend(["-m", model])
        if effort:
            cmd.extend(["-c", f'model_reasoning_effort="{effort}"'])
        cmd.append("-")
        return cmd, prompt

    if runner == "agy":
        if session_id:
            raise ChecklistError("session='shared' is currently supported for runner='claude' and 'custom'")
        cmd = [
            "agy",
            "-p",
            "--output-format",
            "json",
            "--json-schema",
            str(schema_file),
            "--disable-slash-commands",
            "--mode",
            "plan" if mode == "read-only" else "accept-edits",
        ]
        if model:
            cmd.extend(["--model", model])
        if effort:
            cmd.extend(["--effort", effort])
        cmd.extend(["--", prompt])
        return cmd, None

    if runner == "custom":
        _validate_custom_cmd(custom_cmd)
        vars_map = {
            "prompt": prompt,
            "prompt_file": str(prompt_file),
            "schema_file": str(schema_file),
            "output_file": str(output_file),
            "working_dir": str(working_dir),
            "item_id": item_id,
            "model": model,
            "effort": effort,
            "mode": mode,
            "session_id": session_id,
            "session_resume": "true" if session_resume else "false",
        }
        return [_safe_format(part, vars_map, "custom_cmd") for part in custom_cmd], None

    raise ChecklistError(f"Unsupported runner: {runner!r}")


def _extract_json_object(raw: str) -> dict[str, Any]:
    """Extract the result JSON object from raw CLI output or a CLI JSON envelope."""
    text = raw.strip()
    if not text:
        raise ValueError("empty output")

    def unwrap(obj: Any) -> dict[str, Any] | None:
        if not isinstance(obj, dict):
            return None
        if "item_id" in obj and "done" in obj:
            return obj
        for key in ("structured_output", "result", "response", "output"):
            val = obj.get(key)
            if isinstance(val, dict) and "item_id" in val:
                return val
            if isinstance(val, str) and val.strip():
                try:
                    inner = _extract_json_object(val)
                    if "item_id" in inner:
                        return inner
                except ValueError:
                    pass
        return None

    try:
        parsed = json.loads(text)
        unwrapped = unwrap(parsed)
        if unwrapped is not None:
            return unwrapped
    except json.JSONDecodeError:
        pass

    fenced_candidates: list[dict[str, Any]] = []
    for match in re.finditer(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL):
        try:
            parsed = json.loads(match.group(1))
            unwrapped = unwrap(parsed)
            if unwrapped is not None:
                fenced_candidates.append(unwrapped)
        except json.JSONDecodeError:
            continue
    if fenced_candidates:
        return fenced_candidates[-1]

    decoder = json.JSONDecoder()
    candidates: list[dict[str, Any]] = []
    for pos, ch in enumerate(text):
        if ch != "{":
            continue
        try:
            obj, _ = decoder.raw_decode(text, pos)
            unwrapped = unwrap(obj)
            if unwrapped is not None:
                candidates.append(unwrapped)
        except json.JSONDecodeError:
            continue
    if candidates:
        return candidates[-1]

    raise ValueError("no valid completion JSON object found in output")


def validate_result(payload: dict[str, Any], expected_item_id: str) -> dict[str, Any]:
    """Strictly validate the completion contract before allowing the loop to advance."""
    if not isinstance(payload, dict):
        raise ValueError("result must be a JSON object")
    if payload.get("item_id") != expected_item_id:
        raise ValueError(f"item_id mismatch: expected {expected_item_id!r}, got {payload.get('item_id')!r}")
    if payload.get("done") is not True:
        raise ValueError(f"done must be boolean true, got {payload.get('done')!r}")
    status = payload.get("status")
    if not isinstance(status, str) or status not in VALID_STATUSES:
        raise ValueError(f"status must be one of {VALID_STATUSES}, got {status!r}")
    summary = payload.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        raise ValueError("summary must be a non-empty string")
    evidence = payload.get("evidence")
    if not isinstance(evidence, str) or not evidence.strip():
        raise ValueError("evidence must be a non-empty string")

    findings = payload.get("findings")
    if not isinstance(findings, list):
        raise ValueError("findings must be a list")
    clean_findings: list[dict[str, str]] = []
    for idx, f in enumerate(findings):
        if not isinstance(f, dict):
            raise ValueError(f"findings[{idx}] must be an object")
        sev = f.get("severity")
        if not isinstance(sev, str) or sev not in VALID_SEVERITIES:
            raise ValueError(f"findings[{idx}].severity must be one of {VALID_SEVERITIES}, got {sev!r}")
        for key in ("location", "issue", "suggestion"):
            if not isinstance(f.get(key), str):
                raise ValueError(f"findings[{idx}].{key} must be a string")
        clean_findings.append(
            {
                "location": f["location"],
                "issue": f["issue"],
                "severity": sev,
                "suggestion": f["suggestion"],
            }
        )

    actions = payload.get("actions_taken")
    if not isinstance(actions, list) or not all(isinstance(a, str) for a in actions):
        raise ValueError("actions_taken must be a list of strings")

    return {
        "item_id": expected_item_id,
        "done": True,
        "status": status,
        "summary": summary.strip(),
        "evidence": evidence.strip(),
        "findings": clean_findings,
        "actions_taken": actions,
    }


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    _atomic_write_text(path, json.dumps(payload, indent=2) + "\n")


def _pgid_alive(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _terminate_process_group(proc: subprocess.Popen[str]) -> None:
    """Terminate the entire process group so child tools cannot survive a timeout or interrupt."""
    if os.name == "posix":
        pgid = proc.pid
        try:
            os.killpg(pgid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        deadline = time.monotonic() + 0.5
        try:
            proc.wait(timeout=0.5)
        except subprocess.TimeoutExpired:
            pass
        while _pgid_alive(pgid) and time.monotonic() < deadline:
            time.sleep(0.05)
        if _pgid_alive(pgid):
            try:
                os.killpg(pgid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        try:
            proc.wait(timeout=2.0)
        except subprocess.TimeoutExpired:
            pass
    else:
        try:
            proc.terminate()
            proc.wait(timeout=2.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=2.0)


def _run_subagent_process(
    cmd: list[str],
    *,
    stdin_text: str | None,
    working_dir: Path,
    timeout_s: int,
) -> tuple[int, str, str]:
    """Run one subagent attempt in an isolated process group with full-tree timeout cleanup."""
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=str(working_dir),
        start_new_session=(os.name == "posix"),
    )
    try:
        stdout, stderr = proc.communicate(input=stdin_text, timeout=timeout_s)
        return proc.returncode, stdout or "", stderr or ""
    except subprocess.TimeoutExpired:
        _terminate_process_group(proc)
        try:
            stdout, stderr = proc.communicate(timeout=2)
        except Exception:
            stdout, stderr = "", ""
        raise subprocess.TimeoutExpired(cmd, timeout_s, output=stdout, stderr=stderr)
    except KeyboardInterrupt:
        _terminate_process_group(proc)
        raise


def _append_log(log_file: Path, entry: str) -> None:
    with log_file.open("a", encoding="utf-8") as fh:
        fh.write(entry)


def _allocate_default_run_dir(checklist_stem: str) -> Path:
    base = (Path.cwd() / ".systematic-runs").resolve()
    base.mkdir(parents=True, exist_ok=True)
    gitignore = base / ".gitignore"
    if not gitignore.exists():
        gitignore.write_text("*\n", encoding="utf-8")
    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d-%H%M%S")
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", checklist_stem).strip("-") or "check"
    for _ in range(10):
        candidate = base / f"{slug}-{ts}-{uuid.uuid4().hex[:6]}"
        try:
            candidate.mkdir(parents=False, exist_ok=False)
            return candidate
        except FileExistsError:
            continue
    raise ChecklistError(f"Could not allocate a unique run directory under {base}")


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _acquire_run_lock(run_dir: Path) -> Path:
    """Acquire an exclusive PID lock in run_dir so two processes cannot clobber state.json."""
    lock_path = run_dir / ".lock"
    for _ in range(2):
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(f"{os.getpid()}\n")
            return lock_path
        except FileExistsError:
            try:
                raw = lock_path.read_text(encoding="utf-8").strip()
                existing_pid = int(raw) if raw.isdigit() else 0
            except OSError:
                existing_pid = 0
            if _pid_alive(existing_pid):
                raise ChecklistError(
                    f"Run directory {run_dir} is locked by active process pid {existing_pid} ({lock_path})"
                )
            try:
                lock_path.unlink()
            except OSError:
                pass
    raise ChecklistError(f"Could not acquire lock {lock_path}")


def _escape_cell(text: str) -> str:
    return text.replace("\n", " ").replace("|", "\\|")


def write_report(run_dir: Path, checklist: Checklist, state: dict[str, Any]) -> Path:
    counts: dict[str, int] = {s: 0 for s in (*VALID_STATUSES, "ERROR", "PENDING")}
    results = state["results"]
    current_ids = {item.id for item in checklist.items}
    for item in checklist.items:
        rec = results.get(item.id)
        status = rec["status"] if rec else "PENDING"
        counts[status] = counts.get(status, 0) + 1

    lines = [
        f"# Systematic Check Report: {checklist.name}",
        "",
        f"- **Checklist:** `{checklist.source_path}`",
        f"- **Working directory:** `{checklist.working_dir}`",
        f"- **Run directory:** `{run_dir}`",
        f"- **Started:** {state['started_at']}",
        f"- **Updated:** {state['updated_at']}",
        f"- **Summary:** {len(checklist.items)} total — "
        f"PASS: {counts['PASS']}, FIXED: {counts['FIXED']}, "
        f"FAIL: {counts['FAIL']}, NEEDS_USER: {counts['NEEDS_USER']}, "
        f"ERROR: {counts['ERROR']}, PENDING: {counts['PENDING']}",
        "",
        "## Items",
        "",
        "| # | ID | Title | Status | Findings | Summary |",
        "| --- | --- | --- | --- | --- | --- |",
    ]

    for idx, item in enumerate(checklist.items, start=1):
        rec = results.get(item.id)
        safe_title = _escape_cell(item.title)
        if not rec:
            lines.append(f"| {idx} | `{item.id}` | {safe_title} | PENDING | — | Not run yet |")
            continue
        fcount = len(rec.get("findings") or [])
        summary = _escape_cell(rec.get("summary", ""))
        lines.append(f"| {idx} | `{item.id}` | {safe_title} | **{rec['status']}** | {fcount} | {summary} |")

    removed_ids = sorted(set(results) - current_ids)
    if removed_ids:
        lines.extend(["", "## Removed items (present in prior state only)", ""])
        for rid in removed_ids:
            rec = results[rid]
            lines.append(f"- `{rid}` (was **{rec.get('status', 'UNKNOWN')}**): {rec.get('summary', '')}")

    severity_rank = {"high": 0, "medium": 1, "low": 2}
    actionable_items = [
        item for item in checklist.items
        if item.id in results
        and (results[item.id].get("status") in ("FAIL", "NEEDS_USER", "ERROR") or bool(results[item.id].get("findings")))
    ]
    if actionable_items:
        lines.extend(["", "## Actionable Findings", ""])
        rollup: list[tuple[int, str, str, dict[str, str]]] = []
        for item in actionable_items:
            rec = results[item.id]
            if rec.get("findings"):
                for f in rec["findings"]:
                    rollup.append((severity_rank.get(f.get("severity", "low"), 3), item.id, rec["status"], f))
            else:
                lines.append(f"- **{rec['status']}** `{item.id}` ({item.title}): {rec.get('summary', '')}")
        for _, item_id, status, f in sorted(rollup, key=lambda x: (x[0], x[1])):
            lines.append(
                f"- [{f['severity'].upper()}] `{item_id}` ({status}) `{f['location']}` — {f['issue']} "
                f"(Suggestion: {f['suggestion']})"
            )

    detail_items = [item for item in checklist.items if item.id in results]
    if detail_items:
        lines.extend(["", "## Details", ""])
        for item in detail_items:
            rec = results[item.id]
            lines.append(f"### `{item.id}` — {item.title} ({rec['status']})")
            lines.append("")
            if item.target:
                lines.append(f"- **Target:** `{item.target}`")
            lines.append(f"- **Runner:** `{rec.get('runner', '')}`" + (f" (`{rec['model']}`)" if rec.get("model") else ""))
            lines.append(f"- **Summary:** {rec.get('summary', '')}")
            lines.append(f"- **Evidence:** {rec.get('evidence', '')}")
            if rec.get("actions_taken"):
                lines.append("- **Actions taken:** " + "; ".join(rec["actions_taken"]))
            if rec.get("findings"):
                lines.append("- **Findings:**")
                for f in rec["findings"]:
                    lines.append(
                        f"  - [{f['severity'].upper()}] `{f['location']}` — {f['issue']} "
                        f"(Suggestion: {f['suggestion']})"
                    )
            if rec.get("error"):
                lines.append(f"- **Error:** `{rec['error']}` (see `{rec.get('log_file', '')}`)")
            lines.append("")

    report_path = run_dir / "report.md"
    _atomic_write_text(report_path, "\n".join(lines).rstrip() + "\n")
    return report_path


def _effective_item_settings(
    overrides: dict[str, Any], checklist: Checklist, item: CheckItem
) -> tuple[str, str, str, str, list[str], str, str]:
    # Never let CLI --runner clobber a deterministic per-item runner="shell",
    # and never let CLI --mode widen an explicit per-item mode="read-only" to "edit".
    if item.runner == "shell":
        runner = "shell"
    else:
        runner = overrides.get("runner") or item.runner or checklist.defaults.runner
    model = overrides["model"] if overrides.get("model") is not None else (item.model or checklist.defaults.model)
    effort = overrides["effort"] if overrides.get("effort") is not None else (item.effort or checklist.defaults.effort)
    if item.mode == "read-only" and overrides.get("mode") == "edit":
        mode = "read-only"
    else:
        mode = overrides.get("mode") or item.mode or checklist.defaults.mode
    allowed_tools = item.allowed_tools if item.allowed_tools is not None else checklist.defaults.allowed_tools
    def_hash = item_definition_hash(
        item,
        defaults=checklist.defaults,
        working_dir=checklist.working_dir,
        effective_runner=runner,
        context=checklist.context,
    )
    fp = item_fingerprint(
        item,
        defaults=checklist.defaults,
        runner=runner,
        model=model,
        effort=effort,
        mode=mode,
        allowed_tools=allowed_tools,
        working_dir=checklist.working_dir,
        context=checklist.context,
    )
    return runner, model, effort, mode, allowed_tools, def_hash, fp


def _pre_items_signature(checklist: Checklist, results: dict[str, Any]) -> str:
    """Stable hash of all non-post items and their current completed results."""
    entries = []
    for item in checklist.items:
        if item.is_post_item:
            continue
        rec = results.get(item.id)
        if rec:
            entries.append([item.id, rec.get("status"), rec.get("item_hash"), rec.get("completed_at")])
        else:
            entries.append([item.id, "PENDING", None, None])
    encoded = json.dumps(entries, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()[:16]


def _run_shell_item(
    item: CheckItem,
    *,
    working_dir: Path,
    timeout_s: int,
    log_file: Path,
    def_hash: str,
    fp: str,
    mode: str,
) -> dict[str, Any]:
    """Execute a deterministic shell-only item via verify_cmd with zero LLM calls."""
    stamp = dt.datetime.now(dt.timezone.utc).isoformat()
    cmd_str = " ".join(item.verify_cmd)
    try:
        rc, out, err = _run_subagent_process(
            item.verify_cmd,
            stdin_text=None,
            working_dir=working_dir,
            timeout_s=timeout_s,
        )
        _append_log(
            log_file,
            f"=== Shell item ({stamp}) ===\nCommand: {item.verify_cmd}\nExit code: {rc}\n"
            f"--- STDOUT ---\n{out}\n--- STDERR ---\n{err}\n\n",
        )
        combined = (err or out).strip()
        tail = next((ln.strip() for ln in reversed(combined.splitlines()) if ln.strip()), f"exit code {rc}")
        if rc == 0:
            return {
                "item_id": item.id,
                "def_hash": def_hash,
                "item_hash": fp,
                "done": True,
                "status": "PASS",
                "summary": f"Shell command passed (exit 0): {cmd_str}",
                "evidence": f"Command `{cmd_str}` exited 0. Output: {tail[:240]}",
                "findings": [],
                "actions_taken": [f"Ran shell verify_cmd: {cmd_str}"],
                "runner": "shell",
                "model": "",
                "mode": mode,
                "attempts": 1,
                "completed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
                "log_file": str(log_file),
            }
        return {
            "item_id": item.id,
            "def_hash": def_hash,
            "item_hash": fp,
            "done": True,
            "status": "FAIL",
            "summary": f"Shell command failed (exit {rc}): {tail[:160]}",
            "evidence": f"Command `{cmd_str}` exited {rc}. Output: {tail[:240]}",
            "findings": [
                {
                    "location": item.target or item.id,
                    "issue": f"Shell command `{cmd_str}` failed with exit {rc}: {tail[:200]}",
                    "severity": "high",
                    "suggestion": f"Inspect {log_file} and resolve the failing command.",
                }
            ],
            "actions_taken": [f"Ran shell verify_cmd: {cmd_str}"],
            "runner": "shell",
            "model": "",
            "mode": mode,
            "attempts": 1,
            "completed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "log_file": str(log_file),
        }
    except (OSError, subprocess.TimeoutExpired) as exc:
        err_msg = f"shell command failed to complete: {exc}"
        _append_log(log_file, f"=== Shell item ({stamp}) ===\nERROR: {err_msg}\n\n")
        return {
            "item_id": item.id,
            "def_hash": def_hash,
            "item_hash": fp,
            "done": False,
            "status": "ERROR",
            "summary": err_msg,
            "evidence": f"See log: {log_file}",
            "findings": [],
            "actions_taken": [],
            "runner": "shell",
            "model": "",
            "mode": mode,
            "attempts": 1,
            "error": err_msg,
            "completed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "log_file": str(log_file),
        }


def run_checklist(args: argparse.Namespace) -> int:
    if args.run_dir and args.resume:
        raise ChecklistError("--run-dir and --resume cannot be used together")
    if args.rerun_failed and not args.resume:
        raise ChecklistError("--rerun-failed requires --resume <run-dir>")
    if args.retries is not None and args.retries < 0:
        raise ChecklistError("--retries must be >= 0")
    if args.timeout is not None and args.timeout < 1:
        raise ChecklistError("--timeout must be >= 1")

    saved_state: dict[str, Any] | None = None
    saved_overrides: dict[str, Any] = {}
    if args.resume:
        run_dir = Path(args.resume).resolve()
        state_path = run_dir / "state.json"
        if not state_path.is_file():
            raise ChecklistError(f"--resume directory has no state.json: {state_path}")
        try:
            saved_state = json.loads(state_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ChecklistError(f"Corrupt state.json in {run_dir}: {exc}") from exc
        if (
            not isinstance(saved_state, dict)
            or not isinstance(saved_state.get("results"), dict)
            or "started_at" not in saved_state
        ):
            raise ChecklistError(f"Invalid state.json structure in {run_dir}")
        raw_ov = saved_state.get("cli_overrides")
        if isinstance(raw_ov, dict):
            saved_overrides = raw_ov

    # Merge explicit CLI overrides with saved run overrides on --resume so
    # `--resume <dir>` without re-typing `--model` keeps the run's original settings.
    effective_overrides: dict[str, Any] = {
        "runner": args.runner if args.runner is not None else saved_overrides.get("runner"),
        "model": args.model if args.model is not None else saved_overrides.get("model"),
        "effort": args.effort if args.effort is not None else saved_overrides.get("effort"),
        "mode": args.mode if args.mode is not None else saved_overrides.get("mode"),
        "retries": args.retries if args.retries is not None else saved_overrides.get("retries"),
        "timeout": args.timeout if args.timeout is not None else saved_overrides.get("timeout"),
        "working_dir": args.working_dir if args.working_dir is not None else saved_overrides.get("working_dir"),
    }

    checklist = load_checklist(Path(args.checklist), working_dir_override=effective_overrides["working_dir"])
    working_dir = checklist.working_dir

    if effective_overrides["runner"] == "custom":
        _validate_custom_cmd(checklist.defaults.custom_cmd)

    only_ids = {s.strip() for s in args.only.split(",") if s.strip()} if args.only else None
    if only_ids is not None:
        unknown = sorted(only_ids - {item.id for item in checklist.items})
        if unknown:
            raise ChecklistError(f"--only references unknown item id(s): {', '.join(unknown)}")

    total = len(checklist.items)
    if args.dry_run:
        print(f"DRY-RUN: {checklist.name} ({total} item(s), working_dir={working_dir})")
        for idx, item in enumerate(checklist.items, start=1):
            if only_ids is not None and item.id not in only_ids:
                continue
            runner, model, _, mode, _, _, _ = _effective_item_settings(effective_overrides, checklist, item)
            print(f"[{idx}/{total}] DRY-RUN {item.id} ({runner}{f'/{model}' if model else ''}, {mode}): {item.title}")
        return 0

    if args.resume:
        assert saved_state is not None
        state = saved_state
        run_dir = Path(args.resume).resolve()
        saved_path = state.get("checklist_path")
        if saved_path and Path(saved_path).resolve() != checklist.source_path:
            raise ChecklistError(
                f"--resume state belongs to a different checklist ({saved_path}) than {checklist.source_path}"
            )
        if only_ids is None:
            state["cli_overrides"] = effective_overrides
            state["working_dir"] = str(working_dir)
    else:
        if args.run_dir:
            run_dir = Path(args.run_dir).resolve()
            if (run_dir / "state.json").exists():
                raise ChecklistError(
                    f"--run-dir {run_dir} already contains state.json; pass --resume {run_dir} or choose a new directory"
                )
            run_dir.mkdir(parents=True, exist_ok=True)
        else:
            run_dir = _allocate_default_run_dir(checklist.source_path.stem)
        now_iso = dt.datetime.now(dt.timezone.utc).isoformat()
        state = {
            "checklist_name": checklist.name,
            "checklist_path": str(checklist.source_path),
            "working_dir": str(working_dir),
            "cli_overrides": effective_overrides,
            "started_at": now_iso,
            "updated_at": now_iso,
            "results": {},
        }

    # Reconcile fingerprints:
    # - A changed TOML definition invalidates the item everywhere (even if excluded by --only).
    # - A changed CLI override on --resume only invalidates items selected to run.
    # - Any change to non-post items (or rerun of a non-post item) invalidates downstream post_items.
    for idx, item in enumerate(checklist.items, start=1):
        if item.is_post_item:
            continue
        prev = state["results"].get(item.id)
        if not prev:
            continue
        _, _, _, _, _, def_hash, fp = _effective_item_settings(effective_overrides, checklist, item)
        def_changed = prev.get("def_hash") is not None and prev.get("def_hash") != def_hash
        fp_changed = prev.get("item_hash") != fp
        selected = only_ids is None or item.id in only_ids
        if def_changed or (fp_changed and selected):
            reason = "definition changed" if def_changed else "CLI override changed"
            print(f"[{idx}/{total}] STALE {item.id} ({reason}; invalidated prior {prev.get('status')})", flush=True)
            del state["results"][item.id]

    pre_sig_initial = _pre_items_signature(checklist, state["results"])
    for idx, item in enumerate(checklist.items, start=1):
        if not item.is_post_item:
            continue
        prev = state["results"].get(item.id)
        if not prev:
            continue
        _, _, _, _, _, def_hash, fp = _effective_item_settings(effective_overrides, checklist, item)
        def_changed = prev.get("def_hash") is not None and prev.get("def_hash") != def_hash
        fp_changed = prev.get("item_hash") != fp
        pre_changed = prev.get("pre_items_sig") != pre_sig_initial
        selected = only_ids is None or item.id in only_ids
        if def_changed or pre_changed or (fp_changed and selected):
            reason = (
                "definition changed"
                if def_changed
                else ("preceding items changed" if pre_changed else "CLI override changed")
            )
            print(f"[{idx}/{total}] STALE {item.id} ({reason}; invalidated prior {prev.get('status')})", flush=True)
            del state["results"][item.id]

    lock_path = _acquire_run_lock(run_dir)
    try:
        items_dir = run_dir / "items"
        items_dir.mkdir(parents=True, exist_ok=True)
        schema_file = run_dir / "result-schema.json"
        _atomic_write_json(schema_file, RESULT_SCHEMA)
        # Persist initial state and pending report before launching item 1 so
        # interrupting the very first item still leaves a resumable run directory.
        state["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
        _atomic_write_json(run_dir / "state.json", state)
        write_report(run_dir, checklist, state)
        print(f"Run directory: {run_dir}", flush=True)

        stop_on_fail = args.stop_on_fail or checklist.defaults.stop_on_fail
        stop_on_blocked = args.stop_on_blocked or checklist.defaults.stop_on_blocked

        try:
            for idx, item in enumerate(checklist.items, start=1):
                if only_ids is not None and item.id not in only_ids:
                    continue

                runner, model, effort, mode, allowed_tools, def_hash, fp = _effective_item_settings(
                    effective_overrides, checklist, item
                )
                if effective_overrides["retries"] is not None:
                    retries = effective_overrides["retries"]
                elif checklist.defaults.retries_explicit:
                    retries = checklist.defaults.retries
                else:
                    # Edit mode defaults to 0 retries to avoid silently repeating non-idempotent mutations.
                    retries = 0 if mode == "edit" else 1
                timeout_s = effective_overrides["timeout"] if effective_overrides["timeout"] is not None else checklist.defaults.timeout_seconds

                prev = state["results"].get(item.id)
                if item.is_post_item and prev and prev.get("pre_items_sig") != _pre_items_signature(checklist, state["results"]):
                    print(f"[{idx}/{total}] STALE {item.id} (preceding items changed; invalidated prior {prev.get('status')})", flush=True)
                    del state["results"][item.id]
                    prev = None
                if prev and prev.get("done") is True and prev.get("status") != "ERROR":
                    if args.rerun_failed and prev.get("status") in ("FAIL", "NEEDS_USER"):
                        pass
                    else:
                        print(f"[{idx}/{total}] SKIP {item.id} (already {prev['status']})")
                        if stop_on_fail and prev["status"] == "FAIL":
                            print(f"Stopping early (--stop-on-fail): prior item {item.id} is still FAIL (resolve and rerun with --rerun-failed).")
                            break
                        if stop_on_blocked and prev["status"] == "NEEDS_USER":
                            print(f"Stopping early (--stop-on-blocked): prior item {item.id} is still NEEDS_USER (resolve and rerun with --rerun-failed).")
                            break
                        continue

                log_file = items_dir / f"{item.id}.log"
                if runner == "shell":
                    if not item.verify_cmd:
                        raise ChecklistError(f"item {item.id!r} uses runner='shell' and requires a non-empty verify_cmd")
                    print(f"[{idx}/{total}] RUN {item.id} (shell, {mode}): {item.title}", flush=True)
                    record = _run_shell_item(
                        item,
                        working_dir=working_dir,
                        timeout_s=timeout_s,
                        log_file=log_file,
                        def_hash=def_hash,
                        fp=fp,
                        mode=mode,
                    )
                else:
                    prompt = build_item_prompt(checklist, item, idx, total, mode, run_dir=run_dir)
                    prompt_file = items_dir / f"{item.id}.prompt.txt"
                    output_file = items_dir / f"{item.id}.output.json"
                    prompt_file.write_text(prompt, encoding="utf-8")

                    task_sessions = state.setdefault("task_sessions", {})
                    use_shared = item.session_mode == "shared" and bool(item.task_id)
                    session_id = ""
                    session_resume = False
                    if use_shared:
                        existing = task_sessions.get(item.task_id)
                        if (
                            isinstance(existing, dict)
                            and existing.get("session_id")
                            and existing.get("started") is True
                            and existing.get("runner") == runner
                            and existing.get("model") == model
                            and existing.get("mode") == mode
                        ):
                            session_id = str(existing["session_id"])
                            session_resume = True
                        else:
                            session_id = str(uuid.uuid4())
                            session_resume = False

                    task_tag = f", task={item.task_id}/{'resume' if session_resume else 'new'}" if use_shared else ""
                    print(f"[{idx}/{total}] RUN {item.id} ({runner}{f'/{model}' if model else ''}, {mode}{task_tag}): {item.title}", flush=True)

                    record = None
                    last_error = ""
                    attempts_run = 0
                    for attempt in range(1, retries + 2):
                        attempts_run = attempt
                        if use_shared and not session_resume and attempt > 1:
                            # Allocate a fresh UUID if creating the initial shared session failed on a prior attempt.
                            session_id = str(uuid.uuid4())
                        cmd, stdin_text = build_runner_command(
                            runner,
                            prompt=prompt,
                            prompt_file=prompt_file,
                            schema_file=schema_file,
                            output_file=output_file,
                            working_dir=working_dir,
                            model=model,
                            effort=effort,
                            mode=mode,
                            allowed_tools=allowed_tools,
                            item_id=item.id,
                            custom_cmd=checklist.defaults.custom_cmd,
                            session_id=session_id,
                            session_resume=session_resume,
                        )
                        if output_file.exists():
                            output_file.unlink()
                        stamp = dt.datetime.now(dt.timezone.utc).isoformat()
                        try:
                            rc, proc_stdout, proc_stderr = _run_subagent_process(
                                cmd,
                                stdin_text=stdin_text,
                                working_dir=working_dir,
                                timeout_s=timeout_s,
                            )
                        except OSError as exc:
                            last_error = f"failed to launch {cmd[0]!r}: {exc}"
                            _append_log(log_file, f"=== Attempt {attempt} ({stamp}) ===\nERROR: {last_error}\n\n")
                            break
                        except subprocess.TimeoutExpired as exc:
                            last_error = f"timed out after {timeout_s}s"
                            out_part = exc.output.decode("utf-8", errors="replace") if isinstance(exc.output, bytes) else (exc.output or "")
                            err_part = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
                            _append_log(
                                log_file,
                                f"=== Attempt {attempt} ({stamp}) ===\nERROR: {last_error}\n--- STDOUT ---\n{out_part}\n--- STDERR ---\n{err_part}\n\n",
                            )
                            continue

                        file_output = output_file.read_text(encoding="utf-8") if output_file.is_file() else ""
                        raw_output = file_output if file_output.strip() else proc_stdout
                        _append_log(
                            log_file,
                            f"=== Attempt {attempt} ({stamp}) ===\nExit code: {rc}\n"
                            f"--- OUTPUT FILE ---\n{file_output}\n"
                            f"--- STDOUT ---\n{proc_stdout}\n"
                            f"--- STDERR ---\n{proc_stderr}\n\n",
                        )

                        if rc != 0:
                            first_err = next((ln.strip() for ln in proc_stderr.splitlines() if ln.strip()), "")
                            snippet = f": {first_err[:160]}" if first_err else ""
                            last_error = f"runner exited with code {rc}{snippet}"
                            continue

                        try:
                            parsed = _extract_json_object(raw_output)
                            validated = validate_result(parsed, item.id)
                            record = {
                                **validated,
                                "def_hash": def_hash,
                                "item_hash": fp,
                                "runner": runner,
                                "model": model,
                                "mode": mode,
                                "attempts": attempts_run,
                                "completed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
                                "log_file": str(log_file),
                            }
                            if use_shared:
                                task_sessions[item.task_id] = {
                                    "session_id": session_id,
                                    "started": True,
                                    "runner": runner,
                                    "model": model,
                                    "mode": mode,
                                }
                            break
                        except ValueError as exc:
                            last_error = f"invalid completion payload: {exc}"
                            continue

                    if record is not None and item.verify_cmd and record["status"] in ("PASS", "FIXED"):
                        v_stamp = dt.datetime.now(dt.timezone.utc).isoformat()
                        try:
                            v_rc, v_out, v_err = _run_subagent_process(
                                item.verify_cmd,
                                stdin_text=None,
                                working_dir=working_dir,
                                timeout_s=timeout_s,
                            )
                            _append_log(
                                log_file,
                                f"=== Runner verify_cmd ({v_stamp}) ===\nCommand: {item.verify_cmd}\nExit code: {v_rc}\n"
                                f"--- STDOUT ---\n{v_out}\n--- STDERR ---\n{v_err}\n\n",
                            )
                            if v_rc == 0:
                                record["actions_taken"] = [*record["actions_taken"], f"Runner verify_cmd passed: {' '.join(item.verify_cmd)}"]
                            else:
                                tail = next(
                                    (ln.strip() for ln in reversed((v_err or v_out).splitlines()) if ln.strip()),
                                    f"exit code {v_rc}",
                                )
                                record["status"] = "FAIL"
                                record["summary"] = f"{record['summary']} [verify_cmd failed with exit {v_rc}: {tail[:160]}]"
                                record["evidence"] = f"{record['evidence']} | Runner verify_cmd exit {v_rc}: {tail[:240]}"
                                record["findings"] = [
                                    *record["findings"],
                                    {
                                        "location": item.target or item.id,
                                        "issue": f"Runner verify_cmd failed (exit {v_rc}): {' '.join(item.verify_cmd)} — {tail[:200]}",
                                        "severity": "high",
                                        "suggestion": f"Inspect {log_file} and fix the underlying error before rerunning.",
                                    },
                                ]
                        except (OSError, subprocess.TimeoutExpired) as exc:
                            v_err_msg = f"verify_cmd failed to complete: {exc}"
                            _append_log(log_file, f"=== Runner verify_cmd ({v_stamp}) ===\nERROR: {v_err_msg}\n\n")
                            record["status"] = "FAIL"
                            record["summary"] = f"{record['summary']} [{v_err_msg}]"
                            record["evidence"] = f"{record['evidence']} | {v_err_msg}"
                            record["findings"] = [
                                *record["findings"],
                                {
                                    "location": item.target or item.id,
                                    "issue": v_err_msg,
                                    "severity": "high",
                                    "suggestion": f"Check verify_cmd configuration and inspect {log_file}.",
                                },
                            ]

                    if record is None:
                        record = {
                            "item_id": item.id,
                            "def_hash": def_hash,
                            "item_hash": fp,
                            "done": False,
                            "status": "ERROR",
                            "summary": f"Failed after {attempts_run} attempt(s): {last_error}",
                            "evidence": f"See log: {log_file}",
                            "findings": [],
                            "actions_taken": [],
                            "runner": runner,
                            "model": model,
                            "mode": mode,
                            "attempts": attempts_run,
                            "error": last_error,
                            "completed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
                            "log_file": str(log_file),
                        }

                if item.is_post_item:
                    record["pre_items_sig"] = _pre_items_signature(checklist, state["results"])
                else:
                    # A non-post item just ran/updated; invalidate any stale cached post_items right away.
                    for post in checklist.items:
                        if post.is_post_item and post.id in state["results"]:
                            del state["results"][post.id]

                state["results"][item.id] = record
                state["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
                _atomic_write_json(run_dir / "state.json", state)
                write_report(run_dir, checklist, state)

                print(f"[{idx}/{total}] {record['status']} {item.id}: {record['summary']}", flush=True)
                if record["status"] == "ERROR" and not args.continue_on_error:
                    print(f"Halting run: {item.id} did not emit a verified completion payload (resume with --resume {run_dir}).")
                    break
                if stop_on_fail and record["status"] == "FAIL":
                    print(f"Stopping early (--stop-on-fail) after {item.id} returned FAIL.")
                    break
                if stop_on_blocked and record["status"] == "NEEDS_USER":
                    print(f"Stopping early (--stop-on-blocked) after {item.id} returned NEEDS_USER.")
                    break
        except KeyboardInterrupt:
            state["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
            _atomic_write_json(run_dir / "state.json", state)
            write_report(run_dir, checklist, state)
            print(f"\nInterrupted; resume with --resume {run_dir}", file=sys.stderr)
            return 130

        report_path = write_report(run_dir, checklist, state)
        print(f"\nReport written to: {report_path}")
    finally:
        try:
            lock_path.unlink()
        except OSError:
            pass

    statuses = [
        state["results"][item.id]["status"] if item.id in state["results"] else "PENDING"
        for item in checklist.items
    ]
    if any(s == "ERROR" for s in statuses):
        return 1
    if any(s == "PENDING" for s in statuses):
        return 3
    if any(s in ("FAIL", "NEEDS_USER") for s in statuses):
        return 2
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    checklist = load_checklist(Path(args.checklist), working_dir_override=args.working_dir)
    print(
        f"{checklist.name} ({len(checklist.items)} item(s), default runner={checklist.defaults.runner}, "
        f"mode={checklist.defaults.mode}, working_dir={checklist.working_dir})"
    )
    for idx, item in enumerate(checklist.items, start=1):
        target = f" [{item.target}]" if item.target else ""
        print(f"  {idx:3d}. {item.id}: {item.title}{target}")
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    out_path = Path(args.path)
    if out_path.exists() and not args.force:
        raise ChecklistError(f"{out_path} already exists (pass --force to overwrite)")
    tpl_path = EXAMPLES_DIR / TEMPLATE_FILES[args.template]
    if not tpl_path.is_file():
        raise ChecklistError(f"Template file missing: {tpl_path}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(tpl_path.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"Created checklist template ({args.template}): {out_path}")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    runners_to_check = [args.runner] if args.runner else ["claude", "codex", "agy"]
    print(f"Python: {sys.version.split()[0]}")
    print("PDF tools:")
    for tool in ("pdfinfo", "mdls"):
        print(f"  {tool}: {shutil.which(tool) or 'not found'}")
    print("Subagent CLIs:")
    available: list[str] = []
    for r in runners_to_check:
        found = shutil.which(r)
        print(f"  {r}: {found or 'not found'}")
        if found:
            available.append(r)

    if not args.smoke:
        return 0 if available else 1

    if not available:
        print("No requested runner CLI is installed.", file=sys.stderr)
        return 1

    all_ok = True
    with tempfile.TemporaryDirectory(prefix="systematic-smoke-") as tmp:
        root = Path(tmp)
        sample = root / "sample.txt"
        sample.write_text("alpha beta gamma\n", encoding="utf-8")
        for r in available:
            cfg = root / f"smoke-{r}.toml"
            model_line = f'model = {json.dumps(args.model)}\n' if args.model else ""
            cfg.write_text(
                f'name = "Smoke ({r})"\n'
                f"[defaults]\n"
                f'runner = "{r}"\n'
                f"{model_line}"
                f'mode = "read-only"\n'
                f"retries = 0\n"
                f"timeout_seconds = 120\n"
                f"[[items]]\n"
                f'id = "smoke-1"\n'
                f'title = "Read sample.txt"\n'
                f'target = "sample.txt"\n'
                f'check = "Read sample.txt and confirm it contains the word beta."\n'
                f'action = "Return PASS if beta is present, otherwise FAIL."\n'
                f'evidence_required = "Quote the exact line from sample.txt."\n',
                encoding="utf-8",
            )
            run_dir = root / f"run-{r}"
            print(f"\n--- Smoke test: {r} ---")
            rc = main(["run", str(cfg), "--run-dir", str(run_dir)])
            if rc != 0:
                all_ok = False
                smoke_log = run_dir / "items" / "smoke-1.log"
                if smoke_log.is_file():
                    tail = "\n".join(smoke_log.read_text(encoding="utf-8").splitlines()[-30:])
                    print(f"--- Failure log ({r}) ---\n{tail}", file=sys.stderr)
    return 0 if all_ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="check_runner.py",
        description="Run a resumable, step-by-step AI checklist with a fresh subagent per item.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Create a starter checklist TOML file from examples/.")
    p_init.add_argument("path", help="Destination .toml path.")
    p_init.add_argument("--template", choices=tuple(TEMPLATE_FILES), default="basic")
    p_init.add_argument("--force", action="store_true", help="Overwrite if the file exists.")
    p_init.set_defaults(func=cmd_init)

    p_list = sub.add_parser("list", help="Expand generators and list every item in a checklist.")
    p_list.add_argument("checklist", help="Path to checklist .toml or .json file.")
    p_list.add_argument("--working-dir", default=None, help="Working directory for expanding relative paths.")
    p_list.set_defaults(func=cmd_list)

    p_doc = sub.add_parser("doctor", help="Check installed CLIs/PDF tools and optionally run a live smoke test.")
    p_doc.add_argument("--runner", choices=("claude", "codex", "agy"), default=None, help="Limit check to one runner.")
    p_doc.add_argument("--model", default=None, help="Optional model to use during --smoke.")
    p_doc.add_argument("--smoke", action="store_true", help="Run a live 1-item read-only smoke test.")
    p_doc.set_defaults(func=cmd_doctor)

    p_run = sub.add_parser("run", help="Execute a checklist step by step.")
    p_run.add_argument("checklist", help="Path to checklist .toml or .json file.")
    p_run.add_argument("--runner", choices=VALID_RUNNERS, help="Override defaults.runner.")
    p_run.add_argument("--model", default=None, help="Override defaults.model.")
    p_run.add_argument("--effort", default=None, help="Override defaults.effort.")
    p_run.add_argument("--mode", choices=VALID_MODES, help="Override defaults.mode.")
    p_run.add_argument("--retries", type=int, default=None, help="Override defaults.retries.")
    p_run.add_argument("--timeout", type=int, default=None, help="Override defaults.timeout_seconds.")
    p_run.add_argument("--working-dir", default=None, help="Working directory for expansion and subagents.")
    p_run.add_argument("--run-dir", default=None, help="Directory for state.json, logs, and report.md.")
    p_run.add_argument("--resume", default=None, help="Resume an existing run directory.")
    p_run.add_argument("--rerun-failed", action="store_true", help="With --resume, rerun FAIL/NEEDS_USER items.")
    p_run.add_argument("--only", default=None, help="Comma-separated item IDs to run.")
    p_run.add_argument("--stop-on-fail", action="store_true", help="Stop on first FAIL.")
    p_run.add_argument("--stop-on-blocked", action="store_true", help="Stop on first NEEDS_USER.")
    p_run.add_argument("--continue-on-error", action="store_true", help="Continue to later items after an item ERROR.")
    p_run.add_argument("--dry-run", action="store_true", help="Print what would run without creating files or launching subagents.")
    p_run.set_defaults(func=run_checklist)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except ChecklistError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
