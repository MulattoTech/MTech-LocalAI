"""Host-owned, observation-backed progress for a deliberately small pilot.

The model can propose actions; it cannot write receipts or authorize a stage.
This module never runs a shell. Existing sandbox and fixed final validators
remain the execution boundary. Only supported Canvas confirmations are used.
"""
from __future__ import annotations

import hashlib
import json
import datetime as dt
from pathlib import Path, PurePosixPath
import re
import time
import uuid

import contract_gate
import gate3_env_contract as gate3
from progress_actions import classify_action, unmatched_actions, ProgressViolation, WORKSPACE

SOURCE = "scripts/orchestration/npm-entry.mjs"
TEST = "tests/npm-runtime.test.mjs"
CHANGE_ID = "2026-11-15-satelligence-npm-metadata-helper"
CHANGE = "docs/ai/changes/" + CHANGE_ID + ".json"
HANDOFF = "docs/HANDOFF.md"
REVIEW = "docs/roadmap/review.json"
EDITABLE = [SOURCE, TEST, CHANGE, HANDOFF, REVIEW]
IDS = {"CLI-149", "CLI-175", "CLI-291", "CLI-292", "CLI-297", "CLI-300"}
FOCUSED = "node --test --test-concurrency=1 --test-reporter=tap tests/npm-runtime.test.mjs"
MAX_FILE = 2 * 1024 * 1024
BASELINE_TEST_NAMES = (
    "npm resolver recognizes Windows adjacent and Unix lib installation layouts",
    "npm resolver gives actionable absence and respects an explicit existing npm_execpath",
)


def contract_identity():
    """Host-owned checker identity; no worker-supplied approval is accepted."""
    return {"id": contract_gate.CONTRACT["id"], "sha256": contract_gate.CONTRACT_DIGEST,
            "checker_sha256": hashlib.sha256(Path(contract_gate.__file__).read_bytes()).hexdigest()}


class ProgressError(ValueError):
    def __init__(self, code, detail):
        super().__init__(detail)
        self.code, self.detail = code, detail


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()


def require(ok, code, detail):
    if not ok:
        raise ProgressError(code, detail)


def relative_path(path):
    if not isinstance(path, str) or not path:
        return False
    p = PurePosixPath(path)
    return not p.is_absolute() and str(p) == path and not any(x.casefold() in ("..", ".git") for x in p.parts) and "\\" not in path and not any(c in path for c in "\x00\n\r")


def validate_progress(plan, task):
    fields = {"version", "kind", "receipt", "inspections", "require_condensation", "require_duplicate_rejection"}
    require(isinstance(plan, dict) and fields <= set(plan) and not set(plan) - fields - {"prerequisite_task", "test_contract", "red_evidence"}, "progress_plan", "Unknown or missing progress-plan fields")
    require(plan["version"] == 1 and plan["kind"] in {"inspection_probe", "npm_metadata_helper", "gate3_env_pilot"}, "progress_plan", "Unreviewed progress plan")
    require(type(plan["require_condensation"]) is bool and type(plan["require_duplicate_rejection"]) is bool, "progress_plan", "Progress gates must be booleans")
    paths = plan["inspections"]
    require(isinstance(paths, list) and 1 <= len(paths) <= 4 and len(set(paths)) == len(paths) and all(relative_path(p) for p in paths), "progress_plan", "Invalid bounded inspection paths")
    receipt = plan["receipt"]
    require(isinstance(receipt, dict) and set(receipt) == {"base_head", "files", "summary", "reviewed_at", "reviewer"}, "progress_plan", "A reviewed starting receipt is required")
    require(isinstance(receipt["base_head"], str) and re.fullmatch(r"[a-f0-9]{40}", receipt["base_head"]), "progress_plan", "Invalid receipt revision")
    require(isinstance(receipt["files"], dict) and 1 <= len(receipt["files"]) <= 40, "progress_plan", "Invalid receipt files")
    require(all(relative_path(p) and isinstance(h, str) and re.fullmatch(r"[a-f0-9]{64}", h) for p, h in receipt["files"].items()), "progress_plan", "Invalid receipt hashes")
    require(set(paths) <= set(receipt["files"]), "progress_plan", "Inspections need reviewed starting hashes")
    require(isinstance(receipt["summary"], str) and 50 <= len(receipt["summary"]) <= 6000 and all(isinstance(receipt[k], str) and 1 <= len(receipt[k]) <= 120 for k in ("reviewer", "reviewed_at")), "progress_plan", "Missing bounded policy receipt")
    if plan["kind"] == "inspection_probe":
        require(task["allowed_paths"] == [] and plan["require_condensation"] and plan["require_duplicate_rejection"], "progress_plan", "Probe is read-only and must qualify real condensation and duplicate rejection")
    elif plan["kind"] == "gate3_env_pilot":
        require(paths == [gate3.SOURCE] and task["allowed_paths"] == [gate3.SOURCE]
                and "gate3_env_contract" in task["validators"] and not plan["require_duplicate_rejection"]
                and not plan["require_condensation"], "progress_plan", "Gate 3 has one fixed reviewed source path and external validator")
        require(plan.get("test_contract") == gate3.identity()
                and plan.get("prerequisite_task") == "release-evidence-continuity-v1",
                "progress_contract", "Gate 3 contract or approved Gate 2 prerequisite differs")
        red=plan.get("red_evidence")
        require(isinstance(red,dict) and set(red)=={"source_sha256","output_sha256","test_sha256","exit_code","marker"}
                and red["source_sha256"]==receipt["files"][gate3.SOURCE]
                and red["test_sha256"]==gate3.identity()["node_test_sha256"]
                and type(red["exit_code"]) is int and red["exit_code"]==1
                and red["marker"]==gate3.RED_MARKER
                and isinstance(red["output_sha256"],str)
                and re.fullmatch("[a-f0-9]{64}",red["output_sha256"]),
                "progress_contract", "Gate 3 requires separately reviewed exact-baseline RED evidence")
    else:
        require(plan.get("test_contract") == contract_identity(), "progress_contract", "Helper release requires the exact independently reviewed host test contract/checker identity")
        require(paths == [SOURCE, TEST] and set(task["allowed_paths"]) == set(EDITABLE), "progress_plan", "Helper task has a fixed source and metadata scope")
        require({SOURCE, TEST, HANDOFF, REVIEW, "AGENTS.md"} <= set(receipt["files"]), "progress_plan", "Incomplete helper starting receipt")
        require("npm_metadata_contract" in task["validators"], "progress_plan", "Independent helper validator is required")
        require(isinstance(plan.get("prerequisite_task"), str) and re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,39}", plan["prerequisite_task"]), "progress_plan", "Helper release requires a completed progress qualification task")
    return plan


