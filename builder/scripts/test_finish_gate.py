import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import finish_gate as gate


class FinishGateTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.target = self.root / "result"
        self.args = SimpleNamespace(check=[sys.executable, "-c",
            "import pathlib, sys; sys.exit(pathlib.Path(sys.argv[1]).read_text() != 'ready')",
            str(self.target)], timeout=10, check_timeout=None, capture_bytes=32768, protect=[], artifact=[], verify_only=False, light=False, no_skills=False,
            review_runner=None, review_model=None, review_effort=None, skip_review_runner=[], effort="")
        self.target.write_text("ready")

    def run_gate(self, agent):
        with patch.object(gate, "agent", side_effect=agent) as calls:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                rc = gate.finish(self.args, self.root)
        return rc, [call.args[0] for call in calls.call_args_list]

    def test_repairs_check_and_review_and_rechecks_current_work(self):
        self.target.write_text("broken")
        calls = []
        def agent(role, instructions, *_):
            calls.append(role)
            if role == "repair":
                self.target.write_text("ready")
                return {"status": "FIXED"}
            if calls.count("review") == 1:
                return {"status": "FAIL", "summary": "Missing label", "evidence": "empty title", "findings": []}
            self.assertIn("Missing label", instructions)
            return {"status": "PASS", "evidence": "verified label", "findings": []}
        self.assertEqual(self.run_gate(agent), (0, ["repair", "review", "repair", "review"]))
        self.assertEqual(len(list(self.root.glob("*/check.log"))), 3)

    def test_claimed_repairs_cannot_pass_a_failing_check(self):
        self.target.write_text("broken")
        self.assertEqual(self.run_gate(lambda *_: {"status": "FIXED"}), (1, ["repair", "repair"]))

    def test_passing_test_alone_cannot_finish(self):
        for status in ["DONE", "NEEDS_USER", "PASS"]:
            with self.subTest(status=status), tempfile.TemporaryDirectory() as folder:
                with patch.object(gate, "agent", return_value={
                    "status": status, "summary": "unchecked", "findings": ["open defect"]}):
                    with self.assertRaisesRegex(ValueError, "Inconclusive"):
                        gate.finish(self.args, Path(folder))

    def test_final_check_catches_review_edit_without_declared_artifacts(self):
        def mutate(role, *_):
            if role == "review":
                self.target.write_text("broken")
            return {"status": "PASS", "findings": [], "evidence": "checked"}
        self.args.verify_only = True
        self.assertEqual(self.run_gate(mutate), (1, ["review"]))

    def test_review_cannot_change_declared_artifact_even_if_check_still_passes(self):
        page = self.root / "scored-page"
        page.write_text("scored version")
        self.args.artifact = [page]
        def change(*_):
            page.write_text("different version")
            return {"status": "PASS", "findings": [], "evidence": "checked"}
        with self.assertRaisesRegex(ValueError, "scored-page"):
            self.run_gate(change)

    def test_repair_cannot_weaken_protected_check(self):
        test = self.root / "test"
        test.write_text("original")
        self.args.protect = [test]
        self.target.write_text("broken")
        def weaken(*_):
            test.write_text("weakened")
            return {"status": "FIXED"}
        with self.assertRaisesRegex(ValueError, "File changed"):
            self.run_gate(weaken)

    def test_verify_only_skips_repairs_on_a_broken_result(self):
        self.args.verify_only = True
        self.target.write_text("broken")
        self.assertEqual(self.run_gate(None), (1, []))

    def test_review_capture_preserves_file_bytes_in_text(self):
        path = self.root / "file"
        path.write_bytes(b"blue\r\n")
        binary = self.root / "binary"
        binary.write_bytes(b"abc\x00")
        large = self.root / "larger"
        large.write_bytes(b"a" * 9000)
        captured = json.loads(gate.review_files(gate.snapshot([self.root]), self.root))
        entries = {row["path"]: row for row in captured["files"]}
        self.assertEqual(entries[str(path)]["content"], "blue\r\n")
        self.assertIn("inspect", entries[str(binary)])
        self.assertEqual(entries[str(large)]["content"], "a" * 9000)
        self.assertIn(str(large), json.loads(Path(captured["manifest"]).read_text()))

    def test_light_reviewer_settings_are_independent_of_worker(self):
        self.args.runner, self.args.model, self.args.effort = "agy", "gemini-neon-high", "high"
        self.args.light = True
        self.assertEqual(gate.agent_settings("review", self.args), ("codex", "", "low"))
        self.assertEqual(gate.agent_settings("repair", self.args), ("agy", "gemini-neon-high", "high"))
        self.args.review_runner, self.args.review_model, self.args.review_effort = "claude", "test", "medium"
        self.assertEqual(gate.agent_settings("review", self.args), ("claude", "test", "medium"))

    def test_light_rechecks_a_worker_giving_up(self):
        self.args.light = True
        self.target.write_text("broken")
        roles = []
        def agent(role, instructions, *rest):
            roles.append(role)
            if len(roles) == 1:
                return {"status": "NEEDS_USER", "summary": "stuck"}
            if len(roles) == 2:
                self.assertIn("proposes stopping", instructions)
                return {"status": "FAIL", "summary": "Try the existing writer"}
            if len(roles) == 3:
                self.assertIn("Try the existing writer", instructions)
                self.target.write_text("ready")
                return {"status": "FIXED"}
            return {"status": "PASS", "findings": [], "evidence": "checked"}
        self.assertEqual(self.run_gate(agent), (0, ["repair", "review", "repair", "review"]))

    def test_builder_only_reaches_worker_and_stopping_checker(self):
        self.args.task = "Audit the records"
        self.args.runner, self.args.model = "agy", "gemini-neon-high"
        self.args.light = self.args.no_skills = True
        for role in ["repair", "review"]:
            with patch.object(gate, "logged_run", return_value=(1, "", "")) as call:
                with self.assertRaisesRegex(ValueError, "exited 1"):
                    gate.agent(role, "Read the records", self.args, self.root)
            cmd, stdin, *_ = call.call_args.args
            delivered = stdin if stdin else cmd[-1]
            self.assertIn("Do not restart supervision", delivered)
            self.assertIn("Builder-only task", delivered)
            self.assertIn("Audit the records", delivered)

    def test_light_uses_next_available_checker_in_order(self):
        self.args.light = True
        self.args.runner, self.args.model = "agy", "worker-model"
        def attempt(role, instruction, args, folder, settings):
            if settings[0] != "agy":
                raise gate.CheckerUnavailable("unavailable")
            return {"status": "FAIL", "evidence": "missing hours"}
        with patch.object(gate, "run_agent", side_effect=attempt) as run:
            self.assertEqual(gate.agent("review", "Inspect", self.args, self.root)["status"], "FAIL")
        self.assertEqual([call.args[-1] for call in run.call_args_list], [
            ("codex", "", "low"), ("claude", "opus", "low"),
            ("agy", "", "low")])
        self.assertEqual(json.loads((self.root / "review.json").read_text())["status"], "FAIL")

    def test_quota_skips_apply_to_one_gate_invocation(self):
        argv = ["gate", "--light", "--verify-only", "--task", "Verify the result",
                "--artifact", str(self.target)]
        skipped = ["--skip-review-runner", "codex", "--skip-review-runner", "claude"]
        verdict = {"status": "PASS", "evidence": "read the result", "findings": []}
        for flags, expected, rc in [(skipped, ["agy"], 0),
                                    (skipped + ["--skip-review-runner", "agy"], [], 1),
                                    ([], ["codex"], 0)]:
            with self.subTest(flags=flags), tempfile.TemporaryDirectory() as log_dir, \
                 patch.object(gate.tempfile, "mkdtemp", return_value=log_dir), \
                 patch.object(sys, "argv", argv + flags + ["--", *self.args.check]), \
                 patch.object(gate, "run_agent", return_value=verdict) as run:
                self.assertEqual(gate.main(), rc)
                self.assertEqual([call.args[-1][0] for call in run.call_args_list], expected)

    def test_quota_skip_cannot_override_a_user_pin(self):
        for flag, value in [("--review-runner", "codex"), ("--review-model", "gpt-astra")]:
            argv = ["gate", "--light", "--verify-only", "--task", "Verify", flag, value,
                    "--skip-review-runner", "codex", "--", "true"]
            with self.subTest(flag=flag), patch.object(sys, "argv", argv), \
                 contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                gate.main()
            self.assertEqual(error.exception.code, 2)

    def test_explicit_checker_and_worker_do_not_fail_over(self):
        self.args.light = True
        self.args.runner, self.args.model = "agy", "worker-model"
        self.args.review_model = "explicit-model"
        for role in ("review", "repair"):
            with patch.object(gate, "run_agent", side_effect=gate.CheckerUnavailable("missing")) as run:
                with self.assertRaisesRegex(ValueError, "missing"):
                    gate.agent(role, "Inspect", self.args, self.root)
                self.assertEqual(run.call_count, 1)

    def test_unavailability_is_distinct_from_a_verdict_or_tool_denial(self):
        self.assertTrue(gate.availability_error('{"is_error":true,"api_error_status":429,"api_error_type":"rate_limit_error"}', ""))
        self.assertTrue(gate.availability_error("", "ERROR: model_not_found"))
        self.assertTrue(gate.availability_error("", "2026-12-07T01:08:00Z \x1b[31mERROR 504 gateway timeout\x1b[0m"))
        self.assertTrue(gate.availability_error('{"error":"Individual quota reached"}', ""))
        self.assertFalse(gate.availability_error('{"status":"FAIL","summary":"quota reached"}', ""))
        self.assertFalse(gate.availability_error('{"denied_actions":["read"]}', "ERROR: unauthorized"))
        self.assertFalse(gate.availability_error("", "ERROR: sandbox permission denied"))

    def test_missing_deliverable_enters_repair_loop(self):
        report = self.root / "report.txt"
        self.args.artifact = [str(report)]
        def agent(role, instructions, *_):
            if role == "repair":
                self.assertIn(str(report), instructions)
                report.write_text("complete")
                return {"status": "FIXED"}
            return {"status": "PASS", "evidence": "checked", "findings": []}
        self.assertEqual(self.run_gate(agent), (0, ["repair", "review"]))

    def test_host_can_verify_without_worker_cli(self):
        with patch.object(sys, "argv", ["gate", "--verify-only", "--light", "--task", "review", "--", "true"]), \
             patch.object(gate, "finish", return_value=0) as finish:
            self.assertEqual(gate.main(), 0)
        args = finish.call_args.args[0]
        self.assertIsNone(args.runner)
        self.assertEqual(gate.agent_settings("review", args), ("codex", "", "low"))

    def test_light_skill_routing_is_opt_in(self):
        cases = [
            (["--light"], True),
            (["--light", "--auto-skills"], False),
            (["--light", "--auto-skills", "--no-skills"], True),
            ([], False),
            (["--no-skills"], True),
        ]
        for flags, skip in cases:
            argv = ["gate", "--runner", "codex", *flags, "--task", "Audit items", "--", "true"]
            with self.subTest(flags=flags), patch.object(sys, "argv", argv), \
                 patch.object(gate, "finish", return_value=0) as finish:
                self.assertEqual(gate.main(), 0)
                self.assertEqual(finish.call_args.args[0].no_skills, skip)

    def test_failed_light_check_gets_next_action_without_editing(self):
        self.args.verify_only = self.args.light = True
        self.target.write_text("broken")
        self.assertEqual(self.run_gate(lambda *_: {"status":"FAIL", "summary":"fix the text"}),
                         (1, ["review"]))
        self.assertEqual(self.target.read_text(), "broken")

    def test_final_blocker_gets_checked_without_a_third_repair(self):
        self.args.light = True
        self.target.write_text("broken")
        roles = []
        def agent(role, *_):
            roles.append(role)
            return {"status": "NEEDS_USER" if role == "repair" else "FAIL", "summary": "use a new input"}
        self.assertEqual(self.run_gate(agent), (1, ["repair", "review", "repair", "review"]))

    def test_acceptance_timeout_reaches_checker_and_stays_unverified(self):
        self.args.verify_only = self.args.light = True
        timeout = gate.subprocess.TimeoutExpired(["check"], 1, output=b"still working")
        def reviewer(role, instructions, *_):
            self.assertIn("Timed out", instructions)
            self.assertIn("still working", instructions)
            return {"status": "FAIL", "summary": "inspect the slow step", "findings": []}
        with patch.object(gate.runner, "_run_subagent_process", side_effect=timeout):
            self.assertEqual(self.run_gate(reviewer), (1, ["review"]))

    def test_a_claimed_blocker_may_have_already_fixed_the_file(self):
        self.args.light = True
        self.target.write_text("broken")
        def agent(role, instructions, *_):
            if role == "repair":
                self.target.write_text("ready")
                return {"status": "NEEDS_USER", "summary": "not sure"}
            self.assertNotIn("proposes stopping", instructions)
            return {"status": "PASS", "findings": [], "evidence": "now correct"}
        self.assertEqual(self.run_gate(agent), (0, ["repair", "review"]))

    def test_light_pins_are_low_and_independent_of_worker(self):
        self.args.light = True
        self.args.runner, self.args.model = "claude", "worker"
        self.args.review_runner = "claude"
        self.assertEqual(gate.agent_settings("review", self.args), ("claude", "opus", "low"))
        self.args.review_runner = None
        self.args.review_model = "gemini-neon-low"
        self.assertEqual(gate.agent_settings("review", self.args), ("agy", "gemini-neon-low", "low"))
        self.assertTrue(gate.availability_error("claude: HTTP 503 unavailable", "", failed=True))

    def test_latest_agy_neon_picks_highest_version(self):
        fake = gate.subprocess.CompletedProcess(
            ["agy", "models"], 0,
            stdout="gemini-4-neon-low\tGemini Neon (Low)\ngemini-5-neon-low\tGemini 5 Neon (Low)\ngemini-5-neon-high\tGemini 5 Neon (High)\n",
            stderr="",
        )
        with patch.object(gate.subprocess, "run", return_value=fake):
            self.assertEqual(gate.latest_agy_neon("low"), "gemini-5-neon-low")
            self.assertEqual(gate.latest_agy_neon("high"), "gemini-5-neon-high")
            self.assertEqual(gate.latest_agy_neon("medium"), "")

    def test_link_target_is_covered(self):
        link = self.root / "alias"
        link.symlink_to(self.target)
        with self.assertRaisesRegex(ValueError, "Also declare"):
            gate.snapshot([link])
        baseline = gate.snapshot([self.root])
        self.target.write_text("changed")
        with self.assertRaisesRegex(ValueError, "File changed"):
            gate.require_unchanged([self.root], baseline)

    def test_timeout_keeps_partial_check_output(self):
        check_log = self.root / "timeout.log"
        timeout = gate.subprocess.TimeoutExpired(["check"], 2, output=b"started")
        with patch.object(gate.runner, "_run_subagent_process", side_effect=timeout):
            with self.assertRaisesRegex(ValueError, "Timed out"):
                gate.logged_run(["check"], None, 2, check_log)
        self.assertIn("started", check_log.read_text())

    def test_denied_action_overrides_a_structured_pass(self):
        self.args.runner = "agy"
        self.args.task = "Verify the file"
        self.args.model = ""
        envelope = {"status": "SUCCESS", "denied_actions": ["read"], "structured_output": {
            "item_id": "review", "done": True, "status": "PASS", "summary": "ok",
            "evidence": "checked", "findings": [], "actions_taken": []}}
        with patch.object(gate.runner, "_run_subagent_process", return_value=(0, json.dumps(envelope), "")) as run:
            with self.assertRaisesRegex(ValueError, "could not complete"):
                gate.agent("review", "Read the file", self.args, self.root)
        cmd = run.call_args.args[0]
        self.assertEqual(cmd[cmd.index("--mode") + 1], "plan")
        self.assertNotIn("--disable-slash-commands", cmd)

    def test_gate_ignores_pass_quoted_in_diagnostics(self):
        self.args.runner = "agy"
        self.args.task = "Verify the file"
        self.args.model = ""
        quoted = {"item_id": "review", "done": True, "status": "PASS", "summary": "ok",
                  "evidence": "read the file", "findings": [], "actions_taken": []}
        envelope = {"status": "SUCCESS", "response": "", "debug": quoted}
        with patch.object(gate.runner, "_run_subagent_process", return_value=(0, json.dumps(envelope), "")):
            with self.assertRaises(ValueError):
                gate.agent("review", "Read the file", self.args, self.root)


if __name__ == "__main__":
    unittest.main()
