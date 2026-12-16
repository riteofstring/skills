#!/usr/bin/env python3
"""Unit and end-to-end mock-runner tests for check_runner.py."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

import check_runner as cr  # noqa: E402


class TestChecklistRunner(unittest.TestCase):
    def test_extract_and_validate_result_envelopes(self) -> None:
        envelope = json.dumps(
            {
                "type": "result",
                "result": '```json\n{"item_id":"p1","done":true,"status":"PASS","summary":"Clean page.","evidence":"Read lines 1-20.","findings":[],"actions_taken":[]}\n```',
            }
        )
        validated = cr.validate_result(cr._extract_json_object(envelope), "p1")
        self.assertEqual(validated["status"], "PASS")

        structured = json.dumps(
            {
                "type": "result",
                "structured_output": {
                    "item_id": "p2",
                    "done": True,
                    "status": "FIXED",
                    "summary": "Fixed typo.",
                    "evidence": "Line 4 updated.",
                    "findings": [],
                    "actions_taken": ["Fixed typo"],
                },
            }
        )
        self.assertEqual(cr.validate_result(cr._extract_json_object(structured), "p2")["status"], "FIXED")

        with self.assertRaises(ValueError):
            cr.validate_result({**validated, "item_id": "other"}, "p1")
        with self.assertRaises(ValueError):
            cr.validate_result({**validated, "done": False}, "p1")
        with self.assertRaises(ValueError):
            cr.validate_result({**validated, "evidence": "   "}, "p1")
        # Non-string status/severity (e.g. list/dict) must raise ValueError, not TypeError.
        with self.assertRaises(ValueError):
            cr.validate_result({**validated, "status": ["PASS"]}, "p1")
        with self.assertRaises(ValueError):
            cr.validate_result(
                {**validated, "findings": [{"location": "p1", "issue": "x", "severity": ["high"], "suggestion": "y"}]},
                "p1",
            )

    def test_generators_and_unified_working_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            proj = root / "project"
            other = root / "other"
            proj.mkdir()
            other.mkdir()
            (proj / "a.md").write_text("# A\n", encoding="utf-8")
            (proj / "b.md").write_text("# B\n", encoding="utf-8")
            (proj / "urls.txt").write_text("# comment\nhttps://example.com/1\n\nhttps://example.com/2\n", encoding="utf-8")
            (proj / "book.pdf").write_bytes(b"%PDF-1.4\n")

            cfg = proj / "checks.toml"
            cfg.write_text(
                """
name = "Generator Test"
[defaults]
runner = "claude"

[[generators]]
type = "glob"
pattern = "*.md"
id_prefix = "doc"
check = "Check {path}"

[[generators]]
type = "lines"
file = "urls.txt"
id_prefix = "url"
check = "Check {line}"

[[generators]]
type = "pdf_pages"
pdf = "book.pdf"
page_count = 5
pages_per_chunk = 2
id_prefix = "pdf"
check = "Proofread {page_label} of {pdf}"
""",
                encoding="utf-8",
            )
            old_cwd = Path.cwd()
            try:
                os.chdir(other)
                cl = cr.load_checklist(cfg)
            finally:
                os.chdir(old_cwd)
            self.assertEqual(cl.working_dir, proj)
            ids = [i.id for i in cl.items]
            self.assertEqual(ids[:2], ["doc-a-md", "doc-b-md"])
            self.assertTrue(ids[2].startswith("url-") and ids[3].startswith("url-") and ids[2] != ids[3])
            self.assertEqual(ids[4:], ["pdf-p001-002", "pdf-p003-004", "pdf-p005"])
            self.assertEqual(cl.items[0].target, str(proj / "a.md"))

    def test_pdf_checks_existence_even_with_explicit_page_count(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = root / "missing_pdf.toml"
            cfg.write_text(
                '[[generators]]\ntype = "pdf_pages"\npdf = "missing.pdf"\npage_count = 5\ncheck = "Check {page_label}"\n',
                encoding="utf-8",
            )
            with self.assertRaises(cr.ChecklistError):
                cr.load_checklist(cfg)

            pdf = root / "book.pdf"
            pdf.write_bytes(b"%PDF-1.4\n1 0 obj << /Type /Pages /Count 5 >> endobj\n")
            with mock.patch("shutil.which", return_value=None):
                with self.assertRaises(cr.ChecklistError):
                    cr.detect_pdf_page_count(pdf)

    def test_config_validation_ids_modes_and_custom_cmd_preflight(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            for bad_id in ("../escape", "a/b", "/abs", ".."):
                cfg = root / "bad_id.toml"
                cfg.write_text(
                    f'[[items]]\nid = {json.dumps(bad_id)}\ntitle = "T"\ncheck = "C"\n',
                    encoding="utf-8",
                )
                with self.assertRaises(cr.ChecklistError):
                    cr.load_checklist(cfg)

            (root / "a.md").write_text("hi", encoding="utf-8")
            bad_gen = root / "bad_gen.toml"
            bad_gen.write_text(
                '[[generators]]\ntype = "glob"\npattern = "*.md"\nmode = "readonly"\ncheck = "C"\n',
                encoding="utf-8",
            )
            with self.assertRaises(cr.ChecklistError):
                cr.load_checklist(bad_gen)

            bad_custom = root / "bad_custom.toml"
            bad_custom.write_text(
                '[[items]]\nid = "x"\ntitle = "T"\ncheck = "C"\nrunner = "custom"\n',
                encoding="utf-8",
            )
            with self.assertRaises(cr.ChecklistError):
                cr.load_checklist(bad_custom)

            # Preflight catches bad placeholder in custom_cmd during load_checklist.
            bad_placeholder = root / "bad_ph.toml"
            bad_placeholder.write_text(
                '[defaults]\nrunner = "custom"\ncustom_cmd = ["echo", "{nonexistent}"]\n'
                '[[items]]\nid = "x"\ntitle = "T"\ncheck = "C"\n',
                encoding="utf-8",
            )
            with self.assertRaises(cr.ChecklistError):
                cr.load_checklist(bad_placeholder)

            bad_int = root / "bad_int.toml"
            bad_int.write_text(
                '[defaults]\nretries = "two"\n[[items]]\nid = "x"\ntitle = "T"\ncheck = "C"\n',
                encoding="utf-8",
            )
            with self.assertRaises(cr.ChecklistError):
                cr.load_checklist(bad_int)

            # Reject unknown/misspelled keys at defaults, item, and generator levels.
            bad_key_def = root / "bad_key_def.toml"
            bad_key_def.write_text(
                '[defaults]\ntimeout = 60\n[[items]]\nid = "x"\ntitle = "T"\ncheck = "C"\n',
                encoding="utf-8",
            )
            with self.assertRaises(cr.ChecklistError):
                cr.load_checklist(bad_key_def)

            bad_key_item = root / "bad_key_item.toml"
            bad_key_item.write_text(
                '[[items]]\nid = "x"\ntitle = "T"\ncheck = "C"\nevidence_req = "typo"\n',
                encoding="utf-8",
            )
            with self.assertRaises(cr.ChecklistError):
                cr.load_checklist(bad_key_item)

    def test_command_builders_stdin_and_skip_git_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p_file, s_file, o_file = root / "p.txt", root / "s.json", root / "o.json"

            # Claude passes prompt via stdin so variadic --allowedTools cannot swallow it.
            cmd, stdin_val = cr.build_runner_command(
                "claude",
                prompt="hello",
                prompt_file=p_file,
                schema_file=s_file,
                output_file=o_file,
                working_dir=root,
                model="",
                effort="",
                mode="read-only",
                allowed_tools=["Read", "Grep", "Bash(node *)"],
                item_id="i1",
                custom_cmd=[],
            )
            self.assertEqual(stdin_val, "hello")
            self.assertNotIn("hello", cmd)
            self.assertIn("dontAsk", cmd)
            self.assertIn("--allowedTools", cmd)
            self.assertIn("Read,Grep,Bash(node *)", cmd)
            self.assertIn("--disallowedTools", cmd)
            self.assertIn("Edit,Write,NotebookEdit", cmd)

            # Codex includes --skip-git-repo-check so non-git PDF folders work.
            cmd_codex, stdin_codex = cr.build_runner_command(
                "codex",
                prompt="hello",
                prompt_file=p_file,
                schema_file=s_file,
                output_file=o_file,
                working_dir=root,
                model="gpt-6.3-astra",
                effort="medium",
                mode="edit",
                allowed_tools=[],
                item_id="i1",
                custom_cmd=[],
            )
            self.assertEqual(stdin_codex, "hello")
            self.assertIn("--skip-git-repo-check", cmd_codex)
            self.assertIn("workspace-write", cmd_codex)
            self.assertIn("--output-schema", cmd_codex)

            # Agy takes the prompt as the value of --print, last.
            cmd_agy, stdin_agy = cr.build_runner_command(
                "agy",
                prompt="hello",
                prompt_file=p_file,
                schema_file=s_file,
                output_file=o_file,
                working_dir=root,
                model="gemini-4-neon",
                effort="high",
                mode="read-only",
                allowed_tools=[],
                item_id="i1",
                custom_cmd=[],
            )
            self.assertIsNone(stdin_agy)
            self.assertEqual(cmd_agy[-1], "--print=hello")
            self.assertNotIn("-p", cmd_agy)

    def test_end_to_end_resume_stale_only_custom_cmd_and_run_dir_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            trace_file = root / "trace.log"
            mock_agent = root / "mock_agent.py"
            mock_agent.write_text(
                f"""#!/usr/bin/env python3
