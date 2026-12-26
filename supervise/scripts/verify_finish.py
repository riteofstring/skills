#!/usr/bin/env python3
"""Lightweight finish-checker verifier for Supervise light mode.

Watches a T3 Code thread with zero LLM tokens via `acp-mcp-call`. When the
thread finishes a turn and goes idle after performing work, inspects actual
tool/subagent activity (never assistant prose or its own nudges) to verify
whether a fresh read-only checker or `finish_gate.py` ran after the latest
work step. If skipped, sends a bounded nudge to run the required checker.
"""

from __future__ import annotations

import argparse
import atexit
import datetime as dt
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time


ACTIVE_THREAD_STATUSES = {"running", "starting", "queued", "preparing"}
ACTIVE_ITEM_STATUSES = {"running", "starting", "queued", "pending", "in_progress"}
FAILED_ITEM_STATUSES = {"failed", "error", "cancelled", "timed_out", "denied"}
TERMINAL_SKIP_STATUSES = {"cancelled", "rolled_back", "failed", "interrupted"}
TOOL_ITEM_TYPES = {"dynamic_tool", "tool_call", "command", "subagent", "delegated_task", "mcp_tool"}
ASSISTANT_ITEM_TYPES = {"assistant_message", "assistant", "message"}

NUDGE_TAG = "[supervise-verify]"

WORK_TOOL_RE = re.compile(
    r"\b(?:edit_file|write_file|apply_patch|multi_edit|replace_file_content|create_file)\b",
    re.I,
)

FINISH_GATE_RE = re.compile(r"finish_gate\.py", re.I)

DELEGATE_TOOL_RE = re.compile(
    r"\b(?:delegate_task|invoke_subagent|mcp_t3-code_delegate_task)\b",
    re.I,
)

# Evidence that a delegation was specifically a checker / review (not a worker).
CHECKER_ROLE_RE = re.compile(
    r"(?:"
    r"\"role\"\s*:\s*\"review\""
    r"|\brole\s*[:=]\s*['\"]?review\b"
    r"|\bread-only\s+checker\b"
    r"|\bfresh\s+(?:read-only\s+)?checker\b"
    r"|\bstopping\s+check\b"
    r"|\bfinish\s+check\b"
    r"|\bsupervise\s+check(?:er)?\b"
    r")",
    re.I,
)

BUILDER_ESCALATION_RE = re.compile(
    r"(?:\bbuilder/SKILL\.md\b|\bbuilder\s+(?:heavy|fast)\b|\bescalat(?:e|ed|ing)\s+to\s+builder\b)",
    re.I,
)


class AcpError(RuntimeError):
    """Raised when an ACP MCP tool invocation fails or returns an error envelope."""


class AcpClient:
    """Thin wrapper around T3 Code's `acp-mcp-call` bridge."""

    def __init__(self, env: dict[str, str] | None = None, timeout: int = 30):
        self.env = dict(os.environ if env is None else env)
        self.timeout = timeout

    def call(self, tool: str, payload: dict) -> dict:
        raw_payload = json.dumps(payload)
        custom_cmd = self.env.get("T3_ACP_MCP_CMD")
        if custom_cmd:
            cmd = [custom_cmd, tool, raw_payload]
            env = self.env
        else:
            node = self.env.get("T3_ACP_MCP_NODE")
            if not node:
                raise AcpError("T3_ACP_MCP_NODE is not set; cannot call T3 ACP tools.")
            entrypoint = self.env.get("T3_ACP_MCP_ENTRYPOINT")
            cmd = [node]
            if entrypoint:
                cmd.append(entrypoint)
            cmd.extend(["acp-mcp-call", tool, raw_payload])
            env = dict(self.env)
            env["ELECTRON_RUN_AS_NODE"] = "1"
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                env=env,
                timeout=self.timeout,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise AcpError(f"ACP tool '{tool}' failed: {exc}") from exc

        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout).strip()
            raise AcpError(f"ACP tool '{tool}' exited {proc.returncode}: {detail}")

        try:
            envelope = json.loads(proc.stdout)
        except ValueError as exc:
            raise AcpError(f"Invalid JSON from ACP tool '{tool}': {proc.stdout[:200]}") from exc

        if not isinstance(envelope, dict):
            raise AcpError(f"Unexpected non-object response from ACP tool '{tool}'.")
        if envelope.get("isError"):
            raise AcpError(f"ACP tool '{tool}' returned isError: {envelope}")
        if "structuredContent" in envelope:
            sc = envelope["structuredContent"]
            return sc if isinstance(sc, dict) else {}
        return envelope


