"""Unit and integration tests for supervise/scripts/verify_finish.py."""

from __future__ import annotations

import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

import verify_finish as vf  # noqa: E402


# Realistic fixture shaped after actual `t3_thread_read(..., view="activity")` output.
REAL_T3_THREAD_BASE = {
    "threadId": "0219275d-05a9-4393-8070-3ef45d41cf7f",
    "projectId": "4f7e54d5-f237-470b-a6b0-55580b943bcb",
    "status": "idle",
    "latestRunId": "run:thread:0219275d-05a9-4393-8070-3ef45d41cf7f:ordinal:5",
    "activeRunId": None,
    "providerInstanceId": "antigravity",
    "model": "gemini-4-neon",
    "itemCount": 12,
    "pendingRequestCount": 0,
}


class EvaluateSnapshotTests(unittest.TestCase):
    def test_prose_admission_of_skipping_checker_still_nudges(self):
        snap = {
            "thread": REAL_T3_THREAD_BASE,
            "items": [
                {"position": 1, "type": "dynamic_tool", "status": "completed", "text": "edit_file src/app.py"},
                {
                    "position": 2,
                    "type": "assistant_message",
                    "status": "completed",
                    "text": "I skipped the fresh checker because the fix was tiny.",
                },
            ],
        }
        res = vf.evaluate_snapshot(snap)
        self.assertEqual(res["action"], "nudge")
        self.assertEqual(res["state"], "stopped_without_checker")

    def test_own_nudge_text_never_satisfies_checker(self):
        snap = {
            "thread": REAL_T3_THREAD_BASE,
            "items": [
                {"position": 1, "type": "dynamic_tool", "status": "completed", "text": "edit_file src/app.py"},
                {
                    "position": 2,
                    "type": "user_message",
                    "status": "completed",
                    "text": f"{vf.NUDGE_TAG} You stopped without running the required fresh read-only checker.",
                },
                {"position": 3, "type": "assistant_message", "status": "completed", "text": "All good!"},
            ],
        }
        res = vf.evaluate_snapshot(snap)
        self.assertEqual(res["action"], "nudge")
        self.assertEqual(res["state"], "stopped_without_checker")

    def test_unrelated_worker_delegation_does_not_satisfy_checker(self):
        snap = {
            "thread": REAL_T3_THREAD_BASE,
            "items": [
                {"position": 1, "type": "dynamic_tool", "status": "completed", "text": "edit_file src/app.py"},
                {
                    "position": 2,
                    "type": "dynamic_tool",
                    "status": "completed",
                    "text": 'delegate_task {"role":"implementation","task":"Refactor helper"}',
                },
                {"position": 3, "type": "assistant_message", "status": "completed", "text": "Done!"},
            ],
        }
        res = vf.evaluate_snapshot(snap)
        self.assertEqual(res["action"], "nudge")
        self.assertEqual(res["state"], "stopped_without_checker")

    def test_completed_review_checker_or_finish_gate_after_work_passes(self):
        snap_delegate = {
            "thread": REAL_T3_THREAD_BASE,
            "items": [
                {"position": 1, "type": "dynamic_tool", "status": "completed", "text": "edit_file src/app.py"},
                {
                    "position": 2,
                    "type": "dynamic_tool",
                    "status": "completed",
                    "text": 'delegate_task {"role":"review","task":"Fresh read-only checker"}',
                },
                {"position": 3, "type": "assistant_message", "status": "completed", "text": "Verified by GPT Astra Low."},
            ],
        }
        res = vf.evaluate_snapshot(snap_delegate)
        self.assertEqual(res["action"], "stop")
        self.assertEqual(res["state"], "verified")

        snap_gate = {
            "thread": REAL_T3_THREAD_BASE,
            "items": [
                {"position": 1, "type": "dynamic_tool", "status": "completed", "text": "write_file src/new.py"},
                {
                    "position": 2,
                    "type": "command",
                    "status": "completed",
                    "text": "python3 ~/.agents/skills/builder/scripts/finish_gate.py --light --verify-only",
                },
            ],
        }
        res2 = vf.evaluate_snapshot(snap_gate)
        self.assertEqual(res2["action"], "stop")
        self.assertEqual(res2["state"], "verified")

    def test_edit_after_checker_requires_recheck(self):
        snap = {
            "thread": REAL_T3_THREAD_BASE,
            "items": [
                {"position": 1, "type": "dynamic_tool", "status": "completed", "text": "edit_file src/app.py"},
                {
                    "position": 2,
                    "type": "dynamic_tool",
                    "status": "completed",
                    "text": 'delegate_task {"role":"review","task":"Fresh read-only checker"}',
                },
                {"position": 3, "type": "dynamic_tool", "status": "completed", "text": "edit_file src/app.py"},
                {"position": 4, "type": "assistant_message", "status": "completed", "text": "Fixed the finding, done!"},
            ],
        }
        res = vf.evaluate_snapshot(snap)
        self.assertEqual(res["action"], "nudge")
        self.assertEqual(res["state"], "stopped_without_checker")

    def test_polite_closing_question_after_edits_still_nudges_but_pure_question_waits(self):
        snap_after_edit = {
            "thread": REAL_T3_THREAD_BASE,
            "items": [
                {"position": 1, "type": "dynamic_tool", "status": "completed", "text": "edit_file src/app.py"},
                {"position": 2, "type": "assistant_message", "status": "completed", "text": "All fixed! Want me to commit?"},
            ],
        }
        res = vf.evaluate_snapshot(snap_after_edit)
        self.assertEqual(res["action"], "nudge")

        snap_no_edit = {
            "thread": REAL_T3_THREAD_BASE,
            "items": [
                {
                    "position": 1,
                    "type": "assistant_message",
                    "status": "completed",
                    "text": "Should I overwrite the existing config file?",
                },
            ],
        }
        res2 = vf.evaluate_snapshot(snap_no_edit)
        self.assertEqual(res2["action"], "stop")
        self.assertEqual(res2["state"], "waiting_for_user")

    def test_active_child_waits_and_terminal_or_approval_states_stop(self):
        snap_active_child = {
            "thread": REAL_T3_THREAD_BASE,
            "items": [
                {"position": 1, "type": "dynamic_tool", "status": "completed", "text": "edit_file src/app.py"},
                {"position": 2, "type": "dynamic_tool", "status": "running", "text": 'delegate_task {"role":"review"}'},
            ],
        }
        self.assertEqual(vf.evaluate_snapshot(snap_active_child)["action"], "wait")

        for status in ("cancelled", "rolled_back", "failed"):
            snap = {"thread": {**REAL_T3_THREAD_BASE, "status": status}, "items": []}
            res = vf.evaluate_snapshot(snap)
            self.assertEqual(res["action"], "stop")
            self.assertEqual(res["state"], status)

        snap_approval = {"thread": {**REAL_T3_THREAD_BASE, "pendingRequestCount": 1}, "items": []}
        res_app = vf.evaluate_snapshot(snap_approval)
        self.assertEqual(res_app["action"], "stop")
        self.assertEqual(res_app["state"], "waiting_for_user")

    def test_builder_escalation_stops_cleanly(self):
        snap = {
            "thread": REAL_T3_THREAD_BASE,
            "items": [
                {"position": 1, "type": "dynamic_tool", "status": "completed", "text": "read_file builder/SKILL.md"},
                {"position": 2, "type": "dynamic_tool", "status": "completed", "text": "edit_file docs/plan.md"},
            ],
        }
        res = vf.evaluate_snapshot(snap)
        self.assertEqual(res["action"], "stop")
        self.assertEqual(res["state"], "escalated_to_builder")

    def test_baseline_position_scopes_out_older_history(self):
        snap = {
            "thread": REAL_T3_THREAD_BASE,
            "items": [
                {"position": 3, "type": "dynamic_tool", "status": "completed", "text": "edit_file old.py"},
                {"position": 10, "type": "assistant_message", "status": "completed", "text": "Answered your question."},
            ],
        }
        res = vf.evaluate_snapshot(snap, baseline_item_count=8)
        self.assertEqual(res["action"], "stop")
        self.assertEqual(res["state"], "no_work_observed")