import json, sys
from pathlib import Path
item_id, out_path, tag = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
trace = Path({str(trace_file)!r})
calls = trace.read_text().splitlines() if trace.exists() else []
calls.append(f"{{item_id}}:{{tag}}")
trace.write_text("\\n".join(calls) + "\\n")
count = sum(1 for c in calls if c.startswith(item_id + ":"))
if item_id == "item-2" and count == 1:
    print("attempt 1 malformed stdout")
    sys.exit(0)
status = "FAIL" if item_id == "item-3" and count == 1 else "PASS"
payload = json.dumps({{
    "item_id": item_id,
    "done": True,
    "status": status,
    "summary": f"Checked {{item_id}} ({{tag}})",
    "evidence": f"Verified {{item_id}}",
    "findings": [{{"location": "p.1", "issue": "typo", "severity": "low", "suggestion": "fix"}}] if status == "FAIL" else [],
    "actions_taken": [],
}})
if item_id == "item-1":
    out_path.write_text(payload, encoding="utf-8")
else:
    print(payload)
""",
                encoding="utf-8",
            )

            def write_cfg(check1: str, check2: str = "Check 2", tag: str = "v1") -> Path:
                cfg = root / "checks.toml"
                cfg.write_text(
                    f"""
name = "E2E Mock"
[defaults]
runner = "custom"
retries = 1
custom_cmd = [{json.dumps(sys.executable)}, {json.dumps(str(mock_agent))}, "{{item_id}}", "{{output_file}}", {json.dumps(tag)}]

[[items]]
id = "item-1"
title = "First | with pipe"
check = {json.dumps(check1)}

[[items]]
id = "item-2"
title = "Second"
check = {json.dumps(check2)}