def _item_text(item: dict) -> str:
    parts = []
    for key in ("title", "name", "toolName", "text"):
        val = item.get(key)
        if isinstance(val, str) and val:
            parts.append(val)
    return "\n".join(parts)


def is_checker_tool_item(item: dict) -> bool:
    """Return True only for a completed tool/subagent item that ran a real checker."""
    itype = str(item.get("type") or "").lower()
    if itype not in TOOL_ITEM_TYPES:
        return False
    status = str(item.get("status") or "").lower()
    if status in FAILED_ITEM_STATUSES or status in ACTIVE_ITEM_STATUSES:
        return False
    text = _item_text(item)
    if NUDGE_TAG in text:
        return False
    if FINISH_GATE_RE.search(text):
        return True
    if DELEGATE_TOOL_RE.search(text) and CHECKER_ROLE_RE.search(text):
        return True
    if itype in ("subagent", "delegated_task") and CHECKER_ROLE_RE.search(text):
        return True
    return False


def is_work_tool_item(item: dict) -> bool:
    """Return True for a completed mutating work step (excluding checker invocations)."""
    itype = str(item.get("type") or "").lower()
    if itype not in TOOL_ITEM_TYPES:
        return False
    status = str(item.get("status") or "").lower()
    if status in FAILED_ITEM_STATUSES or status in ACTIVE_ITEM_STATUSES:
        return False
    text = _item_text(item)
    if NUDGE_TAG in text or FINISH_GATE_RE.search(text):
        return False
    return bool(WORK_TOOL_RE.search(text))


def evaluate_snapshot(snapshot: dict, *, baseline_item_count: int = 0) -> dict:
    """Pure, deterministic inspection of a `t3_thread_read` activity snapshot.

    Returns a dict with:
      action: "wait" | "stop" | "nudge"
      state: short machine-readable state
      reason: human-readable explanation
    """
    thread = snapshot.get("thread") or {}
    status = str(thread.get("status") or "").lower()
    items = snapshot.get("items") or []

    if status in ACTIVE_THREAD_STATUSES:
        return {"action": "wait", "state": "working", "reason": f"Thread status is '{status}'."}

    if status in TERMINAL_SKIP_STATUSES:
        return {"action": "stop", "state": status, "reason": f"Thread ended with status '{status}'."}

    if (thread.get("pendingRequestCount") or 0) > 0 or status == "waiting":
        return {
            "action": "stop",
            "state": "waiting_for_user",
            "reason": "Thread is waiting for user approval or input.",
        }

    # Never nudge while an async tool call or delegated child is still running.
    for item in items:
        istatus = str(item.get("status") or "").lower()
        if istatus in ACTIVE_ITEM_STATUSES:
            return {
                "action": "wait",
                "state": "active_child",
                "reason": "An async tool call or delegated task is still running.",
            }

    # Filter to items at or after the baseline (when provided) so older history
    # from before `/supervise` was invoked doesn't confuse the check.
    scoped_items = [
        it for it in items
        if not isinstance(it.get("position"), int) or it["position"] >= baseline_item_count
    ]

    last_work_idx = -1
    last_checker_idx = -1
    escalated_to_builder = False
    last_assistant_text = ""

    for idx, item in enumerate(scoped_items):
        itype = str(item.get("type") or "").lower()
        text = _item_text(item)

        # Never treat our own watchdog nudge as work, checker, or escalation.
        if NUDGE_TAG in text:
            continue

        if itype in TOOL_ITEM_TYPES and BUILDER_ESCALATION_RE.search(text):
            escalated_to_builder = True

        if is_checker_tool_item(item):
            last_checker_idx = idx
        elif is_work_tool_item(item):
            last_work_idx = idx
        elif itype in ASSISTANT_ITEM_TYPES and text.strip():
            last_assistant_text = text.strip()

    if escalated_to_builder:
        return {
            "action": "stop",
            "state": "escalated_to_builder",
            "reason": "Task escalated to Builder, which owns its own review flow.",
        }

    if last_work_idx < 0:
        # No mutating work observed in scope. Check if agent asked a question or
        # simply replied without edits.
        if last_assistant_text:
            last_line = last_assistant_text.splitlines()[-1].strip()
            if last_line.endswith("?") and len(last_line) < 240:
                return {
                    "action": "stop",
                    "state": "waiting_for_user",
                    "reason": "Agent asked a clarifying question with no edits made.",
                }
        return {
            "action": "stop",
            "state": "no_work_observed",
            "reason": "No mutating work steps observed since verifier started.",
        }

    if last_checker_idx > last_work_idx:
        return {
            "action": "stop",
            "state": "verified",
            "reason": "Completed fresh checker or finish gate observed after latest work step.",
        }

    return {
        "action": "nudge",
        "state": "stopped_without_checker",
        "reason": "Mutating work completed and thread went idle without a subsequent fresh checker or finish gate.",
    }


