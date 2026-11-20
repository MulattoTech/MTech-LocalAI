"""Independent fixtures for the owned in-process application/auth qualifier.

No Docker daemon, installed SDK, application endpoint, model, or real credential
is accessed. ASGI peers below are explicit synthetic apps; they cannot establish
installed authentication acceptance. That evidence comes from the separate
guarded container observation.
"""
from __future__ import annotations

import asyncio
from contextlib import contextmanager
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import time
import types
import unittest
from unittest import mock


HERE = Path(__file__).resolve().parent
FIXTURE_KEY = "PUBLIC_APPLICATION_SESSION_KEY_CANARY"
WRONG_KEY = "PUBLIC_WRONG_SESSION_KEY_CANARY"
PRIVATE_BODY = "PUBLIC_UNEXPECTED_RESPONSE_BODY_CANARY"
APPLICATION_STAGES = (
    "preimport_source_and_config", "owned_workspace", "application_import",
    "event_loop_creation", "lifespan_startup", "auth_and_no_message_requests",
    "lifespan_shutdown", "event_loop_cleanup", "imported_module_inventory",
)
AUTH_CASES = (
    ("ready_before_startup", 503), ("ready_after_startup", 200),
    ("count_missing_header", 401), ("count_wrong_header", 401), ("count_valid_header", 200),
    ("mint_missing_header", 401), ("mint_wrong_header", 401), ("mint_valid_header", 204),
    ("count_cookie_only", 401), ("create_missing_header", 401), ("create_wrong_header", 401),
    ("create_valid_header", 201), ("count_after_creation", 200),
    ("workspace_missing_auth", 401), ("workspace_wrong_cookie", 401),
    ("workspace_valid_header", 200), ("workspace_valid_cookie", 200),
    ("workspace_wrong_header_valid_cookie", 200), ("delete_missing_header", 401),
    ("delete_valid_header", 204), ("workspace_retained_cookie", 200),
    ("count_retained_header", 200),
)
APPLICATION_QUALIFIED = (
    "preimport_source_and_config_qualified", "owned_workspace_verified",
    "actual_module_application_qualified", "asgi_lifespan_startup_qualified",
    "session_header_authentication_qualified", "workspace_cookie_authentication_qualified",
    "no_message_api_creation_qualified", "application_lifespan_cleanup_qualified",
    "event_loop_cleanup_qualified", "in_process_http_routes_qualified",
)
APPLICATION_UNQUALIFIED = (
    "browser_cookie_or_tls_qualified", "public_listener_qualified",
    "conversation_lease_lifecycle_qualified", "full_agent_tool_initialization_qualified",
    "first_message_ambient_paths_qualified", "cumulative_inference_accounting_qualified",
    "normal_interpreter_and_sdk_shutdown_qualified", "model_or_inference_qualified",
    "compiled_canvas_server_qualified", "live_application_admission_qualified",
)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


class SyntheticASGI:
    """A deterministic message producer, never a substitute application server."""
    def __init__(self, messages=None, *, stall=False, error=None):
        self.messages = copy.deepcopy(messages if messages is not None else [
            {"type": "http.response.start", "status": 200, "headers": []},
            {"type": "http.response.body", "body": b"", "more_body": False},
        ])
        self.stall = stall
        self.error = error
        self.scopes = []
        self.requests = []
        self.entered = False
        self.exited = False

    async def __call__(self, scope, receive, send):
        self.entered = True
        self.scopes.append(copy.deepcopy(scope))
        try:
            self.requests.append(await receive())
            for message in self.messages:
                await send(copy.deepcopy(message))
            if self.error is not None:
                raise self.error
            if self.stall:
                await asyncio.Event().wait()
        finally:
            self.exited = True