[[items]]
id = "item-3"
title = "Third"
check = "Check 3"
""",
                    encoding="utf-8",
                )
                return cfg

            cfg = write_cfg("Check 1 v1")
            run_dir = root / "run1"

            # Dry-run creates no run directory.
            self.assertEqual(cr.main(["run", str(cfg), "--run-dir", str(run_dir), "--dry-run"]), 0)
            self.assertFalse(run_dir.exists())

            # --only leaves other items PENDING -> exit code 3.
            self.assertEqual(cr.main(["run", str(cfg), "--run-dir", str(run_dir), "--only", "item-1"]), 3)
            self.assertEqual(trace_file.read_text().splitlines(), ["item-1:v1"])

            # Fresh run against an occupied --run-dir is rejected (preserves existing state).
            self.assertEqual(cr.main(["run", str(cfg), "--run-dir", str(run_dir)]), 1)
            # Passing both --run-dir and --resume is rejected.
            self.assertEqual(cr.main(["run", str(cfg), "--run-dir", str(run_dir), "--resume", str(run_dir)]), 1)

            # Resume runs item-2 (retries once, appends both attempts) and item-3 (FAIL -> exit 2).
            self.assertEqual(cr.main(["run", str(cfg), "--resume", str(run_dir)]), 2)
            self.assertEqual(trace_file.read_text().splitlines(), ["item-1:v1", "item-2:v1", "item-2:v1", "item-3:v1"])
            item2_log = (run_dir / "items" / "item-2.log").read_text(encoding="utf-8")
            self.assertIn("Attempt 1", item2_log)
            self.assertIn("Attempt 2", item2_log)

            # Complete item-3 so all 3 are PASS (exit 0).
            self.assertEqual(cr.main(["run", str(cfg), "--resume", str(run_dir), "--rerun-failed"]), 0)
            report = (run_dir / "report.md").read_text(encoding="utf-8")
            self.assertIn("First \\| with pipe", report)

            # Edit item-2, then resume with --only item-1 -> item-2 is invalidated as PENDING -> MUST exit 3, NOT 0!
            write_cfg("Check 1 v1", check2="Check 2 edited")
            self.assertEqual(cr.main(["run", str(cfg), "--resume", str(run_dir), "--only", "item-1"]), 3)

            # Change custom_cmd (tag v1 -> v2) -> invalidates ALL items and reruns them all -> exit 0!
            write_cfg("Check 1 v1", check2="Check 2 edited", tag="v2")
            self.assertEqual(cr.main(["run", str(cfg), "--resume", str(run_dir)]), 0)
            self.assertEqual(trace_file.read_text().splitlines()[-3:], ["item-1:v2", "item-2:v2", "item-3:v2"])

            # Resume preserves saved CLI overrides (--model m1) without re-typing them,
            # and overriding --model with --only only reruns the selected item without wiping others.
            run_ov = root / "run_ov"
            trace_file.unlink()
            self.assertEqual(cr.main(["run", str(cfg), "--model", "m1", "--run-dir", str(run_ov), "--only", "item-1"]), 3)
            self.assertEqual(trace_file.read_text().splitlines(), ["item-1:v2"])
            # Resume with NO --model flag must skip item-1 (reusing saved m1) and run item-2 (PASS) & item-3 (FAIL -> exit 2).
            self.assertEqual(cr.main(["run", str(cfg), "--resume", str(run_ov)]), 2)
            self.assertEqual(trace_file.read_text().splitlines(), ["item-1:v2", "item-2:v2", "item-2:v2", "item-3:v2"])
            # Resume with --only item-3 --model m2 reruns ONLY item-3 (now PASS) and keeps item-1 & item-2 PASS (exit 0).
            self.assertEqual(cr.main(["run", str(cfg), "--resume", str(run_ov), "--only", "item-3", "--model", "m2"]), 0)
            self.assertEqual(trace_file.read_text().splitlines(), ["item-1:v2", "item-2:v2", "item-2:v2", "item-3:v2", "item-3:v2"])

    def test_halt_on_unresolved_error_timeout_and_init(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # init copies directly from examples/*.toml
            out_toml = root / "starter.toml"
            self.assertEqual(cr.main(["init", str(out_toml), "--template", "audit"]), 0)
            self.assertTrue(out_toml.is_file())

            trace_file = root / "trace.log"
            bad_agent = root / "bad_agent.py"
            bad_agent.write_text(
                f"""#!/usr/bin/env python3
import sys, time
from pathlib import Path
item_id = sys.argv[1]
trace = Path({str(trace_file)!r})
calls = trace.read_text().splitlines() if trace.exists() else []
calls.append(item_id)
trace.write_text("\\n".join(calls) + "\\n")
if item_id == "slow":
    time.sleep(5)
print("garbage")
""",
                encoding="utf-8",
            )
            cfg = root / "err.toml"
            cfg.write_text(
                f"""
name = "Halt On Error"
[defaults]
runner = "custom"
retries = 0
timeout_seconds = 1
custom_cmd = [{json.dumps(sys.executable)}, {json.dumps(str(bad_agent))}, "{{item_id}}"]

[[items]]
id = "slow"
title = "Times out"
check = "Check slow"

[[items]]
id = "never-reached"
title = "Must not run after error"
check = "Check 2"
""",
                encoding="utf-8",
            )
            run_dir = root / "run_err"
            self.assertEqual(cr.main(["run", str(cfg), "--run-dir", str(run_dir)]), 1)
            self.assertEqual(trace_file.read_text().splitlines(), ["slow"])
            state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["results"]["slow"]["status"], "ERROR")
            self.assertEqual(state["results"]["slow"]["attempts"], 1)

    def test_timeout_kills_process_tree_and_first_item_is_resumable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            marker = root / "leaked_child.txt"
            # Mock runner exits promptly on SIGTERM while its child IGNORES SIGTERM and tries to write after 2.2s.
            spawner = root / "spawner.py"
            spawner.write_text(
                f"""#!/usr/bin/env python3
import signal, subprocess, sys, time
signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
subprocess.Popen([
    sys.executable, "-c",
    "import signal, time; from pathlib import Path; "
    "signal.signal(signal.SIGTERM, signal.SIG_IGN); "
    "time.sleep(2.2); Path({str(marker)!r}).write_text('LEAKED')"
])
time.sleep(5)
""",
                encoding="utf-8",
            )
            cfg = root / "tree.toml"
            cfg.write_text(
                f"""
name = "Process Tree Test"
[defaults]
runner = "custom"
retries = 0
timeout_seconds = 1
custom_cmd = [{json.dumps(sys.executable)}, {json.dumps(str(spawner))}]

