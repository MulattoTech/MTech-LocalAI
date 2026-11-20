"""Independent offline tests for the installed-runtime ownership boundary.

No Docker daemon or installed SDK is contacted. The command ledger refuses every
unrecognised invocation; guard tests invoke only the public audit callback.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import socket
import stat
import shutil
import sys
import tempfile
import time
import types
import unittest
from unittest import mock

import installed_runtime as runtime
import installed_runtime_probe as probe


IMAGE = "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1"
CONTAINER = "a" * 64
OTHER_CONTAINER = "b" * 64
RUN = "0123456789abcdef0123456789abcdef"
CANARY = "NONSECRET_REJECTED_VALUE_CANARY"
IMAGE_NAMES = (
    "ACP_NODE_DIR", "AGENT_CANVAS_BASE_PATH", "AGENT_CANVAS_BUILD_GIT_REF",
    "AGENT_CANVAS_BUILD_GIT_SHA", "CHROME_BIN", "CHROMIUM_FLAGS", "CODE_SERVER_ROOT",
    "EDITOR", "GIT_EDITOR", "LANG", "LC_ALL", "LD_LIBRARY_PATH", "LOG_JSON",
    "OH_ACP_SKILL_SOURCING", "OH_ENABLE_VSCODE", "OPENHANDS_BUILD_GIT_REF",
    "OPENHANDS_BUILD_GIT_SHA", "PATH", "PUPPETEER_EXECUTABLE_PATH", "VISUAL",
    "VITE_POSTHOG_API_KEY",
)
IMAGE_ENV = [name + "=" + CANARY for name in IMAGE_NAMES]

# Exact urllib3 2.8.0 function, lines 114-134, MIT-licensed upstream source:
# https://github.com/urllib3/urllib3/blob/b1d30ab61fe0db8f11092805e8c5ac43e091064a/src/urllib3/util/connection.py
# Full notice: adjacent INSTALLED-RUNTIME-REFERENCE-LICENSES.txt.
# This fixture executes only with a synthetic socket facade, never the network.
IPV6_PROBE_SOURCE = '''def _has_ipv6(host: str) -> bool:
    """Returns True if the system can bind an IPv6 address."""
    sock = None
    has_ipv6 = False

    if socket.has_ipv6:
        # has_ipv6 returns true if cPython was compiled with IPv6 support.
        # It does not tell us if the system has IPv6 support enabled. To
        # determine that we must bind to an IPv6 address.
        # https://github.com/urllib3/urllib3/pull/611
        # https://bugs.python.org/issue658327
        try:
            sock = socket.socket(socket.AF_INET6)
            sock.bind((host, 0))
            has_ipv6 = True
        except Exception:
            pass

    if sock:
        sock.close()
    return has_ipv6
'''

# Exact filelock function, lines 61-76, MIT-licensed upstream source:
# https://github.com/tox-dev/filelock/blob/20929f7d1439d5fa1df158fcac87b60815f5d422/src/filelock/_strict.py
# Full notice: adjacent INSTALLED-RUNTIME-REFERENCE-LICENSES.txt.
# The fixture uses owned temporary files, real os.link, and no installed SDK.
LINK_PROBE_SOURCE = '''def _probe_link_follow_symlinks() -> bool:
    # os.supports_follow_symlinks lists os.link on PyPy, but its linkat then rejects follow_symlinks=False with EINVAL,
    # and Windows raises NotImplementedError for the option outright. Link a throwaway file for real so the answer
    # reflects the runtime rather than its advertisement, and treat any failure as "not honored": the option only
    # hardens a source this process created with O_EXCL, so skipping it is safe, and a real environment fault surfaces
    # when the actual link runs.
    if not _HAS_LINK:
        return False
    try:
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory, "probe-source")
            source.touch()
            os.link(source, Path(directory, "probe-link"), follow_symlinks=False)
    except (OSError, NotImplementedError, ValueError):
        return False
    return True
'''


def encoded(value):
    return json.dumps(value, sort_keys=True, allow_nan=False).encode("utf-8")


def metadata(plan):
    """Synthetic Docker shape: fixed intended boundaries, not a live receipt."""
    mounts, declarations = [], []
    for destination, source in plan["binds"].items():
        mounts.append({"Type": "bind", "Source": source, "Destination": destination,
                       "RW": False, "Propagation": "rprivate"})
        declarations.append({"Type": "bind", "Source": source, "Target": destination,
                             "ReadOnly": True, "BindOptions": {"Propagation": "rprivate"}})
    for destination, size, mode in (("/pilot", 134217728, 0o1777),
                                    ("/tmp", 16777216, 0o1777),
                                    ("/projects", 1048576, 0o1777),
                                    ("/home/openhands/.openhands", 1048576, 0o700)):
        mounts.append({"Type": "tmpfs", "Source": "", "Destination": destination, "RW": True})
        declarations.append({"Type": "tmpfs", "Target": destination,
                             "TmpfsOptions": {"SizeBytes": size, "Mode": mode}})
    return {
        "Id": CONTAINER, "Name": "/" + plan["name"], "Image": IMAGE,
        "Config": {"Image": IMAGE, "User": "10001:10001", "Entrypoint": ["/usr/bin/env"],
                   "Cmd": plan["command"], "WorkingDir": "/pilot", "Healthcheck": {"Test": ["NONE"]},
                   "Env": [key + "=" + value for key, value in sorted(plan["environment"].items())],
                   "Labels": {"com.mtech.satelligence.qualifier": "b01j",
                              "com.mtech.satelligence.run": plan["run_id"]}},
        "State": {"Status": "created", "Running": False, "Pid": 0, "Paused": False,
                  "Restarting": False, "Dead": False, "OOMKilled": False, "ExitCode": 0},
        "NetworkSettings": {"Networks": {"none": {}}}, "Mounts": mounts,
        "HostConfig": {"NetworkMode": "none", "PortBindings": {}, "PublishAllPorts": False,
                       "Links": None, "ExtraHosts": None, "ReadonlyRootfs": True,
                       "Privileged": False, "CapAdd": None, "CapDrop": ["ALL"], "Devices": [],
                       "DeviceRequests": None, "DeviceCgroupRules": None,
                       "SecurityOpt": ["no-new-privileges:true"], "PidMode": "", "IpcMode": "private",
                       "UTSMode": "", "UsernsMode": "", "CgroupnsMode": "private", "VolumesFrom": None,
                       "Memory": 4294967296, "MemorySwap": 4294967296, "NanoCpus": 2000000000,
                       "PidsLimit": 256, "ShmSize": 8388608, "RestartPolicy": {"Name": "no", "MaximumRetryCount": 0},
                       "LogConfig": {"Type": "json-file", "Config": {"max-size": "1m", "max-file": "1"}},
                       "Binds": None, "Tmpfs": None, "Mounts": declarations},
    }


def blocked_probe():
    """Complete observation stopped before imports: a valid negative result."""
    names = ("input_and_environment", "kernel_boundary", "source_pins", "distribution_inventory",
             "installed_imports", "request_validation", "launch_source", "agent_construction",
             "direct_local_conversation", "server_no_message_creation", "imported_module_inventory")
    qualifications = ("reviewed_source_pins_matched", "installed_imports_qualified",
                      "request_model_validation_qualified", "installed_agent_construction_qualified",
                      "direct_local_conversation_qualified", "server_no_message_creation_qualified",
                      "full_agent_tool_initialization_qualified", "first_message_ambient_paths_qualified",
                      "compiled_canvas_server_qualified", "normal_site_startup_qualified",
                      "model_or_inference_qualified", "live_application_admission_qualified")
    return {
        "schema_version": 1, "scope": "real_installed_python_packages_fixed_public_fixture",
        "admission": "BLOCKED", "activation_released": False, "completed": True,
        "candidate_sha256": "0de9932bec1d5a1d726348272e60840e9f8c04140be5b136b622e472b7c2dd26",
        "contract_sha256": runtime.CONTRACT_SHA256, "image_id_expected": IMAGE,
        "image_identity_verified_by_host_not_process": True,
        "interpreter": {"implementation": "cpython", "version": "3.13.0"},
        "stages": [{"name": name, "status": "FAILED" if i == 0 else "NOT_RUN",
                    "code": "ENVIRONMENT_UNQUALIFIED" if i == 0 else "PREVIOUS_STAGE_REQUIRED"}
                   for i, name in enumerate(names)],
        "qualifications": {name: False for name in qualifications}, "provenance": {}, "controls": {},
        "os_boundary": None,
        "limits": {"cooperative_seconds": 60.0, "report_bytes": 131072, "python_log_bytes": 262144,
                   "host_deadline_and_container_cleanup_required": True},
        "effects": {"model_request_submitted": False, "sdk_tool_execution_requested": False,
                    "server_listener_requested": False, "saved_application_state_requested": False,
                    "fresh_owned_local_persistence_requested": False},
        "shutdown": {"explicit_local_close_required_if_constructed": True,
                     "interpreter_atexit_callbacks_executed": False,
                     "normal_interpreter_and_sdk_shutdown_qualified": False,
                     "host_exact_container_cleanup_required": True},
        "error_code": "ENVIRONMENT_UNQUALIFIED",
        "guard": {"unexpected_denials": 0, "counts": {}, "process_attempts": [],
                  "application_methods_stubbed_to_success": False, "sdk_effectful_call_tripwires": False,
                  "python_interception_is_os_sandbox": False, "all_filesystem_metadata_calls_intercepted": False,
                  "bootstrap_ipv6": {"source_sha256": "2633bbdb69731e5ccb5cf4e4afd65605d86c7979cc5633126f50c92d5ad74a74",
                                     "source_verified": False, "helper_calls": 0,
                                     "socket_creation_attempts": 0, "bind_attempts": 0,
                                     "closed_or_never_opened": True, "capability_result": None,
                                     "completed": False, "window_closed": True},
                  "bootstrap_filelock_link": {"source_sha256": "41564e8e8253a0ac0ed146fdaebdbed94afa3f7d604bd6b0ce25410f8dc436df",
                                              "source_verified": False, "helper_calls": 0,
                                              "temporary_directory_attempts": 0, "link_attempts": 0,
                                              "temporary_directory_removed": True, "capability_result": None,
                                              "completed": False, "window_closed": True}},
        "captured_output": {"observed_bytes": 0, "hashed_prefix_bytes": 0,
                            "sha256": hashlib.sha256(b"").hexdigest(), "overflow": False,
                            "raw_content_emitted": False, "scope": "python_stdout_and_stderr_streams"},
        "elapsed_ms": 1.0,
    }


class FakeDockerLedger:
    """Only synthetic commands; unexpected commands raise, never fall through."""
    def __init__(self, *, mutation=None, failure=None, ambiguous=False, unowned=False, daemon_extra=False):
        self.mutation = mutation
        self.failure = failure
        self.ambiguous = ambiguous
        self.unowned = unowned
        self.daemon_extra = daemon_extra
        self.calls = []
        self.object = None
        self.plan = None
        self.root = None
        self.exists = False
        self.created = False
        self.removed = False
        self.report = blocked_probe()

    def __call__(self, argv, *, timeout_seconds, max_stdout_bytes, max_stderr_bytes):
        assert 0 < timeout_seconds <= 120
        assert 0 < max_stdout_bytes <= 262144
        assert max_stderr_bytes == 8192
        args = list(argv)
        if args[:3] == ["docker", "context", "inspect"]:
            assert args == ["docker", "context", "inspect", "desktop-linux", "--format", "{{json .Endpoints.docker.Host}}"]
            self.calls.append(("context", args))
            return encoded("npipe:////./pipe/dockerDesktopLinuxEngine")
        assert args[:2] == ["docker", "--config"]
        assert args[3:5] == ["--host", "npipe:////./pipe/dockerDesktopLinuxEngine"]
        config = Path(args[2]); self.root = config.parent
        assert (config / "config.json").read_bytes() == b"{}\n"
        args = args[5:]
        kind = args[0] if args[0] in ("info", "image") else args[1]
        self.calls.append((kind, args))
        if args[:1] == ["info"]:
            assert args[1:2] == ["--format"]
            assert args[2].startswith('{"id":') and not args[2].startswith('{{"id":')
            value = {"id": "synthetic-owned-daemon", "os": "linux", "version": "29.9.3"}
            if self.daemon_extra:
                value["unexpected"] = CANARY
            return encoded(value)
        if args == ["image", "inspect", IMAGE]:
            return encoded([{"Id": IMAGE, "Os": "linux", "Architecture": "amd64",
                             "Config": {"Volumes": {"/projects": {}, "/home/openhands/.openhands": {}},
                                        "Env": IMAGE_ENV}}])
        if args[:2] == ["container", "ls"]:
            assert args[2:6] == ["--all", "--no-trunc", "--filter", args[5]]
            assert args[5].startswith("name=^/satelligence-b01j-") and args[5].endswith("$")
            assert args[6:] == ["--format", "{{.ID}}"]
            if self.ambiguous and self.created:
                return (CONTAINER + "\n" + OTHER_CONTAINER + "\n").encode()
            return (CONTAINER + "\n").encode() if self.exists else b""
        if args[:2] == ["container", "create"]:
            assert not self.created
            run_id = next(x.split("=", 1)[1] for x in args if x.startswith("com.mtech.satelligence.run="))
            self.plan = runtime.build_plan(self.root / "inputs", run_id, IMAGE_ENV)
            assert args == self.plan["create_args"]
            self.object = metadata(self.plan)
            if self.mutation:
                self.mutation(self.object)
            if self.unowned:
                self.object["Config"]["Labels"]["com.mtech.satelligence.run"] = "f" * 32
            self.created = self.exists = True
            Path(self.plan["cidfile"]).write_text(CONTAINER + "\n", encoding="ascii")
            if self.failure == "create_timeout":
                raise runtime.QualificationError("COMMAND_TIMEOUT")
            if self.failure == "create_malformed":
                return b"malformed " + CANARY.encode()
            return (CONTAINER + "\n").encode()
        assert len(args) == 3 and args[0] == "container" and args[2] == CONTAINER, args
        if kind == "inspect":
            assert self.exists
            return encoded([self.object])
        if kind == "start":
            self.object["State"].update(Status="running", Running=True, Pid=123)
            return (CONTAINER + "\n").encode()
        if kind == "wait":
            if self.failure in ("wait_timeout", "wait_overflow"):
                raise runtime.QualificationError("COMMAND_TIMEOUT" if self.failure == "wait_timeout" else "COMMAND_OUTPUT_LIMIT")
            self.object["State"].update(Status="exited", Running=False, Pid=0)
            return b"0\n"
        if kind == "logs":
            if self.failure == "logs_overflow":
                raise runtime.QualificationError("COMMAND_OUTPUT_LIMIT")
            if self.failure == "logs_private_error":
                raise RuntimeError(CANARY)
            return encoded(self.report)
        if kind == "kill":
            if self.failure == "kill_failure":
                raise runtime.QualificationError("COMMAND_EXIT_FAILED")
            self.object["State"].update(Status="exited", Running=False, Pid=0)
            return (CONTAINER + "\n").encode()
        if kind == "rm":
            if self.failure == "rm_failure":
                raise runtime.QualificationError("COMMAND_EXIT_FAILED")
            self.exists = False; self.removed = True
            return (CONTAINER + "\n").encode()
        raise AssertionError("Unexpected fake Docker command")

    def dispose_retained_test_inputs(self):
        if self.root is not None and self.root.exists():
            def repair(function, path, exc):
                os.chmod(path, 0o700); function(path)
            shutil.rmtree(self.root, onerror=repair)


class PlanAndBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="installed-boundary-test-")
        self.addCleanup(self.temp.cleanup)
        self.plan = runtime.build_plan(Path(self.temp.name), RUN, IMAGE_ENV)

    def reject(self, value):
        with self.assertRaises(runtime.QualificationError) as caught:
            runtime.validate_created(value, self.plan)
        self.assertNotIn(CANARY, str(caught.exception))

    def test_plan_clears_image_values_and_uses_explicit_environment_and_no_start(self):
        self.assertNotIn(CANARY, json.dumps(self.plan))
        self.assertEqual(self.plan["create_args"][:2], ["container", "create"])
        self.assertIn("--pull=never", self.plan["create_args"])
        self.assertEqual(self.plan["entrypoint"], ["/usr/bin/env"])
        command = self.plan["command"]
        self.assertEqual(command[0], "-i")
        self.assertEqual(command[-6:], ["/usr/local/bin/python3.13", "-I", "-S", "-B",
                                       "/opt/pilot/installed_runtime_probe.py", "--json"])
        self.assertIn("HOME=/pilot/home", command)
        self.assertIn("OH_PERSISTENCE_DIR=/pilot/state", command)
        self.assertNotIn("--privileged", self.plan["create_args"])
        self.assertNotIn("--gpus", self.plan["create_args"])

    def test_valid_created_metadata_has_only_safe_projection(self):
        result = runtime.validate_created(metadata(self.plan), self.plan)
        self.assertTrue(result["read_only_root"])
        self.assertFalse(result["existing_volumes_used"])
        self.assertNotIn(self.temp.name, json.dumps(result))
        self.assertNotIn(CANARY, json.dumps(result))

    def test_invalid_or_ambiguous_image_environment_and_run_id_refused(self):
        for env in (IMAGE_ENV + [IMAGE_ENV[0]], IMAGE_ENV + ["HTTP_PROXY=" + CANARY], IMAGE_ENV[:-1], [None]):
            with self.subTest(env_case=len(env)), self.assertRaises(runtime.QualificationError):
                runtime.build_plan(Path(self.temp.name), RUN, env)
        for run_id in ("../" + CANARY, RUN.upper(), "", "f" * 33, None):
            with self.subTest(run_id_type=type(run_id).__name__), self.assertRaises(runtime.QualificationError):
                runtime.build_plan(Path(self.temp.name), run_id, IMAGE_ENV)

    def test_image_identity_and_execution_route_drift_refused(self):
        cases = [("Image", "sha256:" + "b" * 64)]
        for key, value in cases:
            item = metadata(self.plan); item[key] = value; self.reject(item)
        for key, value in (("Image", "untrusted:" + CANARY), ("User", "0:0"),
                           ("Entrypoint", ["/opt/agent-canvas/entrypoint.sh"]),
                           ("Cmd", ["sh", "-c", CANARY]), ("WorkingDir", "/home/openhands"),
                           ("Healthcheck", {"Test": ["CMD", "true"]})):
            with self.subTest(field=key):
                item = metadata(self.plan); item["Config"][key] = value; self.reject(item)

    def test_network_privilege_resource_and_namespace_drift_refused(self):
        cases = {
            "NetworkMode": "bridge", "PortBindings": {"8000/tcp": [{"HostPort": "18330"}]},
            "PublishAllPorts": True, "Links": ["other:other"], "ExtraHosts": ["host:127.0.0.1"],
            "ReadonlyRootfs": False, "Privileged": True, "CapAdd": ["SYS_ADMIN"], "CapDrop": [],
            "Devices": [{"PathOnHost": "/dev/sda"}], "DeviceRequests": [{"Count": -1}],
            "DeviceCgroupRules": ["a *:* rwm"], "SecurityOpt": ["seccomp=unconfined"],
            "PidMode": "host", "IpcMode": "host", "UTSMode": "host", "UsernsMode": "host",
            "CgroupnsMode": "host", "VolumesFrom": ["old-container"], "Memory": 0,
            "MemorySwap": -1, "NanoCpus": 0, "PidsLimit": -1, "ShmSize": 67108864,
            "RestartPolicy": {"Name": "always"}, "LogConfig": {"Type": "json-file", "Config": {}},
        }
        for key, value in cases.items():
            with self.subTest(field=key):
                item = metadata(self.plan); item["HostConfig"][key] = value; self.reject(item)

    def test_unobserved_security_fields_do_not_count_as_false(self):
        for key in ("Privileged", "PublishAllPorts", "ReadonlyRootfs"):
            with self.subTest(field=key):
                item = metadata(self.plan); del item["HostConfig"][key]; self.reject(item)

    def test_extra_or_writable_mount_and_state_volume_refused(self):
        changes = [lambda x: x["Mounts"].append({"Type": "volume", "Name": "old-state", "Destination": "/extra", "RW": True}),
                   lambda x: x["Mounts"][0].update(RW=True),
                   lambda x: x["Mounts"][0].update(Type="volume"),
                   lambda x: x["HostConfig"]["Mounts"][0].update(ReadOnly=False),
                   lambda x: x["HostConfig"]["Mounts"][0].update(Source="/unrelated/" + CANARY),
                   lambda x: x["HostConfig"]["Mounts"][2]["TmpfsOptions"].update(SizeBytes=0)]
        for index, change in enumerate(changes):
            with self.subTest(case=index):
                item = metadata(self.plan); change(item); self.reject(item)

    def test_actual_mount_source_must_match_the_owned_declared_source(self):
        item = metadata(self.plan)
        item["Mounts"][0]["Source"] = "/unrelated-private-state/" + CANARY
        self.reject(item)

    def test_container_identity_environment_and_state_are_not_optional(self):
        changes = [lambda x: x.update(Id=CANARY), lambda x: x.update(Name="/other"),
                   lambda x: x["Config"]["Labels"].clear(),
                   lambda x: x["Config"]["Env"].append("HTTP_PROXY=" + CANARY),
                   lambda x: x["Config"]["Env"].append(x["Config"]["Env"][0]),
                   lambda x: x["State"].update(Status="running", Running=True, Pid=1)]
        for index, change in enumerate(changes):
            with self.subTest(case=index):
                item = metadata(self.plan); change(item); self.reject(item)


class LifecycleTests(unittest.TestCase):
    def run_ledger(self, ledger):
        self.addCleanup(ledger.dispose_retained_test_inputs)
        with mock.patch.object(runtime.subprocess, "Popen", side_effect=AssertionError("No real command allowed")):
            return runtime.run_qualification(runner=ledger)

    def test_completed_negative_probe_is_not_inference_or_conversation_acceptance(self):
        ledger = FakeDockerLedger(); result = self.run_ledger(ledger)
        self.assertTrue(result["completed"])
        self.assertEqual(result["qualification_result"], "CONSTRUCTION_BLOCKED")
        self.assertEqual(result["admission"], "BLOCKED")
        self.assertIsNone(result["model_requests"])
        self.assertTrue(result["cleanup_confirmed"])
        self.assertTrue(result["input_cleanup_confirmed"])
        self.assertTrue(ledger.removed)

    def test_prestart_mismatch_never_starts_and_removes_only_captured_id(self):
        for field, value in (("NetworkMode", "bridge"), ("ReadonlyRootfs", False), ("Privileged", True)):
            with self.subTest(field=field):
                ledger = FakeDockerLedger(mutation=lambda x, k=field, v=value: x["HostConfig"].update({k: v}))
                result = self.run_ledger(ledger)
                self.assertFalse(result["completed"])
                self.assertNotIn("start", [kind for kind, _ in ledger.calls])
                self.assertTrue(result["cleanup_confirmed"])
                self.assertEqual([args for kind, args in ledger.calls if kind == "rm"], [["container", "rm", CONTAINER]])

    def test_create_timeout_and_malformed_response_recover_owned_identity(self):
        for failure in ("create_timeout", "create_malformed"):
            with self.subTest(failure=failure):
                ledger = FakeDockerLedger(failure=failure); result = self.run_ledger(ledger)
                self.assertFalse(result["completed"])
                self.assertTrue(result["cleanup_confirmed"])
                self.assertNotIn("start", [kind for kind, _ in ledger.calls])
                self.assertTrue(ledger.removed)
                self.assertNotIn(CANARY, json.dumps(result))

    def test_ambiguous_or_unowned_create_recovery_never_removes_an_unknown_id(self):
        for arguments in ({"ambiguous": True}, {"unowned": True}):
            with self.subTest(case=next(iter(arguments))):
                ledger = FakeDockerLedger(failure="create_timeout", **arguments); result = self.run_ledger(ledger)
                self.assertEqual(result["error_code"], "CONTAINER_CLEANUP_UNCONFIRMED")
                self.assertFalse(result["cleanup_confirmed"])
                self.assertTrue(result["owned_input_retained"])
                self.assertFalse(any(kind in {"kill", "rm", "start"} for kind, _ in ledger.calls))

    def test_timeout_and_output_limit_kill_owned_running_container_before_removal(self):
        for failure in ("wait_timeout", "wait_overflow"):
            with self.subTest(failure=failure):
                ledger = FakeDockerLedger(failure=failure); result = self.run_ledger(ledger)
                self.assertFalse(result["completed"])
                self.assertTrue(result["cleanup_confirmed"])
                kinds = [kind for kind, _ in ledger.calls]
                self.assertLess(kinds.index("kill"), kinds.index("rm"))
                self.assertEqual([args[2] for kind, args in ledger.calls if kind in {"kill", "rm"}], [CONTAINER, CONTAINER])

    def test_report_failure_and_native_exception_do_not_leak_and_still_cleanup(self):
        for failure in ("logs_overflow", "logs_private_error"):
            with self.subTest(failure=failure):
                ledger = FakeDockerLedger(failure=failure); result = self.run_ledger(ledger)
                self.assertFalse(result["completed"])
                self.assertTrue(result["cleanup_confirmed"])
                self.assertNotIn(CANARY, json.dumps(result))

    def test_removal_failure_invalidates_observation_and_preserves_owned_inputs(self):
        ledger = FakeDockerLedger(failure="rm_failure"); result = self.run_ledger(ledger)
        self.assertFalse(result["completed"])
        self.assertFalse(result["cleanup_confirmed"])
        self.assertTrue(result["owned_input_retained"])
        self.assertEqual(result["error_code"], "CONTAINER_CLEANUP_UNCONFIRMED")

    def test_unknown_daemon_metadata_cannot_enter_public_report(self):
        ledger = FakeDockerLedger(daemon_extra=True); result = self.run_ledger(ledger)
        self.assertFalse(result["completed"])
        self.assertNotIn(CANARY, json.dumps(result))
        self.assertFalse(ledger.created)


class ProbeReportTests(unittest.TestCase):
    def test_complete_blocked_observation_and_bounded_fatal_report_accepted(self):
        for value in (blocked_probe(), {"schema_version": 1, "admission": "BLOCKED", "activation_released": False,
                                       "completed": False, "error_code": "PROBE_FATAL"}):
            self.assertEqual(runtime.validate_probe_report(value), value)

    def test_unreleased_claims_unknown_fields_and_unbacked_success_refused(self):
        mutations = [lambda x: x.update(activation_released=True), lambda x: x.update(admission="READY"),
                     lambda x: x.update(raw_error=CANARY),
                     lambda x: x["qualifications"].update(direct_local_conversation_qualified=True),
                     lambda x: x["qualifications"].update(compiled_canvas_server_qualified=True),
                     lambda x: x["qualifications"].update(full_agent_tool_initialization_qualified=True),
                     lambda x: x["effects"].update(model_request_submitted=True),
                     lambda x: x["captured_output"].update(raw_content_emitted=True),
                     lambda x: x.update(elapsed_ms=float("nan"))]
        for index, mutate in enumerate(mutations):
            with self.subTest(case=index):
                value = blocked_probe(); mutate(value)
                with self.assertRaises(runtime.QualificationError) as caught:
                    runtime.validate_probe_report(value)
                self.assertNotIn(CANARY, str(caught.exception))


class BoundedCommandTests(unittest.TestCase):
    def test_fixed_child_output_and_sanitized_environment(self):
        program = "import json,os;print(json.dumps({k: k in os.environ for k in ('HTTP_PROXY','OPENAI_API_KEY','PYTHONPATH')}))"
        with mock.patch.dict(os.environ, {"HTTP_PROXY": CANARY, "OPENAI_API_KEY": CANARY, "PYTHONPATH": CANARY}):
            raw = runtime.bounded_command([sys.executable, "-I", "-S", "-B", "-c", program],
                                          timeout_seconds=3, max_stdout_bytes=1024)
        self.assertEqual(json.loads(raw), {"HTTP_PROXY": False, "OPENAI_API_KEY": False, "PYTHONPATH": False})

    def test_real_child_timeout_output_overflow_and_stderr_remain_bounded_and_private(self):
        cases = [("import time;time.sleep(5)", 0.15, "COMMAND_TIMEOUT"),
                 ("import sys;sys.stdout.write('x'*1000000);sys.stdout.flush()", 3, "COMMAND_OUTPUT_LIMIT"),
                 ("import sys;sys.stderr.write('" + CANARY + "')", 3, "COMMAND_STDERR")]
        for program, deadline, code in cases:
            with self.subTest(code=code):
                started = time.monotonic()
                with self.assertRaises(runtime.QualificationError) as caught:
                    runtime.bounded_command([sys.executable, "-I", "-S", "-B", "-c", program],
                                            timeout_seconds=deadline, max_stdout_bytes=1024)
                self.assertEqual(caught.exception.code, code)
                self.assertNotIn(CANARY, str(caught.exception))
                self.assertLess(time.monotonic() - started, 4)


class InstalledImageFileBoundaryTests(unittest.TestCase):
    """Real owned files, synthetic image mount observations, no SDK imports."""
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="installed-image-role-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.image = self.root / "image"
        self.image.mkdir()
        self.input = self.root / "input"
        self.input.mkdir()
        self.body = b"PUBLIC_SYNTHETIC_PACKAGE_BYTES\n"
        self.file = self.image / "module.py"
        self.file.write_bytes(self.body)
        os.link(self.file, self.image / "module-copy.py")
        self.assertGreater(self.file.stat().st_nlink, 1)
        for name, value in (("IMAGE_FILE_ROOTS", (self.image,)),
                            ("_IMAGE_MOUNTS", {str(self.root): {"read_only": True}})):
            patcher = mock.patch.object(probe, name, value)
            patcher.start(); self.addCleanup(patcher.stop)
        if sys.platform == "win32":
            # This product reader runs only on Linux. Windows host fixtures
            # check role/mount/hash behavior without treating its distinct
            # lstat birth-time/fstat change-time conventions as a Linux bug.
            patcher = mock.patch.object(probe, "_identity", side_effect=lambda v: (
                v.st_dev, v.st_ino, v.st_mode, v.st_nlink, v.st_size, v.st_mtime_ns))
            patcher.start(); self.addCleanup(patcher.stop)

    def test_readonly_image_hardlinks_keep_hash_binding_but_input_role_stays_single_link(self):
        digest = hashlib.sha256(self.body).hexdigest()
        self.assertEqual(probe._read_regular(self.file, 1024, expected_sha256=digest,
                                            expected_bytes=len(self.body), image_file=True), self.body)
        self.assertEqual(probe._hash_regular(self.file), {"bytes": len(self.body), "sha256": digest})
        with self.assertRaises(probe.ProbeError):
            probe._read_regular(self.file, 1024)
        with self.assertRaises(probe.ProbeError):
            probe._read_regular(self.file, 1024, expected_sha256="0" * 64, image_file=True)
        with self.assertRaises(probe.ProbeError):
            probe._read_regular(self.file, len(self.body) - 1, image_file=True)

    def test_unobserved_or_writable_longest_mount_refuses_image_hardlinks(self):
        maps = [None, {}, {str(self.root): {"read_only": False}},
                {str(self.root): {"read_only": True}, str(self.image): {"read_only": False}}]
        for index, mounts in enumerate(maps):
            with self.subTest(case=index), mock.patch.object(probe, "_IMAGE_MOUNTS", mounts):
                with self.assertRaises(probe.ProbeError):
                    probe._read_regular(self.file, 1024, image_file=True)
                with self.assertRaises(probe.ProbeError):
                    probe._hash_regular(self.file)

    def test_outside_image_hardlinks_cannot_use_image_exception_even_under_readonly_parent(self):
        file = self.input / "candidate.json"
        os.link(self.file, file)
        with self.assertRaises(probe.ProbeError):
            probe._read_regular(file, 1024, image_file=True)
        with self.assertRaises(probe.ProbeError):
            probe._read_regular(file, 1024)
        with self.assertRaises(probe.ProbeError):
            probe._hash_regular(file)

    def test_readonly_prefix_adjacent_mount_cannot_cover_writable_real_mount(self):
        sibling = self.image / "vendor2"
        sibling.mkdir()
        file = sibling / "module.py"
        os.link(self.file, file)
        mounts = {str(self.root): {"read_only": False},
                  str(self.image / "vendor"): {"read_only": True}}
        with mock.patch.object(probe, "_IMAGE_MOUNTS", mounts):
            with self.assertRaises(probe.ProbeError):
                probe._read_regular(file, 1024, image_file=True)
            with self.assertRaises(probe.ProbeError):
                probe._hash_regular(file)


class ProbeGuardTests(unittest.TestCase):
    def setUp(self):
        # The production probe is Linux-only. Pure audit-rule fixtures model
        # POSIX paths explicitly when this host test suite runs on Windows.
        patcher = mock.patch.object(probe.os.path, "realpath",
                                    side_effect=lambda value: posixpath.normpath(os.fsdecode(value)))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_owned_atomic_replace_allowed_but_external_corpus_crossroot_and_dirfd_denied(self):
        guard = probe.EffectGuard(); guard.active = True
        guard.audit("os.rename", ("/pilot/state/base.tmp", "/pilot/state/base_state.json", -1, -1))
        guard.audit("os.rename", ("/tmp/public.tmp", "/tmp/public.json", -1, -1))
        self.assertEqual(guard.counts, {})
        for source, target, srcfd, dstfd in (
            ("/pilot/state/base.tmp", "/projects/MTerm-CLI/README.md", -1, -1),
            ("/pilot/state/base.tmp", "/unrelated/" + CANARY, -1, -1),
            ("/outside/source", "/pilot/state/base_state.json", -1, -1),
            ("/pilot/state/base.tmp", "/tmp/base_state.json", -1, -1),
            ("base.tmp", "base_state.json", 3, 3),
        ):
            with self.subTest(target=target), self.assertRaises(probe.GuardDenied) as caught:
                guard.audit("os.rename", (source, target, srcfd, dstfd))
            self.assertNotIn(CANARY, str(caught.exception))
        self.assertEqual(sum(guard.counts.values()), 5)

    def test_link_creation_and_process_network_calls_latch_without_raw_arguments(self):
        cases = [("os.link", ("/pilot/state/a", "/pilot/state/b", -1, -1)),
                 ("os.symlink", ("/outside/" + CANARY, "/pilot/state/b", -1)),
                 ("subprocess.Popen", ("git", ["git", "init", CANARY], None, None)),
                 ("socket.__new__", (None, 2, 1, 0)),
                 ("socket.connect", (None, (CANARY, 1234))),
                 ("import", ("openhands.automation.app", None))]
        for event, args in cases:
            with self.subTest(event=event):
                guard = probe.EffectGuard(); guard.active = True
                with self.assertRaises(probe.GuardDenied):
                    guard.audit(event, args)
                result = guard.result()
                self.assertEqual(result["unexpected_denials"], 1)
                self.assertNotIn(CANARY, json.dumps(result))

    def test_boot_id_read_is_exact_and_never_grants_adjacent_pid_or_write_access(self):
        guard = probe.EffectGuard(); guard.active = True
        guard.audit("open", ("/proc/sys/kernel/random/boot_id", "r", os.O_RDONLY))
        self.assertEqual(guard.counts, {})
        for path, mode, flags in (("/proc/sys/kernel/random/uuid", "r", os.O_RDONLY),
                                  ("/proc/sys/kernel/random/boot_id_extra", "r", os.O_RDONLY),
                                  ("/proc/1/environ", "r", os.O_RDONLY),
                                  ("/proc/1234/root/etc/passwd", "r", os.O_RDONLY),
                                  ("/proc/sys/kernel/random/boot_id", "w", os.O_WRONLY),
                                  ("/proc/sys/kernel/random/boot_id", "r+", os.O_RDWR)):
            with self.subTest(path=path, mode=mode), self.assertRaises(probe.GuardDenied):
                guard.audit("open", (path, mode, flags))
        self.assertEqual(sum(guard.counts.values()), 6)

    def test_public_sysconfig_hyphenated_module_key_is_supported_without_control_characters(self):
        self.assertIsNotNone(probe.MODULE_NAME.fullmatch("_sysconfigdata__linux_x86_64-linux-gnu"))
        for value in ("module\n" + CANARY, "module\x00", "../private", "a/secret", "a" * 201):
            self.assertIsNone(probe.MODULE_NAME.fullmatch(value))

    def test_request_fields_allow_only_source_documented_null_alternative_removal(self):
        raw = {"initial_message": None, "agent": None, "agent_settings": {"explicit": True},
               "agent_profile_id": None, "autotitle": False, "worktree": False, "max_iterations": 8,
               "security_analyzer": None, "plugins": [], "hook_config": None, "client_tools": [],
               "agent_launch_additions": None, "tool_module_qualnames": {}, "workspace": {}, "confirmation_policy": {}}
        values = dict(raw)
        values.update(workspace=types.SimpleNamespace(working_dir="/projects/MTerm-CLI"),
                      confirmation_policy=type("AlwaysConfirm", (), {})(),
                      model_fields_set=set(raw) - {"agent"})
        request = types.SimpleNamespace(**values)
        model = mock.Mock(); model.model_validate.return_value = request
        modules = (types.SimpleNamespace(StartConversationRequest=model),)
        with mock.patch.object(probe, "CORPUS", PurePosixPath("/projects/MTerm-CLI")):
            self.assertIs(probe._validate_request({"request": raw}, modules), request)
            request.model_fields_set.remove("security_analyzer")
            with self.assertRaises(probe.ProbeError):
                probe._validate_request({"request": raw}, modules)

    def test_strict_json_and_exception_projection_never_echo_raw_input(self):
        for raw in ('{"a":1,"a":2}', '{"x":NaN}', '{"x":1e999}'):
            with self.subTest(kind=raw[:12]), self.assertRaises(probe.ProbeError):
                probe._strict_json(raw)
        # The parser promises a generic error if Python's recursion guard
        # triggers, not a fixed JSON-depth limit independent of the interpreter.
        with mock.patch.object(probe.json, "loads", side_effect=RecursionError(CANARY)):
            with self.assertRaises(probe.ProbeError) as caught:
                probe._strict_json("[]")
            self.assertNotIn(CANARY, str(caught.exception))
        try:
            raise ValueError(CANARY)
        except ValueError as exc:
            self.assertNotIn(CANARY, json.dumps(probe._safe_failure(exc)))


class IPv6BootstrapTests(unittest.TestCase):
    """Run the exact pinned urllib3 function with no real sockets or imports."""
    def make(self, *, bind_error=False, create_error=False, has_ipv6=True,
             family=socket.AF_INET6, kind=socket.SOCK_STREAM, protocol=0,
             bind_address=None, operation=None, duplicate_create=False,
             module="urllib3.util.connection", filename=None, line=114):
        guard = probe.EffectGuard()
        guard.active = True
        guard.stage = "installed_imports"
        with mock.patch.object(probe, "_read_regular", return_value=b"source already pinned by this fixture") as read:
            guard.open_import_window()
        read.assert_any_call(probe.IPV6_SOURCE_PATH, 8192, expected_bytes=4444,
                             expected_sha256="2633bbdb69731e5ccb5cf4e4afd65605d86c7979cc5633126f50c92d5ad74a74",
                             image_file=True)
        self.assertEqual(read.call_count, 2)
        state = {"raw_binds": [], "raw_closes": 0, "sockets": []}

        class FakeSocket:
            def __init__(self):
                self.fd = -1
            def fileno(self):
                return self.fd
            def bind(self, address):
                if bind_address is not None:
                    address = bind_address
                def original(sock, endpoint):
                    guard.audit("socket.bind", (sock, endpoint))
                    if operation is not None:
                        guard.audit(operation, (sock, (CANARY, 1234)))
                    state["raw_binds"].append(endpoint)
                    if bind_error:
                        raise OSError("synthetic kernel reports no IPv6 loopback")
                return guard.bootstrap_bind(self, address, original)
            def close(self):
                def original(sock):
                    sock.fd = -1
                    state["raw_closes"] += 1
                return guard.bootstrap_close(self, original)

        def create(requested_family):
            sock = FakeSocket()
            state["sockets"].append(sock)
            guard.audit("socket.__new__", (sock, requested_family, kind, protocol))
            if duplicate_create:
                guard.audit("socket.__new__", (FakeSocket(), requested_family, kind, protocol))
            if create_error:
                raise OSError("synthetic socket creation failure")
            sock.fd = 123
            return sock

        facade = types.SimpleNamespace(has_ipv6=has_ipv6, AF_INET6=family, socket=create)
        namespace = {"__name__": module, "socket": facade}
        self.assertEqual(hashlib.sha256(IPV6_PROBE_SOURCE.encode()).hexdigest(),
                         "d8ab130d2b780c9623eebffb295089e34150fa55636d9398c1b0f9340a2b09cf")
        exec(compile("\n" * (line - 1) + IPV6_PROBE_SOURCE,
                     filename or str(probe.IPV6_SOURCE_PATH), "exec"), namespace)
        function = namespace["_has_ipv6"]

        def call(host="::1"):
            previous = sys.getprofile()
            try:
                sys.setprofile(guard.profile)
                return function(host)
            finally:
                sys.setprofile(previous)

        return guard, state, call

    def test_exact_helper_allows_one_local_capability_probe_and_observed_close(self):
        guard, state, call = self.make()
        self.assertIs(call(), True)
        # This unit fixture executes only the IPv6 helper; full import-window
        # completion now requires the independently tested filelock helper too.
        guard.close_import_window(require_complete=False)
        result = guard.result()
        self.assertEqual(result["counts"], {})
        self.assertEqual(state["raw_binds"], [("::1", 0)])
        self.assertEqual(state["raw_closes"], 1)
        self.assertTrue(all(sock.fileno() == -1 for sock in state["sockets"]))
        bootstrap = result["bootstrap_ipv6"]
        self.assertEqual((bootstrap["helper_calls"], bootstrap["socket_creation_attempts"], bootstrap["bind_attempts"]), (1, 1, 1))
        self.assertTrue(bootstrap["completed"] and bootstrap["window_closed"] and bootstrap["closed_or_never_opened"])

    def test_normal_kernel_negative_and_no_ipv6_results_are_not_fabricated_successes(self):
        for arguments, counts, closes in (({"bind_error": True}, (1, 1), 1),
                                         ({"create_error": True}, (1, 0), 0),
                                         ({"has_ipv6": False}, (0, 0), 0)):
            with self.subTest(arguments=arguments):
                guard, state, call = self.make(**arguments)
                self.assertIs(call(), False)
                guard.close_import_window(require_complete=False)
                bootstrap = guard.result()["bootstrap_ipv6"]
                self.assertEqual((bootstrap["socket_creation_attempts"], bootstrap["bind_attempts"]), counts)
                self.assertEqual(state["raw_closes"], closes)
                self.assertIs(bootstrap["capability_result"], False)
                self.assertTrue(bootstrap["closed_or_never_opened"])
                self.assertEqual(guard.counts, {})

    def test_wrong_caller_stage_source_host_and_repeat_cannot_gain_exception(self):
        for arguments in ({"module": "unreviewed." + CANARY}, {"filename": "/unreviewed/connection.py"}, {"line": 1}):
            with self.subTest(arguments=arguments):
                guard, state, call = self.make(**arguments)
                with self.assertRaises(probe.GuardDenied):
                    call()
                self.assertEqual(state["raw_binds"], [])
                self.assertNotIn(CANARY, json.dumps(guard.result()))
        for change, host in ((lambda g: setattr(g, "stage", "agent_construction"), "::1"),
                             (lambda g: g._ipv6.update(source_verified=False), "::1"),
                             (lambda g: None, "::")):
            guard, state, call = self.make(); change(guard)
            with self.assertRaises(probe.GuardDenied):
                call(host)
            self.assertEqual(state["raw_binds"], [])
        guard, state, call = self.make(); self.assertTrue(call())
        with self.assertRaises(probe.GuardDenied):
            call()
        self.assertEqual(len(state["raw_binds"]), 1)
        guard, state, call = self.make(); self.assertTrue(call()); guard.close_import_window(require_complete=False)
        with self.assertRaises(probe.GuardDenied):
            call()

    def test_wrong_family_type_protocol_address_port_or_second_socket_refused(self):
        cases = ({"family": socket.AF_INET}, {"kind": socket.SOCK_DGRAM}, {"protocol": 6},
                 {"duplicate_create": True}, {"bind_address": ("::", 0)},
                 {"bind_address": ("::1", 1234)}, {"bind_address": ("::1", False)},
                 {"bind_address": ("::1", 0, 0, 0)}, {"bind_address": ("2001:db8::1", 0)})
        for arguments in cases:
            with self.subTest(arguments=arguments):
                guard, state, call = self.make(**arguments)
                with self.assertRaises(probe.GuardDenied):
                    call()
                self.assertEqual(state["raw_binds"], [])
                self.assertGreater(sum(guard.counts.values()), 0)

    def test_outbound_listen_send_and_dns_still_refused_inside_authorized_helper(self):
        for operation in ("socket.connect", "socket.listen", "socket.send", "socket.sendto", "socket.getaddrinfo"):
            with self.subTest(operation=operation):
                guard, state, call = self.make(operation=operation)
                with self.assertRaises(probe.GuardDenied):
                    call()
                self.assertEqual(state["raw_binds"], [])
                self.assertNotIn(CANARY, json.dumps(guard.result()))

    def test_source_failure_never_opens_window_and_host_rejects_inconsistent_claims(self):
        guard = probe.EffectGuard(); guard.active = True; guard.stage = "installed_imports"
        with mock.patch.object(probe, "_read_regular", side_effect=probe.ProbeError("FILE_PIN_MISMATCH")):
            with self.assertRaises(probe.ProbeError):
                guard.open_import_window()
        self.assertFalse(guard.result()["bootstrap_ipv6"]["source_verified"])
        self.assertTrue(guard.result()["bootstrap_ipv6"]["window_closed"])
        for change in ({"helper_calls": 2}, {"bind_attempts": 1}, {"completed": True},
                       {"capability_result": True}, {"source_sha256": "0" * 64}):
            with self.subTest(change=change):
                value = blocked_probe(); value["guard"]["bootstrap_ipv6"].update(change)
                with self.assertRaises(runtime.QualificationError):
                    runtime.validate_probe_report(value)


class FilelockBootstrapTests(unittest.TestCase):
    """Exact upstream helper, owned files, and real link/result/cleanup checks."""
    def setUp(self):
        owner = tempfile.TemporaryDirectory(prefix="installed-link-fixture-")
        self.addCleanup(owner.cleanup)
        self.owner = Path(owner.name).resolve()
        self.root = self.owner / "pilot-tmp"
        self.root.mkdir(mode=0o700)
        self.sequence = 0
        self.metadata_changes = {}
        self.uid = getattr(os, "getuid", lambda: 0)()
        for patcher in (mock.patch.object(probe, "LINK_PROBE_ROOT", self.root),
                        mock.patch.object(probe, "LINK_PROBE_UID", self.uid)):
            patcher.start(); self.addCleanup(patcher.stop)
        original_lstat = Path.lstat

        def lstat(path, *args, **kwargs):
            value = original_lstat(path, *args, **kwargs)
            changes = dict(self.metadata_changes.get(str(path), {}))
            if sys.platform == "win32" and stat.S_ISDIR(value.st_mode):
                # This models Linux POSIX mode for rule tests only. The actual
                # filesystem capability test below skips Windows explicitly.
                changes.setdefault("st_mode", stat.S_IFDIR | 0o700)
            if not changes:
                return value
            attributes = {key: getattr(value, key) for key in dir(value) if key.startswith("st_")}
            attributes.update(changes)
            return types.SimpleNamespace(**attributes)

        patcher = mock.patch.object(Path, "lstat", lstat)
        patcher.start(); self.addCleanup(patcher.stop)

    def make(self, *, fault=None, has_link=True, link_error=False, temporary_error=False,
             module="filelock._strict", filename=None, line=61, leak=False):
        guard = probe.EffectGuard(); guard.active = True; guard.stage = "installed_imports"
        with mock.patch.object(probe, "_read_regular", return_value=b"fixture source pin") as read:
            guard.open_import_window()
        read.assert_any_call(probe.LINK_SOURCE_PATH, 65536, expected_bytes=38981,
                             expected_sha256="41564e8e8253a0ac0ed146fdaebdbed94afa3f7d604bd6b0ce25410f8dc436df",
                             image_file=True)
        state = {"parents": [], "actual_links": 0, "follow_symlinks": []}
        self.sequence += 1
        child = self.root / ("probe-" + str(self.sequence))
        if fault == "outside_parent":
            child = self.owner / ("outside-" + str(self.sequence))
        elif fault == "existing_parent":
            child.mkdir(mode=0o700)
        owner = self

        class Directory:
            def __init__(self):
                guard.audit("tempfile.mkdtemp", (str(child),))
                state["parents"].append(child)
                if temporary_error:
                    raise OSError("synthetic temporary-directory refusal")
                child.mkdir(mode=0o700)
            def __enter__(self):
                return str(child)
            def __exit__(self, *args):
                if not leak:
                    shutil.rmtree(child)

        def link(source, destination, *, follow_symlinks=True):
            state["follow_symlinks"].append(follow_symlinks)
            srcfd = dstfd = -1
            if fault == "wrong_source_name":
                moved = source.with_name("other-source"); source.rename(moved); source = moved
            elif fault == "wrong_destination_name":
                destination = destination.with_name("other-destination")
            elif fault == "cross_parent":
                destination = self.owner / "probe-link"
            elif fault == "destination_exists":
                destination.touch()
            elif fault == "nonempty_source":
                source.write_bytes(b"public fixture")
            elif fault == "source_hardlink":
                os.link(source, self.owner / ("source-alias-" + str(self.sequence)))
            elif fault == "symbolic_source_metadata":
                owner.metadata_changes[str(source)] = {"st_mode": stat.S_IFLNK | 0o777}
            elif fault == "wrong_owner_metadata":
                owner.metadata_changes[str(source)] = {"st_uid": owner.uid + 1}
            elif fault == "public_parent_mode":
                owner.metadata_changes[str(child)] = {"st_mode": stat.S_IFDIR | 0o777}
            elif fault == "dirfd":
                srcfd = dstfd = 3
            guard.audit("os.link", (source, destination, srcfd, dstfd))
            if link_error:
                raise OSError("synthetic platform lacks link option")
            os.link(source, destination, follow_symlinks=follow_symlinks)
            state["actual_links"] += 1
            self.assertEqual(source.stat().st_ino, destination.stat().st_ino)
            self.assertEqual(source.stat().st_nlink, 2)
            if fault == "second_link":
                guard.audit("os.link", (source, destination, -1, -1))

        self.assertEqual(hashlib.sha256(LINK_PROBE_SOURCE.encode()).hexdigest(),
                         "1d3d0c159b5cf6834c8dfde3737f1f1b3331e80fd2c548e5ede8db2c605a8260")
        namespace = {"__name__": module, "Path": Path, "_HAS_LINK": has_link,
                     "tempfile": types.SimpleNamespace(TemporaryDirectory=Directory),
                     "os": types.SimpleNamespace(link=link)}
        exec(compile("\n" * (line - 1) + LINK_PROBE_SOURCE,
                     filename or str(probe.LINK_SOURCE_PATH), "exec"), namespace)
        function = namespace["_probe_link_follow_symlinks"]

        def call():
            previous = sys.getprofile()
            try:
                sys.setprofile(guard.profile)
                return function()
            finally:
                sys.setprofile(previous)

        return guard, state, call

    @unittest.skipUnless(sys.platform == "linux", "actual POSIX mode/UID capability fixture requires Linux")
    def test_exact_helper_real_hardlink_and_cleanup_are_observed(self):
        guard, state, call = self.make()
        self.assertIs(call(), True)
        guard.close_import_window(require_complete=False)
        value = guard.result()["bootstrap_filelock_link"]
        self.assertEqual(state["actual_links"], 1)
        self.assertEqual(state["follow_symlinks"], [False])
        self.assertTrue(all(not path.exists() for path in state["parents"]))
        self.assertEqual((value["helper_calls"], value["temporary_directory_attempts"], value["link_attempts"]), (1, 1, 1))
        self.assertTrue(value["completed"] and value["temporary_directory_removed"] and value["window_closed"])
        self.assertIs(value["capability_result"], True)
        self.assertEqual(guard.counts, {})

    def test_ordinary_negative_results_do_not_become_successes(self):
        for arguments, counts in (({"link_error": True}, (1, 1, 1)),
                                  ({"temporary_error": True}, (1, 1, 0)),
                                  ({"has_link": False}, (1, 0, 0))):
            with self.subTest(arguments=arguments):
                guard, state, call = self.make(**arguments)
                self.assertIs(call(), False)
                guard.close_import_window(require_complete=False)
                value = guard.result()["bootstrap_filelock_link"]
                self.assertEqual((value["helper_calls"], value["temporary_directory_attempts"], value["link_attempts"]), counts)
                self.assertIs(value["capability_result"], False)
                self.assertTrue(value["completed"] and value["temporary_directory_removed"])
                self.assertEqual(state["actual_links"], 0)
                self.assertEqual(guard.counts, {})

    def test_wrong_caller_source_stage_window_and_repeated_helper_are_refused(self):
        for arguments in ({"module": "unreviewed." + CANARY}, {"filename": "/unreviewed/_strict.py"}, {"line": 1}):
            with self.subTest(arguments=arguments):
                guard, state, call = self.make(**arguments)
                with self.assertRaises(probe.GuardDenied):
                    call()
                self.assertEqual(state["actual_links"], 0)
                self.assertNotIn(CANARY, json.dumps(guard.result()))
        for change in (lambda g: setattr(g, "stage", "agent_construction"),
                       lambda g: g._link.update(source_verified=False),
                       lambda g: g.close_import_window(require_complete=False)):
            guard, state, call = self.make(has_link=False); change(guard)
            with self.assertRaises(probe.GuardDenied):
                call()
        guard, state, call = self.make(has_link=False); self.assertFalse(call())
        with self.assertRaises(probe.GuardDenied):
            call()

    def test_unowned_paths_links_metadata_and_dirfds_cannot_gain_allowance(self):
        for fault in ("outside_parent", "existing_parent", "wrong_source_name", "wrong_destination_name",
                      "cross_parent", "destination_exists", "nonempty_source", "source_hardlink",
                      "symbolic_source_metadata", "wrong_owner_metadata", "public_parent_mode", "dirfd"):
            with self.subTest(fault=fault):
                guard, state, call = self.make(fault=fault)
                with self.assertRaises(probe.GuardDenied):
                    call()
                self.assertEqual(state["actual_links"], 0)
                self.assertGreater(sum(guard.counts.values()), 0)

    def test_second_link_unremoved_directory_and_incomplete_window_refuse_completion(self):
        # Platform-independent failure cases avoid relying on real link support.
        guard, state, call = self.make(link_error=True, leak=True)
        with self.assertRaises(probe.GuardDenied):
            call()
        self.assertFalse(guard.result()["bootstrap_filelock_link"]["completed"])
        self.assertFalse(guard.result()["bootstrap_filelock_link"]["temporary_directory_removed"])
        guard, state, call = self.make(has_link=False); self.assertFalse(call())
        with self.assertRaises(probe.GuardDenied):
            guard.close_import_window(require_complete=True)
        ipv6_guard, _, ipv6_call = IPv6BootstrapTests().make(); self.assertTrue(ipv6_call())
        with self.assertRaises(probe.GuardDenied):
            ipv6_guard.close_import_window(require_complete=True)
        # The once-only audit rule can be checked without creating a second link.
        guard, state, call = self.make(link_error=True)
        guard._link["link_attempts"] = 1
        with self.assertRaises(probe.GuardDenied):
            call()
        self.assertEqual(state["actual_links"], 0)

    def test_source_pin_and_strict_host_report_reject_unearned_claims(self):
        guard = probe.EffectGuard(); guard.active = True; guard.stage = "installed_imports"
        with mock.patch.object(probe, "_read_regular", side_effect=[b"IPv6 pin matched", probe.ProbeError("FILE_PIN_MISMATCH")]):
            with self.assertRaises(probe.ProbeError):
                guard.open_import_window()
        value = guard.result()["bootstrap_filelock_link"]
        self.assertFalse(value["source_verified"])
        self.assertTrue(value["window_closed"])
        for change in ({"helper_calls": 2}, {"link_attempts": 1}, {"completed": True},
                       {"capability_result": True}, {"source_sha256": "0" * 64},
                       {"temporary_directory_removed": 1}, {"helper_calls": True}):
            with self.subTest(change=change):
                report = blocked_probe(); report["guard"]["bootstrap_filelock_link"].update(change)
                with self.assertRaises(runtime.QualificationError):
                    runtime.validate_probe_report(report)


if __name__ == "__main__":
    unittest.main()