def acquire_lock(lock_path: Path, thread_id: str) -> bool:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    if lock_path.exists():
        try:
            existing = json.loads(lock_path.read_text(encoding="utf-8"))
            pid = int(existing.get("pid", 0))
            if pid > 0 and pid != os.getpid():
                os.kill(pid, 0)
                return False
        except (ValueError, OSError, ProcessLookupError):
            pass
    lock_path.write_text(
        json.dumps(
            {
                "pid": os.getpid(),
                "threadId": thread_id,
                "startedAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
        ),
        encoding="utf-8",
    )
    return True


def release_lock(lock_path: Path) -> None:
    try:
        if lock_path.exists():
            data = json.loads(lock_path.read_text(encoding="utf-8"))
            if int(data.get("pid", 0)) == os.getpid():
                lock_path.unlink(missing_ok=True)
    except (ValueError, OSError):
        pass


def daemonize(log_file: Path | None) -> None:
    """Detach into a background session so the verifier survives parent turn exit."""
    pid = os.fork()
    if pid > 0:
        os._exit(0)
    os.setsid()
    pid2 = os.fork()
    if pid2 > 0:
        os._exit(0)
    signal.signal(signal.SIGHUP, signal.SIG_IGN)
    devnull_r = os.open(os.devnull, os.O_RDONLY)
    os.dup2(devnull_r, 0)
    os.close(devnull_r)
    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        out_fd = os.open(str(log_file), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    else:
        out_fd = os.open(os.devnull, os.O_WRONLY)
    os.dup2(out_fd, 1)
    os.dup2(out_fd, 2)
    os.close(out_fd)


def emit_event(event: dict, log_file: Path | None) -> None:
    line = json.dumps(event, ensure_ascii=False)
    if log_file:
        try:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            with log_file.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        except OSError:
            pass
    try:
        print(line, flush=True)
    except BrokenPipeError:
        pass


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Verify that a Supervise light-mode thread runs its fresh checker before stopping."
    )
    p.add_argument("--thread", default="", help="T3 thread ID to watch (default: auto-detect current thread).")
    p.add_argument("--poll-seconds", type=int, default=20, help="Polling interval in seconds (default: 20).")
    p.add_argument(
        "--idle-grace-seconds",
        type=int,
        default=10,
        help="Grace period in seconds after thread goes idle before checking (default: 10).",
    )
    p.add_argument("--max-nudges", type=int, default=2, help="Max missing-checker nudges before exiting (default: 2).")
    p.add_argument(
        "--max-acp-errors",
        type=int,
        default=5,
        help="Max consecutive transient ACP errors before exiting (default: 5).",
    )
    p.add_argument(
        "--baseline-pos",
        type=int,
        default=-1,
        help="Activity position baseline (default: auto-capture current itemCount at startup; 0 inspects all items).",
    )
    p.add_argument("--lock-dir", default=tempfile.gettempdir(), help="Directory for per-thread lockfiles.")
    p.add_argument("--log-file", default="", help="Optional JSONL log file path.")
    p.add_argument("--daemon", action="store_true", help="Detach into a background daemon so it survives turn exit.")
    p.add_argument("--once", action="store_true", help="Run a single inspection cycle and exit.")
    p.add_argument("--dry-run", action="store_true", help="Log decisions without sending nudges.")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_IGN)

    log_file = Path(args.log_file) if args.log_file else None
    client = AcpClient()

    thread_id = args.thread
    if not thread_id:
        cfg = client.call("t3_thread_configure", {})
        thread_id = cfg.get("threadId") or ""
        if not thread_id:
            sys.exit("Error: could not determine threadId; pass --thread explicitly.")

    baseline_pos = args.baseline_pos
    if baseline_pos < 0:
        if args.once:
            baseline_pos = 0
        else:
            try:
                init_snap = client.call("t3_thread_read", {"threadId": thread_id, "view": "messages", "limit": 1})
                baseline_pos = int((init_snap.get("thread") or {}).get("itemCount") or 0)
            except AcpError:
                baseline_pos = 0

    if args.daemon and not args.once:
        daemonize(log_file)
        # In daemon mode stdout is already redirected to log_file or /dev/null.
        log_file_for_emit = None
    else:
        log_file_for_emit = log_file

    lock_path = Path(args.lock_dir) / f"supervise-verify-{thread_id}.lock"
    if not acquire_lock(lock_path, thread_id):
        emit_event({"event": "already_running", "threadId": thread_id}, log_file_for_emit)
        return 0
    atexit.register(release_lock, lock_path)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))

    nudges = 0
    consecutive_errors = 0
    idle_since: float | None = None
    last_nudged_run_id: str | None = None
    last_nudged_item_count: int | None = None

    while True:
        now = dt.datetime.now(dt.timezone.utc)
        try:
            snapshot = client.call("t3_thread_read", {"threadId": thread_id, "view": "activity", "limit": 50})
            consecutive_errors = 0
        except AcpError as exc:
            consecutive_errors += 1
            emit_event(
                {
                    "timestamp": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "threadId": thread_id,
                    "event": "acp_error",
                    "attempt": consecutive_errors,
                    "error": str(exc),
                },
                log_file_for_emit,
            )
            if args.once or consecutive_errors >= args.max_acp_errors:
                return 1
            backoff = min(args.poll_seconds * (2 ** (consecutive_errors - 1)), 120)
            time.sleep(backoff)
            continue

        thread = snapshot.get("thread") or {}
        status = str(thread.get("status") or "").lower()
        latest_run_id = thread.get("latestRunId")
        item_count = thread.get("itemCount")

        # If we already nudged this exact idle state, wait for a new run/item before re-evaluating.
        if (
            not args.once
            and last_nudged_run_id is not None
            and latest_run_id == last_nudged_run_id
            and item_count == last_nudged_item_count
        ):
            time.sleep(max(1, args.poll_seconds))
            continue

        if not args.once and status in ACTIVE_THREAD_STATUSES:
            idle_since = None
            time.sleep(max(1, args.poll_seconds))
            continue

        if not args.once:
            if idle_since is None:
                idle_since = time.monotonic()
            if time.monotonic() - idle_since < args.idle_grace_seconds:
                time.sleep(min(max(1, args.poll_seconds), max(1, args.idle_grace_seconds)))
                continue

        result = evaluate_snapshot(snapshot, baseline_item_count=baseline_pos)
        event = {
            "timestamp": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "threadId": thread_id,
            "status": status,
            "nudges": nudges,
            "result": result,
            "dryRun": args.dry_run,
        }
        emit_event(event, log_file_for_emit)

        action = result["action"]
        if action == "wait":
            idle_since = None
            if args.once:
                return 0
            time.sleep(max(1, args.poll_seconds))
            continue

        if action == "stop":
            return 0

        if action == "nudge":
            if nudges >= args.max_nudges:
                emit_event(
                    {
                        "timestamp": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "threadId": thread_id,
                        "event": "nudge_cap_reached",
                        "maxNudges": args.max_nudges,
                    },
                    log_file_for_emit,
                )
                return 0
            nudge_msg = (
                f"{NUDGE_TAG} You stopped after making changes without running the required "
                "fresh read-only checker (or finish_gate.py) on the final result. "
                "Run the fresh checker now, address any confirmed gap within budget, "
                "and report which checker ran."
            )
            if not args.dry_run:
                try:
                    client.call(
                        "t3_thread_send",
                        {"threadId": thread_id, "message": nudge_msg, "mode": "auto"},
                    )
                except AcpError as exc:
                    consecutive_errors += 1
                    emit_event(
                        {
                            "timestamp": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                            "threadId": thread_id,
                            "event": "send_error",
                            "error": str(exc),
                        },
                        log_file_for_emit,
                    )
                    if args.once or consecutive_errors >= args.max_acp_errors:
                        return 1
                    time.sleep(max(1, args.poll_seconds))
                    continue
            nudges += 1
            last_nudged_run_id = latest_run_id
            last_nudged_item_count = item_count
            idle_since = None
            if args.once:
                return 0
            time.sleep(max(1, args.poll_seconds))
            continue


if __name__ == "__main__":
    raise SystemExit(main())