[[items]]
id = "item-1"
title = "Spawns SIGTERM-ignoring child"
check = "Check 1"
""",
                encoding="utf-8",
            )
            run_dir = root / "run_tree"
            self.assertEqual(cr.main(["run", str(cfg), "--run-dir", str(run_dir)]), 1)
            import time
            time.sleep(2.5)
            self.assertFalse(marker.exists(), "SIGTERM-ignoring child survived process-group kill!")

            # Initial state.json is persisted before item 1 runs, and KeyboardInterrupt exits cleanly with 130.
            run_int = root / "run_int"
            with mock.patch.object(cr, "_run_subagent_process", side_effect=KeyboardInterrupt):
                self.assertEqual(cr.main(["run", str(cfg), "--run-dir", str(run_int)]), 130)
            self.assertTrue((run_int / "state.json").is_file())
            self.assertTrue((run_int / "report.md").is_file())
            self.assertFalse((run_int / ".lock").exists())

            # Active PID lock blocks a concurrent resume on the same run directory.
            (run_int / ".lock").write_text(f"{os.getpid()}\n", encoding="utf-8")
            self.assertEqual(cr.main(["run", str(cfg), "--resume", str(run_int)]), 1)
            (run_int / ".lock").unlink()

    def test_context_post_items_exclude_verify_cmd_stop_on_blocked_and_edit_retries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "src").mkdir()
            (root / "src" / "a.ts").write_text("export const a = 1;\n", encoding="utf-8")
            (root / "src" / "a.test.ts").write_text("test();\n", encoding="utf-8")
            (root / "src" / "b.ts").write_text("export const b = 2;\n", encoding="utf-8")

            # Close-match hint when author writes 'title' instead of 'title_template' in generator.
            bad_gen = root / "bad_title.toml"
            bad_gen.write_text(
                '[[generators]]\ntype = "glob"\npattern = "src/*.ts"\ntitle = "Oops"\ncheck = "C"\n',
                encoding="utf-8",
            )
            with self.assertRaises(cr.ChecklistError) as cm:
                cr.load_checklist(bad_gen)
            self.assertIn("title_template", str(cm.exception))

            # Mock runner that inspects prompt file and returns FIXED for a.ts, PASS for b.ts, NEEDS_USER for post item.
            trace_file = root / "trace.log"
            mock_agent = root / "mock_agent.py"
            mock_agent.write_text(
                f"""#!/usr/bin/env python3
import json, sys
from pathlib import Path
item_id, prompt_file = sys.argv[1], Path(sys.argv[2])
prompt = prompt_file.read_text(encoding="utf-8")
trace = Path({str(trace_file)!r})
calls = trace.read_text().splitlines() if trace.exists() else []
calls.append(item_id)
trace.write_text("\\n".join(calls) + "\\n")
if item_id == "mig-src-a-ts":
    assert "SHARED RULE XYZ" in prompt
    status = "FIXED"
elif item_id == "post-check":
    assert "report.md" in prompt and "state.json" in prompt
    status = "NEEDS_USER"
elif item_id == "prereq-blocked":
    status = "NEEDS_USER"
elif item_id == "edit-err":
    print("broken output")
    sys.exit(0)
else:
    status = "PASS"
print(json.dumps({{
    "item_id": item_id,
    "done": True,
    "status": status,
    "summary": f"Done {{item_id}}",
    "evidence": f"Evidence {{item_id}}",
    "findings": [],
    "actions_taken": [],
}}))
""",
                encoding="utf-8",
            )

            # 1) Test glob exclude, stable path IDs, shared context, verify_cmd (fail on b.ts), post_items, and Actionable Findings.
            cfg = root / "batch.toml"
            cfg.write_text(
                f"""
name = "Batch Features"
context = "SHARED RULE XYZ"

[defaults]
runner = "custom"
mode = "edit"
custom_cmd = [{json.dumps(sys.executable)}, {json.dumps(str(mock_agent))}, "{{item_id}}", "{{prompt_file}}"]

[[generators]]
type = "glob"
id_prefix = "mig"
pattern = "src/*.ts"
exclude = ["**/*.test.ts"]
title_template = "Migrate {{path}}"
check = "Migrate {{path}}"
verify_cmd = [{json.dumps(sys.executable)}, "-c", "import sys; sys.exit(0 if '{{name}}' == 'a.ts' else 1)"]

[[post_items]]
id = "post-check"
title = "Final integration"
mode = "read-only"
check = "Check report"
""",
                encoding="utf-8",
            )
            cl = cr.load_checklist(cfg)
            # a.test.ts excluded; post-check comes AFTER generated items; edit mode defaults retries to 0.
            self.assertEqual([i.id for i in cl.items], ["mig-src-a-ts", "mig-src-b-ts", "post-check"])
            self.assertEqual(cl.defaults.retries, 0)

            run_dir = root / "run_batch"
            # b.ts fails verify_cmd -> FAIL, post-check -> NEEDS_USER => exit 2.
            self.assertEqual(cr.main(["run", str(cfg), "--run-dir", str(run_dir)]), 2)
            state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["results"]["mig-src-a-ts"]["status"], "FIXED")
            self.assertEqual(state["results"]["mig-src-b-ts"]["status"], "FAIL")
            self.assertIn("verify_cmd failed", state["results"]["mig-src-b-ts"]["summary"])
            self.assertEqual(state["results"]["post-check"]["status"], "NEEDS_USER")
            report = (run_dir / "report.md").read_text(encoding="utf-8")
            self.assertIn("## Actionable Findings", report)
            self.assertIn("[HIGH] `mig-src-b-ts` (FAIL)", report)

            # 2) Test --stop-on-blocked halts before subsequent item (exit 3) and edit mode defaults to 0 retries.
            cfg_blk = root / "blocked.toml"
            cfg_blk.write_text(
                f"""
name = "Blocked And Edit Retries"
[defaults]
runner = "custom"
mode = "edit"
stop_on_blocked = true
custom_cmd = [{json.dumps(sys.executable)}, {json.dumps(str(mock_agent))}, "{{item_id}}", "{{prompt_file}}"]

[[items]]
id = "prereq-blocked"
title = "Prerequisite"
check = "Needs user"

[[items]]
id = "after-blocked"
title = "Must not run"
check = "Dependent"
""",
                encoding="utf-8",
            )
            trace_file.unlink()
            self.assertEqual(cr.main(["run", str(cfg_blk), "--run-dir", str(root / "run_blk")]), 3)
            self.assertEqual(trace_file.read_text().splitlines(), ["prereq-blocked"])

            # Edit mode without explicit retries runs only 1 attempt on malformed output (retries=0).
            cfg_ed = root / "edit_retry.toml"
            cfg_ed.write_text(
                f"""
name = "Edit Retry Default"
[defaults]
runner = "custom"
mode = "edit"
custom_cmd = [{json.dumps(sys.executable)}, {json.dumps(str(mock_agent))}, "{{item_id}}", "{{prompt_file}}"]

