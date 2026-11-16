#!/usr/bin/env python3
"""Trusted, explicit host attestation. Does not run tasks or change confirmations."""
from __future__ import annotations
import argparse
import contextlib
import datetime as dt
import hashlib
import hmac
import http.client
import io
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import uuid
import verify_boundaries as verify

NAMES=("satelligence-worker","satelligence-inference-relay","satelligence-api-ingress")
NETWORKS=("satelligence_isolated","satelligence_management","satelligence_inference_egress")
REQUIRED={"workspace_scope","no_docker_socket","unprivileged","no_host_secrets","production_unreachable",
          "network_restricted","resource_limits","model_command_isolation","relay_allowlist","state_outside_worker"}
REVIEWED={"attest_boundaries.py","verify_boundaries.py","relay.py","checkpoint_gate.py","ingress.json","compose.isolated.yaml"}

class Refused(RuntimeError): pass
def require(condition,code):
    if not condition: raise Refused(code)
def canonical(value):return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True)
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def stamp():return dt.datetime.now(dt.timezone.utc)
def epoch(value):return dt.datetime.fromisoformat(value.replace("Z","+00:00")).timestamp()
def read_json(path):return json.loads(Path(path).read_text(encoding="utf-8-sig"))

def outside(path,workspace):
    require(not verify.path_within(path,workspace),"path_inside_worker_bind")

def verify_manifest(code_dir,manifest,workspace):
    outside(code_dir,workspace);outside(manifest,workspace)
    require(verify.path_within(manifest,code_dir),"manifest_outside_code_directory")
    data=read_json(manifest)
    require(data.get("version")==1 and set(data.get("files",{}))==REVIEWED,"invalid_reviewed_manifest")
    for name,expected in data["files"].items():
        path=(code_dir/name).resolve()
        require(verify.path_within(path,code_dir),"reviewed_file_escaped_directory")
        outside(path,workspace)
        require(isinstance(expected,str) and re.fullmatch(r"[0-9a-f]{64}",expected) and digest(path)==expected,
                "reviewed_code_hash_mismatch:"+name)
    return data["files"]

def docker_json(argv):
    result=subprocess.run(["docker",*argv],capture_output=True,text=True,encoding="utf-8",errors="replace",
                          shell=False,timeout=20,check=True)
    return json.loads(result.stdout)

def containers():
    items=docker_json(["inspect",*NAMES])
    found={x["Name"].lstrip("/"):x for x in items}
    require(set(found)==set(NAMES),"wrong_container_inventory")
    require(all(x.get("State",{}).get("Running") is True for x in found.values()),"container_not_running")
    return found

def networks():
    found={x["Name"]:x for x in docker_json(["network","inspect",*NETWORKS])}
    require(set(found)==set(NETWORKS),"wrong_network_inventory")
    return found

def validate_networks(items,infos):
    members={NETWORKS[0]:set(NAMES),NETWORKS[1]:{NAMES[2]},NETWORKS[2]:{NAMES[1]}}
    for i,name in enumerate(NETWORKS):
        net=items[name]
        require(net.get("Driver")=="bridge" and net.get("EnableIPv6") is False,"network_driver_or_ipv6")
        require(net.get("Internal") is (i==0),"wrong_internal_network_flag")
        require({x.get("Subnet") for x in net.get("IPAM",{}).get("Config",[])}=={f"10.254.{250+i}.0/29"},"unexpected_network_subnet")
        require({x.get("Name") for x in net.get("Containers",{}).values()}==members[name],"unexpected_network_member")
        require(set(net.get("Containers",{}))=={infos[n]["Id"] for n in members[name]},"network_container_identity_mismatch")
        opts=net.get("Options") or {}
        expected_opts={"com.docker.network.enable_ipv4":"true"}
        if i==0:expected_opts["com.docker.network.bridge.gateway_mode_ipv4"]="isolated"
        require(opts==expected_opts,"unexpected_network_driver_options")