class IntegrationTests(unittest.TestCase):
    def _make_sequence_acp(self, tmpdir: Path, responses_by_tool: dict) -> tuple[Path, Path]:
        log_path = tmpdir / "acp_calls.jsonl"
        state_path = tmpdir / "acp_seq.json"
        state_path.write_text(json.dumps(responses_by_tool))
        script = tmpdir / "mock_acp.py"
        script.write_text(
            f"""#!/usr/bin/env python3
import json, sys
from pathlib import Path
tool, payload = sys.argv[1], json.loads(sys.argv[2])
with Path({str(log_path)!r}).open("a") as fh:
    fh.write(json.dumps({{"tool": tool, "payload": payload}}) + "\\n")
state_file = Path({str(state_path)!r})
data = json.loads(state_file.read_text())
seq = data.get(tool, [{{"structuredContent": {{}}}}])
item = seq.pop(0) if len(seq) > 1 else seq[0]
data[tool] = seq
state_file.write_text(json.dumps(data))
if item.get("_exit_code"):
    sys.stderr.write(item.get("_stderr", "transient error") + "\\n")
    sys.exit(item["_exit_code"])
print(json.dumps(item))
"""
        )
        script.chmod(script.stat().st_mode | stat.S_IEXEC)
        return script, log_path

    def test_multi_cycle_recovers_from_transient_acp_error_nudges_then_verifies(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            mock_acp, log_path = self._make_sequence_acp(
                tmp,
                {
                    "t3_thread_configure": [{"structuredContent": {"threadId": "thr-1"}}],
                    "t3_thread_read": [
                        # 1. Baseline read at startup
                        {"structuredContent": {"thread": {**REAL_T3_THREAD_BASE, "itemCount": 1}}},
                        # 2. Transient ACP error (must retry, not crash!)
                        {"_exit_code": 1, "_stderr": "IPC timeout"},
                        # 3. Idle after edit with no checker -> should nudge!
                        {
                            "structuredContent": {
                                "thread": {**REAL_T3_THREAD_BASE, "itemCount": 3, "latestRunId": "run-1"},
                                "items": [
                                    {"position": 2, "type": "dynamic_tool", "status": "completed", "text": "edit_file a.py"},
                                    {"position": 3, "type": "assistant_message", "status": "completed", "text": "Done!"},
                                ],
                            }
                        },
                        # 4. After nudge, new run completed with checker -> should stop verified!
                        {
                            "structuredContent": {
                                "thread": {**REAL_T3_THREAD_BASE, "itemCount": 5, "latestRunId": "run-2"},
                                "items": [
                                    {"position": 2, "type": "dynamic_tool", "status": "completed", "text": "edit_file a.py"},
                                    {
                                        "position": 4,
                                        "type": "dynamic_tool",
                                        "status": "completed",
                                        "text": 'delegate_task {"role":"review","task":"fresh checker"}',
                                    },
                                    {"position": 5, "type": "assistant_message", "status": "completed", "text": "Checker passed."},
                                ],
                            }
                        },
                    ],
                    "t3_thread_send": [{"structuredContent": {"ok": True}}],
                },
            )
            env = {**os.environ, "T3_ACP_MCP_CMD": str(mock_acp)}
            res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT_DIR / "verify_finish.py"),
                    "--poll-seconds",
                    "1",
                    "--idle-grace-seconds",
                    "0",
                    "--lock-dir",
                    str(tmp),
                ],
                capture_output=True,
                text=True,
                env=env,
                check=True,
                timeout=15,
            )
            events = [json.loads(line) for line in res.stdout.splitlines() if line.strip()]
            self.assertTrue(any(e.get("event") == "acp_error" for e in events))
            self.assertTrue(any((e.get("result") or {}).get("state") == "stopped_without_checker" for e in events))
            self.assertTrue(any((e.get("result") or {}).get("state") == "verified" for e in events))

            calls = [json.loads(line) for line in log_path.read_text().splitlines()]
            sends = [c for c in calls if c["tool"] == "t3_thread_send"]
            self.assertEqual(len(sends), 1)
            self.assertIn(vf.NUDGE_TAG, sends[0]["payload"]["message"])

    def test_lockfile_prevents_duplicate_instance(self):
        with tempfile.TemporaryDirectory() as td:
            lock_path = Path(td) / "supervise-verify-thr-1.lock"
            lock_path.write_text(json.dumps({"pid": os.getppid(), "threadId": "thr-1"}))
            self.assertFalse(vf.acquire_lock(lock_path, "thr-1"))
            lock_path.write_text(json.dumps({"pid": 99999999, "threadId": "thr-1"}))
            self.assertTrue(vf.acquire_lock(lock_path, "thr-1"))
            vf.release_lock(lock_path)
            self.assertFalse(lock_path.exists())


if __name__ == "__main__":
    unittest.main()