[[items]]
id = "edit-err"
title = "Malformed edit output"
check = "Edit"
""",
                encoding="utf-8",
            )
            trace_file.unlink()
            self.assertEqual(cr.main(["run", str(cfg_ed), "--run-dir", str(root / "run_ed")]), 1)
            self.assertEqual(trace_file.read_text().splitlines(), ["edit-err"])

            # init --template edit copies batch-edit.toml cleanly.
            edit_tpl = root / "starter_edit.toml"
            self.assertEqual(cr.main(["init", str(edit_tpl), "--template", "edit"]), 0)
            self.assertTrue(edit_tpl.is_file())

    def test_resume_stop_policies_post_invalidation_exclude_top_level_and_shell_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            # Top-level exclude matching for **/ patterns documented in SKILL.md and batch-edit.toml.
            (root / "a.ts").write_text("export const a = 1;\n", encoding="utf-8")
            (root / "a.test.ts").write_text("test();\n", encoding="utf-8")
            (root / "dist").mkdir()
            (root / "dist" / "out.ts").write_text("compiled;\n", encoding="utf-8")
            cfg_ex = root / "ex.toml"
            cfg_ex.write_text(
                '[[generators]]\ntype = "glob"\nid_prefix = "f"\npattern = "**/*.ts"\n'
                'exclude = ["**/*.test.ts", "**/dist/**"]\ncheck = "Check {path}"\n',
                encoding="utf-8",
            )
            cl_ex = cr.load_checklist(cfg_ex)
            self.assertEqual([i.id for i in cl_ex.items], ["f-a-ts"])

            # Mock runner supporting stateful PASS/NEEDS_USER transitions + PASS with non-empty findings.
            trace_file = root / "trace.log"
            mock_agent = root / "mock_agent.py"
            mock_agent.write_text(
                f"""#!/usr/bin/env python3
import json, sys
from pathlib import Path
item_id = sys.argv[1]
trace = Path({str(trace_file)!r})
calls = trace.read_text().splitlines() if trace.exists() else []
calls.append(item_id)
trace.write_text("\\n".join(calls) + "\\n")
count = sum(1 for c in calls if c == item_id)
status = "NEEDS_USER" if (item_id == "step-1" and count == 1) else "PASS"
findings = [{{"location": "x:1", "issue": "minor note", "severity": "low", "suggestion": "tidy"}}] if item_id == "step-2" else []
print(json.dumps({{
    "item_id": item_id,
    "done": True,
    "status": status,
    "summary": f"Done {{item_id}} #{{count}}",
    "evidence": f"Evidence {{item_id}}",
    "findings": findings,
    "actions_taken": [],
}}))
""",
                encoding="utf-8",
            )

            cfg = root / "seq.toml"
            cfg.write_text(
                f"""
name = "Sequential + Post + Shell"
[defaults]
runner = "custom"
stop_on_blocked = true
custom_cmd = [{json.dumps(sys.executable)}, {json.dumps(str(mock_agent))}, "{{item_id}}"]

[[items]]
id = "step-1"
title = "Prerequisite"
check = "Check prereq"

[[items]]
id = "step-2"
title = "Dependent"
check = "Check dependent"

[[items]]
id = "shell-ok"
title = "Deterministic shell check"
runner = "shell"
verify_cmd = [{json.dumps(sys.executable)}, "-c", "print('shell-ok-out')"]

[[post_items]]
id = "post-final"
title = "Final synthesis"
mode = "read-only"
check = "Synthesize"
""",
                encoding="utf-8",
            )
            # CLI --runner and --mode edit must not clobber per-item runner="shell" or mode="read-only".
            cl_seq = cr.load_checklist(cfg)
            shell_item = next(i for i in cl_seq.items if i.id == "shell-ok")
            post_item = next(i for i in cl_seq.items if i.id == "post-final")
            eff_shell_runner, _, _, _, _, _, _ = cr._effective_item_settings(
                {"runner": "codex", "mode": "edit"}, cl_seq, shell_item
            )
            _, _, _, eff_post_mode, _, _, _ = cr._effective_item_settings(
                {"runner": "codex", "mode": "edit"}, cl_seq, post_item
            )
            self.assertEqual(eff_shell_runner, "shell")
            self.assertEqual(eff_post_mode, "read-only")
            run_dir = root / "run_seq"
            # Run 1: step-1 returns NEEDS_USER -> stops early (exit 3), step-2 does not run.
            self.assertEqual(cr.main(["run", str(cfg), "--run-dir", str(run_dir)]), 3)
            self.assertEqual(trace_file.read_text().splitlines(), ["step-1"])

            # Plain --resume MUST NOT bypass unresolved NEEDS_USER prerequisite -> still exit 3!
            self.assertEqual(cr.main(["run", str(cfg), "--resume", str(run_dir)]), 3)
            self.assertEqual(trace_file.read_text().splitlines(), ["step-1"])

            # --resume --rerun-failed resolves step-1 -> runs step-2, shell-ok (zero LLM call), post-final -> exit 0!
            self.assertEqual(cr.main(["run", str(cfg), "--resume", str(run_dir), "--rerun-failed"]), 0)
            self.assertEqual(trace_file.read_text().splitlines(), ["step-1", "step-1", "step-2", "post-final"])
            report = (run_dir / "report.md").read_text(encoding="utf-8")
            # PASS item with non-empty findings still surfaces in Actionable Findings.
            self.assertIn("## Actionable Findings", report)
            self.assertIn("[LOW] `step-2` (PASS)", report)
            state = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["results"]["shell-ok"]["runner"], "shell")
            self.assertEqual(state["results"]["shell-ok"]["status"], "PASS")

            # Rerun step-1 with --only step-1 -> MUST invalidate cached post-final so exit is 3 (incomplete)!
            self.assertEqual(cr.main(["run", str(cfg), "--resume", str(run_dir), "--only", "step-1", "--model", "m2"]), 3)
            state2 = json.loads((run_dir / "state.json").read_text(encoding="utf-8"))
            self.assertNotIn("post-final", state2["results"])

            # Plain --resume now refreshes post-final and returns 0.
            self.assertEqual(cr.main(["run", str(cfg), "--resume", str(run_dir)]), 0)
            self.assertEqual(trace_file.read_text().splitlines()[-1], "post-final")

    def test_tasks_shared_sessions_and_claude_resume_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            p_file, s_file, o_file = root / "p.txt", root / "s.json", root / "o.json"
            # Verify claude argv uses --session-id on start and --resume on follow-up (without --no-session-persistence).
            cmd_new, _ = cr.build_runner_command(
                "claude",
                prompt="hi",
                prompt_file=p_file,
                schema_file=s_file,
                output_file=o_file,
                working_dir=root,
                model="",
                effort="",
                mode="read-only",
                allowed_tools=[],
                item_id="a1",
                custom_cmd=[],
                session_id="11111111-1111-4111-8111-111111111111",
                session_resume=False,
            )
            self.assertIn("--session-id", cmd_new)
            self.assertNotIn("--no-session-persistence", cmd_new)
            cmd_res, _ = cr.build_runner_command(
                "claude",
                prompt="hi2",
                prompt_file=p_file,
                schema_file=s_file,
                output_file=o_file,
                working_dir=root,
                model="",
                effort="",
                mode="read-only",
                allowed_tools=[],
                item_id="a2",
                custom_cmd=[],
                session_id="11111111-1111-4111-8111-111111111111",
                session_resume=True,
            )
            self.assertIn("--resume", cmd_res)
            self.assertNotIn("--session-id", cmd_res)
            self.assertNotIn("--no-session-persistence", cmd_res)

            # E2E with 2 shared tasks: Task A (2 items -> same session_id, new then resume), Task B (1 item -> new session_id).
            trace_file = root / "sessions.log"
            mock_agent = root / "mock_sess.py"
            mock_agent.write_text(
                f"""#!/usr/bin/env python3
