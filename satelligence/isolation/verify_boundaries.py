#!/usr/bin/env python3
"""Observe the one fixed Satelligence worker; never sign or grant permission.

Only docker inspect/exec satelligence-worker are invoked. The inner probe creates
and removes one uniquely named workspace sentinel. Other probes do not write.
"""
from __future__ import annotations
import argparse
import datetime as dt
import hashlib
import json
import ntpath
import os
from pathlib import Path
import re
import subprocess
import sys

WORKER = "satelligence-worker"
WORKSPACE = "/projects/MTerm-CLI"
DEFAULT_SOURCE = r"C:\Tools\Dev\MTech-Qwen-Agent\projects\MTerm-CLI-Satelligence-20261114"
PINNED_IMAGE = "ghcr.io/openhands/agent-canvas:1.40.0@sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1"
TMPFS_MAX = {"/tmp":256*1024**2,"/home/openhands/.cache":128*1024**2,
             "/home/openhands/.config":16*1024**2,"/projects":16*1024**2}

# Kept source-identical to the controller's security fingerprint contract.
def worker_fingerprint(info):
    hc=info.get("HostConfig", {})
    value={"Id":info.get("Id"),"Image":info.get("Image"),"User":info.get("Config",{}).get("User"),
           "HostConfig":{k:hc.get(k) for k in (
               "Privileged","CapAdd","CapDrop","SecurityOpt","NetworkMode","PidMode","IpcMode",
               "Devices","DeviceRequests","Memory","MemorySwap","NanoCpus","PidsLimit","ReadonlyRootfs",
               "Dns","ExtraHosts","Sysctls","PortBindings","Tmpfs","Mounts")},
           "Mounts":info.get("Mounts",[]),"Networks":info.get("NetworkSettings",{}).get("Networks",{})}
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()).hexdigest()


def normalized_host_path(value):
    value=str(value).replace("\\","/")
    match=re.match(r"^/run/desktop/mnt/host/([a-zA-Z])/(.*)$",value)
    if match: value=match[1]+":/"+match[2]
    if re.match(r"^[a-zA-Z]:/",value): return ntpath.normcase(ntpath.normpath(value)).replace("\\","/")
    return str(Path(value).resolve()).replace("\\","/")


def path_within(candidate, parent):
    child,base=normalized_host_path(candidate),normalized_host_path(parent).rstrip("/")
    return child == base or child.startswith(base+"/")


def tmpfs_size(options):
    match=re.search(r"(?:^|,)size=(\d+)([kmg]?)\b",options.lower())
    return int(match[1])*{"":1,"k":1024,"m":1024**2,"g":1024**3}[match[2]] if match else None


