import copy
import contextlib
import hashlib
import hmac
import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from unittest import mock
import uuid

import satelligence_controller as sc


HEAD = "a" * 40
COMMIT = "b" * 40
TREE = "c" * 40


def spec(**overrides):
    return {
        "id": "npm12-bootstrap", "objective": "Add npm12 root-remote opt-in without changing npm11 behavior.",
        "allowed_paths": ["scripts/orchestration/post-create.mjs", "tests/orchestration.test.mjs"],
        "validators": ["orchestration"],
        "strategies": [{"name": "version_detection", "approach": "Read the resolved npm package metadata and conditionally append only the root flag."}],
        **overrides,
    }


def inspect_info():
    return {"Id": "worker-id", "Name": "/satelligence-worker", "Image": "sha256:" + "e" * 64,
        "Config": {"User": "openhands"}, "State": {"Running": True},
        "HostConfig": {"Privileged": False, "CapDrop": ["ALL"], "SecurityOpt": ["no-new-privileges:true"],
                       "Memory": 4294967296, "NanoCpus": 2000000000, "PidsLimit": 256},
        "Mounts": [{"Type": "bind", "Source": "/separate/task-clone", "Destination": sc.WORKSPACE, "RW": True}],
        "NetworkSettings": {"Networks": {"internal": {"NetworkID": "net-id"}}}}


def metrics():
    return {"stats": {"usage_to_metrics": {
        "default": {"accumulated_token_usage": {"prompt_tokens": 100, "completion_tokens": 20, "reasoning_tokens": 5},
                    "token_usages": [{"response_id": "response1"}, {"response_id": "response2"}]},
        "condenser": {"accumulated_token_usage": {"prompt_tokens": 30, "completion_tokens": 10},
                      "token_usages": [{"response_id": "cond1"}]},
    }}}


def genuine_events():
    return [
        {"id": "action1", "kind": "ActionEvent", "tool_name": "terminal", "action": {"kind": "TerminalAction", "command": "pwd"}},
        {"id": "observation1", "kind": "ObservationEvent", "tool_name": "terminal", "action_id": "action1",
         "observation": {"exit_code": 0, "is_error": False, "content": [{"type": "text", "text": sc.WORKSPACE}]}},
        {"id": "action2", "kind": "ActionEvent", "tool_name": "file_editor", "action": {"command": "str_replace"}},
        {"id": "observation2", "kind": "ObservationEvent", "tool_name": "file_editor", "action_id": "action2",
         "observation": {"is_error": False, "content": [{"type": "text", "text": "Edit applied"}]}},
        {"id": "finish1", "kind": "ActionEvent", "tool_name": "finish", "action": {"kind": "FinishAction", "message": "Changed bootstrap after inspecting package metadata."}},
        {"id": "finished-observation", "kind": "ObservationEvent", "tool_name": "finish", "observation": {}},
    ]


class FakeDocker:
    def __init__(self):
        self.branch = "main"
        self.head = HEAD
        self.dirty = False
        self.parent = None
        self.commit_message = None
        self.refs = {"refs/heads/main": HEAD}
        self.calls = []
        self.failed_validator = False
        self.info = inspect_info()
        self.target = sc.WORKER
        self.candidate_drift = False
        self.verifier_creations = 0

    def inspect(self):
        return copy.deepcopy(self.info)

    def stop(self, task_id):
        self.calls.append(["stop", sc.WORKER])
        self.info["State"]["Running"] = False

    def create_verifier(self, task, worker, timeout):
        assert not worker["State"]["Running"]
        self.verifier_creations += 1
        self.calls.append(["create_verifier", task["verifier"]["name"]])
        return "f" * 64

    def start_verifier(self, task, timeout):
        self.target = task["verifier"]["id"]
        self.calls.append(["start_verifier", self.target])

    def cleanup_verifier(self, task):
        self.calls.append(["cleanup_verifier", task["verifier"].get("id")])
        task["verifier"]["removed"] = True
        self.target = sc.WORKER

    def git(self, args, task_id, timeout=30):
        self.calls.append(list(args))
        if args[:2] == ["status", "--porcelain=v1"]:
            return " M scripts/orchestration/post-create.mjs" if self.dirty else ""
        if args == ["branch", "--show-current"]:
            return self.branch
        if args == ["rev-parse", "HEAD"]:
            return self.head
        if args[:2] == ["switch", "-c"]:
            self.branch = args[2]
            self.refs["refs/heads/" + self.branch] = self.head
            return ""
        if args[0] == "for-each-ref":
            self.refs["refs/heads/" + self.branch] = self.head
            return "\n".join(f"{name} {value}" for name, value in sorted(self.refs.items()))
        if args[0] == "add":
            return ""
        if args == ["write-tree"] or args == ["rev-parse", "HEAD^{tree}"]:
            return TREE
        if "commit" in args:
            self.parent, self.head = self.head, COMMIT
            self.commit_message = args[-1]
            self.dirty = False
            return "committed"
        if args == ["rev-parse", "HEAD^"]:
            return self.parent
        if args == ["log", "-1", "--format=%s"]:
            return self.commit_message
        raise AssertionError(args)

    def run(self, args, task_id, timeout=120):
        self.calls.append(list(args))
        if args[:3] in (["git", "diff", "--name-only"], ["git", "diff", "--cached"]):
            output = "scripts/orchestration/post-create.mjs\0" if self.dirty else ""
            return subprocess.CompletedProcess(args, 0, output, "")
        if args[:2] == ["git", "ls-files"]:
            return subprocess.CompletedProcess(args, 0, "", "")
        if args == ["git", "diff", "--exit-code", "--quiet"]:
            return subprocess.CompletedProcess(args, int(self.candidate_drift), "", "")
        failed = self.failed_validator and args in list(sc.VALIDATORS.values())
        return subprocess.CompletedProcess(args, int(failed), "test evidence", "")