import json, sys
from pathlib import Path
item_id, sid, res = sys.argv[1], sys.argv[2], sys.argv[3]
trace = Path({str(trace_file)!r})
rows = trace.read_text().splitlines() if trace.exists() else []
rows.append(f"{{item_id}}|{{sid}}|{{res}}")
trace.write_text("\\n".join(rows) + "\\n")
print(json.dumps({{
    "item_id": item_id,
    "done": True,
    "status": "PASS",
    "summary": f"Checked {{item_id}}",
    "evidence": f"Session {{sid}} resume={{res}}",
    "findings": [],
    "actions_taken": [],
}}))
""",
                encoding="utf-8",
            )
            cfg = root / "tasks.toml"
            cfg.write_text(
                f"""
name = "Grouped Shared Tasks"
[defaults]
runner = "custom"
custom_cmd = [{json.dumps(sys.executable)}, {json.dumps(str(mock_agent))}, "{{item_id}}", "{{session_id}}", "{{session_resume}}"]

[[tasks]]
id = "task-a"
title = "Task A"
session = "shared"

[[tasks.items]]
id = "a-1"
title = "A item 1"
check = "Check A1"

[[tasks.items]]
id = "a-2"
title = "A item 2"
check = "Check A2"

[[tasks]]
id = "task-b"
title = "Task B"
session = "shared"

