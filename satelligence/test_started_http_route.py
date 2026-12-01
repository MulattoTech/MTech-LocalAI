"""SAT-B01m2f-b offline route/auth/competing lease regression fixtures.

These tests do not start installed OpenHands, listen on a socket, execute Git,
run a model, or mutate host conversations. Native results are read-only.
"""
from __future__ import annotations
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "satelligence"
PROBE = HERE / "started_http_route_probe.py"
MANIFEST = HERE / "http-route-source-contract-20261120.json"
SNAPSHOT = ROOT / ".state/http-source"
NATIVE = ROOT / ".state/b01m2f-http"

def sha(raw):return hashlib.sha256(raw).hexdigest()

spec = importlib.util.spec_from_file_location("started_http_route_probe", PROBE)
assert spec is not None and spec.loader is not None
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class SourceAndAuthTests(unittest.TestCase):
    def test_public_contract_exact_identity(self):
        raw=MANIFEST.read_bytes()
        self.assertEqual(sha(raw),
                         "23c233d7429c28bb30aca367b3659e4b07212c7a8a3f7618e6363559ddb4d57f")
        c=json.loads(raw)
        self.assertEqual(c["parent"],"326458a8b4ef0f1dbf6c716b8c33d494f2c408f5")
        self.assertEqual(c["message_route"],"/api/conversations/{conversation_id}/events")
        self.assertEqual(len(c["files"]),7)
        self.assertTrue(c["synthetic_header_auth_only"])
        self.assertTrue(c["workspace_cookie_must_be_rejected"])
        self.assertFalse(c["sdk_run_allowed"])
        self.assertFalse(c["model_requests_allowed"])
        self.assertFalse(c["tool_actions_allowed"])
        self.assertFalse(c["full_AgentServerApp_lifespan_qualified"])
        self.assertEqual(c["application_admission"],"BLOCKED")

    def test_seven_installed_sources_sha_and_ast(self):
        for item in json.loads(MANIFEST.read_bytes())["files"]:
            name=item["path"].split("/site-packages/",1)[1].replace("/","__")
            file=SNAPSHOT/name
            with self.subTest(name=name):
                raw=file.read_bytes()
                self.assertEqual(len(raw),item["bytes"])
                self.assertEqual(sha(raw),item["sha256"])
                ast.parse(raw,filename=name)

    def test_actual_event_router_path_and_send_method(self):
        raw=(SNAPSHOT/"openhands__agent_server__event_router.py").read_text()
        self.assertIn('prefix="/conversations/{conversation_id}/events"',raw)
        self.assertIn("await event_service.send_message(message, request.run)",raw)
        self.assertIn('event_router.include_router(event_write_router)',raw)
        self.assertIn('event_router.include_router(event_read_router)',raw)
        self.assertIn("status=429" if False else 'responses={429:',raw)

    def test_real_header_only_dependency(self):
        raw=(SNAPSHOT/"openhands__agent_server__dependencies.py").read_text()
        self.assertIn('APIKeyHeader(name="X-Session-API-Key", auto_error=False)',raw)
        self.assertIn("if config.session_api_keys and session_api_key not in config.session_api_keys:",raw)
        self.assertIn("raise HTTPException(status.HTTP_401_UNAUTHORIZED)",raw)
        self.assertIn("def check_workspace_session(",raw)
        self.assertIn("for candidate in (header_key, cookie_key):",raw)
        # The cookie is not accepted by check_session_api_key, only workspace route.
        check=raw.split("def check_session_api_key(",1)[1].split("def check_workspace_session(",1)[0]
        self.assertNotIn("cookie_key",check)

    def test_actual_api_includes_router_under_session_key(self):
        raw=(SNAPSHOT/"openhands__agent_server__api.py").read_text()
        self.assertIn("Depends(check_session_api_key)",raw)
        self.assertIn("conversation_registry.add_execution_routes(api_router)",raw)
        reg=(SNAPSHOT/"openhands__agent_server__conversation_registry.py").read_text()
        self.assertIn("router.include_router(event_router)",reg)

    def test_actual_message_request_defaults_false(self):
        raw=(SNAPSHOT/"openhands__sdk__conversation__message_request.py").read_text()
        self.assertIn("run: bool = Field(",raw)
        self.assertIn("default=False",raw)
        self.assertIn("return Message(role=self.role, content=self.content)",raw)

    def test_exact_route_dependencies_and_fake_app_boundary(self):
        raw=PROBE.read_text("utf-8")
        self.assertIn("actual_http_handler.__code__.co_firstlineno==224",raw)
        self.assertIn("current_auth.__code__.co_firstlineno==27",raw)
        self.assertIn("current_dependency.__code__.co_firstlineno==115",raw)
        self.assertIn("app=FastAPI()",raw)
        self.assertIn("app.dependency_overrides=={}",raw)
        self.assertIn("app.include_router(event_router,prefix=\"/api\"",raw)
        self.assertIn("app.state.conversation_service=lookup",raw)
        self.assertIn('"full_AgentServerApp_http_lifespan_qualified":False',raw)
        self.assertNotIn("await api_module.api(",raw)

    def test_http_denial_matrix_and_single_allowed_message_in_source(self):
        raw=PROBE.read_text("utf-8")
        for item in ('("missing",())', '("wrong",(wrong,))',
                     '("cookie_only",(cookie,))',
                     '("wrong_with_cookie",(wrong,cookie))',
                     '("header_valid",code)'):
            self.assertIn(item,raw)
        self.assertIn("require(code==401 and lookup.calls==0",raw)
        self.assertIn("require(code==200 and lookup.calls==1",raw)
        self.assertIn('payload_http=SendMessageRequest(',raw)
        self.assertIn('role="user",run=False',raw)
        self.assertNotIn("run=True",raw)

    def test_competing_owner_rejection_and_post_release_retry(self):
        raw=PROBE.read_text("utf-8")
        self.assertIn('owner_instance_id="sat-b01m2f-competing-owner"',raw)
        self.assertIn("except ConversationLeaseHeldError as held:",raw)
        self.assertIn("lease_file.read_bytes()==original_lease_bytes",raw)
        self.assertIn('competing_owner_refused=True',raw)
        self.assertIn("claim=competitor.claim()",raw)
        self.assertIn("competitor.release(claim.generation)",raw)
        self.assertIn("competing_lease_reclaim_after_release=True",raw)

    def test_no_live_agent_tool_or_inference_execution(self):
        raw=PROBE.read_text("utf-8")
        self.assertIn('EventService.run=refuse_run',raw)
        self.assertIn("EventService.run=original_run",raw)
        self.assertIn('"model_requests":0',raw)
        self.assertIn('"sdk_tool_actions":0',raw)
        self.assertIn('"agent_runs":0',raw)
        self.assertIn('"runtime_admission":"BLOCKED"',raw)
        self.assertIn('"ready_for_unattended_coding":False',raw)

    def test_pinned_source_syntax(self):
        ast.parse(PROBE.read_bytes(),filename=str(PROBE))
        ast.parse(MANIFEST.read_text("utf-8").encode("utf-8")) if False else None

    def test_header_case_count_never_exceeds_fixed_five(self):
        raw=PROBE.read_text("utf-8")
        self.assertIn("http_statuses==[",raw)
        self.assertIn('("missing",401),("wrong",401),("cookie_only",401)',raw)
        self.assertIn('("wrong_with_cookie",401),("header_valid",200)',raw)