def public_server_receipt():
    """Historical public evidence, only for synthetic host-protocol fixtures."""
    raw = (HERE.parent / "agent-canvas/server-workspace-qualification-20261120.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != "a55c7368b7608203346c2554d4015fce222442524ccf1576b979c90699c85640":
        raise AssertionError("Public baseline fixture drifted")
    return json.loads(raw)


def positive_application_report(manifest):
    """Synthetic protocol claims, never evidence of a fresh installed run.

    Keep the prior immutable public baseline and reusable workspace records.
    New authentication expectations come from the source-derived route
    contract, including cookie-only refusal and deletion without revocation.
    """
    historical = public_server_receipt()["probe"]
    prior = historical["server"]
    contract_raw = (HERE / "application-session-contract.json").read_bytes()
    contract = json.loads(contract_raw)
    records = [{key: item[key] for key in ("path", "bytes", "sha256")}
               for item in contract["files"]]
    entry = next(item for item in manifest if item["name"] == "application_session_probe.py")
    factory = copy.deepcopy(prior["controls"]["factory"])
    del factory["no_credentials_or_mcp_provider"]
    factory.update(settings_backed_mcp_provider_present=True, empty_owned_secrets_store_present=True,
                   settings_and_secrets_absent=True, provider_not_invoked=True)
    configuration = dict.fromkeys((
        "actual_cached_config_is_module_config", "fresh_session_key_bound", "session_keys_nonempty",
        "explicit_cipher_none", "previous_keys_empty", "paths_fixed", "webhooks_empty", "vscode_disabled",
        "preload_disabled", "browser_disabled", "local_runtime_only", "deferred_init_disabled",
        "retention_disabled", "idle_eviction_disabled", "lease_disabled", "max_runs_one",
        "telemetry_exporter_none", "static_files_disabled", "config_file_unchanged",
        "config_file_contains_no_session_key"), True)
    lifecycle = dict.fromkeys((
        "actual_module_app", "dependency_overrides_empty", "startup_complete", "shutdown_complete",
        "real_configured_service", "real_local_registry", "actual_api_lifespan_observed",
        "optionals_not_started"), True)
    lifecycle["normal_interpreter_shutdown_qualified"] = False
    cleanup = dict.fromkeys((
        "service_map_cleared", "record_map_cleared", "credential_map_cleared",
        "central_renewal_task_cancelled", "run_executor_released", "local_conversation_closed",
        "event_service_closed", "backend_runtime_map_empty", "backend_session_map_empty",
        "backend_reaper_absent", "local_secret_resolver_removed", "tool_catalog_unsealed",
        "telemetry_stopped", "tmux_directory_removed", "owned_environment_restored"), True)
    cleanup["normal_sdk_or_interpreter_shutdown_qualified"] = False
    cases = [
        {"id": name, "status": status, "passed": True,
         "session_dependency_calls": int(not name.startswith(("ready_", "workspace_"))),
         "workspace_dependency_calls": int(name.startswith("workspace_"))}
        for name, status in AUTH_CASES
    ]
    cookie = dict.fromkeys((
        "value_matches_fresh_key", "path_matches_expected", "secure", "httponly", "samesite_none",
        "partitioned", "deletion_value_empty", "deletion_max_age_zero", "deletion_attributes_match",
        "retained_cookie_still_accepted", "retained_header_still_accepted"), True)
    cookie.update(max_age_seconds=315360000, server_key_revocation_qualified=False,
                  browser_tls_or_proxy_qualified=False)
    guard = copy.deepcopy(prior["guard"])
    tmux = dict.fromkeys((
        "source_verified", "binary_verified", "version_result_valid", "list_result_expected_absence",
        "session_list_empty", "fresh_socket_directory", "socket_absent_after",
        "temporary_directory_removed", "completed", "window_closed"), True)
    tmux.update(cleanup_calls=1, version_queries=1, list_queries=1, new_sessions_requested=False,
                raw_results_emitted=False, subprocess_deadline_policy="shared_probe_and_host_deadlines",
                posix_spawn_source_verified=True, posix_spawn_attempts=2, posix_spawn_children_observed=2)
    display = dict.fromkeys((
        "source_verified", "binary_verified", "loader_cache_verified", "display_environment_absent",
        "display_device_and_socket_roots_absent", "devnull_handles_closed", "no_monitor_result_observed",
        "completed", "window_closed"), True)
    display.update(display_probe_calls=1, library_lookup_calls=5, ldconfig_queries=5,
                   ldconfig_results_observed=5, posix_spawn_attempts=5, posix_spawn_children_observed=5,
                   devnull_open_attempts=5, stdout_read_attempts=5, stdout_bytes_observed=1000,
                   stdout_limit_bytes_per_query=65536, drm_absent_open_attempts=16,
                   raw_library_output_emitted=False, native_ffi_calls_intercepted=False,
                   gpu_or_browser_execution_qualified=False)
    logging_environment = {
        "source_verified": True, "module_import_calls": 1, "configure_calls": 1,
        "expected_writes_observed": 4, "final_values_verified": True,
        "owned_values_removed": True, "completed": True, "window_closed": True,
    }
    guard.update(tmux_cleanup=tmux, display_discovery=display, browser_logging_environment=logging_environment,
                 dependency_calls={"session": 14, "workspace": 6, "mint": 1, "delete": 1},
                 request_count=22, raw_http_values_emitted=False)
    provenance = {
        "server_source_pins": copy.deepcopy(prior["provenance"]["extra_source_pins"]),
        "application_source_pins": {
            "contract_sha256": hashlib.sha256(contract_raw).hexdigest(),
            "matched_files": len(records), "matched_bytes": sum(item["bytes"] for item in records),
            "manifest_sha256": hashlib.sha256(canonical(records)).hexdigest(),
            "installed_versions": contract["required_distribution_versions"],
            "complete_import_closure_qualified": False,
        },
        "workspace": copy.deepcopy(prior["provenance"]["workspace"]),
        "request": copy.deepcopy(prior["provenance"]["request"]),
        "imported_modules": copy.deepcopy(prior["provenance"]["imported_modules"]),
    }
    baseline_names = {item["module"] for item in historical["baseline"]["provenance"]["imported_modules"]["sdk_server_tools_modules"]}
    new_modules = {item["module"]: item for item in provenance["imported_modules"]["new_sdk_server_tools_modules"]}
    for item in records:
        prefix = "/usr/local/lib/python3.13/site-packages/"
        if item["path"].startswith(prefix + "openhands/") and item["path"].endswith(".py"):
            relative = item["path"][len(prefix):]
            module = relative[:-3].replace("/", ".")
            if module.endswith(".__init__"):
                module = module[:-9]
            if module not in baseline_names:
                new_modules[module] = {"module": module, "origin": "site-packages/" + relative,
                                       "bytes": item["bytes"], "sha256": item["sha256"]}
    provenance["imported_modules"]["new_sdk_server_tools_modules"] = [new_modules[key] for key in sorted(new_modules)]
    public_file = next(item for item in provenance["workspace"]["files"] if item["path"] == "AGENTS.md")
    application = {
        "contract_sha256": hashlib.sha256(contract_raw).hexdigest(),
        "entry_source": {"origin": "probe/application_session_probe.py", "bytes": entry["bytes"],
                         "sha256": entry["sha256"], "identity_verified_by_host_not_process": True},
        "stages": [{"name": name, "status": "PASS", "code": "COMPLETED"} for name in APPLICATION_STAGES],
        "qualifications": {**dict.fromkeys(APPLICATION_QUALIFIED, True),
                           **dict.fromkeys(APPLICATION_UNQUALIFIED, False)},
        "controls": {"configuration": configuration, "lifecycle": lifecycle, "request_cases": cases,
                     "cookie": cookie, "factory": factory, "persistence": copy.deepcopy(prior["controls"]["persistence"]),
                     "cleanup": cleanup, "event_loop_cleanup": copy.deepcopy(prior["controls"]["event_loop_cleanup"]),
                     "public_file": {"bytes": public_file["bytes"], "sha256": public_file["sha256"],
                                     "source_manifest_match": True}},
        "provenance": provenance,
        "error_code": None,
        "limits": {"overall_cooperative_seconds": 60, "report_bytes": 131072, "python_log_bytes": 262144,
                   "http_request_seconds": 3, "lifespan_phase_seconds": 15, "request_body_bytes": 16384,
                   "response_body_bytes": 65536, "response_header_bytes": 16384,
                   "response_body_messages": 128, "maximum_requests": 24,
                   "separate_host_deadline_and_cleanup_required": True},
        "guard": guard, "captured_output": copy.deepcopy(prior["captured_output"]),
        "elapsed_ms": historical["baseline"]["elapsed_ms"] + 1000,
    }
    return {"schema_version": 1, "scope": "installed_application_session_asgi_owned_fixture",
            "admission": "BLOCKED", "activation_released": False, "completed": True,
            "baseline": copy.deepcopy(historical["baseline"]), "application": application,
            "error_code": None, "elapsed_ms": historical["baseline"]["elapsed_ms"] + 1000}


class ASGIResponseBoundaryTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        import application_session_probe
        cls.probe = application_session_probe

    async def exchange(self, app, **options):
        return await self.probe._asgi_request(app, "GET", "/fixture", **options)

    async def refused(self, messages, **options):
        app = SyntheticASGI(messages)
        with self.assertRaises(self.probe.base.ProbeError) as caught:
            await self.exchange(app, **options)
        self.assertNotIn(PRIVATE_BODY, str(caught.exception))
        self.assertNotIn(FIXTURE_KEY, str(caught.exception))
        self.assertTrue(app.exited)
        return app

    async def test_ordered_chunks_keep_internal_headers_body_and_request_credentials(self):
        headers = [(b"content-type", b"text/plain"), (b"set-cookie", b"first=value"),
                   (b"set-cookie", b"second=value")]
        app = SyntheticASGI([
            {"type": "http.response.start", "status": 200, "headers": headers},
            {"type": "http.response.body", "body": b"public ", "more_body": True},
            {"type": "http.response.body", "body": b"fixture", "more_body": False},
        ])
        result = await self.exchange(app, headers=((b"x-session-api-key", FIXTURE_KEY.encode()),),
                                     body=b"bounded request")
        self.assertEqual(result, {"status": 200, "headers": headers, "body": b"public fixture"})
        self.assertEqual(app.requests, [{"type": "http.request", "body": b"bounded request", "more_body": False}])
        self.assertIn((b"x-session-api-key", FIXTURE_KEY.encode()), app.scopes[0]["headers"])
        self.assertTrue(app.exited)

    async def test_response_start_is_required_exactly_once_before_body(self):
        start = {"type": "http.response.start", "status": 200, "headers": []}
        end = {"type": "http.response.body", "body": b"", "more_body": False}
        for messages in ([end], [start, start, end], [end, start], [start, end, start], [start, end, end]):
            with self.subTest(messages=[m["type"] for m in messages]):
                await self.refused(messages)

    async def test_incomplete_response_is_not_success_after_application_returns(self):
        start = {"type": "http.response.start", "status": 200, "headers": []}
        for messages in ([], [start], [start, {"type": "http.response.body", "body": b"partial", "more_body": True}]):
            with self.subTest(length=len(messages)):
                await self.refused(messages)

    async def test_invalid_status_header_body_and_more_body_types_refuse(self):
        start = {"type": "http.response.start", "status": 200, "headers": []}
        end = {"type": "http.response.body", "body": b"", "more_body": False}
        invalid = [
            [{**start, "status": value}, end] for value in (True, 99, 600, "200")
        ] + [
            [{**start, "headers": headers}, end]
            for headers in ({"x": "value"}, [("x", b"value")], [(b"x", PRIVATE_BODY)], [(b"x", b"y", b"z")])
        ] + [
            [start, {**end, "body": PRIVATE_BODY}],
            [start, {**end, "more_body": 1}],
            [start, {**end, "more_body": "false"}],
        ]
        for index, messages in enumerate(invalid):
            with self.subTest(index=index):
                await self.refused(messages)

    async def test_exact_body_limit_succeeds_but_single_extra_byte_refuses(self):
        body = b"p" * 65536
        start = {"type": "http.response.start", "status": 200, "headers": []}
        app = SyntheticASGI([start, {"type": "http.response.body", "body": body, "more_body": False}])
        self.assertEqual((await self.exchange(app))["body"], body)
        await self.refused([start, {"type": "http.response.body", "body": body + b"x", "more_body": False}])

    async def test_chunked_body_aggregate_cannot_bypass_byte_limit(self):
        await self.refused([
            {"type": "http.response.start", "status": 200, "headers": []},
            {"type": "http.response.body", "body": b"a" * 32768, "more_body": True},
            {"type": "http.response.body", "body": b"b" * 32768, "more_body": True},
            {"type": "http.response.body", "body": b"x", "more_body": False},
        ])

    async def test_response_header_aggregate_is_bounded(self):
        for headers in ([(b"x", b"a" * 16384)], [(b"x", b"a" * 8192), (b"y", b"b" * 8192)]):
            with self.subTest(header_count=len(headers)):
                await self.refused([
                    {"type": "http.response.start", "status": 200, "headers": headers},
                    {"type": "http.response.body", "body": b"", "more_body": False},
                ])

    async def test_zero_byte_message_flood_hits_count_bound(self):
        await self.refused([
            {"type": "http.response.start", "status": 200, "headers": []},
            *({"type": "http.response.body", "body": b"", "more_body": True} for _ in range(128)),
            {"type": "http.response.body", "body": b"", "more_body": False},
        ])

    async def test_pathsend_or_unknown_extensions_are_not_followed(self):
        for event in ("http.response.pathsend", "http.response.push", "http.response.trailers"):
            with self.subTest(event=event), mock.patch("builtins.open", side_effect=AssertionError("unexpected file read")):
                await self.refused([
                    {"type": "http.response.start", "status": 200, "headers": []},
                    {"type": event, "path": "/unowned/" + PRIVATE_BODY},
                ])

    async def test_timeout_cancels_application_even_after_complete_response(self):
        app = SyntheticASGI(stall=True)
        started = time.monotonic()
        with self.assertRaises(self.probe.base.ProbeError) as caught:
            await self.exchange(app, timeout_seconds=0.02)
        self.assertTrue(app.entered)
        self.assertTrue(app.exited)
        self.assertLess(time.monotonic() - started, 1.0)
        self.assertNotIn(PRIVATE_BODY, str(caught.exception))

    async def test_oversized_request_body_never_invokes_application(self):
        app = SyntheticASGI()
        with self.assertRaises(self.probe.base.ProbeError):
            await self.exchange(app, body=b"r" * 16385)
        self.assertFalse(app.entered)

    async def test_invalid_deadlines_never_invoke_application(self):
        for timeout in (0, -1, True, float("nan"), float("inf")):
            with self.subTest(timeout_type=type(timeout).__name__):
                app = SyntheticASGI()
                with self.assertRaises(self.probe.base.ProbeError):
                    await self.exchange(app, timeout_seconds=timeout)
                self.assertFalse(app.entered)

    async def test_caught_response_limit_failure_still_invalidates_exchange(self):
        async def catches_send_failure(scope, receive, send):
            await receive()
            await send({"type": "http.response.start", "status": 200, "headers": []})
            try:
                await send({"type": "http.response.body", "body": b"x" * 65537,
                            "more_body": True})
            except Exception:
                pass
            await send({"type": "http.response.body", "body": b"small", "more_body": False})

        with self.assertRaises(self.probe.base.ProbeError):
            await self.exchange(catches_send_failure)


class SyntheticLifespan:
    """Minimal lifecycle peer with no application, SDK, network, or file effects."""
    def __init__(self, *, startup="lifespan.startup.complete",
                 shutdown="lifespan.shutdown.complete", duplicate_start=False,
                 catch_duplicate=False):
        self.startup = startup
        self.shutdown = shutdown
        self.duplicate_start = duplicate_start
        self.catch_duplicate = catch_duplicate
        self.events = []
        self.scope = None
        self.exited = False

    async def __call__(self, scope, receive, send):
        self.scope = copy.deepcopy(scope)
        try:
            self.events.append((await receive())["type"])
            if self.startup is None:
                await asyncio.Event().wait()
            await send({"type": self.startup, "message": PRIVATE_BODY})
            if self.duplicate_start:
                try:
                    await send({"type": self.startup, "message": PRIVATE_BODY})
                except Exception:
                    if not self.catch_duplicate:
                        raise
            self.events.append((await receive())["type"])
            if self.shutdown is not None:
                await send({"type": self.shutdown, "message": PRIVATE_BODY})
        finally:
            self.exited = True


class ASGILifespanBoundaryTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        import application_session_probe
        cls.probe = application_session_probe

    async def test_actual_protocol_pair_is_required_and_task_finishes(self):
        app = SyntheticLifespan()
        driver = self.probe._ASGILifespan(app)
        await driver.start(timeout_seconds=0.2)
        self.assertTrue(driver.startup_complete)
        self.assertFalse(driver.shutdown_complete)
        self.assertFalse(driver.task.done())
        self.assertEqual(app.scope["type"], "lifespan")
        await driver.shutdown(timeout_seconds=0.2)
        self.assertTrue(driver.shutdown_complete)
        self.assertTrue(driver.task.done())
        self.assertTrue(app.exited)
        self.assertEqual(app.events, ["lifespan.startup", "lifespan.shutdown"])

    async def test_startup_failure_text_is_private_and_task_is_cancelled(self):
        app = SyntheticLifespan(startup="lifespan.startup.failed")
        driver = self.probe._ASGILifespan(app)
        with self.assertRaises(self.probe.base.ProbeError) as caught:
            await driver.start(timeout_seconds=0.2)
        await driver.shutdown(timeout_seconds=0.2)
        self.assertFalse(driver.startup_complete)
        self.assertFalse(driver.shutdown_complete)
        self.assertTrue(driver.task.done())
        self.assertTrue(app.exited)
        self.assertNotIn(PRIVATE_BODY, str(caught.exception))
        self.assertNotIn(PRIVATE_BODY, json.dumps(driver.messages))

    async def test_shutdown_failure_or_missing_ack_never_claims_cleanup(self):
        for response in ("lifespan.shutdown.failed", None):
            with self.subTest(response=response):
                app = SyntheticLifespan(shutdown=response)
                driver = self.probe._ASGILifespan(app)
                await driver.start(timeout_seconds=0.2)
                with self.assertRaises(self.probe.base.ProbeError) as caught:
                    await driver.shutdown(timeout_seconds=0.2)
                self.assertFalse(driver.shutdown_complete)
                self.assertTrue(driver.task.done())
                self.assertTrue(app.exited)
                self.assertNotIn(PRIVATE_BODY, str(caught.exception))

    async def test_stalled_or_duplicate_startup_is_not_qualified(self):
        for options in ({"startup": None}, {"duplicate_start": True},
                        {"duplicate_start": True, "catch_duplicate": True}):
            with self.subTest(options=options):
                app = SyntheticLifespan(**options)
                driver = self.probe._ASGILifespan(app)
                with self.assertRaises(self.probe.base.ProbeError):
                    await driver.start(timeout_seconds=0.02)
                await driver.shutdown(timeout_seconds=0.2)
                self.assertFalse(driver.startup_complete)
                self.assertTrue(driver.task.done())
                self.assertTrue(app.exited)

    async def test_failed_lifespan_retains_safe_original_frames_without_private_text(self):
        class PrivateLifespanError(RuntimeError):
            code = PRIVATE_BODY
        class PrivateCauseError(ValueError):
            code = WRONG_KEY

        def private_origin():
            raise PrivateCauseError(PRIVATE_BODY)

        for relationship in ("cause", "context"):
            with self.subTest(relationship=relationship):
                async def failing_lifespan(scope, receive, send):
                    await receive()
                    await send({"type": "lifespan.startup.failed", "message": FIXTURE_KEY + PRIVATE_BODY})
                    try:
                        private_origin()
                    except PrivateCauseError as origin:
                        if relationship == "cause":
                            raise PrivateLifespanError(FIXTURE_KEY + WRONG_KEY) from origin
                        raise PrivateLifespanError(FIXTURE_KEY + WRONG_KEY)

                driver = self.probe._ASGILifespan(failing_lifespan)
                try:
                    with self.assertRaises(self.probe.base.ProbeError) as caught:
                        await driver.start(timeout_seconds=0.2)
                    self.assertEqual(caught.exception.code, "ASGI_STARTUP_FAILED")
                finally:
                    await driver.shutdown(timeout_seconds=0.2)
                self.assertTrue(driver.task.done())
                self.assertFalse(driver.startup_complete)
                diagnostic = driver.failure
                self.assertEqual(set(diagnostic), {"error_type", "frames"})
                self.assertEqual(diagnostic["error_type"], "PrivateLifespanError")
                for name in ("failing_lifespan", "private_origin"):
                    self.assertTrue(any(frame["function"] == name for frame in diagnostic["frames"]))
                self.assertLessEqual(len(diagnostic["frames"]), 12)
                for frame in diagnostic["frames"]:
                    self.assertNotIn("/", frame["file"]); self.assertNotIn("\\", frame["file"])
                public = json.dumps(diagnostic)
                for canary in (FIXTURE_KEY, WRONG_KEY, PRIVATE_BODY):
                    self.assertNotIn(canary, public)
                    self.assertNotIn(hashlib.sha256(canary.encode()).hexdigest(), public)

    def test_lifespan_origin_survives_repeated_owned_guard_frames(self):
        # Real Python tracebacks with modeled public frame identities; no guard
        # is installed and no application, process, or filesystem work occurs.
        guard_namespace = {"__name__": "installed_runtime_probe",
                           "failure": RuntimeError(PRIVATE_BODY)}
        exec(compile(
            "def audit(depth=4):\n    return _path(depth)\n"
            "def _path(depth):\n    return deny(depth)\n"
            "def deny(depth):\n"
            "    if depth:\n        return audit(depth - 1)\n"
            "    raise failure\n",
            f"/{PRIVATE_BODY}/installed_runtime_probe.py", "exec"), guard_namespace)
        library_namespace = {"__name__": "fixture_library", "guard": guard_namespace["audit"]}
        exec(compile(
            "def library_origin():\n    return _path()\n"
            "def _path():\n    return guard()\n",
            f"/{FIXTURE_KEY}/library.py", "exec"), library_namespace)
        try:
            library_namespace["library_origin"]()
        except RuntimeError as original:
            try:
                raise ValueError(WRONG_KEY) from original
            except ValueError as cleanup:
                diagnostic = self.probe._lifespan_failure(cleanup)
        self.assertEqual(set(diagnostic), {"error_type", "frames"})
        self.assertEqual(diagnostic["error_type"], "ValueError")
        frames = diagnostic["frames"]
        self.assertLessEqual(len(frames), 12)
        for function in ("library_origin", "_path"):
            self.assertTrue(any(frame["module"] == "fixture_library" and
                                frame["function"] == function for frame in frames))
        self.assertFalse(any(frame["module"] == "installed_runtime_probe" and
                             frame["function"] in {"audit", "_path", "deny"} for frame in frames))
        public = json.dumps(diagnostic)
        for canary in (FIXTURE_KEY, WRONG_KEY, PRIVATE_BODY):
            self.assertNotIn(canary, public)
            self.assertNotIn(hashlib.sha256(canary.encode()).hexdigest(), public)
        for frame in frames:
            self.assertNotIn("/", frame["file"])
            self.assertNotIn("\\", frame["file"])


def remove_owned_tree(root):
    if root.exists():
        for path in root.rglob("*"):
            if not path.is_symlink():
                path.chmod(0o700)
        root.chmod(0o700)
        shutil.rmtree(root)


def application_ledger(*, report, failure=None):
    """Strict fake command ledger; unknown operations have no real fallback."""
    import application_session as host
    import installed_runtime as common
    import test_installed_runtime as fixtures

    class Ledger(fixtures.FakeDockerLedger):
        def __call__(self, argv, **limits):
            args = list(argv)
            if args[:2] == ["docker", "--config"] and args[5:7] in (
                    ["container", "ls"], ["container", "create"]):
                assert args[3:5] == ["--host", "npipe:////./pipe/dockerDesktopLinuxEngine"]
                assert 0 < limits["timeout_seconds"] <= 120
                assert 0 < limits["max_stdout_bytes"] <= 262144
                assert limits["max_stderr_bytes"] == 8192
                self.root = Path(args[2]).parent
                assert (Path(args[2]) / "config.json").read_bytes() == b"{}\n"
                command = args[5:]
                self.calls.append((command[1], command))
                if command[1] == "ls":
                    assert command == ["container", "ls", "--all", "--no-trunc", "--filter",
                                       "name=^/satelligence-b01l-" + fixtures.RUN + "$", "--format", "{{.ID}}"]
                    return (fixtures.CONTAINER + "\n").encode() if self.exists else b""
                assert not self.created
                self.plan = host.build_plan(self.root / "inputs", fixtures.RUN, fixtures.IMAGE_ENV)
                assert command == self.plan["create_args"]
                self.object = fixtures.metadata(self.plan)
                self.object["Config"]["Labels"][common.LABEL] = "b01l"
                self.created = self.exists = True
                Path(self.plan["cidfile"]).write_text(fixtures.CONTAINER + "\n", encoding="ascii")
                if self.failure == "create_timeout":
                    raise common.QualificationError("COMMAND_TIMEOUT")
                return (fixtures.CONTAINER + "\n").encode()
            return super().__call__(argv, **limits)

    ledger = Ledger(failure=failure)
    ledger.report = copy.deepcopy(report)
    return ledger


class ApplicationPlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import application_session
        import installed_runtime
        import server_workspace
        import test_installed_runtime
        cls.host = application_session
        cls.base = installed_runtime
        cls.previous = server_workspace
        cls.fixtures = test_installed_runtime

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="application-plan-fixture-"))
        self.addCleanup(remove_owned_tree, self.root)

    def test_only_owned_identity_and_entry_change_from_qualified_server_plan(self):
        old = self.previous.build_plan(self.root, self.fixtures.RUN, self.fixtures.IMAGE_ENV)
        new = self.host.build_plan(self.root, self.fixtures.RUN, self.fixtures.IMAGE_ENV)
        self.assertEqual(new["name"], "satelligence-b01l-" + self.fixtures.RUN)
        self.assertEqual(new["qualifier"], "b01l")
        for key in ("environment", "binds", "entrypoint", "input_dir", "run_id"):
            self.assertEqual(new[key], old[key])
        expected_command = ["/opt/pilot/application_session_probe.py" if part == "/opt/pilot/server_workspace_probe.py"
                            else part for part in old["command"]]
        self.assertEqual(new["command"], expected_command)
        self.assertEqual(new["command"].count("pycache_prefix=/pilot/cache/pyc"), 1)
        expected_create = [new["name"] if part == old["name"] else
                           self.base.LABEL + "=b01l" if part == self.base.LABEL + "=b01k" else
                           "/opt/pilot/application_session_probe.py" if part == "/opt/pilot/server_workspace_probe.py" else part
                           for part in old["create_args"]]
        self.assertEqual(new["create_args"], expected_create)
        self.assertNotIn(FIXTURE_KEY, " ".join(new["create_args"]))

    def test_application_identity_cannot_be_confused_with_older_qualifier(self):
        plan = self.host.build_plan(self.root, self.fixtures.RUN, self.fixtures.IMAGE_ENV)
        metadata = self.fixtures.metadata(plan)
        metadata["Config"]["Labels"][self.base.LABEL] = "b01l"
        self.base.validate_created(metadata, plan)
        for label in ("b01j", "b01k", FIXTURE_KEY):
            with self.subTest(label=label):
                wrong = copy.deepcopy(metadata); wrong["Config"]["Labels"][self.base.LABEL] = label
                with self.assertRaises(self.base.QualificationError) as caught:
                    self.base._owned(wrong, plan, self.fixtures.CONTAINER)
                self.assertNotIn(FIXTURE_KEY, str(caught.exception))

    def test_staged_inputs_are_exact_public_seven_and_corpus_without_credentials(self):
        directory = self.root / "inputs"
        manifest = self.host.stage_inputs(directory)
        expected = {"candidate.json", "public-source-pins.json", "installed_runtime_probe.py",
                    "server_workspace_probe.py", "server-source-pins.json",
                    "application_session_probe.py", "application-source-pins.json"}
        self.assertEqual(len(manifest), 7)
        self.assertEqual({item["name"] for item in manifest}, expected)
        self.assertEqual({path.name for path in directory.iterdir()}, expected | {"corpus"})
        for item in manifest:
            raw = (directory / item["name"]).read_bytes()
            self.assertEqual(len(raw), item["bytes"])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), item["sha256"])
            self.assertNotIn(FIXTURE_KEY.encode(), raw)
        self.base.validate_corpus(directory / "corpus")
        with self.assertRaises(FileExistsError):
            self.host.stage_inputs(directory)

    def test_unsupported_cli_options_never_execute_or_echo_values(self):
        for options in (["--apply", FIXTURE_KEY], ["--output", PRIVATE_BODY],
                        ["--snapshot", PRIVATE_BODY], ["--container", WRONG_KEY]):
            with self.subTest(option=options[0]), \
                 mock.patch.object(self.host, "run_qualification", side_effect=AssertionError("unexpected execution")), \
                 mock.patch("sys.stdout", new_callable=io.StringIO) as output, \
                 mock.patch("sys.stderr", new_callable=io.StringIO) as errors:
                result = self.host.main(options)
                report = json.loads(output.getvalue())
                self.assertEqual(result, 3)
                self.assertEqual(report["error_code"], "INVALID_ARGUMENTS")
                self.assertFalse(report["completed"])
                self.assertEqual(report["admission"], "BLOCKED")
                for canary in (FIXTURE_KEY, WRONG_KEY, PRIVATE_BODY):
                    self.assertNotIn(canary, output.getvalue() + errors.getvalue())

    def test_changed_application_contract_refuses_without_runtime_call(self):
        with mock.patch.object(self.host, "CONTRACT_SHA256", "0" * 64), \
             mock.patch.object(self.base.subprocess, "Popen", side_effect=AssertionError("unexpected process")):
            with self.assertRaises(self.base.QualificationError) as caught:
                self.host.stage_inputs(self.root / "inputs")
        self.assertEqual(caught.exception.code, "APPLICATION_CONTRACT_PIN_MISMATCH")
        self.assertFalse((self.root / "inputs/application_session_probe.py").exists())


class ApplicationReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import application_session
        import installed_runtime
        cls.host, cls.base = application_session, installed_runtime

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="application-report-fixture-"))
        self.addCleanup(remove_owned_tree, self.root)
        self.manifest = self.host.stage_inputs(self.root / "inputs")
        self.report = positive_application_report(self.manifest)

    def refused(self, report=None, manifest=None):
        with self.assertRaises(self.base.QualificationError) as caught:
            self.host.validate_probe_report(self.report if report is None else report,
                                            self.manifest if manifest is None else manifest)
        for canary in (FIXTURE_KEY, WRONG_KEY, PRIVATE_BODY):
            self.assertNotIn(canary, str(caught.exception))

    def test_complete_bound_observation_is_accepted_without_activation(self):
        before = canonical(self.report)
        result = self.host.validate_probe_report(self.report, self.manifest)
        self.assertEqual(canonical(result), before)
        self.assertEqual(canonical(self.report), before)
        self.assertTrue(self.host.probe_succeeded(result))
        self.assertEqual(result["admission"], "BLOCKED")
        self.assertFalse(result["activation_released"])
        for name in APPLICATION_UNQUALIFIED:
            self.assertIs(result["application"]["qualifications"][name], False)

    def test_fixed_auth_statuses_order_and_real_dependency_calls_are_required(self):
        for change in ("wrong_status", "missing_dependency", "wrong_dependency", "duplicate_case",
                       "missing_case", "unpassed_case", "count_mismatch", "bool_status"):
            with self.subTest(change=change):
                value = copy.deepcopy(self.report)
                cases = value["application"]["controls"]["request_cases"]
                if change == "wrong_status": cases[2]["status"] = 200
                if change == "missing_dependency": cases[2]["session_dependency_calls"] = 0
                if change == "wrong_dependency": cases[16]["session_dependency_calls"] = 1
                if change == "duplicate_case": cases[3] = copy.deepcopy(cases[2])
                if change == "missing_case": cases.pop()
                if change == "unpassed_case": cases[2]["passed"] = False
                if change == "count_mismatch": value["application"]["guard"]["dependency_calls"]["mint"] = 0
                if change == "bool_status": cases[2]["status"] = True
                self.refused(value)

    def test_cookie_observation_does_not_claim_short_lifetime_or_revocation(self):
        for key, replacement in (("max_age_seconds", 3600), ("max_age_seconds", True),
                                 ("server_key_revocation_qualified", True),
                                 ("browser_tls_or_proxy_qualified", True),
                                 ("path_matches_expected", False), ("httponly", False),
                                 ("deletion_attributes_match", False),
                                 ("retained_cookie_still_accepted", False)):
            with self.subTest(key=key, replacement=replacement):
                value = copy.deepcopy(self.report)
                value["application"]["controls"]["cookie"][key] = replacement
                self.refused(value)

    def test_real_application_nonempty_keys_and_lifespan_readbacks_are_required(self):
        for group, key in (("configuration", "session_keys_nonempty"),
                           ("configuration", "fresh_session_key_bound"),
                           ("configuration", "actual_cached_config_is_module_config"),
                           ("lifecycle", "actual_module_app"), ("lifecycle", "dependency_overrides_empty"),
                           ("lifecycle", "actual_api_lifespan_observed"),
                           ("lifecycle", "startup_complete"), ("lifecycle", "shutdown_complete"),
                           ("cleanup", "owned_environment_restored")):
            with self.subTest(group=group, key=key):
                value = copy.deepcopy(self.report); value["application"]["controls"][group][key] = False
                self.refused(value)

    def test_source_manifest_import_origin_and_entry_binding_cannot_be_forged(self):
        for change in ("entry", "contract", "manifest", "source_count", "source_digest", "version", "missing_core", "import_hash"):
            with self.subTest(change=change):
                value = copy.deepcopy(self.report); manifest = copy.deepcopy(self.manifest)
                application = value["application"]
                sources = application["provenance"]["application_source_pins"]
                modules = application["provenance"]["imported_modules"]["new_sdk_server_tools_modules"]
                if change == "entry": application["entry_source"]["sha256"] = "0" * 64
                if change == "contract": application["contract_sha256"] = "0" * 64
                if change == "manifest": manifest[-1]["sha256"] = "0" * 64
                if change == "source_count": sources["matched_files"] -= 1
                if change == "source_digest": sources["manifest_sha256"] = "0" * 64
                if change == "version": sources["installed_versions"]["fastapi"] = "0.0.0"
                if change == "missing_core":
                    modules[:] = [item for item in modules if item["module"] != "openhands.agent_server.api"]
                if change == "import_hash":
                    next(item for item in modules if item["module"] == "openhands.agent_server.api")["sha256"] = "0" * 64
                self.refused(value, manifest)

    def test_guard_failure_or_unreleased_qualification_cannot_be_hidden(self):
        for change in ("denial", "tmux_incomplete", "extra_tmux", "spawn_without_source", "spawn_count",
                       "spawn_missing_child", "git_incomplete", "loop_open", "stubbed", "inference", "partial_success"):
            with self.subTest(change=change):
                value = copy.deepcopy(self.report); app = value["application"]; guard = app["guard"]
                if change == "denial": guard.update(counts={"FIXTURE_REFUSAL": 1}, unexpected_denials=1)
                if change == "tmux_incomplete": guard["tmux_cleanup"]["completed"] = False
                if change == "extra_tmux": guard["tmux_cleanup"]["list_queries"] = 2
                if change == "spawn_without_source": guard["tmux_cleanup"]["posix_spawn_source_verified"] = False
                if change == "spawn_count": guard["tmux_cleanup"]["posix_spawn_attempts"] = 3
                if change == "spawn_missing_child": guard["tmux_cleanup"]["posix_spawn_children_observed"] = 1
                if change == "git_incomplete": guard["git_validation"]["expected_output_observed"] = False
                if change == "loop_open": guard["asyncio_self_pipe"]["closed_or_never_opened"] = False
                if change == "stubbed": guard["application_methods_stubbed_to_success"] = True
                if change == "inference": app["qualifications"]["model_or_inference_qualified"] = True
                if change == "partial_success": app["qualifications"]["application_lifespan_cleanup_qualified"] = False
                self.refused(value)

    def test_display_claims_require_source_bounds_actual_results_and_cleanup(self):
        for key, changed in (
            ("source_verified", False), ("binary_verified", False), ("loader_cache_verified", False),
            ("display_environment_absent", False), ("display_device_and_socket_roots_absent", False),
            ("devnull_handles_closed", False), ("no_monitor_result_observed", False),
            ("completed", False), ("window_closed", False), ("display_probe_calls", 2),
            ("library_lookup_calls", 6), ("ldconfig_queries", 4), ("ldconfig_results_observed", 4),
            ("posix_spawn_children_observed", 4), ("stdout_read_attempts", True),
            ("stdout_limit_bytes_per_query", 65537), ("stdout_bytes_observed", 327681),
            ("drm_absent_open_attempts", 15), ("drm_absent_open_attempts", 17), ("raw_library_output_emitted", True),
            ("native_ffi_calls_intercepted", True), ("gpu_or_browser_execution_qualified", True),
        ):
            with self.subTest(field=key):
                value = copy.deepcopy(self.report)
                value["application"]["guard"]["display_discovery"][key] = changed
                self.refused(value)

    def test_logging_environment_claims_require_exact_observation_and_owned_cleanup(self):
        for key, changed in (("source_verified", False), ("module_import_calls", 2),
                             ("configure_calls", 0), ("expected_writes_observed", 3),
                             ("expected_writes_observed", True), ("final_values_verified", False),
                             ("owned_values_removed", False), ("completed", False), ("window_closed", False)):
            with self.subTest(field=key):
                value = copy.deepcopy(self.report)
                value["application"]["guard"]["browser_logging_environment"][key] = changed
                self.refused(value)

    def test_combined_logs_limits_and_private_payload_fields_fail_closed(self):
        for change in ("aggregate_cap", "wrong_prefix", "overflow_flag", "cookie_value", "response_body", "extra_limit"):
            with self.subTest(change=change):
                value = copy.deepcopy(self.report); app = value["application"]
                capture = app["captured_output"]
                if change == "aggregate_cap":
                    value["baseline"]["captured_output"].update(observed_bytes=10, hashed_prefix_bytes=10,
                                                                  sha256=hashlib.sha256(b"a" * 10).hexdigest())
                    capture.update(observed_bytes=262144, hashed_prefix_bytes=262144,
                                   sha256=hashlib.sha256(b"b" * 262144).hexdigest())
                if change == "wrong_prefix": capture.update(observed_bytes=10, hashed_prefix_bytes=9)
                if change == "overflow_flag": capture["overflow"] = True
                if change == "cookie_value": app["controls"]["cookie"]["value"] = FIXTURE_KEY
                if change == "response_body": app["controls"]["request_cases"][2]["body"] = PRIVATE_BODY
                if change == "extra_limit": app["limits"]["arbitrary_endpoint"] = PRIVATE_BODY
                self.refused(value)

    def test_failed_shutdown_is_a_valid_negative_observation_not_success(self):
        value = copy.deepcopy(self.report); app = value["application"]
        app["stages"][6].update(status="FAILED", code="FIXTURE_CLEANUP_FAILED")
        app["error_code"] = value["error_code"] = "FIXTURE_CLEANUP_FAILED"
        for key in APPLICATION_QUALIFIED[3:]: app["qualifications"][key] = False
        app["controls"]["lifecycle"]["shutdown_complete"] = False
        app["controls"]["cleanup"]["service_map_cleared"] = False
        result = self.host.validate_probe_report(value, self.manifest)
        self.assertFalse(self.host.probe_succeeded(result))
        self.assertFalse(result["application"]["qualifications"]["session_header_authentication_qualified"])
        self.assertEqual(result["admission"], "BLOCKED")