class FakeAPI:
    def __init__(self, docker, status="finished"):
        self.docker = docker
        self.status = status
        self.conversations = {}
        self.created = []
        self.runs = []
        self.pauses = []
        self.event_list = genuine_events()

    def settings(self):
        return {"agent_settings": {"llm": {"max_input_tokens": sc.MAX_INPUT, "max_output_tokens": sc.MAX_OUTPUT,
            "api_mode": "chat", "base_url": sc.RELAY_BASE_URL, "model": sc.LOCAL_LLM_MODEL, "api_key": None}}}

    def create(self, payload):
        self.created.append(payload)
        cid = payload["conversation_id"]
        self.conversations[cid] = {"id": cid}
        self.docker.dirty = True
        return self.get(cid)

    def get(self, cid):
        if cid not in self.conversations:
            return None
        return {**self.conversations[cid], "execution_status": self.status, **metrics()}

    def events(self, cid):
        return copy.deepcopy(self.event_list)

    def run(self, cid):
        self.runs.append(cid)
        self.status = "finished"

    def pause(self, cid):
        self.pauses.append(cid)


class FakeDiskWatchdog:
    def check(self, source, now):
        return {"free_bytes": 100 * 1024**3, "workspace_bytes": 1000,
                "workspace_scanned_at": now, "hard_quota": False}


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = sc.Store(self.temp.name)
        self.docker = FakeDocker()
        self.api = FakeAPI(self.docker)
        self.clock = 1000
        self.controller = sc.Controller(self.store, self.docker, self.api, clock=lambda: self.clock,
            sleeper=lambda _: None, disk_watchdog=FakeDiskWatchdog())

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def add(self, **kwargs):
        return self.store.add(spec(**kwargs))

    def test_complete_task_with_real_observation_shapes_and_owned_commit(self):
        self.add()
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["commit"], COMMIT)
        self.assertEqual(result["branch"], "satelligence/npm12-bootstrap")
        self.assertEqual(self.api.created[0]["confirmation_policy"], {"kind": "AlwaysConfirm"})
        self.assertEqual(self.api.created[0]["max_iterations"], 8)
        self.assertEqual(result["usage_total"], {"requests": 3, "tokens": 160})
        self.assertIn(sc.VALIDATORS["orchestration"], self.docker.calls)
        self.assertFalse(self.docker.info["State"]["Running"])
        self.assertTrue(result["verifier"]["removed"])
        self.assertEqual(result["candidate_tree"], TREE)

    def test_complete_task_never_replays_even_with_missing_worker(self):
        self.add()
        self.controller.run("npm12-bootstrap")
        count = len(self.docker.calls)
        self.docker.info["State"]["Running"] = False
        self.assertEqual(self.controller.run("npm12-bootstrap")["status"], "complete")
        self.assertEqual(len(self.docker.calls), count)
        self.assertEqual(len(self.api.created), 1)

    def test_redacted_settings_restore_only_nonsecret_local_keys(self):
        task = self.add()
        self.controller.begin(task)
        settings = self.api.settings()
        settings["agent_settings"]["condenser"] = {
            "condenser_kind": "llm_summarizing", "enabled": True,
            "max_tokens": 12000, "max_size": 20,
            "llm": copy.deepcopy(settings["agent_settings"]["llm"]),
        }
        settings["agent_settings"]["condenser"]["llm"]["api_key"] = "**********"
        self.api.settings = lambda: settings
        self.controller.create_attempt(task)
        sent = self.api.created[0]["agent_settings"]
        self.assertEqual(sent["llm"]["api_key"], "local-llm")
        self.assertEqual(sent["condenser"]["llm"]["api_key"], "local-llm")
        self.assertEqual(sent["condenser"]["max_tokens"], 12000)
        self.assertIsNone(settings["agent_settings"]["llm"]["api_key"])
        self.assertEqual(settings["agent_settings"]["condenser"]["llm"]["api_key"], "**********")

    def test_inspection_probe_exposes_only_file_editor_and_retains_always_confirm(self):
        # The last real Gate 2 attempt was blocked after Qwen proposed a
        # combined terminal git/pwd/ls diagnostic after condensation.
        # Read-only inspection probes must not advertise that tool.
        from test_progress import Harness
        with tempfile.TemporaryDirectory() as directory:
            fixture = Harness(directory)
            try:
                task = self.add(id="tool-surface-unit", allowed_paths=[],
                                validators=["diff_check"],
                                progress=copy.deepcopy(fixture.spec["progress"]))
                task.update(head=HEAD, branch=self.docker.branch,
                            deadline=self.clock + 900,
                            protected_refs=copy.deepcopy(self.docker.refs))
                supplied = self.api.settings()
                supplied["agent_settings"]["condenser"] = {
                    "condenser_kind": "llm_summarizing",
                    "llm": copy.deepcopy(supplied["agent_settings"]["llm"]),
                    "max_size": 20,
                }
                self.api.settings = lambda: supplied
                self.controller.create_attempt(task)
                sent = self.api.created[0]
                self.assertEqual(sent["agent_settings"]["tools"], [{"name": "file_editor"}])
                self.assertEqual(sent["agent_settings"]["tool_concurrency_limit"], 1)
                self.assertEqual(sent["confirmation_policy"], {"kind": "AlwaysConfirm"})
                message = sent["initial_message"]["content"][0]["text"]
                self.assertIn("Never invoke terminal", message)
                self.assertIn("file_editor", message)
                self.assertIn("AGENTS.md", message)
                self.assertEqual(sent["agent_settings"]["llm"]["max_output_tokens"], sc.MAX_OUTPUT)
                self.assertEqual(len(task["attempts"]), 1)
            finally:
                fixture.close()

    def test_coding_attempt_keeps_existing_reviewed_terminal_tools(self):
        task = self.add()
        self.controller.begin(task)
        self.controller.create_attempt(task)
        self.assertEqual(self.api.created[0]["agent_settings"]["tools"],
                         [{"name": "terminal"}, {"name": "file_editor"}])
        self.assertEqual(self.api.created[0]["confirmation_policy"], {"kind": "AlwaysConfirm"})

    def test_inherited_condenser_llm_is_not_replaced(self):
        task = self.add()
        self.controller.begin(task)
        settings = self.api.settings()
        settings["agent_settings"]["llm"].pop("api_key")
        settings["agent_settings"]["condenser"] = {"condenser_kind": "llm_summarizing", "llm": None}
        self.api.settings = lambda: settings
        self.controller.create_attempt(task)
        sent = self.api.created[0]["agent_settings"]
        self.assertEqual(sent["llm"]["api_key"], "local-llm")
        self.assertIsNone(sent["condenser"]["llm"])

    def test_local_key_normalization_refuses_other_llm_model_or_route(self):
        task = self.add()
        self.controller.begin(task)
        original = self.api.settings()
        for role in ("primary", "condenser"):
            for field, value in (("model", "openai/other-model"), ("base_url", "https://example.invalid/v1")):
                with self.subTest(role=role, field=field):
                    settings = copy.deepcopy(original)
                    llm = settings["agent_settings"]["llm"]
                    if role == "condenser":
                        llm = copy.deepcopy(llm)
                        settings["agent_settings"]["condenser"] = {"llm": llm}
                    llm[field] = value
                    self.api.settings = lambda: settings
                    with self.assertRaises(sc.Stop) as raised:
                        self.controller.create_attempt(task)
                    self.assertEqual(raised.exception.code, "configuration")
                    self.assertFalse(self.api.created)
                    self.assertFalse(task["attempts"])

    def test_distinct_terminal_causes_have_distinct_failure_signatures(self):
        task = self.add()
        self.controller.begin(task)
        first = sc.terminal_error("error", [{"kind": "ConversationErrorEvent", "code": "LLMAuthenticationError",
                                            "detail": "The api_key client option must be set"}])
        second = sc.terminal_error("error", [{"kind": "ConversationErrorEvent", "code": "LLMBadRequestError",
                                             "detail": "unsupported_request_field"}])
        self.controller.fail(task, first)
        self.controller.fail(task, second)
        self.assertEqual(sorted(task["failures"].values()), [1, 1])
        self.assertEqual(task["last_error"]["detail"], "LLMBadRequestError: unsupported_request_field")

    def test_terminal_error_uses_latest_event_and_sanitizes_bounded_detail(self):
        secret = "secret-value-should-never-be-logged"
        detail = 'unsupported_request_field Authorization: Bearer ' + secret + ' api_key="' + secret + '" https://example.invalid/?token=' + secret
        event = {"id": "error2", "kind": "ConversationErrorEvent", "code": "LLMBadRequestError", "detail": detail}
        old = {"id": "error1", "kind": "ConversationErrorEvent", "code": "OldError", "detail": "old cause"}
        error = sc.terminal_error("error", [old, event])
        self.assertIn("LLMBadRequestError: unsupported_request_field", error.detail)
        self.assertNotIn(secret, error.detail)
        self.assertLessEqual(len(error.detail), 594)
        saved = self.store.events("test-conversation", [event])[0]
        self.assertNotIn(secret, sc.canonical(saved))
        self.assertEqual(saved["detail_summary"]["sha256"], sc.sha(detail))
        self.assertEqual(sc.safe_error_text(saved["detail"]), saved["detail"])
        self.assertEqual(len(sc.safe_error_text("x" * 50000)), 512)

    def test_repeated_terminal_cause_keeps_identical_error_counter(self):
        task = self.add()
        self.controller.begin(task)
        for suffix in ("0001", "0002"):
            detail = "unsupported_request_field conversation_id=00000000-0000-0000-0000-00000000" + suffix
            self.controller.fail(task, sc.terminal_error("error", [{"kind": "ConversationErrorEvent",
                                                                   "code": "LLMBadRequestError", "detail": detail}]))
        self.assertEqual(list(task["failures"].values()), [2])

    def test_terminal_state_records_real_conversation_error_cause(self):
        self.add()
        self.api.status = "error"
        self.api.event_list = [{"id": "relay-error", "kind": "ConversationErrorEvent",
                               "code": "LLMBadRequestError", "detail": "unsupported_request_field"}]
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "blocked_agent_error")
        self.assertEqual(result["last_error"], {"code": "agent_error", "detail": "LLMBadRequestError: unsupported_request_field"})

    def test_dirty_start_never_discards_user_work(self):
        self.add()
        self.docker.dirty = True
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "blocked_dirty_start")
        self.assertTrue(self.docker.dirty)
        self.assertFalse(self.api.created)

    def test_waiting_confirmation_blocks_without_autoaccept(self):
        self.add()
        self.api.status = "waiting_for_confirmation"
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "blocked_approval")
        self.assertFalse(self.api.pauses)
        self.api.status = "finished"  # External, explicit review completed.
        self.assertEqual(self.controller.run("npm12-bootstrap")["status"], "complete")
        self.assertEqual(len(self.api.created), 1)

    def test_restart_reuses_saved_uuid_and_does_not_repost_running_job(self):
        task = self.add()
        self.controller.begin(task)
        self.controller.create_attempt(task)
        cid = task["conversation_id"]
        self.store.close()
        self.store = sc.Store(self.temp.name)
        resumed = sc.Controller(self.store, self.docker, self.api, clock=lambda: self.clock,
            sleeper=lambda _: None, disk_watchdog=FakeDiskWatchdog())
        result = resumed.run("npm12-bootstrap")
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["conversation_id"], cid)
        self.assertEqual(len(self.api.created), 1)
        self.assertEqual(self.api.runs, [])

    def test_paused_saved_conversation_resumes_once(self):
        task = self.add()
        self.controller.begin(task)
        self.controller.create_attempt(task)
        self.api.status = "paused"
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "complete")
        self.assertEqual(len(self.api.created), 1)
        self.assertEqual(self.api.runs, [task["conversation_id"]])

    def test_deliberate_blocked_pause_resume_keeps_uuid_and_deadline(self):
        task = self.add()
        self.controller.begin(task)
        self.controller.create_attempt(task)
        task["status"] = "blocked_paused"
        self.store.save(task)
        deadline, cid = task["deadline"], task["conversation_id"]
        self.api.status = "paused"
        self.clock += 20
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["deadline"], deadline)
        self.assertEqual(result["conversation_id"], cid)
        self.assertEqual(len(self.api.created), 1)
        self.assertEqual(self.api.runs, [cid])

    def test_lost_create_response_readback_recovers_without_duplicate_post(self):
        self.add()
        create = self.api.create
        def lost(payload):
            create(payload)
            raise sc.Stop("api_uncertain", "connection closed")
        self.api.create = lost
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "complete")
        self.assertEqual(len(self.api.created), 1)

    def test_unobservable_create_blocks_and_never_reposts(self):
        self.add()
        calls = []
        def failed(payload):
            calls.append(payload)
            raise sc.Stop("api_uncertain", "connection closed")
        self.api.create = failed
        self.assertEqual(self.controller.run("npm12-bootstrap")["status"], "blocked_creation_uncertain")
        self.assertEqual(self.controller.run("npm12-bootstrap")["status"], "blocked_isolation")
        self.assertEqual(len(calls), 1)

    def test_finished_without_genuine_tool_observation_cannot_commit(self):
        self.add()
        self.api.event_list = genuine_events()[-2:]
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "blocked_acceptance")
        self.assertEqual(self.docker.head, HEAD)

    def test_validator_failure_cannot_commit(self):
        self.add()
        self.docker.failed_validator = True
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "blocked_validation_failed")
        self.assertEqual(self.docker.head, HEAD)

    def test_validator_timeout_stops_worker_even_when_canvas_finished(self):
        self.add()
        run = self.docker.run
        def timeout_validator(args, task_id, timeout=120):
            if args == sc.VALIDATORS["orchestration"]:
                raise sc.Stop("command_uncertain", "in-container validator could still run")
            return run(args, task_id, timeout)
        self.docker.run = timeout_validator
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "blocked_command_uncertain")
        self.assertTrue(result["worker_stopped"])
        self.assertIn(["stop", sc.WORKER], self.docker.calls)
        self.assertEqual(self.docker.head, HEAD)

    def test_resource_stop_does_not_stop_replacement_container(self):
        task = self.add()
        task["worker_id"] = "original-worker"
        self.controller.fail(task, sc.Stop("resource", "disk exhaustion"))
        self.assertTrue(task["stop_unconfirmed"])
        self.assertNotIn(["stop", sc.WORKER], self.docker.calls)

    def test_two_identical_failures_stop_despite_three_distinct_strategies(self):
        self.add(strategies=[{"name": "one", "approach": "Inspect metadata and adjust initial policy."},
                             {"name": "two", "approach": "Use a narrowly scoped existing helper path."},
                             {"name": "three", "approach": "Reduce the implementation to a pure version parser."}])
        self.api.status = "error"
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "blocked_agent_error")
        self.assertEqual(len(self.api.created), 2)
        # Restart cannot reset the exhausted duplicate-error budget.
        self.controller.run("npm12-bootstrap")
        self.assertEqual(len(self.api.created), 2)

    def test_deadline_survives_restart(self):
        task = self.add(max_seconds=10)
        self.controller.begin(task)
        self.clock += 11
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "blocked_budget")
        self.assertFalse(self.api.created)

    def test_request_and_total_token_counters_include_condenser(self):
        self.add(max_requests=2)
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "blocked_budget")
        self.assertEqual(self.docker.head, HEAD)

    def test_exact_commit_is_recovered_after_process_death_without_recommit(self):
        task = self.add()
        self.controller.begin(task)
        task.update(status="committing", commit_parent=HEAD, commit_tree=TREE, commit_message="Satelligence: npm12-bootstrap")
        self.store.save(task)
        self.docker.parent, self.docker.head = HEAD, COMMIT
        self.docker.commit_message = task["commit_message"]
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "complete")
        self.assertFalse(any("commit" in c for c in self.docker.calls))

    def test_uncertain_commit_is_not_replayed(self):
        task = self.add()
        self.controller.begin(task)
        task.update(status="committing", commit_parent=HEAD, commit_tree=TREE, commit_message="Satelligence: npm12-bootstrap")
        self.store.save(task)
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "blocked_commit_uncertain")
        self.assertFalse(any("commit" in c for c in self.docker.calls))

    def test_unattended_boolean_without_external_proof_is_rejected(self):
        self.add()
        self.controller.unattended = True
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "blocked_isolation")
        self.assertFalse(self.api.created)

    def test_state_directory_mounted_in_worker_is_rejected(self):
        self.add()
        self.docker.info["Mounts"][0]["Source"] = self.temp.name
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "blocked_isolation")

    def test_known_tmpfs_without_host_source_is_accepted(self):
        self.add()
        self.docker.info["Mounts"].extend({"Type": "tmpfs", "Source": "", "Destination": p} for p in sc.EXPECTED_TMPFS)
        self.assertEqual(self.controller.run("npm12-bootstrap")["status"], "complete")

    def test_tmpfs_cannot_smuggle_host_source_or_unknown_destination(self):
        self.add()
        self.docker.info["Mounts"].append({"Type": "tmpfs", "Source": "/host", "Destination": "/tmp"})
        self.assertEqual(self.controller.run("npm12-bootstrap")["status"], "blocked_isolation")

    def test_head_drift_blocks_and_preserves_branch(self):
        task = self.add()
        self.controller.begin(task)
        self.docker.head = "d" * 40
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "blocked_git_drift")
        self.assertEqual(self.docker.head, "d" * 40)

    def test_main_ref_mutation_is_detected_while_owned_head_unchanged(self):
        task = self.add()
        self.controller.begin(task)
        self.docker.refs["refs/heads/main"] = "d" * 40
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "blocked_git_drift")
        self.assertFalse(self.api.created)

    def test_retry_ready_restart_starts_next_strategy_not_old_failed_conversation(self):
        task = self.add(strategies=[{"name": "one", "approach": "Inspect resolved npm metadata directly."},
                                    {"name": "two", "approach": "Use an existing safe version helper instead."}])
        self.controller.begin(task)
        self.controller.create_attempt(task)
        old = task["conversation_id"]
        task["status"] = "retry_ready"
        self.store.save(task)
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "complete")
        self.assertNotEqual(old, result["conversation_id"])
        self.assertEqual(len(self.api.created), 2)
        self.assertEqual(result["attempts"][-1]["strategy"], "two")

    def test_missing_conversation_after_pause_is_uncertain_and_stops_worker(self):
        task = self.add()
        self.controller.begin(task)
        self.controller.create_attempt(task)
        task["worker_id"] = self.docker.info["Id"]
        self.api.get = lambda cid: None
        self.controller.pause_known(task)
        self.assertTrue(task["pause_unconfirmed"])
        self.assertTrue(task["worker_stopped"])

    def test_last_validator_consuming_deadline_cannot_commit_frozen_candidate(self):
        self.add(max_seconds=10)
        original = self.docker.run
        def consumes_budget(args, task_id, timeout=120):
            result = original(args, task_id, timeout)
            if args == sc.VALIDATORS["orchestration"]:
                self.clock += 11
            return result
        self.docker.run = consumes_budget
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "blocked_budget")
        self.assertFalse(any("commit" in c for c in self.docker.calls))

    def test_validator_cannot_commit_source_rewritten_after_test(self):
        self.add()
        original = self.docker.run
        def rewrites_source(args, task_id, timeout=120):
            result = original(args, task_id, timeout)
            if args == sc.VALIDATORS["orchestration"]:
                self.docker.candidate_drift = True
            return result
        self.docker.run = rewrites_source
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "blocked_validation_drift")
        self.assertEqual(self.docker.head, HEAD)
        self.assertTrue(result["verifier"]["removed"])

    def test_crash_during_verification_cleans_owned_verifier_without_duplicate(self):
        task = self.add()
        self.controller.begin(task)
        task["worker_id"] = self.docker.info["Id"]
        self.controller.prepare_verifier(task)
        self.assertEqual(task["status"], "verifying")
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "blocked_verification_interrupted")
        self.assertTrue(result["verifier"]["removed"])
        self.assertEqual(self.docker.verifier_creations, 1)
        self.assertFalse(self.api.created)

    def test_cli_verifier_cleanup_and_completed_replay_do_not_read_key_from_stopped_worker(self):
        task = self.add()
        task.update(status="verifying", verifier={"id": "f"*64, "name": "satelligence-verifier-npm12-bootstrap",
            "owner": "fixture", "removed": False})
        self.store.save(task)
        self.docker.info["State"]["Running"] = False
        self.docker.key = mock.Mock(side_effect=AssertionError("Stopped worker key must not be read"))
        with mock.patch.object(sc, "Docker", return_value=self.docker), contextlib.redirect_stdout(io.StringIO()) as output:
            status = sc.main(["--state", self.temp.name, "run", "npm12-bootstrap"])
        self.assertEqual(status, 2)
        self.assertEqual(json.loads(output.getvalue())["status"], "blocked_verification_interrupted")
        self.docker.key.assert_not_called()
        task = self.store.get("npm12-bootstrap")
        task["status"] = "complete"
        self.store.save(task)
        with mock.patch.object(sc, "Docker", return_value=self.docker), contextlib.redirect_stdout(io.StringIO()) as output:
            status = sc.main(["--state", self.temp.name, "run", "npm12-bootstrap"])
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(output.getvalue())["status"], "complete")
        self.docker.key.assert_not_called()

    def test_windows_docker_mount_prefix_detects_host_state_inside_bind(self):
        self.add()
        self.docker.info["Mounts"][0]["Source"] = "/run/desktop/mnt/host/c/Tools/Dev/TaskClone"
        self.store.directory = Path("C:/Tools/Dev/TaskClone/controller-state")
        result = self.controller.run("npm12-bootstrap")
        self.assertEqual(result["status"], "blocked_isolation")


