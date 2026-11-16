import copy
import datetime as dt
import hashlib
import hmac
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import attest_boundaries as a
from test_boundaries import info as worker_info


def good_report():
    return {"all_core_checks_passed":True,"checks":dict.fromkeys(a.REQUIRED,True),
            "observed_at":a.stamp().isoformat(),"worker_id":"worker-id",
            "worker_fingerprint":a.verify.worker_fingerprint(worker_info())}


def gateway(name,code,state):
    inference=name==a.NAMES[1]
    mounts=[{"Type":"bind","Source":str(code),"Destination":"/opt/satelligence","RW":False}]
    if inference:
        mounts += [{"Type":"bind","Source":str(state/"relay-config.json"),"Destination":"/etc/satelligence/relay.json","RW":False},
                   {"Type":"bind","Source":str(state/"relay"),"Destination":"/relay-state","RW":True}]
    mounts += [{"Type":"tmpfs","Source":"","Destination":p} for p in ("/projects","/home/openhands/.openhands")]
    nets={a.NETWORKS[0]:"10.254.250.2",a.NETWORKS[2]:"10.254.252.2"} if inference else {a.NETWORKS[0]:"10.254.250.4",a.NETWORKS[1]:"10.254.251.2"}
    return {"Id":name+"-id","Name":"/"+name,"Image":"sha256:image","State":{"Running":True,"StartedAt":(a.stamp()+dt.timedelta(seconds=1)).isoformat()},
            "Config":{"Image":a.verify.PINNED_IMAGE,"User":"openhands","Env":["VITE_POSTHOG_API_KEY=do-not-print"],"Cmd":[],
                      "Entrypoint":["python","/opt/satelligence/relay.py","--config","/etc/satelligence/relay.json" if inference else "/opt/satelligence/ingress.json"]},
            "HostConfig":{"ReadonlyRootfs":True,"Privileged":False,"CapDrop":["ALL"],"SecurityOpt":["no-new-privileges:true"],
                          "Memory":256*1024**2,"NanoCpus":500000000,"PidsLimit":32,
                          "Sysctls":{"net.ipv4.ip_forward":"0","net.ipv6.conf.all.disable_ipv6":"1"},
                          "PortBindings":{} if inference else {"8081/tcp":[{"HostIp":"127.0.0.1","HostPort":"18331"}]},
                          "Tmpfs":{"/tmp":"size=16m,mode=1777"},
                          "Mounts":[{"Type":"tmpfs","Target":p,"TmpfsOptions":{"SizeBytes":1024**2,"Mode":mode}}
                                    for p,mode in (("/projects",0o755),("/home/openhands/.openhands",0o700))]},
            "Mounts":mounts,"NetworkSettings":{"Networks":{n:{"IPAddress":ip} for n,ip in nets.items()}}}


