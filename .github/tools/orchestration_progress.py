import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
import time


ROOT = Path(__file__).resolve().parents[2]
STATE = Path("pipeline/state/orchestration-progress.json")
NAMES = (
    "requirements", "design", "design-review", "planning", "implementation",
    "verification", "code-review", "pr",
)
SUCCESS = ("READY", "READY", "READY", "READY", "READY", "PASS", "APPROVE", "READY")
VERDICTS = (
    ("READY", "BLOCKED"), ("READY", "BLOCKED"), ("READY", "REFINE", "NEEDS-HUMAN"),
    ("READY", "BLOCKED"), ("READY", "BLOCKED"), ("PASS", "FAIL", "BLOCKED"),
    ("APPROVE", "CHANGES-REQUIRED", "NEEDS-HUMAN"), ("READY", "BLOCKED"),
)

PHASE_AGENTS = ("ba-agent", "architect-agent", "design-reviewer-agent", "planner-agent",
                "developer-agent", "tester-agent", "review-agent", "pr-generator-agent")
MEMORY_TIMEOUT = {"complete": 300}

class Tracker:
    def __init__(self, root=ROOT):
        self.root = Path(root).resolve()
        self.state_path = self.root / STATE

    def _set_agent(self, agent=None):          # add inside Tracker
            path = self.root / "pipeline/state/active-agent.json"
            if agent is None:
                path.unlink(missing_ok=True)
            else:
                path.write_text(json.dumps({"agent": agent, "epoch": time.time()}), encoding="utf-8")

    def _memory_failed(self, action, feature_id, number, detail):
        message = f"Memory {action} unavailable: {detail}"
        print(message, file=sys.stderr)
        try:
            log = self.root / "pipeline/memory/lifecycle-failures.log"
            log.parent.mkdir(parents=True, exist_ok=True)
            with log.open("a", encoding="utf-8") as handle:
                handle.write(f"{datetime.now(timezone.utc).isoformat()} feature={feature_id} phase={number}{message}\n")
        except OSError:
            pass

    def _memory(self, action, feature_id, number, query=""):
        script = ROOT / ".github/tools/memory_pipeline/lifecycle.py"
        env = dict(os.environ, PROJECT_DIR=str(self.root))
        try:
            result = subprocess.run(
                [sys.executable, str(script), action, str(feature_id), str(number), query],
                cwd=self.root, env=env, capture_output=True, text=True, encoding="utf-8",
                timeout=MEMORY_TIMEOUT.get(action, 30),
            )
            if result.returncode:
                self._memory_failed(action, feature_id, number, " ".join(result.stderr.split())[:500])
                return ""
            return result.stdout.strip()
        except (OSError, subprocess.SubprocessError) as error:
            self._memory_failed(action, feature_id, number, type(error).__name__)
            return ""

    def _load(self):
        return json.loads(self.state_path.read_text(encoding="utf-8"))

    def _save(self, state):
        temporary = self.state_path.with_name(f"{self.state_path.name}.{os.getpid()}.tmp")
        try:
            temporary.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
            os.replace(temporary, self.state_path)
        finally:
            temporary.unlink(missing_ok=True)

    def _file_exists(self, name):
        file_path = (self.root / name).resolve()
        return file_path.is_relative_to(self.root) and file_path.is_file()

    def _feature(self, state, feature_id):
        try:
            return state["features"][str(feature_id)]
        except KeyError:
            raise ValueError(f"Unknown feature {feature_id}; initialize it first") from None

    def _gate_rows(self, feature_id, gate):
        file_path = self.root / f"pipeline/approvals/feature-{feature_id}-approvals.md"
        if not file_path.exists():
            return []
        rows = [line.split("|") for line in file_path.read_text(encoding="utf-8").splitlines()]
        return [[cell.strip() for cell in row] for row in rows if len(row) > 2 and row[1].strip() == gate]

    def _gate_decision(self, feature_id, gate):
        rows = self._gate_rows(feature_id, gate)
        return rows[-1][2] if rows else None

    def _approved(self, item, feature_id, gate):
        return (self._gate_decision(feature_id, gate) == "APPROVED"
                and len(self._gate_rows(feature_id, gate)) > item["gateBaselines"].get(gate, 0))

    def _publication_snapshot(self, item, feature_id):
        snapshot_path = f"pipeline/state/feature-{feature_id}-hg5-publication.json"
        if not self._file_exists(snapshot_path):
            raise ValueError("Publication snapshot is missing")
        snapshot = json.loads((self.root / snapshot_path).read_text(encoding="utf-8"))
        draft = f"pipeline/pr/feature-{feature_id}-pr.md"
        if (str(snapshot.get("feature")) != str(feature_id) or snapshot.get("draft_path") != draft
                or not self._file_exists(draft)
                or hashlib.sha256((self.root / draft).read_bytes()).hexdigest() != str(snapshot.get("draft_sha256", "")).lower()
                or snapshot.get("tracker_hg5_baseline", {}).get("HG-5") != item["gateBaselines"].get("HG-5")
                or not re.fullmatch(r"[^/\s]+/[^/\s]+", str(snapshot.get("repository", "")))
                or not re.fullmatch(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})", str(snapshot.get("prepared_sha", "")))
                or not snapshot.get("title") or not snapshot.get("base") or not snapshot.get("head")
                or not isinstance(snapshot.get("reviewers"), list)
                or (item.get("branch") and snapshot.get("head") != item["branch"])):
            raise ValueError("Publication snapshot does not match the approved draft, branch, or baseline")
        try:
            timestamp = datetime.fromisoformat(snapshot["utc"].replace("Z", "+00:00"))
            if timestamp.utcoffset() is None or timestamp > datetime.now(timezone.utc):
                raise ValueError
        except (KeyError, AttributeError, TypeError, ValueError):
            raise ValueError("Publication snapshot timestamp is invalid") from None
        return snapshot, timestamp

    def record_approval(self, feature_id, gate, status, note=""):
        feature_id = str(feature_id)
        if not re.fullmatch(r"[1-9]\d*", feature_id):
            raise ValueError("Feature ID must be a positive integer")
        if gate not in {f"HG-{number}" for number in range(1, 7)}:
            raise ValueError("Gate must be HG-1 through HG-6")
        if status not in ("APPROVED", "REJECTED"):
            raise ValueError("Status must be APPROVED or REJECTED")
        item = self._feature(self._load(), feature_id)
        if gate == "HG-5" and status == "APPROVED":
            if item["phases"][7]["status"] != "awaiting_approval":
                raise ValueError("Phase 8 must have a ready draft before HG-5 approval")
            self._assert_prerequisites(item, feature_id, 7)
            self._publication_snapshot(item, feature_id)

        file_path = self.root / f"pipeline/approvals/feature-{feature_id}-approvals.md"
        file_path.parent.mkdir(parents=True, exist_ok=True)
        existing = file_path.read_text(encoding="utf-8") if file_path.exists() else ""
        timestamp = datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
        safe_note = str(note).replace("|", "\\|").replace("\r", " ").replace("\n", " ").strip()
        row = f"| {gate} | {status} | {timestamp} | {safe_note} |\n"
        with file_path.open("a", encoding="utf-8", newline="") as approvals:
            if existing and not existing.endswith(("\n", "\r")):
                approvals.write("\n")
            approvals.write(row)
        return f"Recorded {gate} {status} for feature {feature_id}"

    def _required(self, item, feature_id, index, extras=()):
        prefix = f"feature-{feature_id}"
        artifacts = (
            [item["spec"], f"pipeline/requirements/{prefix}-requirements.md"],
            [f"pipeline/adr/{prefix}-adr.md", f"pipeline/decisions/{prefix}-decisions.md"],
            [f"pipeline/adr/{prefix}-design-review.md"],
            [f"pipeline/plans/{prefix}-plan.md"],
            [item["spec"], f"pipeline/decisions/{prefix}-decisions.md", *extras],
            [f"pipeline/verification/{prefix}-verification.md", *extras],
            [f"pipeline/reviews/{prefix}-code-review.md"],
            [f"pipeline/pr/{prefix}-pr.md"],
        )[index]
        if index in (4, 5) and not extras:
            raise ValueError("Provide the changed code files" if index == 4 else "Provide the test files")
        missing = [name for name in artifacts if not self._file_exists(name)]
        if missing:
            raise ValueError(f"Missing artifacts: {', '.join(missing)}")
        if index == 4 and "artifacts" not in (self.root / item["spec"]).read_text(encoding="utf-8").lower():
            raise ValueError("Spec must contain its Artifacts section")
        return artifacts

    @staticmethod
    def _gate_for(item, index):
        if index == 1:
            return "HG-1"
        if index == 3 and item["phases"][2]["verdict"] == "NEEDS-HUMAN":
            return "HG-2"
        if index == 4:
            return "HG-3"
        if index == 6 and item["phases"][6]["verdict"] == "NEEDS-HUMAN":
            return "HG-4"
        return None

    def _assert_prerequisites(self, item, feature_id, index):
        for previous in range(index):
            phase = item["phases"][previous]
            if phase["status"] != "completed":
                raise ValueError(f"Phase {previous + 1} is not completed")
            missing = [name for name in phase["artifacts"] if not self._file_exists(name)]
            if missing:
                raise ValueError(f"Phase {previous + 1} artifacts missing: {', '.join(missing)}")
        for next_index in range(index + 1):
            gate = self._gate_for(item, next_index)
            if gate and not self._approved(item, feature_id, gate):
                raise ValueError(f"{gate} requires a new approved last recorded row")

    @staticmethod
    def _phase_index(number):
        try:
            value = int(number)
        except (TypeError, ValueError):
            raise ValueError("Phase must be 1 through 8") from None
        if not 1 <= value <= len(NAMES):
            raise ValueError("Phase must be 1 through 8")
        return value - 1

    @staticmethod
    def _reset_from(item, index):
        for current in range(index, len(NAMES)):
            artifacts = item["phases"][current]["artifacts"] if current in (4, 5) and index >= 4 else []
            item["phases"][current].update(
                status="ready" if current == index else "pending", verdict=None, artifacts=artifacts
            )

    def init(self, feature_id, spec, jira="", branch=""):
        feature_id = str(feature_id)
        if not re.fullmatch(r"[1-9]\d*", feature_id):
            raise ValueError("Feature ID must be a positive integer")
        if not re.fullmatch(rf"pipeline/features/feature-{feature_id}-[^/\\]+\.md", spec):
            raise ValueError("Provide the feature spec path")
        state = self._load()
        if feature_id in state["features"]:
            raise ValueError(f"Feature {feature_id} already exists")
        state["features"][feature_id] = {
            "spec": spec, "jira": jira, "branch": branch, "designRetries": 0,
            "reviewRetries": 0, "gateBaselines": {},
            "bugfix": {"status": "pending", "verdict": None, "artifacts": []},
            "phases": [{"name": name, "status": "ready" if index == 0 else "pending",
                        "verdict": None, "artifacts": []} for index, name in enumerate(NAMES)],
        }
        self._save(state)

    def start(self, feature_id, number, query=""):
        state = self._load()
        item = self._feature(state, feature_id)
        index = self._phase_index(number)
        phase = item["phases"][index]
        if phase["status"] not in ("ready", "in_progress", "failed"):
            raise ValueError(f"Cannot start phase {number}: {phase['status']}")
        if ((index == 6 and phase["verdict"] in ("CHANGES-REQUIRED", "NEEDS-HUMAN"))
            or (index == 5 and phase["verdict"] == "FAIL")
                or (index == 2 and phase["verdict"] in ("REFINE", "NEEDS-HUMAN"))):
            raise ValueError("Use rework or resolve before restarting this phase")
        self._assert_prerequisites(item, feature_id, index)
        phase.update(status="in_progress", verdict=None)
        self._save(state)
        self._set_agent(PHASE_AGENTS[index])
        return self._memory("start", feature_id, number, query)

    def finish(self, feature_id, number, verdict, *extras):
        state = self._load()
        item = self._feature(state, feature_id)
        index = self._phase_index(number)
        phase = item["phases"][index]
        if phase["status"] != "in_progress":
            raise ValueError("Phase must be in progress")
        self._assert_prerequisites(item, feature_id, index)
        if verdict not in VERDICTS[index]:
            raise ValueError(f"Invalid verdict {verdict}")
        if verdict == SUCCESS[index]:
            required = self._required(item, feature_id, index, extras)
            phase["artifacts"] = list(dict.fromkeys(
                [*phase["artifacts"], *required] if index in (4, 5) else required
            ))
            if index == 5:
                phase["artifacts"].extend(item.get("verificationBugfixReports", []))
            phase["status"] = "awaiting_approval" if index == 7 else "completed"
            gate = {0: "HG-1", 3: "HG-3", 7: "HG-5"}.get(index)
            if gate:
                item["gateBaselines"][gate] = len(self._gate_rows(feature_id, gate))
            if index + 1 < len(NAMES):
                item["phases"][index + 1]["status"] = "ready"
        else:
            if index in (2, 6):
                phase["artifacts"] = self._required(item, feature_id, index)
            if index == 5 and verdict == "FAIL":
                report = f"pipeline/verification/feature-{feature_id}-verification.md"
                if not self._file_exists(report):
                    raise ValueError(f"Missing artifacts: {report}")
                phase["artifacts"] = list(dict.fromkeys([*phase["artifacts"], report]))
                item["verificationBugfixPending"] = True
                previous = item.get("bugfix", {})
                item["bugfix"] = {"status": "ready", "verdict": None, "artifacts": previous.get("artifacts", [])}
            phase["status"] = "failed"
            if index == 2 and verdict in ("REFINE", "NEEDS-HUMAN"):
                item["gateBaselines"]["HG-2"] = len(self._gate_rows(feature_id, "HG-2"))
            if index == 6 and (verdict == "NEEDS-HUMAN" or
                               (verdict == "CHANGES-REQUIRED" and item["reviewRetries"] >= 2)):
                item["gateBaselines"]["HG-4"] = len(self._gate_rows(feature_id, "HG-4"))
        phase["verdict"] = verdict
        self._save(state)
        self._set_agent(None)
        return self._memory("finish", feature_id, number, verdict)

    def start_bugfix(self, feature_id):
        state = self._load()
        item = self._feature(state, feature_id)
        verification = item["phases"][5]
        if verification["status"] != "failed" or verification["verdict"] != "FAIL" or not item.get("verificationBugfixPending"):
            raise ValueError("Bugfix requires a pending verification failure")
        bugfix = item.setdefault("bugfix", {"status": "ready", "verdict": None, "artifacts": []})
        if bugfix["status"] not in ("ready", "in_progress", "failed"):
            raise ValueError("Bugfix is not ready to start")
        bugfix.update(status="in_progress", verdict=None)
        self._save(state)
        self._set_agent("bugfix-agent")

    def ensure_bugfix(self, feature_id):
        state = self._load()
        item = self._feature(state, feature_id)
        status = "ready" if item.get("verificationBugfixPending") else "pending"
        item.setdefault("bugfix", {"status": status, "verdict": None, "artifacts": []})
        self._save(state)

    def finish_bugfix(self, feature_id, verdict, *extras):
        state = self._load()
        item = self._feature(state, feature_id)
        bugfix = item.get("bugfix", {})
        if bugfix.get("status") != "in_progress" or not item.get("verificationBugfixPending"):
            raise ValueError("Bugfix must be in progress")
        if verdict not in ("READY", "BLOCKED"):
            raise ValueError("Invalid bugfix verdict")
        report = f"pipeline/bugs_finding/feature-{feature_id}-bug-finding.md"
        if verdict == "READY":
            if not extras:
                raise ValueError("Provide the fixed code and regression test files")
            artifacts = [report, *extras]
            missing = [name for name in artifacts if not self._file_exists(name)]
            if missing:
                raise ValueError(f"Missing artifacts: {', '.join(missing)}")
            bugfix["artifacts"] = list(dict.fromkeys([*bugfix.get("artifacts", []), *artifacts]))
        bugfix.update(status="completed" if verdict == "READY" else "failed", verdict=verdict)
        self._save(state)
        self._set_agent(None)

    def publish(self, feature_id, url):
        state = self._load()
        item = self._feature(state, feature_id)
        phase = item["phases"][7]
        self._assert_prerequisites(item, feature_id, 7)
        if phase["status"] != "awaiting_approval" or phase["verdict"] != "READY":
            raise ValueError("Phase 8 must have a ready draft")
        if not self._approved(item, feature_id, "HG-5"):
            raise ValueError("HG-5 requires a new approved last recorded row")
        snapshot, timestamp = self._publication_snapshot(item, feature_id)
        try:
            approved_at = datetime.fromisoformat(self._gate_rows(feature_id, "HG-5")[-1][3].replace("Z", "+00:00"))
            if approved_at.utcoffset() is None or timestamp > approved_at:
                raise ValueError
        except (IndexError, TypeError, ValueError):
            raise ValueError("HG-5 approval timestamp must follow the publication snapshot") from None
        repository = snapshot.get("repository", "")
        if not re.fullmatch(r"https://github\.com/" + re.escape(repository) + r"/pull/[1-9]\d*/?", url):
            raise ValueError("Provide the confirmed GitHub PR URL for the snapshot repository")
        phase.update(status="completed", publicationUrl=url)
        self._save(state)
        return self._memory("complete", feature_id, 8)

    def rework(self, feature_id):
        state = self._load()
        item = self._feature(state, feature_id)
        design, verification, review = item["phases"][2], item["phases"][5], item["phases"][6]
        if design["status"] == "failed" and design["verdict"] == "REFINE":
            if item["designRetries"] >= 2:
                raise ValueError("Design retry limit reached; request HG-2")
            item["designRetries"] += 1
            self._reset_from(item, 1)
        elif review["status"] == "failed" and review["verdict"] == "CHANGES-REQUIRED":
            if item["reviewRetries"] >= 2:
                raise ValueError("Review retry limit reached; request HG-4")
            item["reviewRetries"] += 1
            self._reset_from(item, 4)
        elif verification["status"] == "failed" and verification["verdict"] == "FAIL":
            if not item.get("verificationBugfixPending"):
                raise ValueError("Verification FAIL is not awaiting bugfix recovery")
            if item.get("bugfix", {}).get("status") != "completed":
                raise ValueError("Bugfix must be completed before verification rework")
            report = f"pipeline/bugs_finding/feature-{feature_id}-bug-finding.md"
            if not self._file_exists(report):
                raise ValueError(f"Missing artifacts: {report}")
            verification.update(status="ready", verdict=None)
            bugfix_reports = item.setdefault("verificationBugfixReports", [])
            if report not in bugfix_reports:
                bugfix_reports.append(report)
            item["verificationBugfixPending"] = False
        else:
            raise ValueError("Rework requires CHANGES-REQUIRED or verification FAIL")
        self._save(state)


    def reopen(self, feature_id, number, gate):
        state = self._load()
        item = self._feature(state, feature_id)
        index = self._phase_index(number)
        owners = {"HG-1": 0, "HG-2": 2, "HG-3": 3, "HG-4": 6, "HG-5": 7}
        if gate not in owners or self._gate_decision(feature_id, gate) != "REJECTED":
            raise ValueError("A recorded rejected gate is required")
        if gate == "HG-4" and index != 4:
            raise ValueError("HG-4 rejection must return to Phase 5 (Implementation)")
        if index > owners[gate] or item["phases"][owners[gate]]["status"] == "pending":
            raise ValueError("Invalid phase for this gate rejection")
        self._reset_from(item, index)
        if gate == "HG-4":
            item["reviewRetries"] = 0
            item["gateBaselines"][gate] = len(self._gate_rows(feature_id, gate))
        self._save(state)

    def resolve(self, feature_id, number):
        state = self._load()
        item = self._feature(state, feature_id)
        index = self._phase_index(number)
        phase = item["phases"][index]
        gate = {2: "HG-2", 6: "HG-4"}.get(index)
        eligible = (phase["verdict"] == "NEEDS-HUMAN"
                    or (index == 2 and phase["verdict"] == "REFINE" and item["designRetries"] >= 2)
                    or (index == 6 and phase["verdict"] == "CHANGES-REQUIRED" and item["reviewRetries"] >= 2))
        if not gate or phase["status"] != "failed" or not eligible:
            raise ValueError("No eligible escalation to resolve")
        self._assert_prerequisites(item, feature_id, index)
        if not self._approved(item, feature_id, gate):
            raise ValueError(f"{gate} requires a new approved last recorded row")
        phase.update(artifacts=self._required(item, feature_id, index), status="completed", verdict="NEEDS-HUMAN")
        item["phases"][index + 1]["status"] = "ready"
        self._save(state)

    def resume(self, feature_id):
        item = self._feature(self._load(), feature_id)
        index = next((index for index, phase in enumerate(item["phases"]) if phase["status"] != "completed"), len(NAMES))
        try:
            self._assert_prerequisites(item, feature_id, index)
        except ValueError as error:
            return f"BLOCKED: {error}"
        if index == len(NAMES):
            return ("All phases completed; PR published" if item["phases"][7].get("publicationUrl")
                else "BLOCKED: legacy Phase 8 completion has no recorded PR URL; verify publication")
        phase = item["phases"][index]
        if index == 7 and phase["status"] == "awaiting_approval":
            return ("HG-5 approved; publish PR and record its URL" if self._approved(item, feature_id, "HG-5")
                else "Phase 8 draft ready; awaiting HG-5 approval")
        if index == 6 and phase["verdict"] == "CHANGES-REQUIRED":
            return ("BLOCKED: review retry limit reached; request HG-4" if item["reviewRetries"] >= 2
                    else "Run rework to start the next developer retry")
        if index in (2, 6) and phase["verdict"] == "NEEDS-HUMAN":
            return f"BLOCKED: request {'HG-2' if index == 2 else 'HG-4'} and resolve"
        if index == 2 and phase["verdict"] == "REFINE":
            return ("BLOCKED: design retry limit reached; request HG-2" if item["designRetries"] >= 2
                    else "Run rework to return findings to the architect")
        if index == 5 and phase["verdict"] == "FAIL":
            if item.get("verificationBugfixPending"):
                return f"bugfix-agent: {item.get('bugfix', {}).get('status', 'ready')}; complete recovery before Phase 6 rework"
            return "Run rework to rerun Phase 6 after bugfix recovery"
        return f"Phase {index + 1} ({phase['name']}): {phase['status']}; use start to resume"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Track and resume feature orchestration progress")
    commands = parser.add_subparsers(dest="command", required=True)
    init_parser = commands.add_parser("init")
    init_parser.add_argument("feature_id")
    init_parser.add_argument("spec")
    init_parser.add_argument("jira", nargs="?", default="")
    init_parser.add_argument("branch", nargs="?", default="")
    for name in ("start", "resolve"):
        command = commands.add_parser(name)
        command.add_argument("feature_id")
        command.add_argument("number")
        if name == "start":
            command.add_argument("--query", default="")
    finish_parser = commands.add_parser("finish")
    finish_parser.add_argument("feature_id")
    finish_parser.add_argument("number")
    finish_parser.add_argument("verdict")
    finish_parser.add_argument("extras", nargs="*")
    for name in ("rework", "resume", "ensure-bugfix"):
        command = commands.add_parser(name)
        command.add_argument("feature_id")
    bugfix_start = commands.add_parser("start-bugfix")
    bugfix_start.add_argument("feature_id")
    bugfix_finish = commands.add_parser("finish-bugfix")
    bugfix_finish.add_argument("feature_id")
    bugfix_finish.add_argument("verdict")
    bugfix_finish.add_argument("extras", nargs="*")
    publish_parser = commands.add_parser("publish")
    publish_parser.add_argument("feature_id")
    publish_parser.add_argument("url")
    reopen_parser = commands.add_parser("reopen")
    reopen_parser.add_argument("feature_id")
    reopen_parser.add_argument("number")
    reopen_parser.add_argument("gate")
    approval_parser = commands.add_parser("record-approval")
    approval_parser.add_argument("feature_id")
    approval_parser.add_argument("gate")
    approval_parser.add_argument("status", choices=("APPROVED", "REJECTED"))
    approval_parser.add_argument("--note", default="")
    arguments = vars(parser.parse_args(argv))
    command = arguments.pop("command").replace("-", "_")
    extras = arguments.pop("extras", [])
    try:
        result = getattr(Tracker(), command)(*arguments.values(), *extras)
        print(result or "Progress updated")
        return 0
    except (ValueError, OSError, json.JSONDecodeError) as error:
        print(f"BLOCKED: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())