class PureTests(unittest.TestCase):
    def test_task_rejects_unbounded_and_arbitrary_host_commands(self):
        for change in ({"validators": ["powershell rm -rf"]}, {"allowed_paths": ["../host"]},
                       {"allowed_paths": ["src/*"]}, {"max_iterations": 9}, {"shell": "pwsh"},
                       {"strategies": [{"name": "same", "approach": "the same exact approach"}] * 2}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                sc.validate_task(spec(**change))

    def test_reasoning_only_empty_response_detection(self):
        event = {"kind": "MessageEvent", "source": "agent", "llm_message": {"content": [], "reasoning_content": "thinking"}}
        with self.assertRaisesRegex(sc.Stop, "Two consecutive"):
            sc.analyze_events([{**event, "id": "one"}, {**event, "id": "two"}])

    def test_earlier_commentary_is_not_a_final_handoff_after_tools(self):
        events = [{"id": "commentary", "kind": "MessageEvent", "source": "agent",
                   "llm_message": {"content": [{"text": "I will inspect now"}]}}]
        events.extend(genuine_events()[:-2])
        self.assertFalse(sc.analyze_events(events)["has_final"])

    def test_nonzero_terminal_exit_is_failure_even_if_is_error_false(self):
        one = {"kind": "ObservationEvent", "tool_name": "terminal", "observation": {"exit_code": 7, "is_error": False, "content": [{"text": "controlled failure"}]}}
        sc.analyze_events([{**one, "id": "one"}])
        with self.assertRaisesRegex(sc.Stop, "Two identical failing"):
            sc.analyze_events([{**one, "id": "one"}, {**one, "id": "two"}])

    def test_error_then_success_recovery_is_not_false_failure(self):
        failed = {"id": "err", "kind": "ObservationEvent", "tool_name": "terminal", "observation": {"exit_code": 7, "is_error": False, "content": [{"text": "controlled failure"}]}}
        result = sc.analyze_events([failed, *genuine_events()])
        self.assertTrue(result["has_final"])
        self.assertEqual(result["observations"], 3)

    def test_usage_does_not_double_count_reasoning_tokens(self):
        self.assertEqual(sc.usage(metrics()), {"requests": 3, "tokens": 160, "prompt_tokens": 130, "completion_tokens": 30})

    def test_pagination_reads_every_page_and_encodes_cursor(self):
        api = sc.Canvas("private-key")
        responses = [{"items": [{"id": "a"}], "next_page_id": "a+b/c"}, {"items": [{"id": "b"}], "next_page_id": None}]
        calls = []
        def request(method, path, *args):
            calls.append(path)
            return responses.pop(0)
        api.request = request
        self.assertEqual(api.events(str(uuid.uuid4())), [{"id": "a"}, {"id": "b"}])
        self.assertIn("a%2Bb%2Fc", calls[1])

    def test_repeated_pagination_cursor_blocks(self):
        api = sc.Canvas("private-key")
        api.request = lambda *args: {"items": [], "next_page_id": "loop"}
        with self.assertRaisesRegex(sc.Stop, "cursor"):
            api.events(str(uuid.uuid4()))

    def test_mutating_command_timeout_is_uncertain_and_never_retried(self):
        import sys
        docker = sc.Docker(None)
        with mock.patch("subprocess.Popen", wraps=subprocess.Popen) as invoke:
            with self.assertRaises(sc.Stop) as exc:
                docker.invoke([sys.executable, "-c", "import time; time.sleep(2)"], timeout=0.1, record=False)
        self.assertEqual(exc.exception.code, "command_uncertain")
        self.assertEqual(invoke.call_count, 1)
        self.assertFalse(invoke.call_args.kwargs["shell"])

    def test_output_capture_is_bounded_before_process_exit(self):
        import sys
        journal = []
        class Recorder:
            def record(self, *args):
                journal.append(args[-1])
        docker = sc.Docker(Recorder())
        with self.assertRaises(sc.Stop) as error:
            docker.invoke([sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'x' * 4000000)"], task_id="fixture", timeout=5)
        self.assertEqual(error.exception.code, "command_uncertain")
        self.assertEqual(len(journal), 1)
        self.assertLessEqual(len(journal[0]["stdout"].encode()), sc.CAPTURE_BYTES_PER_STREAM)
        self.assertTrue(journal[0]["output_truncated"])

    def test_owned_verifier_missing_inspect_is_exact_case_insensitive_only(self):
        verifier="satelligence-verifier-gate3-credential-env-v1"
        docker=sc.Docker(None)
        inputs=[
            "error: no such object: "+verifier+"\n",
            "Error: No such object: "+verifier+"\n",
            "Error response from daemon: No such container: "+verifier+"\n",
        ]
        for stderr in inputs:
            with self.subTest(stderr=stderr):
                docker.invoke=lambda argv, **kwargs: subprocess.CompletedProcess(argv,1,"[]\n",stderr)
                self.assertIsNone(docker.container_info(verifier,missing_ok=True))
                with self.assertRaises(sc.Stop) as bad:
                    docker.container_info(verifier,missing_ok=False)
                self.assertEqual(bad.exception.code,"isolation")
        for stderr in (
            "permission denied while trying to connect to the Docker daemon",
            "Cannot connect to the Docker daemon",
            "error: no such object: other-verifier",
            "error: no such object: "+verifier+"-other",
            "error: no such object: "+verifier+"\npermission denied",
            "unrecognized Docker server error",
        ):
            with self.subTest(stderr=stderr):
                docker.invoke=lambda argv, **kwargs: subprocess.CompletedProcess(argv,1,"[]\n",stderr)
                with self.assertRaises(sc.Stop) as bad:
                    docker.container_info(verifier,missing_ok=True)
                self.assertEqual(bad.exception.code,"isolation")
        docker.invoke=lambda argv, **kwargs: subprocess.CompletedProcess(
            argv,1,"[]\n","error: no such object: satelligence-worker\n")
        with self.assertRaises(sc.Stop):
            docker.container_info("satelligence-worker",missing_ok=True)

    def test_verifier_creation_after_real_lowercase_absent_result(self):
        worker=inspect_info()
        worker["State"]["Running"]=False
        ident="satelligence-verifier-fixture"
        task={"spec":{"id":"fixture"},
              "verifier":{"name":ident,"owner":"fixed-owned-test"}}
        docker=sc.Docker(None)
        calls=[]
        def invoke(argv, *args, **kwargs):
            calls.append(argv)
            if argv==["docker","inspect",ident]:
                return subprocess.CompletedProcess(argv,1,"[]\n",
                    "error: no such object: "+ident+"\n")
            if argv[:3]==["docker","create","--name"]:
                return subprocess.CompletedProcess(argv,0,"f"*64+"\n","")
            raise AssertionError(argv)
        docker.invoke=invoke
        created=docker.create_verifier(task,worker,200)
        self.assertEqual(created,"f"*64)
        self.assertEqual(len(calls),2)
        self.assertEqual(calls[0],["docker","inspect",ident])
        argv=calls[1]
        self.assertEqual(argv[argv.index("--name")+1],ident)
        self.assertEqual(argv[argv.index("--network")+1],"none")
        self.assertEqual(argv[argv.index("--read-only")],"--read-only")
        self.assertIn("--cap-drop",argv)
        self.assertEqual(argv[argv.index("--cap-drop")+1],"ALL")
        self.assertNotIn("docker.sock"," ".join(argv))

    def test_verifier_creation_has_fixed_isolation_and_no_host_secrets(self):
        task = {"spec": {"id": "fixture"}, "verifier": {"name": "satelligence-verifier-fixture", "owner": "trusted-uuid"}}
        worker = inspect_info()
        worker["State"]["Running"] = False
        docker = sc.Docker(None)
        docker.container_info = lambda *args, **kwargs: None
        captured = []
        def invoke(argv, *args, **kwargs):
            captured.append(argv)
            return subprocess.CompletedProcess(argv, 0, "f" * 64, "")
        docker.invoke = invoke
        self.assertEqual(docker.create_verifier(task, worker, 200), "f" * 64)
        argv = captured[0]
        self.assertEqual(argv[argv.index("--network")+1], "none")
        self.assertEqual(argv[argv.index("--entrypoint")+1], "python")
        mounts = [argv[i+1] for i, value in enumerate(argv) if value == "--mount"]
        self.assertEqual(sum(value.startswith("type=bind,") for value in mounts), 1)
        self.assertEqual(sum(value.startswith("type=tmpfs,") for value in mounts), 2)
        self.assertIn("--read-only", argv)
        self.assertIn(worker["Image"], argv)
        self.assertNotIn("/var/run/docker.sock", " ".join(argv))
        self.assertNotIn("API_KEY", " ".join(argv))

    def test_narrow_docker_desktop_mount_translation(self):
        self.assertEqual(sc.host_mount_path("/run/desktop/mnt/host/c/Tools/Dev/Task"), "C:/Tools/Dev/Task")
        self.assertEqual(sc.comparable_host_path("/run/desktop/mnt/host/c/Tools/Dev/Task"), sc.comparable_host_path("c:\\Tools\\Dev\\Task"))
        self.assertEqual(sc.host_mount_path("/run/desktop/mnt/host/not-a-drive/Task"), "/run/desktop/mnt/host/not-a-drive/Task")

    def test_attestation_signature_freshness_identity_and_config_drift(self):
        info, key, now = inspect_info(), b"a" * 32, 10000
        def stamp(epoch):
            return sc.dt.datetime.fromtimestamp(epoch, sc.dt.timezone.utc).isoformat()
        payload = {"version": 1, "observed_at": stamp(now-10), "expires_at": stamp(now+600),
                   "worker_id": info["Id"], "worker_fingerprint": sc.worker_fingerprint(info),
                   "checks": dict.fromkeys(sc.REQUIRED_CHECKS, True)}
        payload["signature"] = hmac.new(key, sc.canonical(payload).encode(), hashlib.sha256).hexdigest()
        sc.verify_attestation(payload, key, info, now)
        with self.assertRaises(sc.Stop):
            sc.verify_attestation(payload, b"b"*32, info, now)
        with self.assertRaises(sc.Stop):
            sc.verify_attestation(payload, key, info, now+400)
        drift = copy.deepcopy(info)
        drift["HostConfig"]["Privileged"] = True
        with self.assertRaises(sc.Stop):
            sc.verify_attestation(payload, key, drift, now)

    def test_store_deduplicates_events_and_does_not_store_raw_reasoning(self):
        with tempfile.TemporaryDirectory() as directory:
            store = sc.Store(directory)
            event = {"id": "a", "kind": "MessageEvent", "source": "agent", "llm_message": {"content": [], "reasoning_content": "private internal reasoning"}}
            first = store.events("cid", [event])
            second = store.events("cid", [event])
            self.assertEqual(first, second)
            self.assertEqual(len(second), 1)
            self.assertNotIn("reasoning_content", second[0]["llm_message"])
            store.close()

    def test_disk_watchdog_enforces_headroom_and_workspace_size_without_claiming_quota(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "sample").write_bytes(b"four")
            with mock.patch.object(sc.shutil, "disk_usage", return_value=SimpleNamespace(free=100 * 1024**3)):
                result = sc.DiskWatchdog().check(directory, 100)
                self.assertEqual(result["workspace_bytes"], 4)
                self.assertFalse(result["hard_quota"])
                with mock.patch.object(sc, "MAX_WORKSPACE_BYTES", 3), self.assertRaisesRegex(sc.Stop, "workspace|Workspace"):
                    sc.DiskWatchdog().check(directory, 100)
            with mock.patch.object(sc.shutil, "disk_usage", return_value=SimpleNamespace(free=1)):
                with self.assertRaisesRegex(sc.Stop, "headroom|free disk"):
                    sc.DiskWatchdog().check(directory, 100)

    def test_actual_http_adapter_against_local_fake_server(self):
        requests = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass
            def do_GET(self):
                requests.append((self.command, self.path, self.headers.get("X-Session-API-Key")))
                if "/events/search" in self.path:
                    body = {"items": [{"id": "one" if "page_id" not in self.path else "two"}],
                            "next_page_id": "next" if "page_id" not in self.path else None}
                else:
                    body = {"execution_status": "finished", **metrics()}
                data = json.dumps(body).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with mock.patch.object(sc, "ENDPOINT", "http://127.0.0.1:" + str(server.server_port)):
                api = sc.Canvas("fake-test-key")
                cid = str(uuid.uuid4())
                self.assertEqual(api.get(cid)["execution_status"], "finished")
                self.assertEqual(api.events(cid), [{"id": "one"}, {"id": "two"}])
                self.assertTrue(all(x[2] == "fake-test-key" for x in requests))
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_durable_queue_survives_real_process_exit(self):
        import sys
        with tempfile.TemporaryDirectory() as directory:
            task_file = Path(directory) / "task.json"
            task_file.write_text(json.dumps(spec()), encoding="utf-8")
            state = Path(directory) / "state"
            script = Path(sc.__file__).resolve()
            first = subprocess.run([sys.executable, str(script), "--state", str(state), "queue", str(task_file)], capture_output=True, text=True, timeout=10)
            self.assertEqual(first.returncode, 0, first.stderr)
            second = subprocess.run([sys.executable, str(script), "--state", str(state), "status"], capture_output=True, text=True, timeout=10)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual(json.loads(second.stdout)[0]["id"], "npm12-bootstrap")
            self.assertEqual(json.loads(second.stdout)[0]["status"], "queued")


if __name__ == "__main__":
    unittest.main(verbosity=2)