class AttestationTests(unittest.TestCase):
    def test_gated_positive_host_model_marker_requires_actual_local_response(self):
        raw=json.dumps({"choices":[{"finish_reason":"stop","message":{"content":"SATELLIGENCE_BOUNDARY_OK"}}]}).encode()
        class Response:
            status=200
            def read(self,n):
                return raw
        class Conn:
            def __init__(self):self.calls=[];self.closed=False
            def request(self,*args):self.calls.append(args)
            def getresponse(self):return Response()
            def close(self):self.closed=True
        client=Conn()
        with mock.patch.object(a.http.client,"HTTPConnection",return_value=client) as factory:
            result=a.host_model_positive_probe()
        factory.assert_called_once_with("127.0.0.1",1234,timeout=120)
        self.assertEqual(len(client.calls),1)
        self.assertEqual(client.calls[0][0:2],("POST","/v1/chat/completions"))
        self.assertTrue(result["marker_verified"])
        self.assertTrue(result["relay_inference_positive_unverified"])
        self.assertTrue(client.closed)
        class WrongResponse:
            status=200
            def read(self,n):
                return b'{"choices":[{"finish_reason":"stop","message":{"content":"NO"}}]}'
        class WrongConn(Conn):
            def getresponse(self):return WrongResponse()
        with mock.patch.object(a.http.client,"HTTPConnection",return_value=WrongConn()):
            with self.assertRaisesRegex(a.Refused,"host_model_marker_not_observed"):
                a.host_model_positive_probe()

    def test_success_signature_matches_controller_contract(self):
        report=good_report();key=bytes(range(32))
        proof=a.create_proof(report,{"reviewed_code":{"relay.py":"abc"}},key,1800)
        signature=proof.pop("signature")
        self.assertEqual(signature,hmac.new(key,a.canonical(proof).encode(),hashlib.sha256).hexdigest())
        self.assertFalse(proof["hard_disk_quota"])
        self.assertEqual(a.epoch(proof["expires_at"])-a.epoch(proof["observed_at"]),1800)

    def test_failed_missing_and_stale_probe_cannot_sign(self):
        for mode in ("failed","missing","old"):
            report=good_report()
            if mode=="failed":report["checks"]["network_restricted"]=False
            if mode=="missing":report["checks"].pop("workspace_scope")
            if mode=="old":report["observed_at"]=(a.stamp()-dt.timedelta(seconds=301)).isoformat()
            with self.subTest(mode=mode),self.assertRaises(a.Refused):a.create_proof(report,{},b"k"*32,1800)

    def test_output_inside_workspace_rejected_before_probes(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);workspace=root/"task";state=root/"state"
            with mock.patch.object(a,"containers") as inspect,self.assertRaisesRegex(a.Refused,"path_inside_worker_bind"):
                a.main(["--state-root",str(state),"--workspace-source",str(workspace),"--output",str(workspace/"proof.json")])
            inspect.assert_not_called()

    def test_gateway_controls_and_secret_values_not_exposed(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);code=root/"code";state=root/"state";code.mkdir();state.mkdir()
            (code/"relay.py").write_text("# reviewed");(code/"checkpoint_gate.py").write_text("# reviewed")
            (code/"ingress.json").write_text("{}");(state/"relay-config.json").write_text("{}")
            for name in a.NAMES[1:]:
                original=gateway(name,code,state)
                self.assertEqual(a.validate_gateway(original,name,code,state)["id"],name+"-id")
                for mutation in ("privilege","volume","port","secret"):
                    bad=copy.deepcopy(original)
                    if mutation=="privilege":bad["HostConfig"]["Privileged"]=True
                    if mutation=="volume":bad["Mounts"].append({"Type":"volume","Destination":"/projects","Source":"anonymous"})
                    if mutation=="port":bad["HostConfig"]["PortBindings"]={"8081/tcp":[{"HostIp":"0.0.0.0","HostPort":"18331"}]}
                    if mutation=="secret":bad["Config"]["Env"].append("GITHUB_TOKEN=never-log-this")
                    with self.subTest(name=name,mutation=mutation),self.assertRaises(a.Refused) as caught:a.validate_gateway(bad,name,code,state)
                    self.assertNotIn("never-log-this",str(caught.exception))

    def test_attestor_accepts_only_bounded_opt_in_checkpoint_fields(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/"relay").mkdir()
            cfg={"mode":"inference","listen_host":"10.254.250.2","listen_port":8080,
                 "upstream_host":"host.docker.internal","upstream_port":1234,
                 "model":"mtech-local","state_dir":"/relay-state",
                 "run_id":"satelligence-attestor-fixture","max_requests":16,
                 "max_seconds":900,"max_output_tokens":4096,"request_timeout_seconds":180,
                 "checkpoint_mode":"host_file","checkpoint_wait_seconds":60}
            def write_cfg(value):
                (root/"relay-config.json").write_text(json.dumps(value))
            write_cfg(cfg)
            fingerprint=hashlib.sha256(json.dumps({k:cfg[k] for k in
                 ("run_id","model","max_requests","max_seconds","max_output_tokens",
                  "upstream_host","upstream_port")},sort_keys=True).encode()).hexdigest()
            (root/"relay"/(cfg["run_id"]+".json")).write_text(json.dumps(
                 {"fingerprint":fingerprint,"run_id":cfg["run_id"]}))
            self.assertEqual(a.validate_relay_config(root)["run_id"],cfg["run_id"])
            for change in ({"checkpoint_wait_seconds":91},{"checkpoint_mode":"disabled"},
                           {"checkpoint_wait_seconds":-1}):
                bad=dict(cfg,**change)
                write_cfg(bad)
                with self.assertRaisesRegex(a.Refused,"relay_checkpoint_configuration"):
                    a.validate_relay_config(root)
            legacy={k:v for k,v in cfg.items() if k not in {"checkpoint_mode","checkpoint_wait_seconds"}}
            write_cfg(legacy)
            self.assertEqual(a.validate_relay_config(root)["run_id"],cfg["run_id"])

    def test_reviewed_manifest_rejects_file_drift(self):
        with tempfile.TemporaryDirectory() as temp:
            code=Path(temp)
            for name in a.REVIEWED:(code/name).write_text("reviewed",encoding="utf-8")
            manifest=code/"reviewed-code.json"
            manifest.write_text(json.dumps({"version":1,"files":{n:a.digest(code/n) for n in a.REVIEWED}}))
            a.verify_manifest(code,manifest,code/"task")
            (code/"relay.py").write_text("changed")
            with self.assertRaisesRegex(a.Refused,"reviewed_code_hash_mismatch"):a.verify_manifest(code,manifest,code/"task")

    def test_network_membership_and_gateway_mode_fail_closed(self):
        infos={n:{"Id":n+"-id"} for n in a.NAMES}
        memberships=(a.NAMES,(a.NAMES[2],),(a.NAMES[1],))
        networks={name:{"Driver":"bridge","EnableIPv6":False,"Internal":i==0,
                       "IPAM":{"Config":[{"Subnet":f"10.254.{250+i}.0/29"}]},
                       "Containers":{infos[n]["Id"]:{"Name":n} for n in memberships[i]},
                       "Options":({"com.docker.network.enable_ipv4":"true","com.docker.network.bridge.gateway_mode_ipv4":"isolated"}
                                  if i==0 else {"com.docker.network.enable_ipv4":"true"})}
                  for i,name in enumerate(a.NETWORKS)}
        a.validate_networks(networks,infos)
        extra=copy.deepcopy(networks)
        extra[a.NETWORKS[0]]["Containers"]["untrusted-id"]={"Name":"untrusted"}
        with self.assertRaisesRegex(a.Refused,"unexpected_network_member"):a.validate_networks(extra,infos)
        wrong=copy.deepcopy(networks);wrong[a.NETWORKS[0]]["Options"]={}
        with self.assertRaisesRegex(a.Refused,"unexpected_network_driver_options"):a.validate_networks(wrong,infos)

    def test_failed_real_probe_return_creates_no_key_or_proof(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);state=root/"state";workspace=root/"task"
            state.mkdir()
            (state/"relay-config.json").write_text('{"mode":"inference"}')
            snapshots={n:{"Mounts":[]} for n in a.NAMES}
            with mock.patch.object(a,"verify_manifest",return_value={}),mock.patch.object(a,"containers",return_value=snapshots),\
                 mock.patch.object(a,"networks",return_value={}),mock.patch.object(a,"validate_networks"),\
                 mock.patch.object(a,"validate_gateway",return_value={}),mock.patch.object(a,"gateway_probe",return_value={}),\
                 mock.patch.object(a,"validate_relay_config",return_value={}),mock.patch.object(a.verify,"main",return_value=1) as probe:
                with self.assertRaisesRegex(a.Refused,"worker_probe_failed"):
                    a.main(["--state-root",str(state),"--workspace-source",str(workspace)])
                probe.assert_called_once()
            self.assertFalse((state/"controller"/"attestation.key").exists())
            self.assertFalse((state/"controller"/"sandbox-attestation.json").exists())
            self.assertEqual(len(list((state/"attestations").glob("*/rejected.json"))),1)


if __name__=="__main__":unittest.main(verbosity=2)