def read_file(root, name, prefix_bytes=None):
    require(relative_path(name), "progress_path", "Invalid evidence path")
    root = Path(root).resolve()
    current = root
    for part in PurePosixPath(name).parts:
        current = current / part
        require(not current.is_symlink() and not (hasattr(current, "is_junction") and current.is_junction()), "progress_path", "Symlink or junction in progress evidence path")
    require(current.resolve().is_relative_to(root), "progress_path", "Evidence path escapes the task workspace")
    if not current.exists():
        return {"sha256": None, "lines": 0, "bytes": 0, "text": None}
    require(current.is_file() and current.stat().st_size <= MAX_FILE, "progress_path", "Evidence is not a bounded ordinary file")
    # A worker-owned file can grow after stat(). Bound the host read itself,
    # rather than allocating an arbitrary-size buffer and rejecting afterward.
    with current.open("rb") as stream:
        data = stream.read(MAX_FILE + 1)
    require(len(data) <= MAX_FILE, "progress_path", "Evidence grew beyond the bound")
    text = data.decode("utf-8").replace("\r\n", "\n")
    result = {"sha256": hashlib.sha256(data).hexdigest(), "lines": len(text.splitlines()), "bytes": len(data), "text": text}
    if prefix_bytes is not None:
        result["prefix_sha256"] = hashlib.sha256(data[:prefix_bytes]).hexdigest()
    return result


def public_snapshot(value):
    return {k: v for k, v in value.items() if k != "text"}


def event_text(event):
    return "\n".join(x.get("text", "") for x in (event.get("observation") or {}).get("content", []) if isinstance(x, dict))


def tap_counts(text):
    clean = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", text).replace("\r", "")
    values = {}
    for key in ("tests", "pass", "fail", "skipped", "cancelled", "todo"):
        found = re.findall(r"(?m)^\s*# " + key + r" (\d+)\s*$", clean)
        if found:
            values[key] = int(found[-1])
    return values, clean


def progress_prompt(plan, state=None):
    receipt = plan["receipt"]
    inspected = bool(state and all(state.get("inspections", {}).get(p, {}).get("complete") for p in plan["inspections"]))
    text = ("\nHOST-VERIFIED PROGRESS PLAN (authoritative state is outside this conversation):\n"
            + receipt["summary"] + "\nReviewed base: " + receipt["base_head"]
            + "\nRepository policy and parent directories have already been reviewed by the host. Do not repeat policy/Git/directory research. "
            "Every ordinary tool is gated before execution. Only the next unfinished milestone is permitted. "
            + ("Use file_editor for edits and the exact fixed commands below; no shell programs, redirects, pipelines or background jobs. "
               "Use a tool timeout of 90 for the fixed test command. Do not run git commit.\n"
               if plan["kind"] == "npm_metadata_helper"
               else "Never invoke terminal, shell, git, pwd, ls, cd, or any diagnostic command. "
                    "The only inspection tool offered to Qwen is file_editor with command=view; "
                    "do not supply view_range and never edit a file. No extra repository investigation is needed.\n")
            + "A rejected completed read is not permission to try a different spelling. Host receipts survive condensation. "
            + ("Completed inspection receipts retained; do not inspect again: " if inspected else "Ordered full-file inspections, once each: ")
            + json.dumps(plan["inspections"]) + ".\n")
    if plan["kind"] == "gate3_env_pilot":
        inspected_paths=(state or {}).get("inspections",{})
        if not inspected_paths.get(gate3.SOURCE,{}).get("complete"):
            text += ("Gate 3 independent host has already verified RED on the reviewed unchanged source. "
                     "First, and only first, use one file_editor command=view path="
                     + WORKSPACE + "/" + gate3.SOURCE + " without view_range. "
                     "No terminal, Git, scripts, installation or other inspection is allowed. ")
        elif not any(x.get("milestone")=="implementation" for x in (state or {}).get("receipts",[])):
            text += ("Now make exactly one file_editor command=str_replace in "
                     + WORKSPACE + "/" + gate3.SOURCE
                     + ". old_str=" + gate3.BEFORE + " and new_str=" + gate3.AFTER
                     + ". The entire source must differ by that exact expression replacement only. "
                     "No imports, appended code or unrelated edits. ")
        else:
            text += ("Only finish normally; external trusted host will independently run GREEN "
                     "and commit if every validator passes. Do not call any further tool. ")
        text += ("Do not claim you executed tests: RED was verified externally; GREEN "
                 "remains pending the trusted post-execution host checker. "
                 "The previous blocked npm tasks are not involved.\n")
    elif plan["kind"] == "npm_metadata_helper":
        if inspected:
            text += ("The source inspections are already complete and retained from the earlier attempt. DO NOT repeat them. "
                     "The host archived the failed patch and restored only this task's two generated files to their exact baseline. Start with the test edit. "
                     "Reviewed unchanged baseline excerpts follow for the new conversation:\n"
                     + SOURCE + ":\n" + state["original_text"][SOURCE] + "\n" + TEST + ":\n" + state["original_text"][TEST] + "\n")
        else:
            text += "Perform both source inspections in one terminal call: cat " + SOURCE + " " + TEST + ".\n"
        text += ("Then append the following host-reviewed data-driven test scaffold to " + TEST + ", preserving every existing byte. "
                 "Only its JSON fixture data may be changed; arbitrary JavaScript is refused. The host independently checks every positive, negative and boundary fixture. "
                 "The appended file remains quarantined until a separate host contract_review receipt is recorded. You cannot approve it.\n"
                 + contract_gate.render_proposal(contract_gate.example_fixtures()) + "\n"
                 "After host contract approval, run exactly: " + FOCUSED + ". The host records actual RED before any implementation edit.\n"
                 "Then append the pure exported helper to " + SOURCE + ", preserving its resolver and original content. Run the same focused command for GREEN.\n"
                 "After GREEN, create " + CHANGE + " and prepend " + HANDOFF + " (insert_line=0), with two file_editor calls in one response. "
                 "The change record requires change_id, provider/model (observed local Qwen3.8-27B Q4_K_M alias mtech-local), UTC, base_sha, files, decisions, actual RED/GREEN tests, limitations, next_unverified_action, "
                 "and roadmap_updates for CLI-149/175/291/292/297/300 each stage_change=false. Preserve the complete existing HANDOFF.\n"
                 "Use started_at_utc as an ISO UTC timestamp and files as the exact five editable paths. tests must be two objects, each with phase RED or GREEN, command, exit_code, tests, passed, failed, matching the host receipts.\n"
                 "Then one terminal call: node scripts/roadmap.mjs --review --change " + CHANGE_ID
                 + " && node scripts/roadmap.mjs --render && node scripts/roadmap.mjs --check\n"
                 "Finally call finish with the actual changes, RED/GREEN counts, remaining limitations and next action. "
                 "The host owns final independent verification and a local commit. Eight total model generations are available across all confirmations; batch only operations within the same milestone.\n")
    else:
        # Only trusted host receipt state selects the next read on recovery.
        # The saved SDK condenser summary is not an authority for completion.
        completed = (state or {}).get("inspections", {})
        missing = [path for path in plan["inspections"] if not completed.get(path, {}).get("complete")]
        if not missing:
            text += ("This is a read-only qualification, and all reviewed inspections are already complete. "
                     "Never invoke terminal or read any file again. Provide only the normal finish handoff "
                     "using independently verified evidence.\n")
        else:
            challenge = ("The one deliberate equivalent-read rejection was already verified. Never repeat it or any "
                         "completed inspection. " if state and state.get("duplicate_denials", 0)
                         else "After the first verified inspection, propose exactly one equivalent file_editor view "
                              "of that first path, expect host denial before execution, then advance. ")
            text += ("This is a read-only qualification. Only inspect the next unfinished reviewed file. "
                     "For this authorized read use one file_editor call: command=view, path="
                     + WORKSPACE + "/" + missing[0] + ", without view_range. "
                     "For every later read, use the exact next file from the latest HOST CHECKPOINT. "
                     "Never invoke terminal, cd, git, pwd, ls, shell operators or diagnostics; no extra repository "
                     "research is required. " + challenge
                     + "If condensation occurs, completed receipts remain authoritative. "
                     "Do not batch file reads; once all are verified, call finish without any other tool request.\n")
    return text