[[tasks.items]]
id = "b-1"
title = "B item 1"
check = "Check B1"
""",
                encoding="utf-8",
            )
            run_dir = root / "run_tasks"
            self.assertEqual(cr.main(["run", str(cfg), "--run-dir", str(run_dir)]), 0)
            lines = [ln.split("|") for ln in trace_file.read_text().splitlines()]
            self.assertEqual(len(lines), 3)
            self.assertEqual((lines[0][0], lines[0][2]), ("a-1", "false"))
            self.assertEqual((lines[1][0], lines[1][2]), ("a-2", "true"))
            self.assertEqual(lines[0][1], lines[1][1])  # Task A shares one session
            self.assertEqual((lines[2][0], lines[2][2]), ("b-1", "false"))
            self.assertNotEqual(lines[0][1], lines[2][1])  # Task B gets a fresh session

            # Editing one item of a shared task reruns the whole task in a new session on --resume.
            cfg.write_text(cfg.read_text().replace('check = "Check A2"', 'check = "Check A2 edited"'), encoding="utf-8")
            trace_file.unlink()
            self.assertEqual(cr.main(["run", str(cfg), "--resume", str(run_dir)]), 0)
            rerun = [ln.split("|") for ln in trace_file.read_text().splitlines()]
            self.assertEqual([(r[0], r[2]) for r in rerun], [("a-1", "false"), ("a-2", "true")])
            self.assertNotEqual(rerun[0][1], lines[0][1])

    def test_generality_sessions_records_and_status_contract(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            # DONE is a success status; FIXED is rejected in read-only mode.
            base = {"item_id": "x", "done": True, "status": "DONE", "summary": "s", "evidence": "e",
                    "findings": [], "actions_taken": []}
            self.assertEqual(cr.validate_result(base, "x", "read-only")["status"], "DONE")
            with self.assertRaises(ValueError):
                cr.validate_result({**base, "status": "FIXED"}, "x", "read-only")
            self.assertEqual(cr.validate_result({**base, "status": "FIXED"}, "x", "edit")["status"], "FIXED")

            # Tasks default to fresh sessions.
            cfg = root / "fresh.toml"
            cfg.write_text('[defaults]\nrunner = "codex"\n[[tasks]]\nid = "t"\n[[tasks.items]]\nid = "a"\ntitle = "A"\ncheck = "c"\n', encoding="utf-8")
            cl = cr.load_checklist(cfg)
            self.assertEqual(cl.items[0].session_mode, "fresh")

            # Shared sessions on a runner that cannot resume fail at load time (list), not mid-run.
            bad = root / "shared_codex.toml"
            bad.write_text('[defaults]\nrunner = "codex"\n[[tasks]]\nid = "t"\nsession = "shared"\n[[tasks.items]]\nid = "a"\ntitle = "A"\ncheck = "c"\n', encoding="utf-8")
            with self.assertRaises(cr.ChecklistError):
                cr.load_checklist(bad)
            # ...and a CLI --runner override is caught by --dry-run too.
            ok = root / "shared_claude.toml"
            ok.write_text('[defaults]\nrunner = "claude"\n[[tasks]]\nid = "t"\nsession = "shared"\n[[tasks.items]]\nid = "a"\ntitle = "A"\ncheck = "c"\n', encoding="utf-8")
            self.assertEqual(cr.main(["run", str(ok), "--dry-run"]), 0)
            self.assertEqual(cr.main(["run", str(ok), "--dry-run", "--runner", "agy"]), 1)

            # Shell tasks and shell generators do not need a 'check' instruction.
            (root / "a.txt").write_text("x", encoding="utf-8")
            sh = root / "shell_task.toml"
            sh.write_text(
                '[[tasks]]\nid = "t"\nrunner = "shell"\n[[tasks.items]]\nid = "s1"\ntitle = "S1"\nverify_cmd = ["true"]\n'
                '[[generators]]\ntype = "glob"\npattern = "*.txt"\nrunner = "shell"\nverify_cmd = ["test", "-f", "{abs_path}"]\n',
                encoding="utf-8",
            )
            self.assertEqual(len(cr.load_checklist(sh).items), 2)

            # records generator: CSV with id_field, JSONL with content-derived IDs and {record[...]} placeholders.
            (root / "rows.csv").write_text("sku,price\nA-1,10\nB 2,20\n", encoding="utf-8")
            (root / "rows.jsonl").write_text('{"name": "alpha", "n": 1}\n\n{"name": "beta", "n": 2}\n', encoding="utf-8")
            rec = root / "records.toml"
            rec.write_text(
                '[[generators]]\ntype = "records"\nfile = "rows.csv"\nid_field = "sku"\nid_prefix = "sku"\n'
                'title_template = "Price {record[sku]}"\ncheck = "Confirm {record[sku]} costs {record[price]}."\n'
                '[[generators]]\ntype = "records"\nfile = "rows.jsonl"\nid_prefix = "r"\ncheck = "Process {record_json}"\n',
                encoding="utf-8",
            )
            items = cr.load_checklist(rec).items
            self.assertEqual([i.id for i in items[:2]], ["sku-A-1", "sku-B-2"])
            self.assertEqual(items[0].check, "Confirm A-1 costs 10.")
            self.assertEqual(len(items), 4)
            self.assertTrue(items[2].id.startswith("r-alpha-"))
            self.assertIn('"name": "alpha"', items[2].check)

            # lines generator keeps '#' lines when ignore_comments = false.
            (root / "issues.txt").write_text("#123\nplain\n", encoding="utf-8")
            ln = root / "lines.toml"
            ln.write_text('[[generators]]\ntype = "lines"\nfile = "issues.txt"\nignore_comments = false\ncheck = "Look at {line}"\n', encoding="utf-8")
            self.assertEqual(len(cr.load_checklist(ln).items), 2)
            ln.write_text('[[generators]]\ntype = "lines"\nfile = "issues.txt"\ncheck = "Look at {line}"\n', encoding="utf-8")
            self.assertEqual(len(cr.load_checklist(ln).items), 1)

    def test_work_items_defaults_records_edge_cases_and_init_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            # 'instructions' is an alias for 'check'; default action follows the mode.
            cfg = root / "work.toml"
            cfg.write_text('[defaults]\nmode = "edit"\n[[items]]\nid = "w"\ntitle = "W"\ninstructions = "Write x."\n', encoding="utf-8")
            cl = cr.load_checklist(cfg)
            prompt = cr.build_item_prompt(cl, cl.items[0], 1, 1, "edit")
            self.assertIn("Do not restart supervision", prompt)
            self.assertIn("Write x.", prompt)
            self.assertNotIn("Do not modify files", prompt)
            self.assertIn("Do not modify files", cr.build_item_prompt(cl, cl.items[0], 1, 1, "read-only"))
            cfg.write_text('[[items]]\nid = "w"\ntitle = "W"\ncheck = "a"\ninstructions = "b"\n', encoding="utf-8")
            with self.assertRaises(cr.ChecklistError):
                cr.load_checklist(cfg)

            # records: BOM CSV, ragged rows and duplicate id_field values.
            gen = '[[generators]]\ntype = "records"\nfile = "r.csv"\nid_field = "sku"\ncheck = "{record[sku]}"\n'
            rec = root / "rec.toml"
            rec.write_text(gen, encoding="utf-8")
            (root / "r.csv").write_text("\ufeffsku,price\nA,1\n", encoding="utf-8")
            self.assertEqual(cr.load_checklist(rec).items[0].check, "A")
            (root / "r.csv").write_text("sku,price\nA,1,extra\n", encoding="utf-8")
            with self.assertRaises(cr.ChecklistError):
                cr.load_checklist(rec)
            (root / "r.csv").write_text("sku,price\nA,1\nA,2\n", encoding="utf-8")
            with self.assertRaises(cr.ChecklistError):
                cr.load_checklist(rec)

            # Distinct id_field values that slug alike stay distinct; '.' is kept.
            (root / "r.csv").write_text("sku,price\n1.1,1\n1 1,2\n" + "u" * 50 + "a,3\n" + "u" * 50 + "b,4\n", encoding="utf-8")
            ids = [i.id for i in cr.load_checklist(rec).items]
            self.assertEqual(len(set(ids)), 4)
            self.assertEqual(ids[0], "gen1-1.1")

            # init --runner custom yields a loadable checklist with a custom_cmd stub.
            cust = root / "cust.toml"
            self.assertEqual(cr.main(["init", str(cust), "--template", "basic", "--runner", "custom"]), 0)
            self.assertEqual(cr.load_checklist(cust).defaults.runner, "custom")

            # --dry-run --runner shell catches items without verify_cmd.
            plain = root / "plain.toml"
            plain.write_text('[[items]]\nid = "a"\ntitle = "A"\ncheck = "c"\n', encoding="utf-8")
            self.assertEqual(cr.main(["run", str(plain), "--dry-run", "--runner", "shell"]), 1)

            # A verify_cmd that cannot launch is an ERROR that halts the run, not a FAIL.
            agent = root / "agent.py"
            agent.write_text(
                "import json, sys\nprint(json.dumps({'item_id': sys.argv[1], 'done': True, 'status': 'PASS', "
                "'summary': 's', 'evidence': 'e', 'findings': [], 'actions_taken': []}))\n",
                encoding="utf-8",
            )
            vc = root / "vc.toml"
            vc.write_text(
                f'[defaults]\nrunner = "custom"\ncustom_cmd = [{json.dumps(sys.executable)}, {json.dumps(str(agent))}, "{{item_id}}"]\n'
                '[[items]]\nid = "a"\ntitle = "A"\ncheck = "c"\nverify_cmd = ["definitely-not-a-real-command-xyz"]\n'
                '[[items]]\nid = "b"\ntitle = "B"\ncheck = "c"\n',
                encoding="utf-8",
            )
            run_dir = root / "run_vc"
            self.assertEqual(cr.main(["run", str(vc), "--run-dir", str(run_dir)]), 1)
            state = json.loads((run_dir / "state.json").read_text())
            self.assertEqual(state["results"]["a"]["status"], "ERROR")
            self.assertNotIn("b", state["results"])

            # init --runner retargets every template and keeps it loadable as TOML.
            import tomllib
            for tpl in cr.TEMPLATE_FILES:
                out = root / f"init-{tpl}.toml"
                self.assertEqual(cr.main(["init", str(out), "--template", tpl, "--runner", "codex"]), 0)
                data = tomllib.loads(out.read_text(encoding="utf-8"))
                self.assertEqual(data["defaults"]["runner"], "codex")
                self.assertNotIn("allowed_tools", data["defaults"])

    def test_sigterm_run_dir_placeholder_runner_args_and_shared_rerun(self) -> None:
        import signal as _signal
        import subprocess as _sp
        import time as _time
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            # runner_args are appended to codex/agy/claude argv and change the item hash.
            common = dict(prompt="p", prompt_file=root / "items" / "p.txt", schema_file=root / "s.json",
                          output_file=root / "o.json", working_dir=root, model="", effort="", mode="read-only",
                          allowed_tools=[], item_id="a", custom_cmd=[])
            codex_cmd, _ = cr.build_runner_command("codex", runner_args=["-c", "sandbox_workspace_write.network_access=true"], **common)
            self.assertEqual(codex_cmd[-1], "-")
            self.assertIn("sandbox_workspace_write.network_access=true", codex_cmd)
            agy_cmd, _ = cr.build_runner_command("agy", runner_args=["--x"], **common)
            self.assertLess(agy_cmd.index("--x"), agy_cmd.index("--print=p"))

            # {run_dir} binds at run time: a stale file outside this run cannot satisfy verify_cmd.
            lazy = root / "lazy.py"
            lazy.write_text(
                "import json, sys\nprint(json.dumps({'item_id': sys.argv[1], 'done': True, 'status': 'DONE', "
                "'summary': 's', 'evidence': 'e', 'findings': [], 'actions_taken': []}))\n",
                encoding="utf-8",
            )
            (root / "outputs").mkdir()
            (root / "outputs" / "a.md").write_text("old", encoding="utf-8")
            cfg = root / "rd.toml"
            cfg.write_text(
                f'[defaults]\nrunner = "custom"\ncustom_cmd = [{json.dumps(sys.executable)}, {json.dumps(str(lazy))}, "{{item_id}}"]\n'
                '[[items]]\nid = "a"\ntitle = "A"\ninstructions = "Write {run_dir}/outputs/a.md"\n'
                'verify_cmd = ["test", "-s", "{run_dir}/outputs/{item_id}.md"]\n',
                encoding="utf-8",
            )
            run_dir = root / "run_rd"
            self.assertEqual(cr.main(["run", str(cfg), "--run-dir", str(run_dir)]), 2)
            self.assertIn(str(run_dir), (run_dir / "items" / "a.prompt.txt").read_text())

            # Explicit items bind {item_id} in their text like verify_cmd does.
            prompt_text = (run_dir / "items" / "a.prompt.txt").read_text()
            self.assertIn(f"{run_dir}/outputs/a.md", prompt_text)
            self.assertNotIn("{item_id}", prompt_text)

            # Default run folder lives under the working directory, not the caller's cwd.
            sub = root / "sub"
            sub.mkdir()
            (sub / "c.toml").write_text(cfg.read_text(), encoding="utf-8")
            old_cwd = os.getcwd()
            try:
                os.chdir(root)
                cr.main(["run", str(sub / "c.toml")])
            finally:
                os.chdir(old_cwd)
            self.assertTrue((sub / ".systematic-runs").is_dir())
            self.assertFalse((root / ".systematic-runs").exists())

            # Shell-default items overridden to an LLM runner are rejected (they have no instructions).
            shd = root / "shd.toml"
            shd.write_text('[defaults]\nrunner = "shell"\n[[items]]\nid = "s1"\ntitle = "S"\nverify_cmd = ["true"]\n', encoding="utf-8")
            self.assertEqual(cr.main(["run", str(shd), "--dry-run"]), 0)
            self.assertEqual(cr.main(["run", str(shd), "--dry-run", "--runner", "codex"]), 1)

            # SIGTERM to a running runner kills the subagent and leaves a resumable state.
            marker = root / "late.txt"
            slow = root / "slow.py"
            slow.write_text(f"import time\ntime.sleep(3)\nopen({str(marker)!r}, 'w').write('x')\n", encoding="utf-8")
            scfg = root / "slow.toml"
            scfg.write_text(
                f'[defaults]\nrunner = "custom"\ntimeout_seconds = 30\ncustom_cmd = [{json.dumps(sys.executable)}, {json.dumps(str(slow))}]\n'
                '[[items]]\nid = "s"\ntitle = "S"\ncheck = "c"\n',
                encoding="utf-8",
            )
            srun = root / "run_sig"
            proc = _sp.Popen([sys.executable, str(SCRIPT_DIR / "check_runner.py"), "run", str(scfg), "--run-dir", str(srun)],
                             stdout=_sp.DEVNULL, stderr=_sp.DEVNULL)
            deadline = _time.monotonic() + 10
            while not (srun / "items" / "s.prompt.txt").exists() and _time.monotonic() < deadline:
                _time.sleep(0.05)
            _time.sleep(0.3)
            proc.send_signal(_signal.SIGTERM)
            self.assertEqual(proc.wait(timeout=10), 130)
            _time.sleep(3.5)
            self.assertFalse(marker.exists())  # the subagent was killed, not orphaned
            self.assertFalse((srun / ".lock").exists())
            self.assertIn("results", json.loads((srun / "state.json").read_text()))


if __name__ == "__main__":
    unittest.main()