class ApplicationLifecycleTests(unittest.TestCase):
    def run_fake(self, failure=None):
        import application_session as host
        import installed_runtime as common
        import test_installed_runtime as fixtures
        root = Path(tempfile.mkdtemp(prefix="application-ledger-report-"))
        self.addCleanup(remove_owned_tree, root)
        ledger = application_ledger(report=positive_application_report(host.stage_inputs(root / "inputs")),
                                    failure=failure)
        self.addCleanup(ledger.dispose_retained_test_inputs)
        with mock.patch.object(common.uuid, "uuid4", return_value=types.SimpleNamespace(hex=fixtures.RUN)), \
             mock.patch.object(common.subprocess, "Popen", side_effect=AssertionError("real process forbidden")):
            report = host.run_qualification(runner=ledger)
        return ledger, report

    def test_success_requires_exact_id_container_and_input_cleanup(self):
        import test_installed_runtime as fixtures
        ledger, report = self.run_fake()
        self.assertTrue(report["completed"])
        self.assertTrue(report["cleanup_confirmed"])
        self.assertTrue(report["input_cleanup_confirmed"])
        self.assertEqual(report["scope"], "installed_application_session_cpu_only")
        self.assertEqual(report["qualification_result"], "APPLICATION_SESSION_ASGI_QUALIFIED")
        self.assertEqual(report["admission"], "BLOCKED")
        self.assertFalse(report["activation_released"])
        self.assertFalse(ledger.root.exists())
        self.assertEqual([args for kind, args in ledger.calls if kind == "rm"],
                         [["container", "rm", fixtures.CONTAINER]])

    def test_late_cleanup_failure_withdraws_overall_qualification(self):
        ledger, report = self.run_fake("rm_failure")
        self.assertFalse(report["completed"])
        self.assertFalse(report["cleanup_confirmed"])
        self.assertEqual(report["qualification_result"], "CONSTRUCTION_BLOCKED")
        self.assertTrue(report["probe"]["application"]["qualifications"]["in_process_http_routes_qualified"])
        self.assertTrue(report["owned_input_retained"])
        self.assertFalse(ledger.removed)
        self.assertNotIn(FIXTURE_KEY, json.dumps(report))

    def test_ambiguous_create_deadline_and_output_limit_keep_cleanup_scoped(self):
        import test_installed_runtime as fixtures
        for failure in ("create_timeout", "wait_timeout", "logs_overflow"):
            with self.subTest(failure=failure):
                ledger, report = self.run_fake(failure)
                self.assertFalse(report["completed"])
                self.assertTrue(report["cleanup_confirmed"])
                self.assertTrue(ledger.removed)
                for kind, args in ledger.calls:
                    if kind in ("kill", "rm"):
                        self.assertEqual(args[-1], fixtures.CONTAINER)


def application_guard():
    import application_session_probe as probe
    # This constructor merely saves the primitive for later use. Windows may
    # not have the native Unix primitive at all. Pure policy fixtures must not
    # silently substitute socket.socketpair's TCP emulation or execute it.
    if not hasattr(probe.server._socket, "socketpair"):
        with mock.patch.object(probe.server._socket, "socketpair", create=True,
                               side_effect=AssertionError("fixture must not create a native socket pair")):
            return probe.ApplicationGuard()
    return probe.ApplicationGuard()


def modeled_frame(module, name, path, line, *, local=None, parent=None):
    """Explicit frame metadata model, not execution of an installed function."""
    return types.SimpleNamespace(f_globals={"__name__": module},
                                 f_code=types.SimpleNamespace(co_name=name, co_filename=path,
                                                              co_firstlineno=line),
                                 f_locals={} if local is None else local, f_back=parent)


class InventoryAndProfilerEquivalenceTests(unittest.TestCase):
    """Owned files and explicit frames; no installed package or guard install."""

    @unittest.skipIf(sys.platform == "win32", "actual inventory identity contract runs in the Linux container")
    def test_canonical_aliases_preserve_manifest_hashes_and_lexical_file_guards(self):
        import application_session_probe as probe
        base = probe.base
        with tempfile.TemporaryDirectory(prefix="application-inventory-") as directory:
            root = Path(directory)
            site = root / "site-packages"
            site.mkdir()
            (site / "alias").mkdir()
            bodies = {"alpha.py": b"PUBLIC_ALPHA\n", "empty.py": b""}
            for name, body in bodies.items():
                (site / name).write_bytes(body)
            modules = {
                "openhands.tools.empty": types.SimpleNamespace(__file__=str(site / "empty.py")),
                "openhands.sdk.alpha_alias": types.SimpleNamespace(__file__=str(site / "alias" / ".." / "alpha.py")),
                "openhands.sdk.alpha": types.SimpleNamespace(__file__=str(site / "alpha.py")),
                "relative_ignored": types.SimpleNamespace(__file__="not-an-absolute-file.py"),
                "frozen_ignored": types.SimpleNamespace(__file__="<frozen example>"),
            }
            expected = [
                {"module": module, "origin": "site-packages/" + filename,
                 "bytes": len(bodies[filename]), "sha256": hashlib.sha256(bodies[filename]).hexdigest()}
                for module, filename in (("openhands.sdk.alpha", "alpha.py"),
                                         ("openhands.sdk.alpha_alias", "alpha.py"),
                                         ("openhands.tools.empty", "empty.py"))
            ]
            with mock.patch.object(base, "SITE_PACKAGES", site), \
                    mock.patch.object(base, "IMAGE_FILE_ROOTS", (site,)), \
                    mock.patch.object(base, "_IMAGE_MOUNTS", {str(root): {"read_only": True}}), \
                    mock.patch.object(base, "sys", types.SimpleNamespace(modules=modules)), \
                    mock.patch.object(base, "_hash_regular", wraps=base._hash_regular) as hashing:
                result = base._module_inventory()
                self.assertEqual(result["file_backed_module_count"], 3)
                self.assertEqual(result["unique_hashed_files"], 2)
                self.assertEqual(hashing.call_count, 2)
                self.assertEqual(result["hashed_bytes"], len(bodies["alpha.py"]))
                self.assertEqual(result["sdk_server_tools_modules"], expected)
                self.assertEqual(result["manifest_sha256"], hashlib.sha256(canonical(expected)).hexdigest())
                for key in ("other_module_records_emitted", "native_library_and_frozen_module_closure_qualified",
                            "normal_site_and_pth_startup_executed"):
                    self.assertIs(result[key], False)
                with self.assertRaises(base.ProbeError):
                    base._hash_regular(site / "alpha.py", cap=len(bodies["alpha.py"]) - 1)
                # Canonical classification cannot relax the original lexical
                # last-lstat identity check after the descriptor was hashed.
                original_lstat = os.lstat
                observations = 0
                def changed_final_identity(path, *args, **kwargs):
                    nonlocal observations
                    value = original_lstat(path, *args, **kwargs)
                    if os.fspath(path) == str(site / "alpha.py"):
                        observations += 1
                        if observations >= 3:  # realpath, pre-open, then final lstat
                            class ChangedIdentity:
                                st_ino = value.st_ino + 1
                                def __getattr__(self, name):
                                    return getattr(value, name)
                            return ChangedIdentity()
                    return value
                with mock.patch.object(base.os, "lstat", side_effect=changed_final_identity):
                    with self.assertRaises(base.ProbeError):
                        base._hash_regular(site / "alpha.py")
                self.assertGreaterEqual(observations, 3)
                # Adjacent names never inherit the accepted package prefix.
                outside = root / "site-packages-adjacent"
                outside.mkdir()
                (outside / "alpha.py").write_bytes(b"PUBLIC_OUTSIDE\n")
                modules["outside"] = types.SimpleNamespace(__file__=str(outside / "alpha.py"))
                with self.assertRaises(base.ProbeError):
                    base._module_inventory()

    def test_inventory_aggregate_and_exposed_record_caps_remain_enforced(self):
        import application_session_probe as probe
        base = probe.base
        site = Path(tempfile.gettempdir()).resolve() / "synthetic-inventory-site"
        with mock.patch.object(base, "SITE_PACKAGES", site):
            modules = {"ordinary": types.SimpleNamespace(__file__=str(site / "one.py"))}
            with mock.patch.object(base, "sys", types.SimpleNamespace(modules=modules)), \
                    mock.patch.object(base, "_hash_regular", return_value={"bytes": 536870913, "sha256": "0" * 64}):
                with self.assertRaises(base.ProbeError):
                    base._module_inventory()
            modules = {"openhands.sdk.item%d" % index: types.SimpleNamespace(__file__=str(site / "one.py"))
                       for index in range(701)}
            with mock.patch.object(base, "sys", types.SimpleNamespace(modules=modules)), \
                    mock.patch.object(base, "_hash_regular", return_value={"bytes": 1, "sha256": "0" * 64}) as hashing:
                with self.assertRaises(base.ProbeError):
                    base._module_inventory()
                self.assertEqual(hashing.call_count, 1)

    def test_c_events_are_inert_but_python_effects_and_tracked_returns_are_not(self):
        import application_session_probe as probe
        denied = (
            ("openhands.sdk.llm.llm", "completion", "MODEL_CALL_DENIED"),
            ("openhands.sdk.conversation.local_conversation", "run", "CONVERSATION_EXECUTION_DENIED"),
            ("openhands.sdk.agent.agent", "step", "AGENT_EXECUTION_DENIED"),
            ("openhands.tools.terminal", "execute", "SDK_TOOL_EXECUTION_DENIED"),
            ("openhands.sdk.hooks", "execute_hook", "HOOK_EXECUTION_DENIED"),
            ("openhands.agent_server.event_service", "run", "SERVER_CONVERSATION_EXECUTION_DENIED"),
        )
        for module, name, code in denied:
            with self.subTest(module=module):
                guard = application_guard()
                guard.active = True
                frame = modeled_frame(module, name, "/synthetic/public-source.py", 1)
                for event in ("c_call", "c_return", "c_exception"):
                    guard.profile(frame, event, None)
                self.assertEqual(sum(guard.counts.values()), 0)
                with self.assertRaises(probe.base.GuardDenied) as failure:
                    guard.profile(frame, "call", None)
                self.assertEqual(failure.exception.code, code)
                self.assertEqual(guard.counts[code], 1)
        for attribute, callback in (("_ipv6_frame", "leave_ipv6_helper"),
                                    ("_link_frame", "leave_filelock_link_helper"),
                                    ("_make_frame", "leave_make_self_pipe")):
            with self.subTest(callback=callback):
                guard = application_guard()
                guard.active = True
                frame = modeled_frame("synthetic", "tracked", "/synthetic/public-source.py", 1)
                setattr(guard, attribute, frame)
                with mock.patch.object(guard, callback) as observed:
                    guard.profile(frame, "c_return", True)
                    observed.assert_not_called()
                    guard.profile(frame, "return", True)
                    observed.assert_called_once_with(frame, True)


class ApplicationGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import application_session_probe
        cls.probe = application_session_probe

    def test_pinned_formatter_separator_is_retained(self):
        # Pinned libtmux neo.py builds one '#{field}'+U+241E token per field;
        # formats.py supplies U+241E by default, with no environment override.
        # This is a representative return value under that exact source rule,
        # not an installed get_output_format invocation or a native tmux query.
        fields = ("session_id", "session_name")
        rendered = "#{session_id}\u241e#{session_name}\u241e"
        guard = application_guard(); guard.active = True; guard.stage = "lifespan_startup"
        frame = modeled_frame("libtmux.neo", "get_output_format", self.probe.LIBTMUX_ROOT + "neo.py", 530)
        guard._tmux_format_frame = frame
        try:
            guard.profile(frame, "return", (fields, rendered))
        except self.probe.base.GuardDenied as exc:
            self.fail("Reviewed formatter representation was rejected: " + exc.code)
        self.assertEqual(guard._tmux_format, rendered)
        self.assertEqual(guard.application_result()["counts"], {})

    def test_formatter_rejects_other_unicode_mismatched_fields_and_control_text(self):
        for value in ((("session_id",), "#{session_id}\u241f"),
                      (("session_id",), "#{session_name}\u241e"),
                      (("session_id",), "#{session_id}\u241e\n"),
                      (("session_id",), "#(unexpected_command)\u241e"),
                      ((PRIVATE_BODY,), "#{session_id}\u241e")):
            with self.subTest(format_length=len(value[1])):
                guard = application_guard(); guard.active = True
                frame = modeled_frame("libtmux.neo", "get_output_format", self.probe.LIBTMUX_ROOT + "neo.py", 530)
                guard._tmux_format_frame = frame
                with self.assertRaises(self.probe.base.GuardDenied):
                    guard.profile(frame, "return", value)
                self.assertIsNone(guard._tmux_format)
                self.assertGreater(guard.application_result()["unexpected_denials"], 0)
                self.assertNotIn(PRIVATE_BODY, json.dumps(guard.application_result()))

    def test_tmux_command_requires_source_parent_live_cleanup_and_stage(self):
        for mismatch in ("source", "parent", "ancestor", "stage", "arguments"):
            with self.subTest(mismatch=mismatch):
                guard = application_guard(); guard.active = True; guard.stage = "lifespan_startup"
                guard._tmux_frame = sys._getframe()
                parent = modeled_frame("libtmux.common", "_query_version", self.probe.LIBTMUX_ROOT + "common.py", 400)
                frame = modeled_frame("libtmux.common", "__init__", self.probe.LIBTMUX_ROOT + "common.py", 312,
                                      local={"args": ("-V",)}, parent=parent)
                if mismatch == "source": frame.f_code.co_filename = "/unreviewed/" + PRIVATE_BODY
                if mismatch == "parent": parent.f_code.co_name = "unreviewed"
                if mismatch == "ancestor": guard._tmux_frame = object()
                if mismatch == "stage": guard.stage = "auth_and_no_message_requests"
                if mismatch == "arguments": frame.f_locals["args"] = ("new-session",)
                with self.assertRaises(self.probe.base.GuardDenied):
                    guard.enter_tmux_command(frame)
                self.assertGreater(guard.application_result()["unexpected_denials"], 0)
        guard = application_guard(); guard.active = True; guard.stage = "lifespan_startup"
        guard._tmux_frame = sys._getframe()
        parent = modeled_frame("libtmux.common", "_query_version", self.probe.LIBTMUX_ROOT + "common.py", 400)
        frame = modeled_frame("libtmux.common", "__init__", self.probe.LIBTMUX_ROOT + "common.py", 312,
                              local={"args": ("-V",)}, parent=parent)
        guard.enter_tmux_command(frame)
        self.assertEqual(guard._tmux_command_kind, "version")
        self.assertIs(guard._tmux_command_frame, frame)

    def test_tmux_process_exact_argv_environment_ancestry_and_single_query(self):
        with tempfile.TemporaryDirectory(prefix="application-tmux-policy-") as temporary:
            for change in (None, "ancestor", "stage", "argv", "cwd", "explicit_env", "extra_env", "wrong_key", "repeat"):
                with self.subTest(change=change):
                    guard = application_guard(); guard.active = True; guard.stage = "lifespan_startup"
                    guard._key = FIXTURE_KEY; guard._tmux_root = Path(temporary).resolve()
                    guard._tmux_frame = guard._tmux_command_frame = sys._getframe()
                    guard._tmux_command_kind = "version"
                    environment = dict(self.probe.base.ENVIRONMENT)
                    environment.update({self.probe.CONFIG_ENV: str(self.probe.APP_CONFIG_PATH),
                                        self.probe.SESSION_ENV: FIXTURE_KEY, "TMUX_TMPDIR": str(guard._tmux_root)})
                    args = [str(self.probe.TMUX_PATH), [str(self.probe.TMUX_PATH), "-V"], None, None]
                    if change == "ancestor": guard._tmux_command_frame = object()
                    if change == "stage": guard.stage = "application_import"
                    if change == "argv": args[1] = [str(self.probe.TMUX_PATH), "new-session"]
                    if change == "cwd": args[2] = temporary
                    if change == "explicit_env": args[3] = environment.copy()
                    if change == "extra_env": environment["LD_PRELOAD"] = PRIVATE_BODY
                    if change == "wrong_key": environment[self.probe.SESSION_ENV] = WRONG_KEY
                    if change == "repeat": guard._tmux["version_queries"] = 1
                    with mock.patch.dict(os.environ, environment, clear=True):
                        if change is None:
                            guard.track_tmux_process(tuple(args))
                            self.assertEqual(guard._tmux["version_queries"], 1)
                            with self.assertRaises(self.probe.base.GuardDenied):
                                guard.track_tmux_process(tuple(args))
                        else:
                            with self.assertRaises(self.probe.base.GuardDenied):
                                guard.track_tmux_process(tuple(args))
                    for canary in (FIXTURE_KEY, WRONG_KEY, PRIVATE_BODY):
                        self.assertNotIn(canary, json.dumps(guard.application_result()))

    def test_tmux_list_failure_cannot_hide_behind_empty_session_result(self):
        with tempfile.TemporaryDirectory(prefix="application-tmux-result-") as temporary:
            for failure in ("permission", "wrong_exit", "stdout", "bool_exit"):
                with self.subTest(failure=failure):
                    guard = application_guard(); guard.active = True
                    guard._tmux_socket = Path(temporary) / "missing-socket"
                    guard._tmux.update(version_queries=1, version_result_valid=True, list_queries=1,
                                       session_list_empty=True)
                    expected = "error connecting to " + str(guard._tmux_socket) + " (No such file or directory)"
                    instance = types.SimpleNamespace(returncode=1, stdout=[], stderr=[expected])
                    if failure == "permission": instance.stderr = [PRIVATE_BODY + " permission denied"]
                    if failure == "wrong_exit": instance.returncode = 0
                    if failure == "stdout": instance.stdout = [PRIVATE_BODY]
                    if failure == "bool_exit": instance.returncode = True
                    frame = modeled_frame("libtmux.common", "__init__", self.probe.LIBTMUX_ROOT + "common.py", 312,
                                          local={"self": instance})
                    guard._tmux_command_frame = frame; guard._tmux_command_kind = "list"
                    with self.assertRaises(self.probe.base.GuardDenied):
                        guard.leave_tmux_command(frame)
                    cleanup = object(); guard._tmux_frame = cleanup
                    with self.assertRaises(self.probe.base.GuardDenied):
                        guard.leave_tmux_cleanup(cleanup, None)
                    self.assertFalse(guard._tmux["completed"])
                    self.assertNotIn(PRIVATE_BODY, json.dumps(guard.application_result()))
            guard = application_guard(); guard.active = True
            guard._tmux_socket = Path(temporary) / "missing-socket"
            guard._tmux.update(version_queries=1, version_result_valid=True, list_queries=1,
                               session_list_empty=True)
            expected = "error connecting to " + str(guard._tmux_socket) + " (No such file or directory)"
            frame = modeled_frame("libtmux.common", "__init__", self.probe.LIBTMUX_ROOT + "common.py", 312,
                                  local={"self": types.SimpleNamespace(returncode=1, stdout=[], stderr=[expected])})
            guard._tmux_command_frame = frame; guard._tmux_command_kind = "list"
            guard.leave_tmux_command(frame)
            self.assertTrue(guard._tmux["list_result_expected_absence"])

    def test_git_allowance_is_limited_to_authorized_no_message_creation_case(self):
        with tempfile.TemporaryDirectory(prefix="application-git-policy-") as temporary, \
             mock.patch.object(self.probe.server, "WORKSPACE", Path(temporary).resolve()), \
             mock.patch.dict(os.environ, self.probe.base.ENVIRONMENT, clear=True):
            for case in ("count_valid_header", "create_wrong_header", None, "create_valid_header"):
                with self.subTest(case=case):
                    guard = application_guard(); guard.active = True
                    guard.stage = "auth_and_no_message_requests"; guard.active_case = case
                    guard.mark_sources_verified(); guard._git["validation_calls"] = 1
                    guard._git_frame = guard._git_subprocess_frame = sys._getframe()
                    args = ("git", ["git", "rev-parse", "--git-dir"], str(self.probe.server.WORKSPACE), None)
                    if case == "create_valid_header":
                        guard.track_git_process(args)
                        self.assertEqual(guard._git["process_attempts"], 1)
                    else:
                        with self.assertRaises(self.probe.base.GuardDenied):
                            guard.track_git_process(args)
                        self.assertEqual(guard._git["process_attempts"], 0)
                    self.assertEqual(guard.stage, "auth_and_no_message_requests")

    def test_lower_spawn_entry_binds_exact_parent_object_and_process_controls(self):
        with tempfile.TemporaryDirectory(prefix="application-spawn-entry-") as temporary:
            for change in (None, "source", "parent", "object", "stage", "source_unverified",
                           "before_popen", "cwd", "shell", "pass_fds", "explicit_env"):
                with self.subTest(change=change):
                    guard = application_guard(); guard.active = True; guard.stage = "lifespan_startup"
                    guard._key = FIXTURE_KEY; guard._tmux_root = Path(temporary).resolve()
                    guard._tmux_frame = guard._tmux_command_frame = sys._getframe()
                    guard._tmux_command_kind = "version"
                    guard._tmux.update(version_queries=1, posix_spawn_source_verified=True)
                    instance = object(); wanted = [str(self.probe.TMUX_PATH), "-V"]
                    shared = {"self": instance, "args": wanted, "executable": str(self.probe.TMUX_PATH), "env": None}
                    parent = modeled_frame("subprocess", "_execute_child", self.probe.SUBPROCESS_SOURCE, 1827,
                                           local={**shared, "cwd": None, "preexec_fn": None, "pass_fds": (),
                                                  "shell": False, "start_new_session": False, "process_group": -1,
                                                  "gid": None, "gids": None, "uid": None, "umask": -1})
                    frame = modeled_frame("subprocess", "_posix_spawn", self.probe.SUBPROCESS_SOURCE, 1787,
                                          local={**shared, "restore_signals": True, "close_fds": True}, parent=parent)
                    if change == "source": frame.f_code.co_filename = "/unreviewed/subprocess.py"
                    if change == "parent": parent.f_code.co_firstlineno += 1
                    if change == "object": parent.f_locals["self"] = object()
                    if change == "stage": guard.stage = "auth_and_no_message_requests"
                    if change == "source_unverified": guard._tmux["posix_spawn_source_verified"] = False
                    if change == "before_popen": guard._tmux["version_queries"] = 0
                    if change == "cwd": parent.f_locals["cwd"] = temporary
                    if change == "shell": parent.f_locals["shell"] = True
                    if change == "pass_fds": parent.f_locals["pass_fds"] = (123,)
                    if change == "explicit_env": frame.f_locals["env"] = {}
                    environment = dict(self.probe.base.ENVIRONMENT)
                    environment.update({self.probe.CONFIG_ENV: str(self.probe.APP_CONFIG_PATH),
                                        self.probe.SESSION_ENV: FIXTURE_KEY, "TMUX_TMPDIR": str(guard._tmux_root)})
                    with mock.patch.dict(os.environ, environment, clear=True):
                        if change is None:
                            guard.enter_tmux_spawn(frame)
                            self.assertIs(guard._tmux_spawn_frame, frame)
                            self.assertIs(guard._tmux_spawn_parent_frame, parent)
                        else:
                            with self.assertRaises(self.probe.base.GuardDenied):
                                guard.enter_tmux_spawn(frame)
                            self.assertEqual(guard._tmux["posix_spawn_attempts"], 0)

    def test_lower_spawn_event_and_child_observation_are_bounded_and_latched(self):
        with tempfile.TemporaryDirectory(prefix="application-spawn-event-") as temporary:
            for change in (None, "ancestor", "stage", "argv", "explicit_env", "current_env", "repeat", "source_unverified"):
                with self.subTest(event_change=change):
                    guard = application_guard(); guard.active = True; guard.stage = "lifespan_startup"
                    guard._key = FIXTURE_KEY; guard._tmux_root = Path(temporary).resolve()
                    guard._tmux_frame = guard._tmux_command_frame = sys._getframe()
                    guard._tmux_spawn_frame = guard._tmux_spawn_parent_frame = sys._getframe()
                    guard._tmux_command_kind = "version"
                    guard._tmux.update(version_queries=1, posix_spawn_source_verified=True)
                    environment = dict(self.probe.base.ENVIRONMENT)
                    environment.update({self.probe.CONFIG_ENV: str(self.probe.APP_CONFIG_PATH),
                                        self.probe.SESSION_ENV: FIXTURE_KEY, "TMUX_TMPDIR": str(guard._tmux_root)})
                    args = [str(self.probe.TMUX_PATH), [str(self.probe.TMUX_PATH), "-V"], None]
                    if change == "ancestor": guard._tmux_spawn_parent_frame = object()
                    if change == "stage": guard.stage = "application_import"
                    if change == "argv": args[1] = [str(self.probe.TMUX_PATH), "new-session"]
                    if change == "explicit_env": args[2] = environment.copy()
                    if change == "current_env": environment["LD_PRELOAD"] = PRIVATE_BODY
                    if change == "repeat": guard._tmux_spawn_seen.add("version")
                    if change == "source_unverified": guard._tmux["posix_spawn_source_verified"] = False
                    with mock.patch.dict(os.environ, environment, clear=True):
                        if change is None:
                            guard.audit("os.posix_spawn", tuple(args))
                            self.assertEqual(guard._tmux["posix_spawn_attempts"], 1)
                            with self.assertRaises(self.probe.base.GuardDenied):
                                guard.audit("os.posix_spawn", tuple(args))
                        else:
                            with self.assertRaises(self.probe.base.GuardDenied):
                                guard.audit("os.posix_spawn", tuple(args))
                    self.assertNotIn(FIXTURE_KEY, json.dumps(guard.application_result()))
                    self.assertNotIn(PRIVATE_BODY, json.dumps(guard.application_result()))
            for change in (None, "pid_bool", "pid_zero", "child_uncreated", "return_value", "frame"):
                with self.subTest(child_change=change):
                    guard = application_guard(); guard.active = True; guard._tmux_command_kind = "version"
                    guard._tmux_spawn_seen.add("version"); guard._tmux["posix_spawn_attempts"] = 1
                    instance = types.SimpleNamespace(pid=1234567, _child_created=True)
                    frame = modeled_frame("subprocess", "_posix_spawn", self.probe.SUBPROCESS_SOURCE, 1787,
                                          local={"self": instance})
                    guard._tmux_spawn_frame = frame
                    result = None
                    if change == "pid_bool": instance.pid = True
                    if change == "pid_zero": instance.pid = 0
                    if change == "child_uncreated": instance._child_created = False
                    if change == "return_value": result = PRIVATE_BODY
                    if change == "frame": guard._tmux_spawn_frame = object()
                    if change is None:
                        guard.leave_tmux_spawn(frame, result)
                        self.assertEqual(guard._tmux["posix_spawn_children_observed"], 1)
                        self.assertIsNone(guard._tmux_spawn_frame)
                    else:
                        with self.assertRaises(self.probe.base.GuardDenied):
                            guard.leave_tmux_spawn(frame, result)
                        self.assertEqual(guard._tmux["posix_spawn_children_observed"], 0)
                    public = json.dumps(guard.application_result())
                    self.assertNotIn("1234567", public); self.assertNotIn(PRIVATE_BODY, public)