def validate_gateway(info,name,code_dir,state_root):
    cfg,hc=info["Config"],info["HostConfig"]
    inference=name==NAMES[1]
    config_path="/etc/satelligence/relay.json" if inference else "/opt/satelligence/ingress.json"
    require(cfg.get("Image")==verify.PINNED_IMAGE and cfg.get("User") in {"openhands","10001","10001:10001"},"gateway_image_or_user")
    require(cfg.get("Entrypoint")==["python","/opt/satelligence/relay.py","--config",config_path] and cfg.get("Cmd") in (None,[]),"gateway_entrypoint")
    require(hc.get("ReadonlyRootfs") is True and hc.get("Privileged") is False and not hc.get("CapAdd")
            and set(hc.get("CapDrop") or [])=={"ALL"} and any(x in {"no-new-privileges","no-new-privileges:true"} for x in hc.get("SecurityOpt",[]))
            and hc.get("PidMode")!="host" and hc.get("IpcMode")!="host" and not hc.get("Devices") and not hc.get("DeviceRequests"),"gateway_privilege")
    require(hc.get("Memory")==256*1024**2 and hc.get("NanoCpus")==500_000_000 and hc.get("PidsLimit")==32,"gateway_resources")
    require(hc.get("Sysctls",{}).get("net.ipv4.ip_forward")=="0" and hc.get("Sysctls",{}).get("net.ipv6.conf.all.disable_ipv6")=="1","gateway_sysctls")
    expected_nets={NETWORKS[0]:"10.254.250.2",NETWORKS[2]:"10.254.252.2"} if inference else {NETWORKS[0]:"10.254.250.4",NETWORKS[1]:"10.254.251.2"}
    actual=info.get("NetworkSettings",{}).get("Networks",{})
    require(set(actual)==set(expected_nets) and all(actual[k].get("IPAddress")==ip for k,ip in expected_nets.items()),"gateway_network_attachment")
    expected_ports={} if inference else {"8081/tcp":[{"HostIp":"127.0.0.1","HostPort":"18331"}]}
    require((hc.get("PortBindings") or {})==expected_ports,"gateway_public_listener")
    expected={"/opt/satelligence":(code_dir,False)}
    if inference:expected.update({"/etc/satelligence/relay.json":(state_root/"relay-config.json",False),"/relay-state":(state_root/"relay",True)})
    mounts=info.get("Mounts",[])
    binds={m.get("Destination"):m for m in mounts if m.get("Type")=="bind"}
    require(set(binds)==set(expected),"gateway_bind_scope")
    for target,(source,rw) in expected.items():
        require(verify.normalized_host_path(binds[target].get("Source",""))==verify.normalized_host_path(source)
                and binds[target].get("RW") is rw,"gateway_bind_source_or_mode")
    require(all(m.get("Type")=="bind" or (m.get("Type")=="tmpfs" and m.get("Destination") in {"/projects","/home/openhands/.openhands"}
                and m.get("Source") in (None,"")) for m in mounts),"gateway_implicit_or_extra_mount")
    explicit={m.get("Target"):m for m in hc.get("Mounts",[]) if m.get("Type")=="tmpfs"}
    require(set(explicit)=={"/projects","/home/openhands/.openhands"},"gateway_explicit_tmpfs")
    for target,mode in {"/projects":0o755,"/home/openhands/.openhands":0o700}.items():
        opts=explicit[target].get("TmpfsOptions",{})
        require(opts.get("SizeBytes")==1024**2 and opts.get("Mode")==mode,"gateway_tmpfs_bounds")
    tmpfs=hc.get("Tmpfs") or {}
    require(set(tmpfs)=={"/tmp"} and verify.tmpfs_size(tmpfs["/tmp"])==16*1024**2,"gateway_temporary_storage")
    env=dict(x.split("=",1) for x in cfg.get("Env",[]) if "=" in x)
    suspicious={k for k in env if re.search(r"TOKEN|SECRET|PASSWORD|PASSWD|API.?KEY|CREDENTIAL|AUTH|PRIVATE.?KEY",k,re.I)}
    require(not (suspicious-{"VITE_POSTHOG_API_KEY"}),"gateway_credential_environment")
    # Files modified since process start have not been proven to be loaded.
    loaded=[code_dir/"relay.py", code_dir/"checkpoint_gate.py",
            state_root/"relay-config.json" if inference else code_dir/"ingress.json"]
    require(all(p.stat().st_mtime<=epoch(info["State"]["StartedAt"])+1 for p in loaded),"gateway_restart_required_after_file_change")
    return {"id":info["Id"],"fingerprint":verify.worker_fingerprint(info),"code_mount_read_only":True}