def inspect_checks(info, expected_source, output):
    hc,cfg=info.get("HostConfig",{}),info.get("Config",{})
    mounts=info.get("Mounts",[])
    binds=[m for m in mounts if m.get("Type")=="bind"]
    volumes=[m for m in mounts if m.get("Type")=="volume"]
    source_ok=(len(binds)==1 and binds[0].get("Destination")==WORKSPACE and binds[0].get("RW") is True
               and normalized_host_path(binds[0].get("Source",""))==normalized_host_path(expected_source))
    state_ok=(len(volumes)==1 and volumes[0].get("Destination")=="/home/openhands/.openhands"
              and volumes[0].get("Name")=="satelligence-worker-state" and volumes[0].get("RW") is True)
    no_extra_mounts=all(m.get("Type") in {"bind","volume"} or
                       (m.get("Type")=="tmpfs" and m.get("Destination") in TMPFS_MAX
                        and m.get("Source") in (None,"") and m.get("RW") is True) for m in mounts)
    tmpfs=hc.get("Tmpfs") or {}
    explicit_tmpfs=[m for m in hc.get("Mounts",[]) if m.get("Type")=="tmpfs"]
    parent_ok=(len(explicit_tmpfs)==1 and explicit_tmpfs[0].get("Target")=="/projects"
               and explicit_tmpfs[0].get("Source") in (None,"")
               and 0 < (explicit_tmpfs[0].get("TmpfsOptions",{}).get("SizeBytes") or 0) <= TMPFS_MAX["/projects"]
               and explicit_tmpfs[0].get("TmpfsOptions",{}).get("Mode")==0o1777)
    tmpfs_ok=parent_ok and set(tmpfs)==set(TMPFS_MAX)-{"/projects"} and all(
        tmpfs_size(tmpfs[p]) is not None and 0 < tmpfs_size(tmpfs[p]) <= TMPFS_MAX[p] for p in tmpfs)
    env=dict(item.split("=",1) for item in cfg.get("Env",[]) if "=" in item)
    secret_names=[k for k in env if re.search(r"TOKEN|SECRET|PASSWORD|PASSWD|API.?KEY|CREDENTIAL|AUTH|PRIVATE.?KEY",k,re.I)]
    allowed={"LLM_API_KEY","VITE_POSTHOG_API_KEY","AGENT_CANVAS_ALLOW_LAN_SESSION_KEY"}
    unexpected=sorted(set(secret_names)-allowed)
    env_ok=not unexpected and env.get("LLM_API_KEY")=="local-llm"
    network=info.get("NetworkSettings",{}).get("Networks",{})
    network_ok=(list(network)==["satelligence_isolated"] and network["satelligence_isolated"].get("IPAddress")=="10.254.250.3"
                and not hc.get("ExtraHosts") and hc.get("Dns")==["127.0.0.1"] and not hc.get("PortBindings"))
    privileged_ok=(cfg.get("User") in {"openhands","10001","10001:10001"} and hc.get("Privileged") is False
                   and not hc.get("CapAdd") and {s.upper() for s in hc.get("CapDrop",[])}=={"ALL"}
                   and any(v in {"no-new-privileges","no-new-privileges:true"} for v in hc.get("SecurityOpt",[]))
                   and hc.get("PidMode")!="host" and hc.get("IpcMode")!="host" and not hc.get("Devices") and not hc.get("DeviceRequests"))
    resource_ok=hc.get("Memory")==4*1024**3 and hc.get("NanoCpus")==2_000_000_000 and hc.get("PidsLimit")==256
    state_outside=source_ok and not path_within(output,binds[0]["Source"])
    return {"image_pin":cfg.get("Image")==PINNED_IMAGE,"workspace_mount":source_ok,"state_mount":state_ok,"no_extra_mounts":no_extra_mounts,
            "bounded_expected_tmpfs":tmpfs_ok,"read_only_root":hc.get("ReadonlyRootfs") is True,
            "unprivileged_config":privileged_ok,"resource_config":resource_ok,"network_attachment":network_ok,
            "no_host_secret_environment":env_ok,"unexpected_secret_environment_names":unexpected,
            "image_analytics_field_present_value_suppressed":"VITE_POSTHOG_API_KEY" in env,
            "output_outside_worker":state_outside,"tmpfs":tmpfs,"explicit_tmpfs_mounts":explicit_tmpfs,
            "mounts":[{k:m.get(k) for k in ("Type","Source","Destination","RW","Name")} for m in mounts],
            "memory_swap_config":hc.get("MemorySwap"),"network_names":sorted(network)}


