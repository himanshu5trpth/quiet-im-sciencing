"""Behavioral tests for the local runtime. No model provider is contacted."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "qis.py"
spec = importlib.util.spec_from_file_location("qis", SCRIPT)
qis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qis)


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "workspace.jsonld"

    def cli(self, *args, code=0):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            result = qis.main(["--state", str(self.path), *args])
        self.assertEqual(result, code, err.getvalue())
        return json.loads(out.getvalue()) if out.getvalue() else None

    def task(self, **kwargs):
        return qis.add_task(self.state, "Fix parser", "builder", checks=["Reject malformed input"], **kwargs)

    def test_empty_init_preserves_unknowns(self):
        state = self.cli("init")
        self.assertEqual(state["goal"]["state"], "unknown")
        self.assertEqual(state["tasks"], [])
        self.assertEqual(qis.validate(state), [])

    def test_dry_run_does_not_create_workspace(self):
        self.cli("--dry-run", "init")
        self.assertFalse(self.path.exists())
        self.assertFalse(Path(str(self.path) + ".lock").exists())

    def test_dry_run_does_not_change_existing_state(self):
        self.cli("init")
        before = self.path.read_bytes()
        self.cli("--dry-run", "task", "Fix", "--owner", "builder", "--check", "Run parser")
        self.assertEqual(self.path.read_bytes(), before)

    def test_completion_requires_evidence_and_dependencies(self):
        self.state = qis.new_state()
        first = self.task()
        second = qis.add_task(self.state, "Downstream", "reviewer", [first["@id"]], ["Review output"])
        with self.assertRaises(qis.FrameworkError):
            qis.ready(self.state, first)
        with self.assertRaises(qis.FrameworkError):
            qis.check_task(self.state, first["@id"], first["checks"][0], "passed")
        qis.check_task(self.state, second["@id"], second["checks"][0], "passed", "review.txt", "Reviewed changed behavior")
        with self.assertRaises(qis.FrameworkError):
            qis.ready(self.state, second)
        qis.check_task(self.state, first["@id"], first["checks"][0], "passed", "tests.log", "Parser rejects malformed input")
        qis.ready(self.state, first)
        first["status"] = "completed"
        qis.ready(self.state, second)
        second["status"] = "completed"
        qis.check_task(self.state, first["@id"], first["checks"][0], "failed", reason="New failure")
        self.assertEqual(first["status"], "working")
        self.assertEqual(second["status"], "working")

    def test_empty_acceptance_set_cannot_complete(self):
        state = qis.new_state()
        task = qis.add_task(state, "Unknown proof", "a")
        with self.assertRaises(qis.FrameworkError):
            qis.ready(state, task)

    def test_permission_survives_checkpoints_off(self):
        self.cli("init")
        self.cli("config", "--human-checkpoints", "off")
        task = self.cli("task", "Release", "--owner", "builder", "--permission-required", "--check", "Review")
        self.cli("check", task["@id"], task["checks"][0], "--status", "passed", "--evidence", "review.log", "--summary", "Review passed")
        self.cli("complete", task["@id"], code=2)
        optional = self.cli("checkpoint", "Pick color", "--kind", "optional")
        required = self.cli("checkpoint", "Approval needed", "--kind", "permission", "--task", task["@id"])
        self.assertEqual(optional["status"], "deferred")
        self.assertEqual(required["status"], "pending")

    def test_recipient_acknowledges_before_reply(self):
        state = qis.new_state()
        message = qis.send(state, "a", "b", "Review this")
        with self.assertRaises(qis.FrameworkError):
            qis.transition_message(state, message["@id"], "a", "acknowledged")
        with self.assertRaises(qis.FrameworkError):
            qis.send(state, "b", "a", "Done", message["@id"])
        qis.transition_message(state, message["@id"], "b", "acknowledged")
        qis.transition_message(state, message["@id"], "b", "working")
        reply = qis.send(state, "b", "a", "Result with evidence", message["@id"])
        self.assertEqual(reply["replyTo"], message["@id"])
        self.assertEqual(message["status"], "completed")
        self.assertEqual(qis.validate(state), [])

    def test_retry_limit_and_no_delivery_claim(self):
        state = qis.new_state()
        message = qis.send(state, "a", "b", "Request")
        for _ in range(6):
            rows = qis.pending_notifications(state, retry=True)
        self.assertEqual(rows[0]["attempts"], 3)
        self.assertEqual(rows[0]["status"], "unacknowledged")
        self.assertEqual(message["status"], "unread")
        qis.transition_message(state, message["@id"], "b", "acknowledged")
        self.assertEqual(qis.pending_notifications(state), [])

    def test_task_owner_and_dependency_gate(self):
        self.cli("init")
        first = self.cli("task", "First", "--owner", "a", "--check", "Inspect")
        second = self.cli("task", "Second", "--owner", "b", "--depends", first["@id"], "--check", "Inspect")
        self.cli("status", first["@id"], "--owner", "b", "--status", "working", code=2)
        self.cli("status", second["@id"], "--owner", "b", "--status", "working", code=2)

    def test_cycles_duplicate_ids_and_dangling_refs_rejected(self):
        state = qis.new_state()
        a = qis.add_task(state, "A", "a", checks=["Check"])
        b = qis.add_task(state, "B", "b", [a["@id"]], ["Check"])
        a["dependencies"] = [b["@id"]]
        self.assertIn("Cyclic task dependencies.", qis.validate(state))
        a["dependencies"] = ["missing"]
        self.assertTrue(any("Broken dependency" in x for x in qis.validate(state)))
        note = qis.record("Note", body="Duplicate", kind="finding", sources=[])
        note["@id"] = a["@id"]
        state["notes"].append(note)
        self.assertTrue(any("Duplicate" in x for x in qis.validate(state)))

    def test_malformed_shapes_return_errors(self):
        self.assertTrue(qis.validate([]))
        for key, value in (("config", []), ("tasks", [None]), ("tasks", [{"@id": "a", "dependencies": [None]}])):
            state = qis.new_state()
            state[key] = value
            self.assertTrue(qis.validate(state))

    def test_acknowledgement_is_idempotent(self):
        state = qis.new_state()
        message = qis.send(state, "a", "b", "Request")
        qis.transition_message(state, message["@id"], "b", "acknowledged")
        count = len(state["events"])
        qis.transition_message(state, message["@id"], "b", "acknowledged")
        self.assertEqual(len(state["events"]), count)
        qis.transition_message(state, message["@id"], "b", "working")
        qis.transition_message(state, message["@id"], "b", "acknowledged")
        self.assertEqual(message["status"], "working")

    def test_task_requests_and_disagreements_gate_completion(self):
        self.cli("init")
        task = self.cli("task", "A", "--owner", "a", "--check", "Review")
        self.cli("check", task["@id"], task["checks"][0], "--status", "passed", "--evidence", "review.log", "--summary", "Reviewed")
        message = self.cli("send", "--sender", "a", "--recipient", "b", "--body", "Review", "--task", task["@id"])
        self.cli("complete", task["@id"], code=2)
        self.cli("ack", message["@id"], "--agent", "b")
        self.cli("reply", message["@id"], "--agent", "b", "--body", "Done")
        note = self.cli("note", "Conflicting result", "--kind", "disagreement", "--task", task["@id"])
        self.cli("complete", task["@id"], code=2)
        self.cli("resolve-note", note["@id"], "--resolution", "Checked original result", "--evidence", "review.log")
        self.cli("complete", task["@id"])
        self.cli("invalidate", task["@id"], "--reason", "Artifact changed")
        self.cli("complete", task["@id"], code=2)

    def test_rejected_permission_does_not_grant_access(self):
        self.cli("init")
        task = self.cli("task", "A", "--owner", "a", "--check", "Review", "--permission-required")
        cp = self.cli("checkpoint", "Approve?", "--kind", "permission", "--task", task["@id"])
        self.cli("resolve", cp["@id"], "--decision", "No", "--evidence", "message:1", "--outcome", "rejected")
        state = qis.load(self.path)
        self.assertFalse(state["tasks"][0]["permissionGranted"])

    def test_mode_deadline_budget_validation(self):
        self.cli("init")
        self.cli("config", "--mode", "single", code=2)
        result = self.cli("config", "--mode", "single", "--module", "proof-before-done", "--budget-usd", "2", "--deadline", "2026-12-03T10:00:00+00:00")
        self.assertEqual(result["mode"], "single")
        self.cli("config", "--budget-usd", "-1", code=2)
        self.cli("config", "--deadline", "tomorrow", code=2)

    def test_export_escapes_script_closers(self):
        state = qis.new_state("</script><script>alert('x')</script> & \u2028")
        template = Path(self.temp.name) / "template.html"
        output = Path(self.temp.name) / "output.html"
        template.write_text('<script type="application/json">__RUN_DATA__</script>', encoding="utf-8")
        qis.export_html(state, template, output)
        text = output.read_text(encoding="utf-8")
        self.assertEqual(text.count("</script>"), 1)
        self.assertIn("\\u003c", text)
        self.assertNotIn("alert('x')</script>", text)

    def test_replay_snapshot_is_immutable(self):
        state = qis.new_state()
        task = qis.add_task(state, "A", "a", checks=["Check"])
        task["status"] = "working"
        self.assertEqual(state["events"][0]["snapshot"]["tasks"][0]["status"], "pending")

    def test_lock_timeout_does_not_delete_other_lock(self):
        lock_path = Path(str(self.path) + ".lock")
        lock_path.write_text("other writer", encoding="utf-8")
        with self.assertRaises(qis.FrameworkError):
            with qis.lock(self.path, timeout=0.01):
                self.fail("Must not acquire held lock")
        self.assertEqual(lock_path.read_text(), "other writer")

    def test_output_cannot_overwrite_state(self):
        self.cli("init")
        before = self.path.read_bytes()
        self.cli("--output", str(self.path), "task", "A", "--owner", "a", code=2)
        self.assertEqual(self.path.read_bytes(), before)

    def test_concurrent_process_writes_keep_every_message(self):
        self.cli("init")
        processes = [subprocess.Popen([sys.executable, str(SCRIPT), "--state", str(self.path), "send", "--sender", "coordinator", "--recipient", f"worker-{i}", "--body", str(i)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for i in range(8)]
        for process in processes:
            stdout, stderr = process.communicate(timeout=15)
            self.assertEqual(process.returncode, 0, stderr)
        state = qis.load(self.path)
        self.assertEqual(len(state["messages"]), 8)
        self.assertEqual(state["revision"], 9)
        self.assertEqual(len({x["@id"] for x in state["messages"]}), 8)

    def test_demo_is_explicitly_labelled(self):
        state = self.cli("init", "--demo")
        self.assertTrue(state["demo"])
        self.assertIn("SYNTHETIC DEMO", state["goal"]["value"])

    def test_observed_execution_and_tamper_detection(self):
        self.cli("init")
        task = self.cli("task", "Execute a real check", "--owner", "builder", "--check", "Exit zero")
        result = self.cli("run-check", task["@id"], task["checks"][0], "--", sys.executable, "-c", "print('verified')")
        self.assertEqual(result["status"], "passed")
        report = json.loads(Path(result["artifact"]).read_text())
        self.assertEqual(report["stdout"].strip(), "verified")
        self.cli("complete", task["@id"])
        Path(result["artifact"]).write_text("changed", encoding="utf-8")
        self.cli("complete", task["@id"], code=2)
        self.cli("invalidate", task["@id"], "--reason", "Result file changed")
        self.assertEqual(qis.load(self.path)["checks"][0]["status"], "pending")

    def test_execution_failure_timeout_and_dry_run(self):
        self.cli("init")
        task = self.cli("task", "Check", "--owner", "builder", "--check", "Exit zero")
        result = self.cli("run-check", task["@id"], task["checks"][0], "--", sys.executable, "-c", "raise SystemExit(7)", code=2)
        self.assertEqual(result["exitCode"], 7)
        result = self.cli("run-check", "--timeout", "0.1", task["@id"], task["checks"][0], "--", sys.executable, "-c", "import time; time.sleep(2)", code=2)
        self.assertTrue(result["timedOut"])
        before = self.path.read_bytes()
        target = Path(self.temp.name)/"should-not-exist"
        self.cli("--dry-run", "run-check", task["@id"], task["checks"][0], "--", sys.executable, "-c", f"open({str(target)!r},'w').write('bad')")
        self.assertFalse(target.exists())
        self.assertEqual(before, self.path.read_bytes())

    def test_execution_releases_lock_and_refuses_stale_success(self):
        self.cli("init")
        task = self.cli("task", "Check", "--owner", "builder", "--check", "Exit zero")
        code = "import subprocess,sys; subprocess.run([sys.executable," + repr(str(SCRIPT)) + ", '--state'," + repr(str(self.path)) + ", 'note', 'Concurrent finding'],check=True)"
        result = self.cli("run-check", task["@id"], task["checks"][0], "--", sys.executable, "-c", code, code=2)
        self.assertEqual(result["exitCode"], 0)
        self.assertTrue(result["stale"])
        self.assertEqual(result["status"], "pending")

    def test_execution_permission_blocks_command(self):
        self.cli("init")
        task = self.cli("task", "Protected", "--owner", "builder", "--check", "Check", "--permission-required")
        target = Path(self.temp.name)/"should-not-exist"
        self.cli("run-check", task["@id"], task["checks"][0], "--", sys.executable, "-c", f"open({str(target)!r},'w').write('bad')", code=2)
        self.assertFalse(target.exists())

    def test_host_binding_dispatch_receipts_and_ack_are_distinct(self):
        self.cli("init")
        self.cli("agent", "worker", "--host", "codex", "--host-id", "actual-host-id")
        message = self.cli("send", "--sender", "lead", "--recipient", "worker", "--body", "Review")
        before = self.path.read_bytes()
        packet = self.cli("dispatch", "--agent", "worker")[0]
        self.assertEqual(packet["hostAgentId"], "actual-host-id")
        self.assertEqual(before, self.path.read_bytes())
        receipt = self.cli("delivery", message["@id"], "--status", "delivered", "--receipt", "host-call:observed-success")
        self.assertEqual(receipt["attempts"], 1)
        self.assertEqual(qis.load(self.path)["messages"][0]["status"], "unread")
        self.cli("ack", message["@id"], "--agent", "worker")
        self.assertEqual(qis.load(self.path)["notifications"][0]["status"], "acknowledged")

    def test_invalidation_requires_downstream_recheck(self):
        self.cli("init")
        first = self.cli("task", "First", "--owner", "a", "--check", "Check")
        second = self.cli("task", "Second", "--owner", "b", "--depends", first["@id"], "--check", "Check")
        for task in (first,second):
            self.cli("check", task["@id"], task["checks"][0], "--status", "passed", "--evidence", "log", "--summary", "Checked")
            self.cli("complete", task["@id"])
        self.cli("invalidate", first["@id"], "--reason", "Changed")
        self.cli("check", first["@id"], first["checks"][0], "--status", "passed", "--evidence", "log2", "--summary", "Rechecked")
        self.cli("complete", first["@id"])
        self.cli("complete", second["@id"], code=2)

    def test_late_receipt_preserves_ack_and_duplicate_is_idempotent(self):
        self.cli("init")
        message=self.cli("send", "--sender", "lead", "--recipient", "worker", "--body", "Review")
        self.cli("ack", message["@id"], "--agent", "worker")
        receipt=self.cli("delivery", message["@id"], "--status", "delivered", "--receipt", "host:1")
        self.assertEqual(receipt["status"], "acknowledged")
        receipt=self.cli("delivery", message["@id"], "--status", "delivered", "--receipt", "host:1")
        self.assertEqual(receipt["attempts"], 1)
        self.cli("delivery", message["@id"], "--status", "failed", "--receipt", "host:1", code=2)

    def test_rejected_permission_checkpoint_blocks_unflagged_task(self):
        self.cli("init")
        task=self.cli("task", "A", "--owner", "a", "--check", "Check")
        self.cli("check", task["@id"], task["checks"][0], "--status", "passed", "--evidence", "log", "--summary", "Checked")
        cp=self.cli("checkpoint", "Approve?", "--kind", "permission", "--task", task["@id"])
        self.cli("resolve", cp["@id"], "--decision", "Denied", "--evidence", "message:1", "--outcome", "rejected")
        self.cli("complete", task["@id"], code=2)

    def test_project_records_searches_hyperedges_and_handoff(self):
        self.cli("init", "--goal", "Compare methods")
        self.cli("setup", "--domain", "Parsing", "--scope", "Local files", "--term", "schema")
        concept=self.cli("entity", "Schema", "--kind", "Concept", "--body", "A data contract")
        requirement=self.cli("entity", "Preserve fields", "--kind", "Requirement", "--body", "No dropped fields", "--ref", concept["@id"])
        self.cli("entity", "Bad reference", "--kind", "Concept", "--body", "Unknown", "--ref", "missing", code=2)
        self.cli("query", "schema preservation", "--provider", "official docs", "--access", "full-text")
        edge=self.cli("hyperedge", "Related research", "--member", concept["@id"], "--member", requirement["@id"])
        self.assertEqual(len(edge["members"]), 2)
        task=self.cli("task", "Investigate", "--owner", "researcher", "--check", "Read source")
        before=self.path.read_bytes()
        summary=self.cli("handoff")
        self.assertEqual(summary["ontology"]["domain"]["value"], "Parsing")
        self.assertEqual(summary["openTasks"][0]["@id"], task["@id"])
        self.assertEqual(self.path.read_bytes(),before)

    def test_early_workspace_additive_compatibility(self):
        self.cli("init")
        state=qis.load(self.path)
        del state["nodes"]
        del state["searches"]
        self.path.write_text(json.dumps(state),encoding="utf-8")
        self.assertEqual(qis.load(self.path)["nodes"], [])

    def test_project_folder_export_and_default(self):
        self.cli("init")
        project=Path(self.temp.name)/"user-project"
        output=self.cli("export", "--project", str(project))
        folder=project/"quiet-im-sciencing"
        self.assertEqual(Path(output["output"]).resolve(),(folder/"dashboard.html").resolve())
        self.assertTrue((folder/"run.jsonld").is_file())
        self.assertTrue((folder/"README.md").is_file())
        self.assertTrue((folder/"assets/logo.png").is_file())
        html=(folder/"dashboard.html").read_text(encoding="utf-8")
        self.assertIn('data-theme="dark"',html)
        self.assertNotIn('id="theme"',html)
        self.assertEqual(json.loads((folder/"run.jsonld").read_text())["@id"],qis.load(self.path)["@id"])
        default=self.cli("export")
        self.assertEqual(Path(default["output"]).resolve(),(Path(self.temp.name)/"quiet-im-sciencing/dashboard.html").resolve())

    def test_folder_export_dry_run_collision_and_source_protection(self):
        self.cli("init")
        project=Path(self.temp.name)/"user-project"
        self.cli("--dry-run","export","--project",str(project))
        self.assertFalse(project.exists())
        self.cli("--output",str(self.path),"export","--project",str(project),code=2)
        target=project/"quiet-im-sciencing"
        target.mkdir(parents=True)
        (target/"SKILL.md").write_text("preserve source",encoding="utf-8")
        self.cli("export","--project",str(project),code=2)
        self.assertFalse((target/"dashboard.html").exists())

    def test_role_catalog_requires_no_workspace_and_agent_assignment(self):
        roles=self.cli("roles")
        self.assertEqual(len(roles),8)
        self.assertEqual(roles["token-saver"]["name"],"Penny Pincher")
        self.assertTrue(all(len(role['example'])>20 for role in roles.values()))
        self.assertFalse(self.path.exists())
        self.cli("init")
        worker=self.cli("agent","explainer","--role","explain-anything")
        self.assertEqual(worker["role"],"Plain Speaker")
        self.assertEqual(worker["module"],"explain-anything")
        self.assertIn('hyperedge',worker['example'])


if __name__ == "__main__":
    unittest.main()

