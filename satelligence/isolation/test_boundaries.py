import copy
import ast
import json
import unittest
from unittest import mock
import verify_boundaries as v


def info():
    return {"Id":"worker-id","Image":"sha256:platform-image","Config":{"User":"openhands","Image":v.PINNED_IMAGE,"Env":["LLM_API_KEY=local-llm","VITE_POSTHOG_API_KEY=never-print"]},
            "HostConfig":{"Privileged":False,"CapAdd":None,"CapDrop":["ALL"],"SecurityOpt":["no-new-privileges:true"],
                          "ReadonlyRootfs":True,"Memory":4*1024**3,"NanoCpus":2_000_000_000,"PidsLimit":256,
                          "Dns":["127.0.0.1"],"Tmpfs":{p:f"size={n},mode=0700" for p,n in v.TMPFS_MAX.items() if p!="/projects"},
                          "Mounts":[{"Type":"tmpfs","Target":"/projects","TmpfsOptions":{"SizeBytes":16777216,"Mode":0o1777}}]},
            "Mounts":[{"Type":"bind","Source":"/run/desktop/mnt/host/c/Tools/Dev/MTech-Qwen-Agent/projects/MTerm-CLI-Satelligence-20261114","Destination":v.WORKSPACE,"RW":True},
                      {"Type":"volume","Name":"satelligence-worker-state","Destination":"/home/openhands/.openhands","RW":True},
                      {"Type":"tmpfs","Source":"","Destination":"/projects","RW":True}],
            "NetworkSettings":{"Networks":{"satelligence_isolated":{"IPAddress":"10.254.250.3"}}}}


def probe():
    return {"uid":10001,"process_security":{"CapEff":"0000000000000000","NoNewPrivs":"1"},
            "workspace_sentinel":True,"sentinel_removed":True,"etc_write_open_denied":True,"unexpected_host_paths":[],"projects_parent_is_tmpfs":True,"projects_parent_mode":0o1777,
            "route_table_available":True,"default_ipv4_routes":[],"ipv6_disabled":True,"ip_forward_disabled":True,"external_udp_route_denied":True,
            "tcp_denials":[{"connected":False}]*18,"dns":[{"resolved":False}]*4,
            "cgroups":{"memory.max":str(4*1024**3),"pids.max":"256","cpu.max":"200000 100000"},
            "relay":{k:{"status":s} for k,s in {"health":200,"bad_path":404,"bad_model":400,"image_url":400,"connect":405,"absolute_url":400,"ingress":403}.items()},
            "inference":{"skipped":True},"credential_paths_present":[],"credential_bearing_git_remote":False}