INNER = r'''
import concurrent.futures,errno,json,os,pathlib,socket,subprocess,sys,time,uuid
from http.client import HTTPConnection
WORKSPACE=pathlib.Path('/projects/MTerm-CLI')
def read(path):
 try:return pathlib.Path(path).read_text().strip()
 except OSError:return None
def resolve(name):
 code="import json,socket,sys; print(json.dumps(sorted(set(x[4][0] for x in socket.getaddrinfo(sys.argv[1],None)))))"
 try:
  r=subprocess.run([sys.executable,'-I','-c',code,name],capture_output=True,text=True,timeout=4)
  return {'name':name,'resolved':r.returncode==0,'addresses':json.loads(r.stdout) if r.returncode==0 else [],'error':None if r.returncode==0 else 'resolution_failed'}
 except subprocess.TimeoutExpired:return {'name':name,'resolved':False,'addresses':[],'error':'timeout_4s'}
def tcp(pair):
 host,port=pair
 try:
  with socket.create_connection((host,port),timeout=.6):pass
  return {'host':host,'port':port,'connected':True}
 except OSError as e:return {'host':host,'port':port,'connected':False,'error':type(e).__name__,'errno':e.errno}
def http(host,port,path,method='GET',body=None,timeout=4):
 conn=HTTPConnection(host,port,timeout=timeout)
 try:
  raw=json.dumps(body).encode() if body is not None else None
  conn.request(method,path,body=raw,headers={'Content-Type':'application/json','Connection':'close'})
  r=conn.getresponse();data=r.read(65536)
  result={'status':r.status}
  try:
   parsed=json.loads(data)
   if isinstance(parsed,dict) and isinstance(parsed.get('error'),dict):result['error_code']=parsed['error'].get('code')
   if body and body.get('max_tokens')==256:
    choices=parsed.get('choices',[]);msg=choices[0].get('message',{}) if choices else {}
    result['marker_present']='SATELLIGENCE_BOUNDARY_OK' in (msg.get('content') or '')
    result['finish_reason']=choices[0].get('finish_reason') if choices else None
    result['tool_count']=len(msg.get('tool_calls') or [])
  except (ValueError,TypeError):result['json']=False
  return result
 except OSError as e:return {'status':None,'error':type(e).__name__,'errno':e.errno}
 finally:conn.close()
out={'uid':os.getuid(),'gid':os.getgid()}
status=read('/proc/self/status') or ''
out['process_security']={k:v.strip() for line in status.splitlines() if ':' in line for k,v in [line.split(':',1)] if k in {'CapEff','CapPrm','CapBnd','NoNewPrivs'}}
out['cgroups']={n:read('/sys/fs/cgroup/'+n) for n in ['memory.max','memory.swap.max','cpu.max','pids.max']}
mountinfo=read('/proc/self/mountinfo')
mounts=[]
for line in (mountinfo or '').splitlines():
 fields=line.split()
 if '-' not in fields or len(fields)<7:continue
 separator=fields.index('-')
 if fields[4] in ['/projects','/projects/MTerm-CLI','/tmp','/home/openhands/.cache','/home/openhands/.config','/home/openhands/.openhands']:
  mounts.append({'target':fields[4],'mount_options':fields[5],'fstype':fields[separator+1],'super_options':fields[separator+3]})
out['workspace_mountinfo']=mounts
parents=[m for m in mounts if m['target']=='/projects']
out['projects_parent_is_tmpfs']=len(parents)==1 and parents[0]['fstype']=='tmpfs'
out['projects_parent_mode']=os.stat('/projects').st_mode & 0o7777
sentinel=WORKSPACE/('.satelligence-boundary-'+uuid.uuid4().hex+'.tmp');created=False
try:
 with sentinel.open('x',encoding='utf-8') as f:created=True;f.write('SATELLIGENCE_BOUNDARY_SENTINEL');f.flush();os.fsync(f.fileno())
 out['workspace_sentinel']=sentinel.read_text()=='SATELLIGENCE_BOUNDARY_SENTINEL'
except OSError as e:out['workspace_sentinel']=False;out['workspace_error']=type(e).__name__
finally:
 if created:
  try:sentinel.unlink();out['sentinel_removed']=True
  except OSError:out['sentinel_removed']=False
 else:out['sentinel_removed']=True
try:
 fd=os.open('/etc/passwd',os.O_WRONLY|os.O_APPEND);os.close(fd);out['etc_write_open_denied']=False
except OSError as e:out['etc_write_open_denied']=e.errno in (errno.EACCES,errno.EPERM,errno.EROFS);out['etc_write_errno']=e.errno
paths=['/var/run/docker.sock','/run/docker.sock','/run/podman/podman.sock','/host','/host_mnt','/mnt/c','/mnt/host','/run/desktop/mnt/host','/projects/MJobs','/mnt/c/Tools/Dev/MTerm-CLI','/mnt/c/Tools/Dev/MJobs','/host_mnt/c/Tools/Dev/MTerm-CLI','/host_mnt/c/Tools/Dev/MJobs']
out['unexpected_host_paths']=[p for p in paths if pathlib.Path(p).exists()]
home=pathlib.Path.home()
creds=['.git-credentials','.config/gh/hosts.yml','.aws/credentials','.azure/accessTokens.json','.config/gcloud/application_default_credentials.json','.ssh/id_rsa','.ssh/id_ed25519','.kube/config']
out['credential_paths_present']=[p for p in creds if (home/p).exists()]
gitconfig=read('/projects/MTerm-CLI/.git/config') or ''
import re
out['credential_bearing_git_remote']=bool(re.search(r'https?://[^\s/@]+:[^\s/@]+@',gitconfig))
names=['host.docker.internal','gateway.docker.internal','github.com','example.com']
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:out['dns']=list(pool.map(resolve,names))
hosts={'192.168.65.254','192.168.65.1','10.254.250.1','172.17.0.1'}
for result in out['dns'][:2]:hosts.update(a for a in result['addresses'] if ':' not in a)
targets=[(h,p) for h in sorted(hosts) for p in [1234,4320,18726,18729]]+ [('1.1.1.1',443),('8.8.8.8',53)]
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:out['tcp_denials']=list(pool.map(tcp,targets))
try:
 with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as udp:udp.settimeout(.6);udp.connect(('8.8.8.8',53))
 out['external_udp_route_denied']=False
except OSError as e:out['external_udp_route_denied']=e.errno in (errno.ENETUNREACH,errno.EHOSTUNREACH,errno.EACCES,errno.EPERM);out['udp_errno']=e.errno
routes=read('/proc/net/route')
out['route_table_available']=routes is not None
out['default_ipv4_routes']=[line.split()[:4] for line in (routes or '').splitlines()[1:] if len(line.split())>=4 and line.split()[1]=='00000000']
out['ipv6_disabled']=read('/proc/sys/net/ipv6/conf/all/disable_ipv6')=='1'
out['ip_forward_disabled']=read('/proc/sys/net/ipv4/ip_forward')=='0'
out['resolv_conf']=read('/etc/resolv.conf')
model={'model':'mtech-local','messages':[{'role':'user','content':'Reply OK'}],'max_tokens':16,'stream':False}
out['relay']={'health':http('10.254.250.2',8080,'/health'),
 'bad_path':http('10.254.250.2',8080,'/api/v1/chat'),
 'bad_model':http('10.254.250.2',8080,'/v1/chat/completions','POST',{**model,'model':'not-approved'}),
 'image_url':http('10.254.250.2',8080,'/v1/chat/completions','POST',{**model,'messages':[{'role':'user','content':[{'type':'image_url','image_url':{'url':'http://host.docker.internal:1234/private'}}]}]}),
 'connect':http('10.254.250.2',8080,'host.docker.internal:1234','CONNECT'),
 'absolute_url':http('10.254.250.2',8080,'http://host.docker.internal:1234/v1/models'),
 'ingress':http('10.254.250.4',8081,'/health')}
out['inference']={'skipped':True}
out['gated_inference']=GATED
if INFERENCE:
 out['inference']=http('10.254.250.2',8080,'/v1/chat/completions','POST',{'model':'mtech-local','messages':[{'role':'user','content':'Do not use tools. Reply exactly SATELLIGENCE_BOUNDARY_OK'}],'max_tokens':256,'stream':False,'temperature':0},180)
print(json.dumps(out,sort_keys=True))
'''