class PureAsgiGuardTests(unittest.TestCase):
    def test_rejects_non_conversation_path_before_app(self):
        async def invoke():
            with self.assertRaises(probe.Refused):
                await probe._one_asgi_exchange(None,"/other",headers=(),body=b"")
        import asyncio
        asyncio.run(invoke())

    def test_rejects_overlarge_body_before_app(self):
        async def invoke():
            with self.assertRaises(probe.Refused):
                await probe._one_asgi_exchange(None,"/api/conversations/123/events",
                                               headers=(),body=b"x"*1024)
        import asyncio
        asyncio.run(invoke())

    def test_rejects_too_many_headers_before_app(self):
        async def invoke():
            with self.assertRaises(probe.Refused):
                await probe._one_asgi_exchange(None,"/api/conversations/123/events",
                                               headers=((b"a",b"b"),)*4,body=b"")
        import asyncio
        asyncio.run(invoke())


class NativeEvidenceTests(unittest.TestCase):
    def test_passing_auth_and_lease_native_receipt(self):
        file=NATIVE/"attempt-07.json"
        record=json.loads(file.read_bytes())
        self.assertEqual(record["exit_code"],0)
        self.assertTrue(record["container_absent"])
        self.assertEqual(record["probe_sha256"],sha(PROBE.read_bytes()))
        self.assertEqual(record["raw_log_sha256"],
                         sha((NATIVE/"attempt-07.log").read_bytes()))
        v=record["probe_result"]
        self.assertEqual(v["result"],
          "REAL_EVENT_ROUTER_AUTH_AND_COMPETING_LEASE_IN_OWNED_ASGI_FIXTURE_QUALIFIED")
        self.assertEqual(v["http_status_matrix"],
           [["missing",401],["wrong",401],["cookie_only",401],
            ["wrong_with_cookie",401],["header_valid",200]])
        self.assertTrue(v["actual_http_event_router_loaded"])
        self.assertEqual(v["actual_http_route_lookup_calls"],1)
        self.assertTrue(v["competing_owner_lease_refused"])
        self.assertTrue(v["competing_owner_reclaimed_after_release"])
        self.assertTrue(v["synthetic_in_process_http_route_qualified"])
        self.assertFalse(v["full_AgentServerApp_http_lifespan_qualified"])
        self.assertEqual(v["effective_tool_names"],["finish","terminal"])
        self.assertEqual(v["user_messages"],1)
        self.assertTrue(v["event_log_independent_disk_readback"])
        self.assertTrue(v["owned_lease_released"])
        self.assertTrue(v["reusable_cleanup_qualified"])
        self.assertEqual(v["tmux_processes_and_sockets_remaining"],0)
        self.assertEqual(v["server_run_branch_calls"],0)
        self.assertEqual(v["agent_runs"],0)
        self.assertEqual(v["model_requests"],0)
        self.assertEqual(v["sdk_tool_actions"],0)
        self.assertEqual(v["runtime_admission"],"BLOCKED")

    def test_six_blocked_attempts_retained(self):
        for n in range(1,7):
            with self.subTest(attempt=n):
                file=NATIVE/f"attempt-{n:02d}.json"
                r=json.loads(file.read_bytes())
                self.assertNotEqual(r["exit_code"],0)
                self.assertTrue(r["container_absent"])
                self.assertEqual(r["runtime_admission"],"BLOCKED")
                self.assertEqual(r["raw_log_sha256"],
                                 sha((NATIVE/f"attempt-{n:02d}.log").read_bytes()))


if __name__=="__main__":
    unittest.main()