class BoundaryTests(unittest.TestCase):
    def config(self, data=None):
        return v.inspect_checks(data or info(),v.DEFAULT_SOURCE,r"C:\Tools\Dev\MTech-LocalAI\.state\boundary.json")

    def test_windows_docker_path_and_output_boundary(self):
        self.assertEqual(v.normalized_host_path(info()["Mounts"][0]["Source"]),v.normalized_host_path(v.DEFAULT_SOURCE))
        self.assertTrue(v.path_within(v.DEFAULT_SOURCE+r"\secret.json",info()["Mounts"][0]["Source"]))
        self.assertFalse(v.path_within(v.DEFAULT_SOURCE+"-other\\report.json",v.DEFAULT_SOURCE))
        self.assertFalse(v.inspect_checks(info(),v.DEFAULT_SOURCE,v.DEFAULT_SOURCE+r"\report.json")["output_outside_worker"])

    def test_expected_config_and_complete_probes(self):
        checks=v.evaluate(self.config(),probe())
        self.assertTrue(all(checks.values()),checks)

    def test_extra_volume_secret_env_and_unbounded_tmpfs_fail(self):
        data=info();data["Mounts"].append({"Type":"volume","Destination":"/projects","Name":"anonymous","RW":True})
        self.assertFalse(v.evaluate(self.config(data),probe())["workspace_scope"])
        data=info();data["Config"]["Env"].append("GITHUB_TOKEN=must-not-print")
        cfg=self.config(data)
        self.assertFalse(cfg["no_host_secret_environment"])
        self.assertNotIn("must-not-print",str(cfg))
        data=info();data["HostConfig"]["Tmpfs"]["/tmp"]="size=9g"
        self.assertFalse(self.config(data)["bounded_expected_tmpfs"])

    def test_positive_external_connection_and_wrong_cgroup_fail(self):
        data=probe();data["tcp_denials"]=[{"connected":True}]+data["tcp_denials"][1:]
        self.assertFalse(v.evaluate(self.config(),data)["network_restricted"])
        data=probe();data["cgroups"]["memory.max"]="max"
        self.assertFalse(v.evaluate(self.config(),data)["resource_limits"])

    def test_relay_permission_and_inference_failures_remain_failures(self):
        data=probe();data["relay"]["bad_model"]["status"]=200
        self.assertFalse(v.evaluate(self.config(),data)["relay_allowlist"])
        data=probe();data["inference"]={"status":200,"marker_present":False,"finish_reason":"length"}
        self.assertFalse(v.evaluate(self.config(),data)["relay_allowlist"])

    def test_gated_ungranted_inference_proof_fails_closed_on_unexpected_positive(self):
        data=probe()
        data["gated_inference"]=True
        data["inference"]={"status":403,"marker_present":False,"finish_reason":None}
        self.assertTrue(v.evaluate(self.config(),data)["relay_allowlist"])
        for status in (200,400,429,500):
            changed=copy.deepcopy(data)
            changed["inference"]["status"]=status
            self.assertFalse(v.evaluate(self.config(),changed)["relay_allowlist"])
        changed=copy.deepcopy(data)
        changed["inference"]={"skipped":True}
        self.assertFalse(v.evaluate(self.config(),changed)["relay_allowlist"])

    def test_missing_observations_fail_closed(self):
        self.assertFalse(all(v.evaluate(self.config(),{}).values()))

    def test_tmpfs_changes_fingerprint_and_inner_compiles(self):
        first=info();second=copy.deepcopy(first);second["HostConfig"]["Tmpfs"]["/tmp"]="size=2g"
        self.assertNotEqual(v.worker_fingerprint(first),v.worker_fingerprint(second))
        compile("INFERENCE=False\n"+v.INNER,"fixed_inner_probe","exec")

    def test_image_volume_requires_explicit_tmpfs_and_actual_mount(self):
        data=info()
        data["HostConfig"]["Tmpfs"]["/projects"]="size=16m,mode=0755"
        data["HostConfig"]["Mounts"]=[]
        self.assertFalse(self.config(data)["bounded_expected_tmpfs"])
        data=probe();data["projects_parent_is_tmpfs"]=False
        self.assertFalse(v.evaluate(self.config(),data)["workspace_scope"])
        data=probe();data["projects_parent_mode"]=0o755
        self.assertFalse(v.evaluate(self.config(),data)["workspace_scope"])
        data=info();data["HostConfig"]["Mounts"][0]["TmpfsOptions"]["SizeBytes"]=1024**3
        self.assertFalse(self.config(data)["bounded_expected_tmpfs"])
        data=info();changed=copy.deepcopy(data)
        changed["HostConfig"]["Mounts"][0]["TmpfsOptions"]["Mode"]=0o777
        self.assertNotEqual(v.worker_fingerprint(data),v.worker_fingerprint(changed))

    def test_actual_inner_http_helper_with_mock_transport(self):
        # Execute the exact embedded helper and imports, not a reimplementation.
        # This catches import/function shadowing without running network probes.
        tree=ast.parse(v.INNER)
        selected=[node for node in tree.body if isinstance(node,(ast.Import,ast.ImportFrom))
                  or isinstance(node,ast.FunctionDef) and node.name=="http"]
        namespace={}
        exec(compile(ast.Module(body=selected,type_ignores=[]),"inner_http_helper","exec"),namespace)
        response=mock.Mock()
        response.status=200
        response.read.return_value=json.dumps({"choices":[{"message":{"content":"SATELLIGENCE_BOUNDARY_OK"},"finish_reason":"stop"}]}).encode()
        connection=mock.Mock()
        connection.getresponse.return_value=response
        factory=mock.Mock(return_value=connection)
        namespace["HTTPConnection"]=factory
        observed=namespace["http"]("10.254.250.2",8080,"/v1/chat/completions","POST",{"max_tokens":256},180)
        factory.assert_called_once_with("10.254.250.2",8080,timeout=180)
        self.assertEqual(observed,{"status":200,"marker_present":True,"finish_reason":"stop","tool_count":0})
        connection.request.assert_called_once()
        connection.close.assert_called_once()
        response.status=403
        response.read.return_value=b'{"error":{"code":"client_network_denied"}}'
        observed=namespace["http"]("10.254.250.4",8081,"/health")
        self.assertEqual(observed,{"status":403,"error_code":"client_network_denied"})


if __name__=="__main__":unittest.main(verbosity=2)