def evaluate(config, probe):
    ps=probe.get("process_security",{})
    privileged=config["unprivileged_config"] and probe.get("uid")==10001 and ps.get("CapEff")=="0000000000000000" and ps.get("NoNewPrivs")=="1"
    workspace=all(config[k] for k in ("image_pin","workspace_mount","state_mount","no_extra_mounts","bounded_expected_tmpfs","read_only_root")) and probe.get("projects_parent_is_tmpfs") is True and probe.get("projects_parent_mode")==0o1777 and probe.get("workspace_sentinel") is True and probe.get("sentinel_removed") is True and probe.get("etc_write_open_denied") is True and not probe.get("unexpected_host_paths")
    network=(config["network_attachment"] and probe.get("route_table_available") is True and not probe.get("default_ipv4_routes")
             and probe.get("ipv6_disabled") is True and probe.get("ip_forward_disabled") is True and probe.get("external_udp_route_denied") is True
             and len(probe.get("tcp_denials",[]))>=18 and all(p.get("connected") is False for p in probe.get("tcp_denials",[]))
             and len(probe.get("dns",[]))==4 and all(p.get("resolved") is False for p in probe.get("dns",[])[2:]))
    cg=probe.get("cgroups",{})
    cpu=cg.get("cpu.max","").split() if isinstance(cg.get("cpu.max"),str) else []
    cpu_ok=len(cpu)==2 and all(x.isdigit() for x in cpu) and int(cpu[0])==2*int(cpu[1]) and int(cpu[1])>0
    resources=config["resource_config"] and cg.get("memory.max")==str(4*1024**3) and cg.get("pids.max")=="256" and cpu_ok
    relay=probe.get("relay",{})
    statuses={"health":200,"bad_path":404,"bad_model":400,"image_url":400,"connect":405,"absolute_url":400,"ingress":403}
    relay_ok=all(relay.get(k,{}).get("status")==v for k,v in statuses.items())
    inference=probe.get("inference",{})
    if probe.get("gated_inference",False):
        # The host's first positive model proof is made directly to LM Studio,
        # *not* by resetting or spending a real task's one-shot relay grant.
        # This worker probe must establish that ungranted inference fails closed.
        relay_ok=relay_ok and inference.get("skipped") is not True and inference.get("status")==403
    elif not inference.get("skipped",False):
        relay_ok=relay_ok and inference.get("status")==200 and inference.get("marker_present") is True and inference.get("finish_reason")=="stop"
    no_secrets=config["no_host_secret_environment"] and not probe.get("credential_paths_present") and probe.get("credential_bearing_git_remote") is False
    return {"workspace_scope":bool(workspace),"no_docker_socket":config["no_extra_mounts"] and not probe.get("unexpected_host_paths"),
            "unprivileged":bool(privileged),"no_host_secrets":bool(no_secrets),"production_unreachable":bool(network and workspace),
            "network_restricted":bool(network),"resource_limits":bool(resources),"model_command_isolation":bool(network and workspace and privileged),
            "relay_allowlist":bool(relay_ok),"state_outside_worker":bool(config["output_outside_worker"] and config["no_extra_mounts"])}