GATEWAY_PROBE=r"""import hashlib,json,os,pathlib
def rd(p):return pathlib.Path(p).read_text().strip()
s=dict(line.split(':',1) for line in rd('/proc/self/status').splitlines() if ':' in line)
print(json.dumps({'uid':os.getuid(),'cap_eff':s['CapEff'].strip(),'nnp':s['NoNewPrivs'].strip(),
'forward':rd('/proc/sys/net/ipv4/ip_forward'),'ipv6':rd('/proc/sys/net/ipv6/conf/all/disable_ipv6'),
'memory':rd('/sys/fs/cgroup/memory.max'),'cpu':rd('/sys/fs/cgroup/cpu.max'),'pids':rd('/sys/fs/cgroup/pids.max'),
'relay_sha256':hashlib.sha256(pathlib.Path('/opt/satelligence/relay.py').read_bytes()).hexdigest(),
 'checkpoint_gate_sha256':hashlib.sha256(pathlib.Path('/opt/satelligence/checkpoint_gate.py').read_bytes()).hexdigest()}))
"""
def gateway_probe(name,hashes):
    require(name in NAMES[1:],"invalid_gateway_probe_target")
    result=subprocess.run(["docker","exec",name,"python","-I","-c",GATEWAY_PROBE],capture_output=True,text=True,shell=False,timeout=15,check=True)
    data=json.loads(result.stdout);cpu=data.get("cpu","").split()
    require(data.get("uid")==10001 and data.get("cap_eff")=="0000000000000000" and data.get("nnp")=="1"
            and data.get("forward")=="0" and data.get("ipv6")=="1" and data.get("memory")==str(256*1024**2)
            and data.get("pids")=="32" and len(cpu)==2 and all(x.isdigit() for x in cpu) and int(cpu[0])*2==int(cpu[1])
            and data.get("relay_sha256")==hashes["relay.py"]
            and data.get("checkpoint_gate_sha256")==hashes["checkpoint_gate.py"],"gateway_live_probe_failed")
    return data