class DisplayDiscoveryGuardTests(unittest.TestCase):
    """Modeled call frames and owned byte streams, never native display work."""

    @classmethod
    def setUpClass(cls):
        import application_session_probe
        cls.probe = application_session_probe

    @contextmanager
    def fixture(self):
        with tempfile.TemporaryDirectory(prefix="application-display-policy-") as temporary:
            root = Path(temporary).resolve()
            guard = application_guard(); guard.active = True; guard.stage = "lifespan_startup"
            guard._key = FIXTURE_KEY; guard._tmux_root = root / "tmux"
            guard._tmux["completed"] = True
            guard._display.update(source_verified=True, binary_verified=True, loader_cache_verified=True)
            environment = dict(self.probe.base.ENVIRONMENT)
            environment.update({self.probe.CONFIG_ENV: str(self.probe.APP_CONFIG_PATH),
                                self.probe.SESSION_ENV: FIXTURE_KEY, "TMUX_TMPDIR": str(guard._tmux_root)})
            with mock.patch.dict(os.environ, environment, clear=True), \
                 mock.patch.object(self.probe, "DISPLAY_DEVICE_ROOT", root / "missing-dri"), \
                 mock.patch.object(self.probe, "DISPLAY_SOCKET_ROOT", root / "missing-x11"), \
                 mock.patch.object(self.probe.base, "_IMAGE_MOUNTS", {str(root.anchor): {"read_only": True}}):
                yield guard

    def source_facade(self, module, name, filename, line, parameters, body):
        # A tiny owned function gives Python genuine frame/ancestor behavior.
        # Its body is fixture code, not copied or executed upstream code.
        namespace = {"__name__": module}
        exec(compile("\n" * (line - 1) + f"def {name}({parameters}):\n" + body,
                     filename, "exec"), namespace)
        return namespace[name]

    def test_display_admission_requires_fixed_source_stage_environment_and_absent_roots(self):
        for change in (None, "source", "parent", "ancestor", "stage", "source_unverified", "repeat",
                       "display_environment", "socket_environment", "device_present", "socket_present", "shadow_mount"):
            with self.subTest(change=change), self.fixture() as guard:
                grandparent = modeled_frame("browser_use.browser.profile", "model_post_init",
                                            self.probe.DISPLAY_PROFILE_SOURCE, 797)
                parent = modeled_frame("browser_use.browser.profile", "detect_display_configuration",
                                       self.probe.DISPLAY_PROFILE_SOURCE, 1167, parent=grandparent)
                frame = modeled_frame("browser_use.browser.profile", "get_display_size",
                                      self.probe.DISPLAY_PROFILE_SOURCE, 200, parent=parent)
                if change == "source": frame.f_code.co_filename = "/unreviewed/" + PRIVATE_BODY
                if change == "parent": parent.f_code.co_name = "unreviewed"
                if change == "ancestor": grandparent.f_code.co_firstlineno += 1
                if change == "stage": guard.stage = "auth_and_no_message_requests"
                if change == "source_unverified": guard._display["source_verified"] = False
                if change == "repeat": guard._display["display_probe_calls"] = 1
                if change == "display_environment": os.environ["DISPLAY"] = PRIVATE_BODY
                if change == "socket_environment": os.environ["WAYLAND_SOCKET"] = "100"
                if change == "device_present": self.probe.DISPLAY_DEVICE_ROOT.mkdir()
                if change == "socket_present": self.probe.DISPLAY_SOCKET_ROOT.mkdir()
                if change == "shadow_mount":
                    self.probe.base._IMAGE_MOUNTS[str(self.probe.DISPLAY_DEVICE_ROOT)] = {"read_only": True}
                if change is None:
                    guard.enter_display_probe(frame)
                    self.assertIs(guard._display_frame, frame)
                    self.assertEqual(guard._display["display_probe_calls"], 1)
                    self.assertFalse(guard._display["window_closed"])
                else:
                    with self.assertRaises(self.probe.base.GuardDenied): guard.enter_display_probe(frame)
                    self.assertGreater(sum(guard.counts.values()), 0)
                    self.assertFalse(guard._display["completed"])
                self.assertNotIn(PRIVATE_BODY, json.dumps(guard.application_result()))

    def test_library_lookup_chain_rejects_outsiders_fallback_names_and_repeats(self):
        for change in (None, "source", "caller", "call_line", "name", "ancestor", "repeat"):
            with self.subTest(change=change), self.fixture() as guard:
                guard._display_frame = sys._getframe()
                parent = modeled_frame("screeninfo.enumerators.xrandr", "enumerate_monitors",
                                       self.probe.SCREENINFO_ROOT + "enumerators/xrandr.py", 7)
                parent.f_lineno = 65
                frame = modeled_frame("screeninfo.util", "load_library", self.probe.SCREENINFO_ROOT + "util.py", 7,
                                      local={"name": "X11"}, parent=parent)
                if change == "source": frame.f_code.co_filename = "/unreviewed/util.py"
                if change == "caller": parent.f_globals["__name__"] = "unreviewed"
                if change == "call_line": parent.f_lineno = 66
                if change == "name": frame.f_locals["name"] = "gcc"
                if change == "ancestor": guard._display_frame = object()
                if change == "repeat": guard._display_last_lookup = 0
                if change is None:
                    guard.enter_display_library(frame)
                    self.assertEqual(guard._display["library_lookup_calls"], 1)
                    self.assertEqual(guard._display_library_name, "X11")
                else:
                    with self.assertRaises(self.probe.base.GuardDenied): guard.enter_display_library(frame)
                    self.assertEqual(guard._display["library_lookup_calls"], 0)
        for change in (None, "caller", "parent", "library", "name", "ancestor"):
            with self.subTest(ldconfig_change=change), self.fixture() as guard:
                guard._display_frame = guard._display_library_frame = sys._getframe()
                guard._display_library_name = "X11"
                parent = modeled_frame("ctypes.util", "find_library", self.probe.CTYPES_UTIL_SOURCE, 338,
                                       local={"name": "X11"}, parent=guard._display_library_frame)
                frame = modeled_frame("ctypes.util", "_findSoname_ldconfig", self.probe.CTYPES_UTIL_SOURCE, 282,
                                      local={"name": "X11"}, parent=parent)
                if change == "caller": frame.f_code.co_name = "_findLib_gcc"
                if change == "parent": parent.f_code.co_firstlineno += 1
                if change == "library": parent.f_back = object()
                if change == "name": frame.f_locals["name"] = PRIVATE_BODY
                if change == "ancestor": guard._display_frame = object()
                if change is None:
                    guard.enter_ldconfig(frame); self.assertIs(guard._display_ldconfig_frame, frame)
                else:
                    with self.assertRaises(self.probe.base.GuardDenied): guard.enter_ldconfig(frame)
                    self.assertIsNone(guard._display_ldconfig_frame)

    def test_display_process_and_spawn_bind_arguments_environment_and_descriptor_roles(self):
        for change in (None, "ancestor", "stage", "executable", "argv", "cwd", "child_environment",
                       "inherited_environment", "before_devnull", "repeat"):
            with self.subTest(process_change=change), self.fixture() as guard:
                guard._display_frame = guard._display_popen_frame = guard._display_ldconfig_frame = sys._getframe()
                guard._display_devnull_fd = 37; guard._display["library_lookup_calls"] = 1
                args = [str(self.probe.LDCONFIG_PATH), [str(self.probe.LDCONFIG_PATH), "-p"], None,
                        {"LC_ALL": "C", "LANG": "C"}]
                if change == "ancestor": guard._display_ldconfig_frame = object()
                if change == "stage": guard.stage = "application_import"
                if change == "executable": args[0] = "/unreviewed/ldconfig"
                if change == "argv": args[1] = [str(self.probe.LDCONFIG_PATH)]
                if change == "cwd": args[2] = PRIVATE_BODY
                if change == "child_environment": args[3]["LD_PRELOAD"] = PRIVATE_BODY
                if change == "inherited_environment": os.environ["LD_LIBRARY_PATH"] = PRIVATE_BODY
                if change == "before_devnull": guard._display_devnull_fd = None
                if change == "repeat": guard._display["ldconfig_queries"] = 1
                if change is None:
                    guard.track_display_process(tuple(args)); self.assertEqual(guard._display["ldconfig_queries"], 1)
                else:
                    with self.assertRaises(self.probe.base.GuardDenied): guard.track_display_process(tuple(args))
                    self.assertGreater(sum(guard.counts.values()), 0)
        for change in (None, "source", "parent", "object", "environment", "stdin_fd", "stderr_fd", "shell", "pass_fds"):
            with self.subTest(spawn_change=change), self.fixture() as guard:
                guard._display_popen_frame = guard._display_ldconfig_frame = sys._getframe()
                instance = types.SimpleNamespace(pid=1234567, _child_created=True)
                guard._display_process = instance; guard._display_devnull_fd = 37
                guard._display["ldconfig_queries"] = 1
                shared = {"self": instance, "args": [str(self.probe.LDCONFIG_PATH), "-p"],
                          "executable": str(self.probe.LDCONFIG_PATH), "env": {"LC_ALL": "C", "LANG": "C"}}
                parent = modeled_frame("subprocess", "_execute_child", self.probe.SUBPROCESS_SOURCE, 1827,
                                       local={**shared, "cwd": None, "preexec_fn": None, "pass_fds": (), "shell": False,
                                              "start_new_session": False, "process_group": -1, "gid": None,
                                              "gids": None, "uid": None, "umask": -1}, parent=guard._display_popen_frame)
                frame = modeled_frame("subprocess", "_posix_spawn", self.probe.SUBPROCESS_SOURCE, 1787,
                                      local={**shared, "restore_signals": True, "close_fds": True, "p2cread": 37,
                                             "errwrite": 37, "p2cwrite": -1, "errread": -1}, parent=parent)
                if change == "source": frame.f_code.co_filename = "/unreviewed/subprocess.py"
                if change == "parent": parent.f_back = object()
                if change == "object": parent.f_locals["self"] = object()
                if change == "environment": frame.f_locals["env"] = {"LC_ALL": "C", "LANG": "C", "PATH": PRIVATE_BODY}
                if change == "stdin_fd": frame.f_locals["p2cread"] = 0
                if change == "stderr_fd": frame.f_locals["errwrite"] = 2
                if change == "shell": parent.f_locals["shell"] = True
                if change == "pass_fds": parent.f_locals["pass_fds"] = (99,)
                if change is None:
                    guard.enter_display_spawn(frame)
                    self.assertIs(guard._display_spawn_frame, frame)
                    # Model only the call stack for the audit event; the event
                    # never invokes posix_spawn or returns a real child PID.
                    guard._display_spawn_frame = guard._display_spawn_parent_frame = sys._getframe()
                    event = (str(self.probe.LDCONFIG_PATH), [str(self.probe.LDCONFIG_PATH), "-p"],
                             {"LC_ALL": "C", "LANG": "C"})
                    guard.track_display_spawn(event)
                    guard._display_spawn_frame = frame
                    guard.leave_display_spawn(frame, None)
                    self.assertEqual(guard._display["posix_spawn_children_observed"], 1)
                    guard._display_spawn_frame = guard._display_spawn_parent_frame = sys._getframe()
                    with self.assertRaises(self.probe.base.GuardDenied): guard.track_display_spawn(event)
                else:
                    with self.assertRaises(self.probe.base.GuardDenied): guard.enter_display_spawn(frame)
                    self.assertEqual(guard._display["posix_spawn_attempts"], 0)
                public = json.dumps(guard.application_result())
                self.assertNotIn(PRIVATE_BODY, public); self.assertNotIn("1234567", public)

    def test_devnull_open_is_bound_to_preparation_device_identity_and_descriptor_closure(self):
        # Faithful Linux device metadata is explicitly modeled so this guard
        # fixture remains portable; no real device or descriptor is opened.
        device = types.SimpleNamespace(st_mode=stat.S_IFCHR | 0o666, st_rdev=259, st_dev=1, st_ino=5)
        for change in (None, "ancestor", "path", "mode", "flags", "repeat", "regular_file", "wrong_device", "symlink"):
            with self.subTest(change=change), self.fixture() as guard:
                guard._display_devnull_frame = guard._display_popen_frame = guard._display_ldconfig_frame = sys._getframe()
                observed = copy.copy(device); resolved = "/dev/null"
                args = ["/dev/null", None, os.O_RDWR | getattr(os, "O_CLOEXEC", 0)]
                if change == "ancestor": guard._display_devnull_frame = object()
                if change == "path": args[0] = "/dev/zero"
                if change == "mode": args[1] = "w"
                if change == "flags": args[2] |= os.O_CREAT
                if change == "repeat": guard._display_devnull_seen = True
                if change == "regular_file": observed.st_mode = stat.S_IFREG | 0o666
                if change == "wrong_device": observed.st_rdev = 261
                if change == "symlink": resolved = "/unreviewed/null"
                with mock.patch.object(self.probe.os, "lstat", return_value=observed), \
                     mock.patch.object(self.probe.os.path, "realpath", return_value=resolved), \
                     mock.patch.object(self.probe.os, "major", side_effect=lambda value: value >> 8, create=True), \
                     mock.patch.object(self.probe.os, "minor", side_effect=lambda value: value & 255, create=True):
                    if change is None:
                        guard.track_display_devnull_open(tuple(args))
                        self.assertEqual(guard._display["devnull_open_attempts"], 1)
                        self.assertFalse(guard._display["devnull_handles_closed"])
                    else:
                        with self.assertRaises(self.probe.base.GuardDenied): guard.track_display_devnull_open(tuple(args))
        class ModeledPipe(io.BufferedReader):
            def fileno(self): return 41
        for open_descriptor in (False, True):
            with self.subTest(open_descriptor=open_descriptor), self.fixture() as guard:
                with ModeledPipe(io.BytesIO(b"public fixture")) as stream:
                    instance = types.SimpleNamespace(stdout=stream, stdin=None, stderr=None, _child_created=True)
                    frame = modeled_frame("subprocess", "__init__", self.probe.SUBPROCESS_SOURCE, 817,
                                          local={"self": instance})
                    guard._display_popen_frame = frame; guard._display_process = instance
                    guard._display_spawn_seen = True; guard._display_devnull_fd = 37
                    def fd_metadata(descriptor):
                        if descriptor == 41: return types.SimpleNamespace(st_mode=stat.S_IFIFO | 0o600)
                        if descriptor != 37: raise AssertionError("unowned fixture descriptor")
                        if open_descriptor: return device
                        raise OSError(9, "fixture descriptor already closed")
                    with mock.patch.object(self.probe.os, "fstat", side_effect=fd_metadata):
                        if open_descriptor:
                            with self.assertRaises(self.probe.base.GuardDenied): guard.leave_display_popen(frame, None)
                            self.assertFalse(guard._display["completed"])
                        else:
                            guard.leave_display_popen(frame, None)
                            self.assertIsInstance(instance.stdout, self.probe._BoundedDisplayReader)
                            self.assertTrue(guard._display["devnull_handles_closed"])

    def test_pipe_reader_preserves_accepted_bytes_and_latches_overflow_reentry_and_wrong_caller(self):
        invoke = self.source_facade("ctypes.util", "_findSoname_ldconfig", self.probe.CTYPES_UTIL_SOURCE, 282,
                                    "reader", "    return reader.read()\n")
        class ObservedStream(io.BytesIO):
            def __init__(self, data): super().__init__(data); self.read_sizes = []
            def read(self, size=-1): self.read_sizes.append(size); return super().read(size)
        for amount in (0, 65536, 65537):
            with self.subTest(amount=amount), self.fixture() as guard:
                guard._display_frame = guard._display_ldconfig_frame = sys._getframe()
                stream = ObservedStream(b"a" * amount)
                instance = types.SimpleNamespace(stdout=None); guard._display_process = instance
                reader = self.probe._BoundedDisplayReader(guard, instance, stream); instance.stdout = reader
                try:
                    if amount <= 65536:
                        self.assertEqual(invoke(reader), b"a" * amount)
                        with self.assertRaises(self.probe.base.GuardDenied): invoke(reader)
                    else:
                        with self.assertRaises(self.probe.base.GuardDenied): invoke(reader)
                    self.assertEqual(stream.read_sizes, [65537])
                    self.assertEqual(guard._display["stdout_bytes_observed"], amount)
                    self.assertGreater(sum(guard.counts.values()), 0)
                    self.assertFalse(guard._display["completed"])
                finally:
                    reader.close()
                self.assertTrue(stream.closed)
        for change in ("outsider", "stage", "ancestor", "substituted_stream"):
            with self.subTest(change=change), self.fixture() as guard:
                guard._display_frame = guard._display_ldconfig_frame = sys._getframe()
                stream = ObservedStream(PRIVATE_BODY.encode()); instance = types.SimpleNamespace(stdout=None)
                guard._display_process = instance
                reader = self.probe._BoundedDisplayReader(guard, instance, stream); instance.stdout = reader
                if change == "stage": guard.stage = "auth_and_no_message_requests"
                if change == "ancestor": guard._display_ldconfig_frame = object()
                if change == "substituted_stream": instance.stdout = object()
                try:
                    with self.assertRaises(self.probe.base.GuardDenied):
                        reader.read() if change == "outsider" else invoke(reader)
                    self.assertEqual(stream.read_sizes, [])
                    self.assertNotIn(PRIVATE_BODY, json.dumps(guard.application_result()))
                finally:
                    reader.close()

    def test_drm_absence_queries_are_ordered_readonly_and_source_bound(self):
        invoke = self.source_facade("screeninfo.enumerators.drm", "enumerate_monitors",
                                    self.probe.SCREENINFO_ROOT + "enumerators/drm.py", 7, "guard, index, path, flags",
                                    "    card_no = index\n    card_path = path\n"
                                    "    guard.track_display_drm_open((path, None, flags))\n")
        with self.fixture() as guard:
            guard._display_frame = sys._getframe(); guard._display_last_lookup = 4
            for index in range(16):
                invoke(guard, index, str(self.probe.DISPLAY_DEVICE_ROOT / ("card" + str(index))), os.O_RDONLY)
            self.assertEqual(guard._display["drm_absent_open_attempts"], 16)
            with self.assertRaises(self.probe.base.GuardDenied):
                invoke(guard, 16, str(self.probe.DISPLAY_DEVICE_ROOT / "card16"), os.O_RDONLY)
        for change in ("outsider", "path", "write", "ancestor", "device_present", "before_library"):
            with self.subTest(change=change), self.fixture() as guard:
                guard._display_frame = sys._getframe(); guard._display_last_lookup = 4
                path = str(self.probe.DISPLAY_DEVICE_ROOT / ("card1" if change == "path" else "card0"))
                flags = os.O_WRONLY if change == "write" else os.O_RDONLY
                if change == "ancestor": guard._display_frame = object()
                if change == "device_present": self.probe.DISPLAY_DEVICE_ROOT.mkdir()
                if change == "before_library": guard._display_last_lookup = 3
                with self.assertRaises(self.probe.base.GuardDenied):
                    if change == "outsider": guard.track_display_drm_open((path, None, flags))
                    else: invoke(guard, 0, path, flags)
                self.assertEqual(guard._display["drm_absent_open_attempts"], 0)

    def test_monitor_presence_incomplete_results_and_swallowed_refusal_never_complete(self):
        for result in (False, {}, [], types.SimpleNamespace(width=800, height=600)):
            with self.subTest(result_type=type(result).__name__), self.fixture() as guard:
                frame = object(); guard._display_frame = frame
                with self.assertRaises(self.probe.base.GuardDenied): guard.leave_display_probe(frame, result)
                self.assertFalse(guard._display["no_monitor_result_observed"])
        for change in (None, "cache_misses", "cache_size", "monitor", "missing_result", "missing_card",
                       "missing_close", "oversized_output", "prior_refusal"):
            with self.subTest(change=change), self.fixture() as guard:
                guard._display.update(display_probe_calls=1, library_lookup_calls=5, ldconfig_queries=5,
                                      ldconfig_results_observed=5, posix_spawn_attempts=5,
                                      posix_spawn_children_observed=5, devnull_open_attempts=5,
                                      stdout_read_attempts=5, stdout_bytes_observed=1000,
                                      drm_absent_open_attempts=16, no_monitor_result_observed=True,
                                      devnull_handles_closed=True, window_closed=True)
                guard._display_devnull_closed = [True] * 5
                cache = types.SimpleNamespace(misses=1, currsize=1)
                if change == "cache_misses": cache.misses = 2
                if change == "cache_size": cache.currsize = 0
                if change == "monitor": guard._display["no_monitor_result_observed"] = False
                if change == "missing_result": guard._display["ldconfig_results_observed"] = 4
                if change == "missing_card": guard._display["drm_absent_open_attempts"] = 15
                if change == "missing_close": guard._display_devnull_closed.pop()
                if change == "oversized_output": guard._display["stdout_bytes_observed"] = 327681
                if change == "prior_refusal": guard.counts["FIXTURE_DENIAL"] = 1
                module = types.SimpleNamespace(get_display_size=types.SimpleNamespace(cache_info=lambda: cache))
                with mock.patch.dict(sys.modules, {"browser_use.browser.profile": module}):
                    if change is None:
                        guard.finish_display_discovery(); self.assertTrue(guard._display["completed"])
                    else:
                        with self.assertRaises(self.probe.base.GuardDenied): guard.finish_display_discovery()
                        self.assertFalse(guard._display["completed"])
                        guard.close_display_window()
                        self.assertFalse(guard._display["no_monitor_result_observed"])
                for canary in (FIXTURE_KEY, WRONG_KEY, PRIVATE_BODY):
                    self.assertNotIn(canary, json.dumps(guard.application_result()))