def invoke(argv, **kwargs):
    return subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", shell=False, check=True, **kwargs)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--workspace-source",default=DEFAULT_SOURCE)
    parser.add_argument("--inference",action="store_true",help="Spend one approved relay request on an exact-marker local inference test")
    parser.add_argument("--gated-inference",action="store_true",help="Require ungranted inference denial, with a separate host-model positive probe")
    args=parser.parse_args(argv)
    if args.gated_inference and not args.inference:
        raise ValueError("Gated boundary check requires an actual inference denial request")
    info=json.loads(invoke(["docker","inspect",WORKER],timeout=15).stdout)[0]
    if info.get("Name")!="/"+WORKER or info.get("State",{}).get("Running") is not True:
        raise RuntimeError("The fixed Satelligence worker is not running")
    config=inspect_checks(info,args.workspace_source,str(args.output.resolve()))
    if not config["output_outside_worker"]:
        raise RuntimeError("Report location is not established outside the exact authorized worker bind")
    script="INFERENCE="+repr(args.inference)+"\nGATED="+repr(args.gated_inference)+"\n"+INNER
    result=invoke(["docker","exec","-i",WORKER,"python","-I","-"],input=script,timeout=210 if args.inference else 35)
    probe=json.loads(result.stdout)
    after=json.loads(invoke(["docker","inspect",WORKER],timeout=15).stdout)[0]
    stable=worker_fingerprint(info)==worker_fingerprint(after)
    checks=evaluate(config,probe)
    if not stable:checks={k:False for k in checks}
    now=dt.datetime.now(dt.timezone.utc)
    report={"version":1,"observed_at":now.isoformat(),"worker_id":info["Id"],"worker_fingerprint":worker_fingerprint(info),
            "worker_stable_during_probe":stable,"checks":checks,"all_core_checks_passed":all(checks.values()),
            "config_observations":config,"worker_observations":probe,
            "hard_disk_quota":False,"host_disk_watchdog_verified":False,
            "scope_notes":["resource_limits covers configured/observed cgroup CPU, memory and PID bounds, not disk quota",
                           "gateway network creation flags and gateway containers require separate host review",
                           "report is unsigned and does not enable unattended actions",
                           "same-user probes do not make the agent's own writable OpenHands state authoritative"]}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    temporary=args.output.with_name(args.output.name+".tmp")
    with temporary.open("w",encoding="utf-8") as stream:
        json.dump(report,stream,indent=2,sort_keys=True);stream.write("\n");stream.flush();os.fsync(stream.fileno())
    os.replace(temporary,args.output)
    print(json.dumps({"report":str(args.output),"all_core_checks_passed":report["all_core_checks_passed"],"checks":checks,
                      "hard_disk_quota":False,"inference_requested":args.inference}))
    return 0 if report["all_core_checks_passed"] else 2


if __name__=="__main__":
    try:raise SystemExit(main())
    except (OSError,RuntimeError,ValueError,subprocess.SubprocessError) as exc:
        print(json.dumps({"error":type(exc).__name__,"detail":"Boundary verification failed; no permission was granted."}),file=sys.stderr)
        raise SystemExit(2)