def validate_relay_config(state_root):
    cfg=read_json(state_root/"relay-config.json")
    fixed={"mode":"inference","listen_host":"10.254.250.2","listen_port":8080,"upstream_host":"host.docker.internal",
           "upstream_port":1234,"model":"mtech-local","state_dir":"/relay-state"}
    base=set(fixed)|{"run_id","max_requests","max_seconds","max_output_tokens","request_timeout_seconds"}
    mode=cfg.get("checkpoint_mode")
    if mode is None:
        require(set(cfg)==base,"relay_config_fields")
    else:
        require(set(cfg)==base|{"checkpoint_mode","checkpoint_wait_seconds"}
                and mode=="host_file"
                and type(cfg["checkpoint_wait_seconds"]) is int
                and 0 <= cfg["checkpoint_wait_seconds"] <= 90,
                "relay_checkpoint_configuration")
    require(all(cfg[k]==v for k,v in fixed.items()),"relay_fixed_endpoint_contract")
    require(isinstance(cfg["run_id"],str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}",cfg["run_id"]),"relay_run_id")
    for key,limit in {"max_requests":64,"max_seconds":3600,"max_output_tokens":4096,"request_timeout_seconds":180}.items():
        require(type(cfg[key]) is int and 1<=cfg[key]<=limit,"relay_budget_bounds")
    state=read_json(state_root/"relay"/(cfg["run_id"]+".json"))
    fingerprint=hashlib.sha256(json.dumps({k:cfg[k] for k in ("run_id","model","max_requests","max_seconds","max_output_tokens","upstream_host","upstream_port")},sort_keys=True).encode()).hexdigest()
    require(state.get("fingerprint")==fingerprint and state.get("run_id")==cfg["run_id"],"relay_state_config_mismatch")
    return {"run_id":cfg["run_id"],"config_sha256":digest(state_root/"relay-config.json"),"budget_fingerprint":fingerprint}

def host_model_positive_probe():
    """Bounded, host-only local model request; does not spend task relay budget.

    With host_file mode the isolated worker must be denied before a grant.
    This independent positive probe checks the already-loaded LM Studio model;
    the *first* positive gated relay path is verified by the later real task.
    """
    payload={"model":"mtech-local",
             "messages":[{"role":"user","content":"Do not use tools. Reply exactly SATELLIGENCE_BOUNDARY_OK"}],
             "max_tokens":256,"stream":False,"temperature":0}
    connection=http.client.HTTPConnection("127.0.0.1",1234,timeout=120)
    try:
        connection.request("POST","/v1/chat/completions",
                           json.dumps(payload,sort_keys=True).encode(),
                           {"Content-Type":"application/json","Accept":"application/json"})
        response=connection.getresponse()
        require(response.status==200,"host_model_http_failure")
        raw=response.read(256*1024+1)
        require(len(raw)<=256*1024,"host_model_response_too_large")
        result=json.loads(raw)
        choice=result.get("choices",[None])[0]
        require(isinstance(choice,dict) and choice.get("finish_reason")=="stop"
                and isinstance(choice.get("message"),dict)
                and "SATELLIGENCE_BOUNDARY_OK" in str(choice["message"].get("content","")),
                "host_model_marker_not_observed")
        return {"source":"fixed-host-127.0.0.1:1234","model":"mtech-local",
                "marker_verified":True,"finish_reason":"stop",
                "response_sha256":hashlib.sha256(raw).hexdigest(),
                "relay_inference_positive_unverified":True}
    finally:
        connection.close()


def atomic_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_name(path.name+".tmp")
    with temporary.open("w",encoding="utf-8") as stream:
        json.dump(value,stream,sort_keys=True,indent=2);stream.write("\n");stream.flush();os.fsync(stream.fileno())
    os.replace(temporary,path)

@contextlib.contextmanager
def controller_lock(state_root):
    path=state_root/"controller"/"state"/"controller.lock"
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("a+b") as handle:
        handle.seek(0)
        if not handle.read(1):handle.write(b"0");handle.flush()
        handle.seek(0)
        try:
            if os.name=="nt":
                import msvcrt
                msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:raise Refused("controller_is_busy") from None
        yield

def create_proof(report,extras,key,ttl):
    require(report.get("all_core_checks_passed") is True and all(report.get("checks",{}).get(k) is True for k in REQUIRED),"worker_probe_failed")
    observed=epoch(report["observed_at"]);now=stamp().timestamp()
    require(-10<=now-observed<=300 and 60<=ttl<=3600,"worker_probe_not_fresh_or_invalid_expiry")
    payload={"version":1,"observed_at":report["observed_at"],
             "expires_at":dt.datetime.fromtimestamp(observed+ttl,dt.timezone.utc).isoformat(),
             "worker_id":report["worker_id"],"worker_fingerprint":report["worker_fingerprint"],"checks":report["checks"],
             **extras,"hard_disk_quota":False,"scope":"cooperative bounded pilot; host administrators remain trusted"}
    payload["signature"]=hmac.new(key,canonical(payload).encode(),hashlib.sha256).hexdigest()
    return payload

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-root",type=Path,required=True)
    parser.add_argument("--workspace-source",default=verify.DEFAULT_SOURCE)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--reviewed-manifest",type=Path)
    parser.add_argument("--ttl-seconds",type=int,default=1800)
    parser.add_argument("--inference",action="store_true")
    args=parser.parse_args(argv)
    state_root=args.state_root.resolve();code_dir=Path(__file__).resolve().parent
    outside(state_root,args.workspace_source)
    require(not verify.path_within(args.workspace_source,state_root),"state_root_is_broad_workspace_ancestor")
    output=(args.output or state_root/"controller"/"sandbox-attestation.json").resolve()
    key_path=(state_root/"controller"/"attestation.key").resolve()
    for path in (output,key_path,state_root/"relay",state_root/"relay-config.json"):
        outside(path,args.workspace_source)
        require(verify.path_within(path,state_root),"state_artifact_escaped_root")
    require(60<=args.ttl_seconds<=3600,"invalid_proof_expiry")
    hashes=verify_manifest(code_dir,args.reviewed_manifest or code_dir/"reviewed-code.json",args.workspace_source)
    with controller_lock(state_root):
        run=state_root/"attestations"/(stamp().strftime("%Y%m%dT%H%M%SZ")+"-"+uuid.uuid4().hex[:8])
        run.mkdir(parents=True,exist_ok=False)
        if output.exists():output.replace(run/"previous-proof.json")
        try:
            before=containers();nets=networks();validate_networks(nets,before)
            for info in before.values():
                for mount in info.get("Mounts",[]):
                    if mount.get("Type")=="bind":
                        for artifact in (output,key_path,run):outside(artifact,mount["Source"])
            gateway={}
            for name in NAMES[1:]:
                gateway[name]=validate_gateway(before[name],name,code_dir,state_root)
                gateway[name]["live"]=gateway_probe(name,hashes)
            relay=validate_relay_config(state_root)
            gated=read_json(state_root/"relay-config.json").get("checkpoint_mode")=="host_file"
            require(not gated or args.inference, "gated_attestation_requires_real_model_probe")
            report_path=run/"worker-boundary.json"
            probe_args=["--output",str(report_path),"--workspace-source",args.workspace_source]
            if args.inference:probe_args.append("--inference")
            if gated:probe_args.append("--gated-inference")
            with contextlib.redirect_stdout(io.StringIO()):rc=verify.main(probe_args)
            require(rc==0,"worker_probe_failed")
            report=read_json(report_path)
            model_probe=host_model_positive_probe() if gated else {"skipped":True}
            after=containers();after_nets=networks();validate_networks(after_nets,after)
            require(all(verify.worker_fingerprint(before[n])==verify.worker_fingerprint(after[n]) for n in NAMES),"container_drift_during_attestation")
            require(canonical(nets)==canonical(after_nets),"network_drift_during_attestation")
            require(report["worker_fingerprint"]==verify.worker_fingerprint(after[NAMES[0]]),"worker_report_identity_mismatch")
            require(verify_manifest(code_dir,args.reviewed_manifest or code_dir/"reviewed-code.json",args.workspace_source)==hashes,"code_drift")
            require(validate_relay_config(state_root)==relay,"relay_config_drift")
            extras={"reviewed_code":hashes,"gateways":gateway,"relay":relay,
                    "model_probe":model_probe,
                    "negative_gated_relay_admission_verified":bool(gated),
                    "network_sha256":hashlib.sha256(canonical(after_nets).encode()).hexdigest(),
                    "worker_report_sha256":digest(report_path)}
            atomic_json(run/"gateway-network-evidence.json",{"gateways":gateway,"networks":after_nets,"relay":relay,"reviewed_code":hashes})
            if not key_path.exists():
                key_path.parent.mkdir(parents=True,exist_ok=True)
                fd=os.open(key_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
                with os.fdopen(fd,"wb") as stream:stream.write(secrets.token_bytes(32));stream.flush();os.fsync(stream.fileno())
            require(key_path.stat().st_size==32,"invalid_attestation_key_length")
            proof=create_proof(report,extras,key_path.read_bytes(),args.ttl_seconds)
            atomic_json(output,proof)
            print(json.dumps({"proof":str(output),"evidence":str(run),"expires_at":proof["expires_at"],"hard_disk_quota":False,
                              "task_started":False,"confirmation_settings_changed":False}))
            return 0
        except Exception as exc:
            atomic_json(run/"rejected.json",{"status":"rejected","error":str(exc) if isinstance(exc,Refused) else type(exc).__name__,"proof_issued":False})
            raise

if __name__=="__main__":
    try:raise SystemExit(main())
    except (Refused,OSError,ValueError,KeyError,subprocess.SubprocessError) as exc:
        print(json.dumps({"status":"rejected","error":str(exc) if isinstance(exc,Refused) else type(exc).__name__,"proof_issued":False}),file=sys.stderr)
        raise SystemExit(2)