class BrowserLoggingEnvironmentGuardTests(unittest.TestCase):
    """Explicit source-frame models for four nonsecret import-time writes."""

    @classmethod
    def setUpClass(cls):
        import application_session_probe
        cls.probe = application_session_probe

    @contextmanager
    def fixture(self):
        with DisplayDiscoveryGuardTests.fixture(self) as guard:
            guard._initial_environment = dict(self.probe.base.ENVIRONMENT)
            guard._browser_logging["source_verified"] = True
            guard._display.update(no_monitor_result_observed=True, window_closed=True)
            yield guard

    def execute_modeled_import(self, guard, *, fault=None):
        # This is fixture code with modeled exact file/line/frame identities,
        # never an import or copied body of browser_use or installed SDK code.
        lines = [""] * 91
        lines[0] = "guard.enter_browser_logging_import(sys._getframe())"
        def write(name, value, *, assign=True):
            observed = f"guard.audit('os.putenv', ({name!r}.encode(), {value!r}.encode()))"
            return observed + (f"; os.environ[{name!r}] = {value!r}" if assign else "")
        lines[29] = write("BROWSER_USE_LOGGING_LEVEL", PRIVATE_BODY if fault == "value" else "critical",
                          assign=fault != "unperformed")
        lines[30] = write("BROWSER_USE_SETUP_LOGGING", "false")
        if fault == "order": lines[29], lines[30] = lines[30], lines[29]
        if fault == "repeat": lines[30] = write("BROWSER_USE_LOGGING_LEVEL", "critical")
        if fault == "partial": lines[30] = "raise FixtureInterrupted()"
        if fault == "extra_environment": lines[31] = f"os.environ['LD_PRELOAD'] = {PRIVATE_BODY!r}"
        lines[60] = "def _configure_mcp_server_logging():"
        lines[61] = "    guard.enter_browser_logging_configure(sys._getframe())"
        lines[63] = "    " + write("BROWSER_USE_LOGGING_LEVEL", "warning")
        lines[64] = "    " + write("BROWSER_USE_SETUP_LOGGING", "false")
        lines[65] = "    guard.leave_browser_logging_configure(sys._getframe(), None)"
        lines[86] = "_configure_mcp_server_logging()"
        lines[89] = "guard.leave_browser_logging_import(sys._getframe(), None)"
        namespace = {"__name__": "browser_use.mcp.server", "guard": guard, "sys": sys, "os": os,
                     "FixtureInterrupted": RuntimeError}
        module_code = compile("\n".join(lines), self.probe.BROWSER_MCP_SOURCE, "exec")
        caller = {"__name__": "openhands.tools.browser_use.logging_fix",
                  "module_code": module_code, "namespace": namespace}
        exec(compile("exec(module_code, namespace)", self.probe.BROWSER_LOGGING_FIX_SOURCE, "exec"), caller)

    def test_import_requires_exact_source_ancestry_stage_and_initial_absence(self):
        for change in (None, "source", "parent", "stage", "source_unverified", "display_unobserved",
                       "repeat", "initial_key", "current_key"):
            with self.subTest(change=change), self.fixture() as guard:
                parent = modeled_frame("openhands.tools.browser_use.logging_fix", "<module>",
                                       self.probe.BROWSER_LOGGING_FIX_SOURCE, 1)
                frame = modeled_frame("browser_use.mcp.server", "<module>", self.probe.BROWSER_MCP_SOURCE, 1,
                                      parent=parent)
                if change == "source": frame.f_code.co_filename = "/unreviewed/server.py"
                if change == "parent": parent.f_globals["__name__"] = "unreviewed"
                if change == "stage": guard.stage = "auth_and_no_message_requests"
                if change == "source_unverified": guard._browser_logging["source_verified"] = False
                if change == "display_unobserved": guard._display["no_monitor_result_observed"] = False
                if change == "repeat": guard._browser_logging["module_import_calls"] = 1
                if change == "initial_key": guard._initial_environment["BROWSER_USE_LOGGING_LEVEL"] = PRIVATE_BODY
                if change == "current_key": os.environ["BROWSER_USE_SETUP_LOGGING"] = "false"
                if change is None:
                    guard.enter_browser_logging_import(frame)
                    self.assertEqual(guard._browser_logging["module_import_calls"], 1)
                    self.assertFalse(guard._browser_logging["completed"])
                else:
                    with self.assertRaises(self.probe.base.GuardDenied): guard.enter_browser_logging_import(frame)
                    self.assertGreater(sum(guard.counts.values()), 0)
                self.assertNotIn(PRIVATE_BODY, json.dumps(guard.application_result()))

    def test_exact_four_writes_require_actual_values_and_owned_only_cleanup(self):
        with self.fixture() as guard:
            original = dict(os.environ)
            self.execute_modeled_import(guard)
            self.assertEqual(guard._browser_logging["expected_writes_observed"], 4)
            self.assertEqual(guard._browser_logging["module_import_calls"], 1)
            self.assertEqual(guard._browser_logging["configure_calls"], 1)
            self.assertTrue(guard._browser_logging["final_values_verified"])
            self.assertFalse(guard._browser_logging["completed"])
            self.assertFalse(guard._browser_logging["owned_values_removed"])
            self.assertEqual(os.environ["BROWSER_USE_LOGGING_LEVEL"], "warning")
            self.assertEqual(os.environ["BROWSER_USE_SETUP_LOGGING"], "false")
            os.environ["UNRELATED_FIXTURE_VALUE"] = PRIVATE_BODY
            guard.restore_browser_logging_environment()
            self.assertEqual(dict(os.environ), {**original, "UNRELATED_FIXTURE_VALUE": PRIVATE_BODY})
            self.assertTrue(guard._browser_logging["completed"])
            self.assertTrue(guard._browser_logging["owned_values_removed"])
            # The narrow group proves only its own cleanup. The enclosing
            # full-environment boundary still rejects unrelated drift.
            os.environ.pop("TMUX_TMPDIR")
            with self.assertRaises(self.probe.base.ProbeError): guard.restore_environment()
            self.assertEqual(os.environ["UNRELATED_FIXTURE_VALUE"], PRIVATE_BODY)
            self.assertNotIn(PRIVATE_BODY, json.dumps(guard.application_result()))
        with self.fixture() as guard:
            original = dict(os.environ)
            with self.assertRaises(RuntimeError): self.execute_modeled_import(guard, fault="partial")
            self.assertEqual(guard._browser_logging["expected_writes_observed"], 1)
            guard.restore_browser_logging_environment()
            self.assertEqual(dict(os.environ), original)
            self.assertTrue(guard._browser_logging["owned_values_removed"])
            self.assertFalse(guard._browser_logging["completed"])
        for change in ("changed_value", "missing_value", "originally_present"):
            with self.subTest(cleanup_change=change), self.fixture() as guard:
                self.execute_modeled_import(guard)
                if change == "changed_value": os.environ["BROWSER_USE_LOGGING_LEVEL"] = PRIVATE_BODY
                if change == "missing_value": del os.environ["BROWSER_USE_SETUP_LOGGING"]
                if change == "originally_present": guard._initial_environment["BROWSER_USE_LOGGING_LEVEL"] = "warning"
                before = dict(os.environ)
                with self.assertRaises(self.probe.base.GuardDenied): guard.restore_browser_logging_environment()
                self.assertEqual(dict(os.environ), before)
                self.assertFalse(guard._browser_logging["completed"])

    def test_wrong_order_value_repeated_foreign_or_unperformed_writes_refuse_and_latch(self):
        for fault in ("order", "value", "repeat", "unperformed", "extra_environment"):
            with self.subTest(fault=fault), self.fixture() as guard:
                with self.assertRaises(self.probe.base.GuardDenied): self.execute_modeled_import(guard, fault=fault)
                self.assertGreater(sum(guard.counts.values()), 0)
                report = guard.application_result()
                self.assertFalse(report["browser_logging_environment"]["completed"])
                self.assertNotIn(PRIVATE_BODY, json.dumps(report))
        for event, args in (("os.putenv", (b"BROWSER_USE_LOGGING_LEVEL", b"critical")),
                            ("os.unsetenv", (b"BROWSER_USE_LOGGING_LEVEL",))):
            with self.subTest(foreign_event=event), self.fixture() as guard:
                guard._browser_logging_module_frame = sys._getframe()
                guard._browser_logging["window_closed"] = False
                with self.assertRaises(self.probe.base.GuardDenied): guard.audit(event, args)
                self.assertEqual(guard._browser_logging["expected_writes_observed"], 0)
                self.assertGreater(sum(guard.counts.values()), 0)


class CookieAndProjectionTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        import application_session_probe
        cls.probe = application_session_probe

    def cookie(self, *, deletion=False):
        value = b'""' if deletion else FIXTURE_KEY.encode()
        age = b"0" if deletion else b"315360000"
        return (b"oh_workspace_session_key=" + value + b"; HttpOnly; Max-Age=" + age
                + b"; Path=/api/conversations; SameSite=none; Secure; Partitioned")

    async def test_cookie_projection_preserves_attributes_without_secret_or_secret_hash(self):
        for deletion in (False, True):
            with self.subTest(deletion=deletion):
                response = {"status": 204, "headers": [(b"set-cookie", self.cookie(deletion=deletion))], "body": b""}
                result = self.probe._cookie_projection(response, FIXTURE_KEY, deletion=deletion)
                self.assertEqual(result["max_age_seconds"], 0 if deletion else 315360000)
                self.assertIs(result["value_empty"], deletion)
                self.assertIs(result["value_matches_fresh_key"], not deletion)
                self.assertTrue(all(result[key] for key in ("path_matches_expected", "secure", "httponly", "samesite_none", "partitioned")))
                public = json.dumps(result)
                self.assertNotIn(FIXTURE_KEY, public)
                self.assertNotIn(hashlib.sha256(FIXTURE_KEY.encode()).hexdigest(), public)

    async def test_malformed_or_mismatched_cookie_is_never_projected_as_valid(self):
        for headers in ([], [(b"set-cookie", self.cookie()), (b"set-cookie", self.cookie())],
                        [(b"set-cookie", self.cookie().replace(b"315360000", b"3600"))],
                        [(b"set-cookie", self.cookie().replace(b"; Secure", b"; HttpOnly"))],
                        [(b"set-cookie", self.cookie().replace(FIXTURE_KEY.encode(), WRONG_KEY.encode()))],
                        [(b"set-cookie", self.cookie() + b"; Domain=" + PRIVATE_BODY.encode())]):
            with self.subTest(header_count=len(headers)):
                with self.assertRaises(self.probe.base.ProbeError) as caught:
                    self.probe._cookie_projection({"status": 204, "headers": headers, "body": b""}, FIXTURE_KEY)
                for canary in (FIXTURE_KEY, WRONG_KEY, PRIVATE_BODY):
                    self.assertNotIn(canary, str(caught.exception))

    async def test_case_projection_requires_dependency_observation_and_redacts_raw_failure(self):
        for mode in ("success", "no_dependency", "wrong_status", "latched"):
            with self.subTest(mode=mode):
                guard = types.SimpleNamespace(dependency_calls={"session": 0, "workspace": 0, "mint": 0, "delete": 0},
                                               active_case=None, request_count=0, counts={})
                synthetic = SyntheticASGI([
                    {"type": "http.response.start", "status": 500 if mode == "wrong_status" else 200,
                     "headers": [(b"set-cookie", FIXTURE_KEY.encode())]},
                    {"type": "http.response.body", "body": PRIVATE_BODY.encode(), "more_body": False},
                ])
                async def app(scope, receive, send):
                    if mode != "no_dependency": guard.dependency_calls["session"] += 1
                    if mode == "latched": guard.counts["FIXTURE_REFUSAL"] = 1
                    await synthetic(scope, receive, send)
                results = []
                if mode == "success":
                    response = await self.probe._case(app, guard, results, "count_valid_header", "GET", "/api/conversations/count")
                    self.assertEqual(response["body"], PRIVATE_BODY.encode())  # Internal only.
                    self.assertTrue(results[0]["passed"])
                else:
                    with self.assertRaises(self.probe.base.ProbeError) as caught:
                        await self.probe._case(app, guard, results, "count_valid_header", "GET", "/api/conversations/count")
                    self.assertFalse(results[0]["passed"])
                    self.assertNotIn(PRIVATE_BODY, str(caught.exception))
                self.assertIsNone(guard.active_case)
                self.assertEqual(guard.request_count, 1)
                public = json.dumps(results)
                self.assertNotIn(FIXTURE_KEY, public); self.assertNotIn(PRIVATE_BODY, public)

    async def test_probe_cli_fatal_is_safe_and_accepted_only_as_negative_evidence(self):
        import application_session as host
        class PrivateException(RuntimeError):
            code = PRIVATE_BODY
        with mock.patch.object(self.probe, "run_application_probe", side_effect=PrivateException(FIXTURE_KEY)), \
             mock.patch("sys.stdout", new_callable=io.StringIO) as output:
            result = self.probe.main(["--json"])
        self.assertEqual(result, 3)
        report = json.loads(output.getvalue())
        self.assertEqual(report["error_code"], "APPLICATION_PROBE_FATAL")
        self.assertFalse(report["completed"])
        self.assertFalse(report["activation_released"])
        self.assertEqual(report["admission"], "BLOCKED")
        host.validate_probe_report(report, [])
        self.assertFalse(host.probe_succeeded(report))
        self.assertNotIn(FIXTURE_KEY, output.getvalue()); self.assertNotIn(PRIVATE_BODY, output.getvalue())


class ApplicationReadbackRegressions(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        import application_session_probe
        cls.probe = application_session_probe

    async def test_module_owned_agent_server_app_is_the_expected_concrete_type(self):
        # Exact pinned api.py constructs its own AgentServerApp, a FastAPI
        # subclass. This object models only the identity/readback surface;
        # it does not run an application factory or replace native evidence.
        app_type = type("AgentServerApp", (), {"__module__": "openhands.agent_server.api"})
        app = app_type(); app.dependency_overrides = {}
        config = types.SimpleNamespace(conversations_path=self.probe.CONVERSATIONS)
        service = type("ConversationService", (), {})()
        service.conversations_dir = config.conversations_path
        service.session_api_key = FIXTURE_KEY; service.cipher = None
        app.state = types.SimpleNamespace(config=config, conversation_service=service,
                                           conversation_registry=type("LocalConversationRegistry", (), {})())
        module = types.SimpleNamespace(api=app, AgentServerApp=app_type,
                                        get_vscode_service=lambda: None,
                                        get_tool_preload_service=lambda: None)
        guard = types.SimpleNamespace(_key=FIXTURE_KEY, api_lifespan_observed=True)
        lifespan = types.SimpleNamespace(startup_complete=True, shutdown_complete=True)
        controls = self.probe._lifecycle_controls(module, guard, lifespan)
        self.assertTrue(controls["actual_module_app"])
        self.assertNotIn(FIXTURE_KEY, json.dumps(controls))
        module.AgentServerApp = type("DifferentApp", (), {})
        self.assertFalse(self.probe._lifecycle_controls(module, guard, lifespan)["actual_module_app"])

    async def test_prestartup_ready_payload_reaches_lifespan_start(self):
        # Exact source's 503 payload includes a fixed message. Stop at the
        # startup boundary: no application, SDK, or factory gets invoked.
        class ReachedStartup(Exception):
            pass
        driver = types.SimpleNamespace(
            startup_complete=False, shutdown_complete=False,
            start=mock.AsyncMock(side_effect=ReachedStartup()), shutdown=mock.AsyncMock())
        response = {"status": 503, "headers": [],
                    "body": b'{"status":"initializing","message":"Server is still initializing"}'}
        stages = {name: {"name": name, "status": "NOT_RUN", "code": "PREVIOUS_STAGE_REQUIRED"}
                  for name in APPLICATION_STAGES}
        guard = types.SimpleNamespace(stage=None, restore_environment=mock.Mock(return_value=True))
        with mock.patch.object(self.probe, "_ASGILifespan", return_value=driver), \
             mock.patch.object(self.probe, "_case", new=mock.AsyncMock(return_value=response)):
            try:
                await self.probe._exercise_application(types.SimpleNamespace(api=object()), {}, None, {},
                                                       guard, stages, {}, time.monotonic())
            except ReachedStartup:
                pass
            except self.probe.base.ProbeError as exc:
                self.fail("Reference readiness response refused before startup: " + exc.code)
            else:
                self.fail("Synthetic startup boundary was not reached")
        driver.start.assert_awaited_once()
        driver.shutdown.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