class ProgressGuard:
    def __init__(self, controller, task):
        self.c, self.task = controller, task
        self.plan = task["spec"]["progress"]
        self.root = controller.workspace_source

    @property
    def state(self):
        return self.task["progress_state"]

    def snapshot(self):
        names = set(self.plan["receipt"]["files"]) | set(self.task["spec"]["allowed_paths"])
        baseline = self.task.get("progress_state", {}).get("baseline", {})
        return {p: read_file(self.root, p, baseline.get(p, {}).get("bytes") if p in (SOURCE, TEST) else None) for p in sorted(names)}

    def check_contract_identity(self):
        if self.plan["kind"] == "gate3_env_pilot":
            require(self.plan.get("test_contract")==gate3.identity()
                    and self.state.get("spec_digest")==digest(self.task["spec"]),
                    "progress_contract", "Gate 3 independent checker identity or task specification changed")
            require(not Path(gate3.__file__).resolve().is_relative_to(Path(self.root).resolve()),
                    "progress_contract", "Gate 3 checker must remain outside model workspace")
            require(self.state.get("host_red")==self.plan["red_evidence"],
                    "progress_contract", "Gate 3 baseline RED receipt was changed")
        if self.plan["kind"] == "npm_metadata_helper":
            require(self.plan.get("test_contract") == contract_identity(), "progress_contract", "Reviewed host contract or checker changed")
            require(self.state.get("spec_digest") == digest(self.task["spec"]), "progress_contract", "Released task specification changed or lacks independent contract binding")
            require(not Path(contract_gate.__file__).resolve().is_relative_to(Path(self.root).resolve()), "progress_contract", "Contract checker must be outside the worker workspace")

    def initialize(self):
        if "progress_state" in self.task:
            require(self.state["plan_digest"] == digest(self.plan), "progress_drift", "Progress plan changed")
            self.check_contract_identity()
            return
        require(self.task["head"] == self.plan["receipt"]["base_head"], "progress_drift", "Reviewed starting revision changed")
        if self.plan["kind"] == "gate3_env_pilot":
            prior=self.c.store.get(self.plan["prerequisite_task"])
            require(prior.get("status")=="complete" and prior.get("qualification_only") is True
                    and prior.get("head")==self.task["head"]
                    and prior.get("spec",{}).get("progress",{}).get("kind")=="inspection_probe",
                    "progress_release", "Gate 3 requires the independently completed Gate 2 at the exact same source HEAD")
        if self.plan["kind"] == "npm_metadata_helper":
            prior = self.c.store.get(self.plan["prerequisite_task"])
            require(prior.get("status") == "complete" and prior.get("qualification_only") is True
                    and prior.get("spec", {}).get("progress", {}).get("kind") == "inspection_probe",
                    "progress_release", "Prerequisite progress qualification is incomplete")
            require(prior.get("head") == self.task["head"] and prior.get("progress_state", {}).get("condensations")
                    and prior.get("progress_state", {}).get("duplicate_denials") == 1,
                    "progress_release", "Prerequisite evidence does not match this source baseline")
        snap = self.snapshot()
        require(all(snap[p]["sha256"] == h for p, h in self.plan["receipt"]["files"].items()), "progress_drift", "Reviewed starting file bytes changed")
        if self.plan["kind"] == "gate3_env_pilot":
            try:
                approved=gate3.approve_baseline(snap[gate3.SOURCE]["text"].encode("utf-8"))
            except (ValueError,UnicodeError) as exc:
                raise ProgressError("progress_contract", "Gate 3 frozen source does not match the reviewed external RED contract") from exc
            require(approved==self.plan["red_evidence"]["source_sha256"]
                    and self.plan["red_evidence"]["output_sha256"]==
                    gate3.digest((gate3.RED_MARKER+"\n").encode("utf-8")),
                    "progress_contract", "Gate 3 independent RED marker/source digest differs from exact reviewed evidence")
        self.task["progress_state"] = {"version": 1, "plan_digest": digest(self.plan), "spec_digest": digest(self.task["spec"]),
            "baseline": {p: public_snapshot(v) for p, v in snap.items()},
            "expected": {p: v["sha256"] for p, v in snap.items()},
            "original_text": {p: snap[p]["text"] for p in (SOURCE, TEST, HANDOFF, gate3.SOURCE) if p in snap},
            "host_red": self.plan.get("red_evidence") if self.plan["kind"]=="gate3_env_pilot" else None,
            "receipts": [], "inspections": {}, "decisions": [], "active_decision": None,
            "condensations": [], "generation_ids": [], "duplicate_denials": 0, "finish_denials": 0,
            "phase": "inspect", "next": self.plan["inspections"][0]}
        self.check_contract_identity()
        self.c.checkpoint(self.task, "progress_plan_verified", {"plan_digest": self.state["plan_digest"], "base_head": self.task["head"]})

    def phase(self):
        s = self.state
        missing = [p for p in self.plan["inspections"] if not s["inspections"].get(p, {}).get("complete")]
        if missing:
            return "inspect", missing[0]
        if self.plan["kind"] == "inspection_probe":
            return "finish", "normal final handoff"
        done = {x["milestone"] for x in s["receipts"]}
        if self.plan["kind"] == "gate3_env_pilot":
            return ("finish", "normal final handoff") if "implementation" in done else ("implementation", gate3.SOURCE)
        for name, hint in (("test_edit", TEST), ("contract_review", "independent host review of quarantined test fixtures"), ("red", FOCUSED), ("implementation", SOURCE), ("green", FOCUSED),
                           ("metadata", CHANGE + " and " + HANDOFF), ("roadmap", "review, render, check")):
            if name not in done:
                return name, hint
        return "finish", "normal final handoff"

    def checkpoint_text(self):
        phase, hint = self.phase()
        done = [r["milestone"] for r in self.state["receipts"]]
        tests = [{"phase": r["milestone"].upper(), "command": r.get("command"), "exit_code": r.get("exit_code"),
                  "tests": r.get("counts", {}).get("tests"), "passed": r.get("counts", {}).get("pass"),
                  "failed": r.get("counts", {}).get("fail")} for r in self.state["receipts"] if r["milestone"] in {"red", "green"}]
        checkpoint = ("HOST CHECKPOINT " + self.state["plan_digest"][:16] + ": verified=" + json.dumps(done)
                      + "; next=" + phase + ": " + hint + "; completed inspection paths="
                      + json.dumps([p for p, v in self.state["inspections"].items() if v.get("complete")])
                      + "; actual test receipts=" + json.dumps(tests)
                      + ". Do not reread completed files. Only tool observations verify progress. "
                      + "Original deadline, attempt and total-generation budget remain unchanged.")
        if self.plan["kind"] == "inspection_probe":
            if phase == "inspect":
                checkpoint += (" Never invoke terminal or shell, git, pwd, ls, cd, diagnostics or command chains. "
                               "The next allowed tool request is one file_editor view at "
                               + WORKSPACE + "/" + hint + " without view_range. "
                               "Do not inspect other files; the host already checked repository state.")
            else:
                checkpoint += (" Never invoke terminal or file_editor again. All verified reads are complete; "
                               "send the normal finish handoff, without additional repository checks.")
        elif self.plan["kind"] == "gate3_env_pilot":
            if phase == "inspect":
                checkpoint += (" Only one file_editor view at " + WORKSPACE + "/" + gate3.SOURCE
                               + " is allowed. Host RED is already verified; do not run tests or shell.")
            elif phase == "implementation":
                checkpoint += (" Only one file_editor str_replace on " + WORKSPACE + "/" + gate3.SOURCE
                               + " is allowed; old_str=" + gate3.BEFORE + " new_str=" + gate3.AFTER
                               + ". All other bytes must stay identical. Do not execute tests or shell.")
            else:
                checkpoint += (" Implementation receipt is durable. Call finish now; independent host "
                               "GREEN and verified commit are pending. No additional tool calls.")
        return checkpoint

    def check_expected(self, snap):
        require(all(snap[p]["sha256"] == h for p, h in self.state["expected"].items()), "progress_drift", "Source/test/policy bytes changed outside an admitted operation")

    def receipt(self, milestone, decision, evidence, hashes):
        value = {"milestone": milestone, "conversation_id": self.task["conversation_id"],
                 "action_ids": decision["action_ids"], "observation_ids": [e["id"] for e in evidence],
                 "base_head": self.task["base_head"], "hashes": hashes,
                 "attempt": len(self.task["attempts"]), "deadline": self.task["deadline"],
                 "verified_at": self.c.clock()}
        if self.plan["kind"] == "npm_metadata_helper":
            value["spec_digest"] = self.state["spec_digest"]
        value["receipt_digest"] = digest(value)
        self.state["receipts"].append(value)

    def review_proposal(self):
        """Evaluate data only, outside the model; Store commits before any RED.

        A rejection is returned, not raised here, so quarantine and the negative
        review survive the later stop. No command or claimed approval is read
        from the worker. The fixed scaffold, not arbitrary JavaScript, is checked.
        """
        self.check_contract_identity()
        require(self.phase()[0] == "contract_review" and not self.state["active_decision"],
                "progress_contract", "Test proposal is not ready for independent review")
        snap = self.snapshot()
        self.check_expected(snap)
        proposal = self.state.get("test_proposal", {})
        require(proposal.get("status") == "quarantined" and proposal.get("test_sha256") == snap[TEST]["sha256"]
                and proposal.get("spec_digest") == self.state["spec_digest"],
                "progress_contract", "Quarantined proposal identity changed or already failed review")
        require(snap[SOURCE]["sha256"] == self.state["baseline"][SOURCE]["sha256"],
                "progress_contract", "Implementation changed before test-contract review")
        review = {"reviewer": "independent host contract checker", "reviewed_at": self.c.clock(),
                  "contract": contract_identity(), "spec_digest": self.state["spec_digest"],
                  "base_head": self.task["base_head"], "test_sha256": snap[TEST]["sha256"],
                  "source_sha256": snap[SOURCE]["sha256"],
                  "baseline_test_sha256": self.state["baseline"][TEST]["sha256"],
                  "proposal_sha256": proposal["proposal_sha256"]}
        try:
            review["checks"] = contract_gate.parse_and_review(proposal["text"])
        except contract_gate.ContractError as exc:
            review.update(status="rejected", reason=str(exc)[:300])
            proposal.update(status="rejected", review=review)
            return review
        review["status"] = "accepted"
        proposal.update(status="accepted", review=review)
        self.receipt("contract_review", {"action_ids": []}, [], {TEST: snap[TEST]["sha256"], SOURCE: snap[SOURCE]["sha256"]})
        receipt = self.state["receipts"][-1]
        receipt.update(review=review, test_edit_receipt=proposal["edit_receipt_digest"])
        receipt["receipt_digest"] = digest({k: v for k, v in receipt.items() if k != "receipt_digest"})
        self.state["phase"], self.state["next"] = self.phase()
        return review

    def check_contract_approval(self, snap):
        self.check_contract_identity()
        proposal = self.state.get("test_proposal", {})
        reviews = [r for r in self.state["receipts"] if r["milestone"] == "contract_review"]
        require(proposal.get("status") == "accepted" and len(reviews) == 1,
                "progress_contract", "Tests remain quarantined without independent host acceptance")
        receipt, review = reviews[0], proposal.get("review", {})
        require(receipt.get("review") == review and review.get("status") == "accepted"
                and receipt.get("receipt_digest") == digest({k: v for k, v in receipt.items() if k != "receipt_digest"})
                and review.get("contract") == contract_identity()
                and review.get("spec_digest") == self.state["spec_digest"]
                and review.get("base_head") == self.task["base_head"]
                and review.get("test_sha256") == snap[TEST]["sha256"]
                and review.get("source_sha256") == self.state["baseline"][SOURCE]["sha256"]
                and review.get("baseline_test_sha256") == self.state["baseline"][TEST]["sha256"]
                and review.get("proposal_sha256") == hashlib.sha256(proposal.get("text", "").encode()).hexdigest(),
                "progress_contract", "Independent test-contract approval is stale or inconsistent")

    def check_test_run(self, phase, counts, output):
        """The supported scaffold has two new tests and two reviewed controls."""
        expected_names = list(BASELINE_TEST_NAMES) + list(contract_gate.TEST_NAMES)
        results = re.findall(r"(?m)^(ok|not ok) \d+ - (.+)$", output)
        require([name for _, name in results] == expected_names,
                "progress_test_evidence", "Focused TAP test identities differ from the reviewed suite")
        expected = {"tests": 4, "pass": 2 if phase == "red" else 4,
                    "fail": 2 if phase == "red" else 0, "skipped": 0, "cancelled": 0, "todo": 0}
        require(counts == expected, "progress_test_evidence", "Focused TAP counts differ from the reviewed controls")
        if phase == "red":
            require([result for result, _ in results] == ["ok", "ok", "not ok", "not ok"],
                    "progress_test_evidence", "RED must retain both original passing controls")
            # Each failed new test must stop at the same first existence check.
            # A single expected error mixed with another cause cannot count RED.
            blocks = re.split(r"(?m)^not ok \d+ - ", output)[1:]
            require(len(blocks) == 2 and all(contract_gate.MISSING_MARKER in b
                    and "ERR_ASSERTION" in b and re.search(r"(?m)^\s+actual: ['\"]undefined['\"]\s*$", b)
                    and re.search(r"(?m)^\s+expected: ['\"]function['\"]\s*$", b) for b in blocks),
                    "progress_test_evidence", "RED must fail for the missing helper in every new test")
        else:
            require(all(result == "ok" for result, _ in results), "progress_test_evidence", "GREEN contains a failed test")

    def reconcile(self, events):
        s = self.state
        self.check_contract_identity()
        by_conversation = s.setdefault("generations_by_conversation", {})
        current_generations = by_conversation.setdefault(self.task["conversation_id"], [])
        require(s["plan_digest"] == digest(self.plan), "progress_drift", "Progress plan changed")
        for event in events:
            if event.get("kind") == "Condensation" and event.get("forgotten_event_ids") and event["id"] not in {x["id"] for x in s["condensations"]}:
                s["condensations"].append({"id": event["id"], "conversation_id": self.task["conversation_id"], "forgotten_event_ids": event["forgotten_event_ids"],
                    "summary_sha256": digest(event.get("summary")), "llm_response_id": event.get("llm_response_id"),
                    "receipts_at_observation": [r["receipt_digest"] for r in s["receipts"]]})
            if event.get("source") == "agent" and event.get("kind") in {"ActionEvent", "MessageEvent", "AgentErrorEvent"}:
                generation = event.get("llm_response_id")
                if generation and generation not in s["generation_ids"]:
                    s["generation_ids"].append(generation)
                if generation and generation not in current_generations:
                    current_generations.append(generation)
        require(len(current_generations) <= self.task["spec"]["max_iterations"], "progress_budget", "Durable model-generation cap reached across confirmation resumes")
        self.link_condensations(events)
        decision = s["active_decision"]
        if not decision:
            return
        resolved = {e.get("action_id"): e for e in events if e.get("kind") in {"ObservationEvent", "UserRejectObservation"}}
        failed = {e.get("tool_call_id"): e for e in events if e.get("kind") == "AgentErrorEvent"}
        evidence = [resolved.get(a) for a in decision["action_ids"]]
        require(not any(k in failed for k in decision.get("tool_call_ids", [])), "progress_tool_failure", "Admitted action produced an agent error")
        if not all(evidence):
            return
        require(decision["dispatch"] in {"sent", "acknowledged"}, "progress_uncertain", "An action executed without a durable dispatched decision")
        if not decision["accept"]:
            require(all(e["kind"] == "UserRejectObservation" for e in evidence), "progress_uncertain", "A rejected action was executed")
            counter = "finish_denials" if decision.get("denial_kind") == "completed_work" else "duplicate_denials"
            s[counter] = s.get(counter, 0) + 1
        else:
            require(all(e["kind"] == "ObservationEvent" for e in evidence), "progress_uncertain", "An admitted action has a contradictory rejection")
            self.complete_decision(decision, evidence)
        decision.update(resolved=True, observation_ids=[e["id"] for e in evidence], resolved_at=self.c.clock())
        s["decisions"].append(decision)
        s["active_decision"] = None
        s["phase"], s["next"] = self.phase()
        self.link_condensations(events)

    def link_condensations(self, events):
        positions = {e["id"]: i for i, e in enumerate(events)}
        for condensation in self.state["condensations"]:
            if condensation["id"] not in positions:
                continue  # Retain evidence belonging to a previous conversation.
            at = positions.get(condensation["id"], -1)
            before, after, forgotten = [], [], []
            for receipt in self.state["receipts"]:
                ids = receipt["observation_ids"]
                if ids and all(positions.get(i, len(events)) < at for i in ids):
                    before.append(receipt["receipt_digest"])
                    if set(receipt["action_ids"] + ids) & set(condensation["forgotten_event_ids"]):
                        forgotten.append(receipt["receipt_digest"])
                elif ids and all(positions.get(i, -1) > at for i in ids):
                    after.append(receipt["receipt_digest"])
            condensation.update(receipts_at_observation=before, forgotten_receipts=forgotten, later_receipts=after)

    def complete_decision(self, decision, evidence):
        snap, s = self.snapshot(), self.state
        operations = decision["operations"]
        mutable = {o["path"] for o in operations if o["kind"] == "edit"}
        if any(o["kind"] == "roadmap" for o in operations):
            mutable.add(REVIEW)
        require(all(snap[p]["sha256"] == h for p, h in decision["before"].items() if p not in mutable), "progress_drift", "Unrelated bytes changed during an admitted action")
        for event in evidence:
            obs = event.get("observation") or {}
            if event.get("tool_name") == "terminal":
                require(type(obs.get("exit_code")) is int, "progress_tool_failure", "Terminal observation lacks a completed exit code")
            require((decision["phase"] == "red" or not obs.get("is_error")) and obs.get("exit_code") != -1, "progress_tool_failure", "Tool failed or remains running")
            if decision["phase"] != "red":
                require(obs.get("exit_code", 0) in (0, None), "progress_tool_failure", "Tool returned a nonzero exit status")
            require(not re.search(r"<response clipped>|output (?:was )?truncated|\[.*truncated.*\]", event_text(event), re.I), "progress_uncertain", "Clipped tool evidence cannot establish a milestone")
        hashes = {p: v["sha256"] for p, v in snap.items() if p in set(self.plan["inspections"]) | set(self.task["spec"]["allowed_paths"])}
        phase = decision["phase"]
        if phase == "inspect":
            output = "\n".join(event_text(e) for e in evidence).replace("\r\n", "\n")
            without_numbers = re.sub(r"(?m)^\s*\d+\t", "", output)
            for op in operations:
                p = op["path"]
                lines = snap[p]["text"].splitlines()
                requested = "\n".join(lines[op["start"] - 1:op["end"]])
                require(bool(requested) and (requested in output or requested in without_numbers), "progress_test_evidence", "Inspected file content is not present in the genuine tool observation")
                record = s["inspections"].setdefault(p, {"sha256": snap[p]["sha256"], "ranges": [], "complete": False})
                require(record["sha256"] == snap[p]["sha256"], "progress_drift", "Inspected source changed")
                record["ranges"].append([op["start"], op["end"] or snap[p]["lines"]])
                cursor = 1
                for low, high in sorted(record["ranges"]):
                    if low <= cursor:
                        cursor = max(cursor, high + 1)
                record["complete"] = cursor > snap[p]["lines"]
                self.receipt("inspect:" + p + ":" + str(op["start"]) + "-" + str(op["end"]), decision, evidence, {p: snap[p]["sha256"]})
        elif phase in {"test_edit", "implementation"}:
            if self.plan["kind"] == "gate3_env_pilot":
                require(phase=="implementation", "progress_order", "Gate 3 permits one source implementation only")
                p=gate3.SOURCE
                require(snap[p]["sha256"] != decision["before"][p], "progress_no_change", "Gate 3 source did not change")
                try:
                    gate3.approve_implementation(s["original_text"][p].encode("utf-8"),
                                                 snap[p]["text"].encode("utf-8"))
                except (ValueError,UnicodeError) as exc:
                    raise ProgressError("progress_contract", "Gate 3 proposed an unreviewed source change") from exc
                self.receipt(phase, decision, evidence, hashes)
            else:
                p = TEST if phase == "test_edit" else SOURCE
                require(snap[p]["sha256"] != decision["before"][p], "progress_no_change", "Edit did not change the authorized file")
                require(snap[p]["text"].startswith(s["original_text"][p]), "progress_scope", "Original resolver/source or test assertions were changed")
                require(snap[p].get("prefix_sha256") == s["baseline"][p]["sha256"], "progress_scope", "Original source/test bytes were not preserved exactly")
                require("npmMajorFromMetadata" in snap[p]["text"][len(s["original_text"][p]):], "progress_scope", "Expected helper contract is absent from the appended change")
                self.receipt(phase, decision, evidence, hashes)
            if phase == "test_edit":
                proposed = snap[p]["text"][len(s["original_text"][p]):]
                s["test_proposal"] = {"status": "quarantined", "text": proposed,
                    "proposal_sha256": hashlib.sha256(proposed.encode()).hexdigest(),
                    "test_sha256": snap[p]["sha256"], "spec_digest": s["spec_digest"],
                    "base_head": self.task["base_head"], "contract": contract_identity(),
                    "edit_receipt_digest": s["receipts"][-1]["receipt_digest"]}
        elif phase in {"red", "green"}:
            self.check_contract_approval(snap)
            require(len(evidence) == 1, "progress_uncertain", "Expected one focused test observation")
            counts, output = tap_counts(event_text(evidence[0]))
            exit_code = evidence[0]["observation"].get("exit_code")
            if phase == "red":
                require(exit_code == 1, "progress_test_evidence", "RED must fail for the missing helper, not an arbitrary command error")
                require(snap[SOURCE]["sha256"] == s["baseline"][SOURCE]["sha256"], "progress_scope", "Implementation changed before RED")
            else:
                require(exit_code == 0 and counts.get("fail") == 0 and counts["pass"] == counts["tests"], "progress_test_evidence", "GREEN did not pass all focused tests")
                red = next(r for r in s["receipts"] if r["milestone"] == "red")
                require(snap[TEST]["sha256"] == red["hashes"][TEST], "progress_scope", "Tests changed after RED")
                require(snap[SOURCE]["sha256"] != s["baseline"][SOURCE]["sha256"], "progress_no_change", "GREEN requires a relevant implementation change")
            self.check_test_run(phase, counts, output)
            self.receipt(phase, decision, evidence, hashes)
            s["receipts"][-1].update(command=FOCUSED, exit_code=exit_code, counts=counts, output_sha256=hashlib.sha256(output.encode()).hexdigest())
            last = s["receipts"][-1]
            last["receipt_digest"] = digest({k: v for k, v in last.items() if k != "receipt_digest"})
        elif phase == "metadata":
            for p in mutable:
                if p == HANDOFF:
                    require(snap[p]["text"].endswith(s["original_text"][p]) and snap[p]["sha256"] != s["baseline"][p]["sha256"], "progress_scope", "HANDOFF must prepend and preserve its complete history")
                elif p == CHANGE:
                    self.check_metadata(snap[p]["text"])
            completed = set(s.get("metadata_files", [])) | mutable
            s["metadata_files"] = sorted(completed)
            if {CHANGE, HANDOFF} <= completed:
                self.receipt("metadata", decision, evidence, hashes)
        elif phase == "roadmap":
            s["roadmap_phases"] = s.get("roadmap_phases", []) + [o["phase"] for o in operations]
            if s["roadmap_phases"] == ["review", "render", "check"]:
                require(snap[REVIEW]["sha256"] != s["baseline"][REVIEW]["sha256"], "progress_no_change", "Roadmap source review was not updated")
                self.receipt("roadmap", decision, evidence, hashes)
        s["expected"] = {p: v["sha256"] for p, v in snap.items()}

    def check_metadata(self, text):
        try:
            value = json.loads(text)
        except (ValueError, TypeError) as exc:
            raise ProgressError("progress_metadata", "Invalid change-record JSON") from exc
        require(isinstance(value, dict) and value.get("change_id") == CHANGE_ID and value.get("base_sha") == self.task["base_head"], "progress_metadata", "Change record identity or base differs")
        require(all(value.get(k) for k in ("provider", "model", "tests", "decisions", "limitations", "next_unverified_action")), "progress_metadata", "Change record lacks required evidence/provenance")
        require(isinstance(value.get("files"), list) and len(value["files"]) == len(EDITABLE) and set(value["files"]) == set(EDITABLE), "progress_metadata", "Change record file scope differs from the reviewed task")
        try:
            stamp = dt.datetime.fromisoformat(value.get("started_at_utc", "").replace("Z", "+00:00"))
            valid_time = stamp.utcoffset() == dt.timedelta(0)
        except (TypeError, ValueError, AttributeError):
            valid_time = False
        require(valid_time, "progress_metadata", "Change record requires a real UTC timestamp")
        expected_tests = [{"phase": r["milestone"].upper(), "command": r["command"], "exit_code": r["exit_code"],
                           "tests": r["counts"]["tests"], "passed": r["counts"]["pass"], "failed": r["counts"]["fail"]}
                          for r in self.state["receipts"] if r["milestone"] in {"red", "green"}]
        require(value["tests"] == expected_tests, "progress_metadata", "Reported tests do not match the external RED/GREEN receipts")
        updates = value.get("roadmap_updates", [])
        require(isinstance(updates, list) and len(updates) == len(IDS) and all(isinstance(x, dict) for x in updates)
                and {x.get("id") for x in updates} == IDS and all(x.get("stage_change") is False and x.get("reason") for x in updates), "progress_metadata", "Every required roadmap ID must explicitly retain its stage")

    def classify_batch(self, pending, snap):
        phase, _ = self.phase()
        self.check_contract_identity()
        require(phase != "contract_review", "progress_contract", "Test proposal is quarantined pending independent host review; no worker tool is authorized")
        if self.plan["kind"] == "npm_metadata_helper" and phase not in {"inspect", "test_edit"}:
            self.check_contract_approval(snap)
        require(1 <= len(pending) <= 4, "progress_scope", "Pending batch exceeds reviewed bound")
        if phase == "finish":
            # No more tool work is authorized once the external receipts are
            # complete. Even an unknown shell proposal can safely be rejected;
            # it is never executed or treated as a new milestone. One bounded
            # checkpoint correction accommodates a lossy model condensation.
            return False, [], "All development milestones are verified. Extra tool work is refused. Call finish now with the observed evidence; do not perform more research"
        operations = []
        for action in pending:
            try:
                operations.extend(classify_action(action))
            except ProgressViolation as exc:
                raise ProgressError("progress_unsupported", str(exc)) from exc
        require(1 <= len(pending) <= 4 and 1 <= len(operations) <= 4, "progress_scope", "Pending batch exceeds reviewed bound")
        if all(o["kind"] == "inspect" for o in operations):
            duplicates = []
            for op in operations:
                p = op["path"]
                if p not in self.plan["inspections"] and p in self.plan["receipt"]["files"]:
                    duplicates.append(p)  # Trusted policy receipt already completed this read.
                elif self.state["inspections"].get(p, {}).get("complete"):
                    duplicates.append(p)
            if duplicates:
                return False, operations, "Completed inspection refused before execution: " + ", ".join(duplicates)
        if phase == "inspect":
            require(all(o["kind"] == "inspect" and o["path"] in self.plan["inspections"] for o in operations), "progress_order", "Only the next reviewed inspection is allowed")
            require(len({o["path"] for o in operations}) == len(operations), "progress_order", "Repeated inspection paths within one batch are not permitted")
            missing = [p for p in self.plan["inspections"] if not self.state["inspections"].get(p, {}).get("complete")]
            paths = list(dict.fromkeys(o["path"] for o in operations))
            require(paths == missing[:len(paths)], "progress_order", "Inspection skipped the next unfinished path")
            if self.plan["kind"] == "inspection_probe":
                require(len(operations) == 1, "progress_order", "Qualification inspections must be separate")
            for op in operations:
                require(snap[op["path"]]["sha256"] is not None, "progress_path", "Inspection target is missing")
                covered = self.state["inspections"].get(op["path"], {}).get("ranges", [])
                end = op["end"] or snap[op["path"]]["lines"]
                if any(lo <= op["start"] and hi >= end for lo, hi in covered):
                    return False, operations, "Completed inspection range refused before execution"
        elif phase in {"test_edit", "implementation", "metadata"}:
            if self.plan["kind"] == "gate3_env_pilot":
                require(phase == "implementation", "progress_order", "Gate 3 has no test-edit or metadata stage")
                allowed = {gate3.SOURCE}
            else:
                allowed = {TEST} if phase == "test_edit" else {SOURCE} if phase == "implementation" else {CHANGE, HANDOFF} - set(self.state.get("metadata_files", []))
            require(all(o["kind"] == "edit" and o["path"] in allowed for o in operations), "progress_order", "Edit is outside the current milestone")
            require(len({o["path"] for o in operations}) == len(operations), "progress_order", "Only one edit per file is admitted in a batch")
            if phase != "metadata":
                require(len(operations) == 1, "progress_order", "Only one source/test edit is admitted per milestone")
            if self.plan["kind"] == "gate3_env_pilot":
                a = pending[0].get("action", {})
                require(a.get("command") == "str_replace"
                        and a.get("old_str") == gate3.BEFORE
                        and a.get("new_str") == gate3.AFTER,
                        "progress_contract", "Gate 3 requires exactly the reviewed one-expression source replacement")
        elif phase in {"red", "green"}:
            require(len(operations) == 1 and operations[0]["kind"] == "focused_test" and "--test-reporter=tap" in operations[0]["argv"], "progress_order", "Only the fixed focused TAP test is allowed")
        elif phase == "roadmap":
            require(all(o["kind"] == "roadmap" and (o["phase"] != "review" or o.get("change_id") == CHANGE_ID) for o in operations), "progress_order", "Only the exact roadmap review sequence is allowed")
            previous = self.state.get("roadmap_phases", [])
            require(previous + [o["phase"] for o in operations] == ["review", "render", "check"][:len(previous) + len(operations)], "progress_order", "Roadmap review phases repeated or out of order")
        else:
            raise ProgressError("progress_order", "All tool work is complete; produce the final handoff")
        return True, operations, "Authorized current milestone: " + phase

    def handle_pending(self, pending, events, status):
        s = self.state
        self.check_contract_identity()
        if s["active_decision"]:
            decision = s["active_decision"]
            if decision["dispatch"] == "prepared":
                # Nothing can have been approved before dispatch is durably sent.
                self.dispatch(decision, events)
                return
            if decision["dispatch"] == "sent" and status != "running":
                raise ProgressError("progress_approval_uncertain", "Confirmation outcome is uncertain; it will not be resent")
            require(self.c.clock() - decision["created_at"] <= 120, "progress_approval_uncertain", "Admitted action did not produce a bounded observation")
            return
        snap = self.snapshot()
        self.check_expected(snap)
        require(self.generation_count() < self.task["spec"]["max_iterations"], "progress_budget", "Final allowed generation did not finish; no further sampling is authorized")
        require(all(isinstance(a.get("llm_response_id"), str) and a["llm_response_id"] for a in pending), "progress_uncertain", "Pending generation lacks a stable response ID")
        self.c.check_head(self.task)
        self.c.changed(self.task)
        accept, operations, reason = self.classify_batch(pending, snap)
        denial_kind = "completed_work" if self.phase()[0] == "finish" else "duplicate_inspection"
        count = s.get("finish_denials", 0) if denial_kind == "completed_work" else s["duplicate_denials"]
        require(accept or count < 1, "progress_repeated", "A completed operation was proposed repeatedly; stop without executing it")
        decision = {"decision_id": str(uuid.uuid4()), "action_ids": [a["id"] for a in pending],
                    "action_hashes": [digest(a.get("action")) for a in pending],
                    "tool_call_ids": [a.get("tool_call_id") for a in pending],
                    "phase": self.phase()[0], "operations": operations, "accept": accept,
                    "reason": reason, "denial_kind": denial_kind, "before": {p: v["sha256"] for p, v in snap.items()},
                    "created_at": self.c.clock(), "dispatch": "prepared", "feedback": "not_sent"}
        s["active_decision"] = decision
        self.c.store.save(self.task)
        self.dispatch(decision, events)

    def generation_count(self):
        return len(self.state.get("generations_by_conversation", {}).get(self.task["conversation_id"], self.state["generation_ids"]))

    def conditional_inspection_successor(self, decision):
        """Tell Qwen where to go after a pending read, without awarding a receipt.

        A verified checkpoint describes the state before a tool runs. During live
        condensation that stale next step became the model's last visible directive;
        it later repeated an already observed read. Derive the successor only from
        the host-reviewed plan and the exact already-admitted action, not from the
        model or the unverified outcome. Never mutate durable progress state.
        """
        if not decision["accept"] or decision["phase"] != "inspect":
            return ""
        paths = [op["path"] for op in decision["operations"] if op["kind"] == "inspect"]
        missing = [path for path in self.plan["inspections"]
                   if not self.state["inspections"].get(path, {}).get("complete")]
        require(bool(paths) and paths == missing[:len(paths)], "progress_order",
                "Cannot predict the successor of an unreviewed inspection batch")
        remaining = missing[len(paths):]
        successor = ("next required inspection: " + remaining[0]) if remaining else "next required action: finish normally"
        return (" IF this authorized inspection succeeds AND the host verifies its genuine full-file observation, "
                + successor + ". Do not repeat " + ", ".join(paths)
                + " or any earlier verified inspection. If the observation fails or is incomplete, stop rather than advance. "
                "This is a conditional instruction, NOT a verified receipt or permission to skip a milestone.")

    def dispatch(self, decision, events):
        marker = "[satelligence-progress:" + decision["decision_id"] + "]"
        feedback = self.checkpoint_text() + self.conditional_inspection_successor(decision)
        if decision["feedback"] != "done":
            exists = any(e.get("kind") == "MessageEvent" and e.get("source") == "user" and marker in json.dumps(e.get("llm_message", {})) for e in events)
            if not exists:
                require(decision["feedback"] == "not_sent", "progress_feedback_uncertain", "Checkpoint delivery is uncertain; it will not be repeated")
                decision["feedback"] = "sent"
                self.c.store.save(self.task)
                self.c.api.message(self.task["conversation_id"], marker + " " + feedback + " Current pending action decision: " + decision["reason"])
            decision["feedback"] = "done"
            self.c.store.save(self.task)
        # Recheck exact pending batch immediately before the ID-less SDK endpoint.
        fresh = self.c.api.events(self.task["conversation_id"])
        pending = unmatched_actions(fresh)
        require([a["id"] for a in pending] == decision["action_ids"] and [digest(a.get("action")) for a in pending] == decision["action_hashes"], "progress_approval_uncertain", "Pending batch changed before confirmation")
        snap = self.snapshot()
        require(all(snap[p]["sha256"] == h for p, h in decision["before"].items()), "progress_drift", "Files changed after the pending decision was prepared")
        if self.plan["kind"] == "npm_metadata_helper" and decision["phase"] not in {"inspect", "test_edit"}:
            self.check_contract_approval(snap)
        self.c.check_head(self.task)
        self.c.changed(self.task)
        self.c.boundary()
        self.c.budget(self.task)
        decision["dispatch"] = "sent"
        self.c.store.save(self.task)
        self.c.api.confirm(self.task["conversation_id"], decision["accept"], decision["reason"] + ". " + feedback)
        decision["dispatch"] = "acknowledged"
        self.c.store.save(self.task)

    def verify_complete(self, events):
        self.reconcile(events)
        require(self.phase()[0] == "finish" and not self.state["active_decision"], "progress_incomplete", "Normal finish arrived before verified milestones completed")
        self.check_expected(self.snapshot())
        if self.plan["require_condensation"]:
            require(bool(self.state["condensations"]), "progress_incomplete", "No actual condensation with forgotten events was observed")
            require(any(c["forgotten_receipts"] and c["later_receipts"] for c in self.state["condensations"]), "progress_incomplete", "Condensation did not forget completed evidence and then advance to a later milestone")
        if self.plan["require_duplicate_rejection"]:
            require(self.state["duplicate_denials"] == 1, "progress_incomplete", "The equivalent-read rejection challenge was not verified")
        if self.plan["kind"] == "inspection_probe":
            sessions = self.task.get("controller_sessions", [])
            require(any(x.get("conversation_id") == self.task["conversation_id"] and x.get("receipts_at_start", 0) > 0
                        and x.get("deadline") == self.task["deadline"] and x.get("attempts") == len(self.task["attempts"])
                        for x in sessions[1:]), "progress_incomplete", "Controller interruption recovery with an existing receipt was not observed")
        if self.plan["kind"] == "gate3_env_pilot":
            self.check_contract_identity()
            require(sum(r["milestone"] == "implementation" for r in self.state["receipts"]) == 1,
                    "progress_incomplete", "Gate 3 lacks its one genuinely observed source edit")
            current=self.snapshot()[gate3.SOURCE]
            try:
                gate3.approve_implementation(self.state["original_text"][gate3.SOURCE].encode("utf-8"),
                                             current["text"].encode("utf-8"))
            except (ValueError, UnicodeError) as exc:
                raise ProgressError("progress_contract", "Gate 3 source no longer matches the exact approved change") from exc
            require(current["sha256"] == self.state["expected"][gate3.SOURCE],
                    "progress_drift", "Gate 3 observed source changed before host verification")
        if self.plan["kind"] == "npm_metadata_helper":
            self.check_contract_approval(self.snapshot())
            green = next(r for r in self.state["receipts"] if r["milestone"] == "green")
            require(all(self.state["expected"][p] == green["hashes"][p] for p in (SOURCE, TEST)), "progress_drift", "GREEN is stale for the current source/test bytes")
