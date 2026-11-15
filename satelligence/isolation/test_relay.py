#!/usr/bin/env python3
"""Real local HTTP integration tests; no model, Docker, or network service needed."""
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest

from relay import Budget, Gateway, MAX_BODY


class FakeUpstream(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *_): pass
    def do_GET(self): self.do_POST()
    def do_POST(self):
        data = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self.server.seen.append({"path":self.path, "body":data, "headers":dict(self.headers)})
        self.server.entered.set()
        self.server.release.wait(3)
        body = json.dumps({"choices":[{"message":{"role":"assistant","content":"OK"},"finish_reason":"stop"}]}).encode()
        self.send_response(self.server.response_status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        if self.server.connection_close:
            self.send_header("Connection", "close")
        if self.server.response_status == 302:
            self.send_header("Location", "http://127.0.0.1:9/forbidden")
        self.end_headers()
        self.wfile.write(body)


class RelayTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.upstream = ThreadingHTTPServer(("127.0.0.1",0), FakeUpstream)
        self.upstream.seen = []
        self.upstream.entered = threading.Event()
        self.upstream.release = threading.Event()
        self.upstream.release.set()
        self.upstream.response_status = 200
        self.upstream.connection_close = False
        self.upstream_thread = threading.Thread(target=self.upstream.serve_forever, daemon=True)
        self.upstream_thread.start()
        self.cfg = {"mode":"inference","upstream_host":"127.0.0.1","upstream_port":self.upstream.server_port,
                    "model":"mtech-local","run_id":"test-run","state_dir":self.temp.name,
                    "max_requests":16,"max_seconds":900,"max_output_tokens":4096,"request_timeout_seconds":2}
        self.start_gateway()

    def start_gateway(self):
        self.gateway = Gateway(("127.0.0.1",0), self.cfg)
        self.thread = threading.Thread(target=self.gateway.serve_forever, daemon=True)
        self.thread.start()

    def stop_gateway(self):
        self.gateway.shutdown()
        self.gateway.server_close()
        self.thread.join(2)

    def tearDown(self):
        self.upstream.release.set()
        self.stop_gateway()
        self.upstream.shutdown()
        self.upstream.server_close()
        self.upstream_thread.join(2)
        self.temp.cleanup()

    @staticmethod
    def valid():
        return {"model":"mtech-local","messages":[{"role":"user","content":"Say OK"}],"max_tokens":64}

    def request(self, path="/v1/chat/completions", body=None, method="POST", headers=None, raw=None):
        if raw is None:
            raw = json.dumps(self.valid() if body is None else body).encode() if method in {"POST","PATCH"} else None
        h = {"Content-Type":"application/json", **(headers or {})}
        connection = http.client.HTTPConnection("127.0.0.1",self.gateway.server_port,timeout=5)
        try:
            connection.request(method,path,body=raw,headers=h)
            response = connection.getresponse()
            return response.status,json.loads(response.read())
        finally:
            connection.close()

    def test_real_forwarding_and_credentials_stripped(self):
        status, data = self.request(headers={"Authorization":"Bearer never-forward", "X-Session-API-Key":"never-forward", "Host":"evil.invalid"})
        self.assertEqual(status,200)
        self.assertEqual(data["choices"][0]["message"]["content"],"OK")
        forwarded = self.upstream.seen[0]
        self.assertEqual(forwarded["path"],"/v1/chat/completions")
        self.assertNotIn("Authorization",forwarded["headers"])
        self.assertNotIn("X-Session-API-Key",forwarded["headers"])
        self.assertNotEqual(forwarded["headers"]["Host"],"evil.invalid")
        body=json.loads(forwarded["body"])
        self.assertEqual(body["model"],"mtech-local")
        self.assertFalse(body["stream"])

    def test_native_function_call_payload(self):
        body=self.valid()
        body["tools"]=[{"type":"function","function":{"name":"status","parameters":{"type":"object","properties":{}}}}]
        body["messages"] += [{"role":"assistant","content":None,"tool_calls":[{"id":"a","type":"function","function":{"name":"status","arguments":"{}"}}]},
                             {"role":"tool","tool_call_id":"a","content":"ready"}]
        self.assertEqual(self.request(body=body)[0],200)

    def test_sdk_conversation_cache_uuid_is_validated_and_stripped(self):
        body={**self.valid(),"prompt_cache_key":"61743ab9-1234-4567-89ab-0123456789ab"}
        self.assertEqual(self.request(body=body)[0],200)
        self.assertNotIn("prompt_cache_key",json.loads(self.upstream.seen[-1]["body"]))
        before=len(self.upstream.seen)
        for invalid in [{}, "http://host.docker.internal/", "x"*200, "", "not-a-uuid"]:
            self.assertEqual(self.request(body={**self.valid(),"prompt_cache_key":invalid})[0],400)
        self.assertEqual(len(self.upstream.seen),before)

    def test_known_length_connection_close_completes_normally(self):
        self.upstream.connection_close=True
        status,data=self.request()
        self.assertEqual(status,200)
        self.assertEqual(data["choices"][0]["message"]["content"],"OK")

    def test_models_is_static_and_filtered(self):
        status, data=self.request("/v1/models",method="GET")
        self.assertEqual(status,200)
        self.assertEqual([x["id"] for x in data["data"]],["mtech-local"])
        self.assertEqual(self.upstream.seen,[])

    def test_paths_queries_proxy_and_methods_blocked(self):
        for path in ["http://127.0.0.1:9/x","//evil.invalid/x","/v1/chat/completions?url=http://evil.invalid","/api/v1/chat","/v1/%63hat/completions","/v1/../chat/completions"]:
            with self.subTest(path=path):
                self.assertIn(self.request(path)[0],{400,404})
        self.assertEqual(self.request("evil.invalid:443",method="CONNECT")[0],405)
        self.assertEqual(self.upstream.seen,[])

    def test_model_stream_and_unknown_fields_blocked(self):
        for patch in [{"model":"cloud-other"},{"stream":True},{"base_url":"http://evil.invalid"},{"plugins":[{"id":"web"}]}]:
            with self.subTest(patch=patch):
                self.assertEqual(self.request(body={**self.valid(),**patch})[0],400)
        self.assertEqual(self.upstream.seen,[])

    def test_multimodal_url_and_builtin_tool_blocked(self):
        body=self.valid()
        body["messages"]=[{"role":"user","content":[{"type":"image_url","image_url":{"url":"http://host.docker.internal/secret"}}]}]
        self.assertEqual(self.request(body=body)[0],400)
        body=self.valid();body["tools"]=[{"type":"web_search"}]
        self.assertEqual(self.request(body=body)[0],400)
        self.assertEqual(self.upstream.seen,[])

    def test_malformed_duplicate_and_nonfinite_json(self):
        for raw in [b"{broken",b'{"model":"a","model":"mtech-local"}',b'{"temperature":NaN}',b'{"temperature":1e999}']:
            with self.subTest(raw=raw): self.assertEqual(self.request(raw=raw)[0],400)
        self.assertEqual(self.upstream.seen,[])

    def test_null_tool_calls_is_client_error(self):
        body=self.valid()
        body["messages"][0]["tool_calls"]=None
        self.assertEqual(self.request(body=body)[0],400)
        self.assertEqual(self.upstream.seen,[])

    def test_output_cap_and_conversion(self):
        for value in [4097,0,-1,True,1.5]:
            self.assertEqual(self.request(body={**self.valid(),"max_tokens":value})[0],400)
        body=self.valid();body.pop("max_tokens");body["max_completion_tokens"]=123
        self.assertEqual(self.request(body=body)[0],200)
        sent=json.loads(self.upstream.seen[-1]["body"])
        self.assertEqual(sent["max_tokens"],123)
        self.assertNotIn("max_completion_tokens",sent)

    def test_oversized_request_and_transfer_encoding(self):
        self.assertEqual(self.request(raw=b"",headers={"Content-Length":str(MAX_BODY+1)})[0],413)
        self.assertEqual(self.request(headers={"Transfer-Encoding":"chunked"})[0],400)
        self.assertEqual(self.upstream.seen,[])

    def test_budget_survives_restart_and_failed_upstream_counts(self):
        self.stop_gateway()
        self.cfg.update(run_id="single-request", max_requests=1)
        self.start_gateway()
        self.upstream.response_status=503
        self.assertEqual(self.request()[0],503)
        self.assertEqual(self.request()[0],429)
        self.stop_gateway()
        self.start_gateway()
        self.assertEqual(self.gateway.budget.state["reserved"],1)
        self.assertEqual(self.request()[0],429)

    def test_budget_config_drift_fails_closed(self):
        self.stop_gateway()
        changed={**self.cfg,"max_requests":17}
        with self.assertRaises(ValueError): Budget(changed)
        self.start_gateway()

    def test_budget_excludes_a_second_process(self):
        with self.assertRaises(OSError): Budget(self.cfg)

    def test_external_schema_reference_and_nonfunction_choice(self):
        body=self.valid();body["tool_choice"]={"type":"web_search"}
        self.assertEqual(self.request(body=body)[0],400)
        body=self.valid();body["response_format"]={"type":"json_schema","json_schema":{"schema":{"$ref":"http://host.docker.internal/secret"}}}
        self.assertEqual(self.request(body=body)[0],400)
        self.assertEqual(self.upstream.seen,[])

    def test_expired_budget_refuses_upstream(self):
        budget=self.gateway.budget
        budget.state["started_at"]=time.time()-1000
        budget._save()
        self.assertEqual(self.request()[0],429)
        self.assertEqual(self.upstream.seen,[])

    def test_backward_clock_refuses_upstream(self):
        self.gateway.budget.state["last_seen"]=time.time()+60
        self.assertEqual(self.request()[0],503)
        self.assertEqual(self.upstream.seen,[])

    def test_concurrent_inference_is_rejected(self):
        self.upstream.release.clear()
        results=[]
        worker=threading.Thread(target=lambda:results.append(self.request()))
        worker.start()
        self.assertTrue(self.upstream.entered.wait(1))
        self.assertEqual(self.request()[0],429)
        self.assertEqual(self.gateway.budget.state["reserved"],1)
        self.upstream.release.set()
        worker.join(4)
        self.assertEqual(results[0][0],200)

    def test_redirect_is_not_followed(self):
        self.upstream.response_status=302
        status,data=self.request()
        self.assertEqual(status,502)
        self.assertEqual(data["error"]["code"],"upstream_redirect_refused")

    def test_ingress_explicit_routes_and_session_header(self):
        self.stop_gateway()
        self.cfg={"mode":"ingress","upstream_host":"127.0.0.1","upstream_port":self.upstream.server_port,"request_timeout_seconds":2}
        self.start_gateway()
        self.assertEqual(self.request("/api/settings",method="GET",headers={"X-Session-API-Key":"local-session"})[0],200)
        self.assertEqual(self.upstream.seen[-1]["headers"]["X-Session-API-Key"],"local-session")
        for path in ["/api/bash/execute_bash_command","/api/settings/secrets","/canvas","/sockets/session/x","/v1/chat/completions"]:
            self.assertEqual(self.request(path,method="GET")[0],404)

    def test_ingress_denies_worker_subnet(self):
        self.stop_gateway()
        self.cfg={"mode":"ingress","upstream_host":"127.0.0.1","upstream_port":self.upstream.server_port,"deny_client_subnets":["127.0.0.0/8"]}
        self.start_gateway()
        self.assertEqual(self.request("/health",method="GET")[0],403)


if __name__ == "__main__":
    unittest.main(verbosity=2)
