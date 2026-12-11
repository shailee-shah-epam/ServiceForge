import contextlib
import hashlib
import io
import json
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import orchestration_progress as progress


class OrchestrationProgressTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        environment = patch.dict(os.environ, {"MEMORY_STORE": str(self.root / "pipeline/memory/memory_store.json"),
                              "MEMORY_LEDGER_SOURCE": "test:tracker-regression"})
        environment.start()
        self.addCleanup(environment.stop)
        self.write(progress.STATE, json.dumps({"version": 1, "features": {}}))
        self.api = progress.Tracker(self.root)
        self.api.init("9", "pipeline/features/feature-9-test.md")

    def write(self, name, contents="artifact"):
        file_path = self.root / name
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(contents, encoding="utf-8")

    def standard_files(self):
        files = [
            "pipeline/features/feature-9-test.md", "pipeline/requirements/feature-9-requirements.md",
            "pipeline/adr/feature-9-adr.md", "pipeline/decisions/feature-9-decisions.md",
            "pipeline/adr/feature-9-design-review.md", "pipeline/plans/feature-9-plan.md",
            "backend/src/main/Change.java", "pipeline/reviews/feature-9-code-review.md",
            "pipeline/verification/feature-9-verification.md", "backend/src/test/ChangeTest.java",
            "pipeline/pr/feature-9-pr.md",
        ]
        for name in files:
            self.write(name, "## Artifacts")
        return files

    def advance(self, last_phase, files):
        for phase in range(1, last_phase + 1):
            self.api.start("9", phase)
            extras = [files[6]] if phase == 5 else ([files[9]] if phase == 6 else [])
            verdict = {6: "PASS", 7: "APPROVE"}.get(phase, "READY")
            self.api.finish("9", phase, verdict, *extras)
            if phase == 1:
                self.write("pipeline/approvals/feature-9-approvals.md", "| HG-1 | APPROVED |")
            if phase == 4:
                self.write("pipeline/approvals/feature-9-approvals.md", "| HG-1 | APPROVED |\n| HG-3 | APPROVED |")

    def test_artifacts_approval_and_resuming_in_progress(self):
        self.api.start("9", 1)
        self.assertIn("in_progress", self.api.resume("9"))
        with self.assertRaisesRegex(ValueError, "Missing artifacts"):
            self.api.finish("9", 1, "READY")
        self.write("pipeline/features/feature-9-test.md", "## Artifacts")
        self.write("pipeline/requirements/feature-9-requirements.md")
        self.api.finish("9", 1, "READY")
        self.assertIn("HG-1", self.api.resume("9"))
        self.write("pipeline/approvals/feature-9-approvals.md", "| HG-1 | APPROVED |\n| HG-1 | REJECTED |")
        with self.assertRaisesRegex(ValueError, "HG-1"):
            self.api.start("9", 2)
        self.write("pipeline/approvals/feature-9-approvals.md", "| HG-1 | APPROVED |")
        self.api.start("9", 2)
        self.assertRegex(self.api.resume("9"), "Phase 2.*in_progress")

    def test_existing_feature_bugfix_checkpoint_is_initialized_idempotently(self):
        state = self.api._load()
        del state["features"]["9"]["bugfix"]
        state["features"]["9"]["verificationBugfixPending"] = True
        self.api._save(state)
        self.api.ensure_bugfix("9")
        self.api.ensure_bugfix("9")
        self.assertEqual(self.api._load()["features"]["9"]["bugfix"]["status"], "ready")

    def test_persistent_developer_retry_limit(self):
        files = self.standard_files()
        self.advance(6, files)
        for attempt in range(3):
            self.api.start("9", 7)
            self.api.finish("9", 7, "CHANGES-REQUIRED")
            if attempt < 2:
                progress.Tracker(self.root).rework("9")
                self.api.start("9", 5)
                self.api.finish("9", 5, "READY", files[6])
                self.api.start("9", 6)
                self.api.finish("9", 6, "PASS", files[9])
        self.assertRegex(self.api.resume("9"), "retry limit.*HG-4")
        with self.assertRaisesRegex(ValueError, "retry limit"):
            self.api.rework("9")
        with self.assertRaisesRegex(ValueError, "HG-4"):
            self.api.resolve("9", 7)
        approvals = "| HG-1 | APPROVED |\n| HG-3 | APPROVED |\n| HG-4 | REJECTED |"
        self.write("pipeline/approvals/feature-9-approvals.md", approvals)
        with self.assertRaisesRegex(ValueError, "Phase 5"):
            self.api.reopen("9", 7, "HG-4")
        self.api.reopen("9", 5, "HG-4")
        self.assertRegex(self.api.resume("9"), "Phase 5.*ready")

        for attempt in range(3):
            self.api.start("9", 5)
            self.api.finish("9", 5, "READY", files[6])
            self.api.start("9", 6)
            self.api.finish("9", 6, "PASS", files[9])
            self.api.start("9", 7)
            self.api.finish("9", 7, "CHANGES-REQUIRED")
            if attempt < 2:
                self.api.rework("9")

        self.assertRegex(self.api.resume("9"), "retry limit.*HG-4")
        state = json.loads((self.root / progress.STATE).read_text(encoding="utf-8"))
        self.assertEqual(state["features"]["9"]["gateBaselines"]["HG-4"], 1)
        self.write("pipeline/approvals/feature-9-approvals.md", approvals + "\n| HG-4 | APPROVED |")
        self.api.resolve("9", 7)
        self.assertRegex(self.api.resume("9"), "Phase 8.*ready")

    def test_review_retry_preserves_implementation_and_verification_artifacts(self):
        files = self.standard_files()
        self.advance(6, files)
        self.api.start("9", 7)
        self.api.finish("9", 7, "CHANGES-REQUIRED")
        self.api.rework("9")
        new_code = "backend/src/main/Retry.java"
        new_test = "backend/src/test/RetryTest.java"
        self.write(new_code)
        self.write(new_test)
        self.api.start("9", 5)
        self.api.finish("9", 5, "READY", new_code)
        self.api.start("9", 6)
        self.api.finish("9", 6, "PASS", new_test)
        item = self.api._feature(self.api._load(), "9")
        self.assertIn(files[6], item["phases"][4]["artifacts"])
        self.assertIn(new_code, item["phases"][4]["artifacts"])
        self.assertIn(files[9], item["phases"][5]["artifacts"])
        self.assertIn(new_test, item["phases"][5]["artifacts"])

    def test_design_refinement_and_rejection(self):
        files = self.standard_files()
        self.advance(2, files)
        for attempt in range(3):
            self.api.start("9", 3)
            self.api.finish("9", 3, "REFINE")
            if attempt < 2:
                self.assertIn("rework", self.api.resume("9"))
                self.api.rework("9")
                self.assertRegex(self.api.resume("9"), "Phase 2.*ready")
                self.api.start("9", 2)
                self.api.finish("9", 2, "READY")
        self.assertRegex(self.api.resume("9"), "design retry limit.*HG-2")
        with self.assertRaisesRegex(ValueError, "(?i)design retry limit"):
            self.api.rework("9")
        with self.assertRaisesRegex(ValueError, "HG-2"):
            self.api.resolve("9", 3)
        self.write("pipeline/approvals/feature-9-approvals.md", "| HG-1 | APPROVED |\n| HG-2 | APPROVED |")
        self.api.resolve("9", 3)
        self.assertRegex(self.api.resume("9"), "Phase 4.*ready")
        self.write("pipeline/approvals/feature-9-approvals.md", "| HG-1 | REJECTED |")
        self.api.reopen("9", 1, "HG-1")
        self.assertRegex(self.api.resume("9"), "Phase 1.*ready")
        self.api.start("9", 1)
        self.api.finish("9", 1, "READY")
        self.assertIn("HG-1", self.api.resume("9"))

    def test_verification_rework_and_final_approval(self):
        files = self.standard_files()
        self.advance(5, files)
        state_path = self.root / progress.STATE
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["features"]["9"]["reviewRetries"] = 1
        state_path.write_text(json.dumps(state), encoding="utf-8")
        self.api.start("9", 6)
        self.api.finish("9", 6, "FAIL")
        self.assertIn("bugfix-agent", self.api.resume("9"))
        with self.assertRaisesRegex(ValueError, "Bugfix must be completed"):
            self.api.rework("9")
        self.api.start_bugfix("9")
        self.assertIn("in_progress", self.api.resume("9"))
        with self.assertRaisesRegex(ValueError, "Missing artifacts:.*feature-9-bug-finding.md"):
            self.api.finish_bugfix("9", "READY", files[6], files[9])
        self.write("pipeline/bugs_finding/feature-9-bug-finding.md", "## Failure and fix\n")
        self.api.finish_bugfix("9", "READY", files[6], files[9])
        self.api.rework("9")
        self.assertRegex(self.api.resume("9"), "Phase 6.*ready")
        state = json.loads(state_path.read_text(encoding="utf-8"))
        self.assertEqual(state["features"]["9"]["reviewRetries"], 1)
        self.api.start("9", 6)
        with self.assertRaisesRegex(ValueError, "test files"):
            self.api.finish("9", 6, "PASS")
        self.api.finish("9", 6, "PASS", files[9])
        state = json.loads((self.root / progress.STATE).read_text(encoding="utf-8"))
        self.assertIn("pipeline/bugs_finding/feature-9-bug-finding.md",
                  state["features"]["9"]["phases"][5]["artifacts"])
        self.api.start("9", 7)
        self.api.finish("9", 7, "APPROVE")
        self.api.start("9", 8)
        self.api.finish("9", 8, "READY")
        self.assertIn("awaiting HG-5", self.api.resume("9"))
        url = "https://github.com/example/repo/pull/42"
        with self.assertRaisesRegex(ValueError, "HG-5"):
            self.api.publish("9", url)
        with self.assertRaisesRegex(ValueError, "snapshot is missing"):
            self.api.record_approval("9", "HG-5", "APPROVED")
        self.write("pipeline/state/feature-9-hg5-publication.json", json.dumps({
            "feature": 9, "draft_path": files[10], "repository": "example/repo",
            "draft_sha256": hashlib.sha256((self.root / files[10]).read_bytes()).hexdigest(),
            "tracker_hg5_baseline": {"HG-5": 0}, "title": "Test", "base": "main", "head": "feature-9",
            "prepared_sha": "a" * 40, "reviewers": [],
            "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }))
        self.api.record_approval("9", "HG-5", "APPROVED")
        self.assertIn("publish PR", self.api.resume("9"))
        self.write(files[10], "changed draft")
        with self.assertRaisesRegex(ValueError, "snapshot"):
            self.api.publish("9", url)
        self.write(files[10], "## Artifacts")
        with self.assertRaisesRegex(ValueError, "GitHub PR URL"):
            self.api.publish("9", "https://github.com/other/repo/pull/42")
        self.assertFalse((self.root / 'pipeline/memory/memory-audit-report.md').exists())
        with patch.object(self.api, '_memory') as memory, patch.object(self.api, '_save', side_effect=OSError('save failed')):
            with self.assertRaisesRegex(OSError, 'save failed'):
                self.api.publish('9', url)
            memory.assert_not_called()

        def completed(action, feature, phase, query=''):
            self.assertEqual((action, feature, phase), ('complete', '9', 8))
            saved = self.api._load()['features']['9']['phases'][7]
            self.assertEqual(saved['status'], 'completed')
            self.assertEqual(saved['publicationUrl'], url)
            return ''

        with patch.object(self.api, '_memory', side_effect=completed) as memory:
            self.api.publish("9", url)
            memory.assert_called_once_with('complete', '9', 8)
        self.assertIn("PR published", self.api.resume("9"))

    def test_stale_approval_and_missing_artifact(self):
        self.write("pipeline/features/feature-9-test.md")
        self.write("pipeline/requirements/feature-9-requirements.md")
        self.write("pipeline/approvals/feature-9-approvals.md", "| HG-1 | APPROVED |")
        self.api.start("9", 1)
        self.api.finish("9", 1, "READY")
        self.assertIn("HG-1", self.api.resume("9"))
        self.write("pipeline/approvals/feature-9-approvals.md", "| HG-1 | APPROVED |\n| HG-1 | APPROVED |")
        self.assertRegex(self.api.resume("9"), "Phase 2.*ready")
        (self.root / "pipeline/requirements/feature-9-requirements.md").unlink()
        self.assertIn("artifacts missing", self.api.resume("9"))

    def test_cli_passes_arguments_and_reports_errors(self):
        output = io.StringIO()
        with patch.object(progress, "Tracker", return_value=self.api), contextlib.redirect_stdout(output):
            self.assertEqual(progress.main(["start", "9", "1"]), 0)
            self.assertEqual(progress.main(["resume", "9"]), 0)
        self.assertIn("in_progress", output.getvalue())
        errors = io.StringIO()
        with patch.object(progress, "Tracker", return_value=self.api), contextlib.redirect_stderr(errors):
            self.assertEqual(progress.main(["finish", "9", "1", "READY"]), 1)
        self.assertIn("BLOCKED: Missing artifacts", errors.getvalue())

    def test_start_and_finish_integrate_memory(self):
        self.write("pipeline/decisions/feature-1-decisions.md", "## Decision: Travel buffer\n\n"
                   "**What was decided:** Booked jobs include a 45 minute travel buffer because technicians need travel time.\n")
        context = self.api.start("9", 1, "travel buffer for booked technician jobs")
        self.assertIn("<memory-context", context)
        self.assertIn("Travel buffer", context)
        self.write("pipeline/features/feature-9-test.md", "## Artifacts")
        self.write("pipeline/requirements/feature-9-requirements.md")
        self.api.finish("9", 1, "READY")
        memory = self.root / "pipeline/memory"
        events = [json.loads(line) for line in (memory / "usage-log.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertTrue(any(event["kind"] == "read" and event["agent"] == "ba-agent" for event in events))
        self.assertTrue(any(event["kind"] == "write" for event in events))
        report = (memory / "memory-usage-report.md").read_text(encoding="utf-8")
        self.assertIn("Full readable store", report)
        self.assertIn("not confirmed agent consumption", report)
        token = memory / "feature-9-token-report.md"
        self.assertTrue(token.exists())
        self.assertIn("ba-agent", token.read_text(encoding="utf-8"))

    def test_cli_finish_records_extra_artifact_paths(self):
        files = self.standard_files()
        self.advance(4, files)
        with patch.object(progress, "Tracker", return_value=self.api), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(progress.main(["start", "9", "5"]), 0)
            self.assertEqual(progress.main(["finish", "9", "5", "READY", files[6]]), 0)
        state = json.loads((self.root / progress.STATE).read_text(encoding="utf-8"))
        phase = state["features"]["9"]["phases"][4]
        self.assertEqual(phase["status"], "completed")
        self.assertIn(files[6], phase["artifacts"])

    def test_record_approval_appends_decisions_and_rejects_invalid_values(self):
        with patch.object(progress, "Tracker", return_value=self.api), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(progress.main(["record-approval", "9", "HG-2", "APPROVED", "--note", "design accepted"]), 0)
            self.assertEqual(progress.main(["record-approval", "9", "HG-2", "REJECTED", "--note", "revise | concurrency"]), 0)

        approval_file = self.root / "pipeline/approvals/feature-9-approvals.md"
        rows = approval_file.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(rows), 2)
        self.assertIn("| HG-2 | APPROVED |", rows[0])
        self.assertIn("| HG-2 | REJECTED |", rows[1])
        self.assertIn("Z |", rows[0])
        self.assertIn(r"revise \| concurrency", rows[1])

        with self.assertRaisesRegex(ValueError, "Gate must be"):
            self.api.record_approval("9", "HG-7", "APPROVED")
        with self.assertRaisesRegex(ValueError, "Status must be"):
            self.api.record_approval("9", "HG-2", "approve")


if __name__ == "__main__":
    unittest.main()