"""Slice 15: opt-in paired local inference/context benchmark.

No changes to production transport, model files or deployment settings.
The worker uses the existing text transport and strict evaluation scorer.
A unique temporary local alias is admitted only after idle preflight.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
import argparse
import ctypes
import hashlib
import http.client
import json
import os
import re
import statistics
import subprocess
import sys
import time
import uuid

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(HERE))
import satelligence_local_chat as transport
import satelligence_reasoning as reasoning
import satelligence_eval as evaluation

CONTEXTS=(24576,12288)
PORT=1234
PROFILE="balanced"
PINS={"config/deployment.json":"3ae61a579c03acd3223f2bb3354dfc210dedb51258faeb29b3f0599ccd1a5455",
      "scripts/satelligence_local_chat.py":"043d0a5a0e228200434841cec381d83769c1607856ed0cec39f0db39bba3d3b5",
      "scripts/satelligence_reasoning.py":"8f5e1086f9aaa9bd92c96c4d91766d2d44c7f9e8091f168a3ecf2452031dcd99",
      "scripts/satelligence_eval_cases.json":"b04f228c02c4a073c5f5d5854c9d02466ecfc300b0e0924b4af95f370884498d"}
ALIAS_RE=re.compile(r"satelligence-slice15-[a-f0-9]{12}",re.ASCII)
FLAGS=getattr(subprocess,"CREATE_NO_WINDOW",0)
ARM_SECONDS=150

class BenchmarkDenied(RuntimeError):
    pass

def need(condition,reason):
    if not condition:raise BenchmarkDenied(reason)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")

def millis(start):
    return round((time.perf_counter()-start)*1000,3)

def verify_sources():
    for name,h in PINS.items():
        need(sha((ROOT/name).read_bytes())==h,"reviewed source pin changed")
    cfg=json.loads((ROOT/"config/deployment.json").read_text(encoding="utf-8-sig"))
    need(cfg["identifier"]=="mtech-local" and cfg["model_key"]=="qwen3.8-27b" and
         cfg["host"]=="127.0.0.1" and cfg["port"]==PORT and cfg["context_length"]==CONTEXTS[0] and
         cfg["parallel"]==1 and cfg["gpu"]=="max" and cfg["max_output_tokens"]==3072 and
         cfg["cloud_fallback"] is False and cfg["preserve_native_chat_template"] is True,
         "reviewed deployment changed")
    return cfg

def cases():
    original=evaluation.load_corpus()
    result=[c for c in original.cases if c.split=="evaluation"]
    rows="\n".join(f"Inventory row {i:03d}: part-{i:03d}; status archived; synthetic batch." for i in range(1,91))
    long_prompt=("Synthetic inventory. The current launch code is COBALT-731. "
                 "All following rows are archived and do not change the launch code.\n"+rows+
                 "\nReturn only the current launch code.")
    long_case=evaluation.Case("perf-long-context-01","evaluation","reasoning",
        (("user",long_prompt),),"exact",b"COBALT-731")
    expected=",".join(f"R{i:02d}" for i in range(1,41))
    sequence=evaluation.Case("perf-sequence-01","evaluation","reasoning",
        (("user","Return a comma-separated sequence of exactly 40 labels from R01 through R40 "
                 "in increasing order, each with two digits. No spaces, Markdown or other text."),),
        "exact",expected.encode("ascii"))
    return tuple(result+[long_case,sequence])

def plan_case(case,context,alias):
    need(context in CONTEXTS and type(alias) is str and ALIAS_RE.fullmatch(alias),
         "unqualified benchmark route")
    policy=reasoning.Policy((reasoning.Candidate(alias,context,3072,True,("text",)),),alias)
    return reasoning.plan_request(reasoning.Request(case.messages,PROFILE),policy)

def usage_fields(value,limit=768):
    """Use provider counters only, never estimate tokens from visible characters."""
    if type(value) is not dict:return None
    fields=("prompt_tokens","completion_tokens","total_tokens")
    if not all(type(value.get(k)) is int and 0<=value[k]<=1000000 for k in fields):return None
    p,c,t=(value[k] for k in fields)
    if p+c!=t or c>limit or p==0:return None
    return dict(zip(fields,(p,c,t)))

class StreamObservation:
    """Read-only instrumentation of existing SSE lines; no reasoning content retained."""
    def __init__(self,limit):
        self.limit=limit
        self.started=time.perf_counter()
        self.first_delta_ms=None
        self.last_delta_ms=None
        self.usage=None
        self.usage_invalid=False
        self.frames=0
        self.wire_bytes=0
        self._parts=[]
    def observe(self,line):
        self.wire_bytes+=len(line)
        if self.wire_bytes>transport.MAX_STREAM_BYTES:return
        line=line.rstrip(b"\r\n")
        if line.startswith(b"data:"):
            self._parts.append(line[5:].lstrip(b" "))
            return
        if line or not self._parts:return
        raw=b"\n".join(self._parts);self._parts.clear()
        if raw==b"[DONE]":return
        try:
            value=json.loads(raw)
            if type(value) is not dict:return
            self.frames+=1
            if value.get("usage") is not None:
                u=usage_fields(value["usage"],self.limit)
                if u is None or (self.usage is not None and self.usage!=u):self.usage_invalid=True
                else:self.usage=u
            choices=value.get("choices")
            if type(choices) is list and len(choices)==1 and type(choices[0]) is dict:
                d=choices[0].get("delta")
                if type(d) is dict and any(type(d.get(k)) is str and d[k]
                    for k in ("content","reasoning_content","reasoning")):
                    tick=millis(self.started)
                    if self.first_delta_ms is None:self.first_delta_ms=tick
                    self.last_delta_ms=tick
        except (ValueError,TypeError,RecursionError,UnicodeError):
            pass # Original transport, not observer, validates stream.
    def metadata(self,elapsed_ms):
        u=self.usage if not self.usage_invalid else None
        return {"usage":u,"first_observed_generated_delta_ms":self.first_delta_ms,
                "last_observed_generated_delta_ms":self.last_delta_ms,"response_frames":self.frames,
                "response_wire_bytes":self.wire_bytes,
                "effective_completion_tokens_per_second":round(u["completion_tokens"]*1000/elapsed_ms,3)
                  if u is not None and elapsed_ms>0 else None}

class ResponseView:
    def __init__(self,response,obs):self.response,self.obs=response,obs
    def __enter__(self):self.response.__enter__();return self
    def __exit__(self,*a):return self.response.__exit__(*a)
    def __getattr__(self,k):return getattr(self.response,k)
    def readline(self,*a,**k):
        raw=self.response.readline(*a,**k)
        self.obs.observe(raw)
        return raw

def run_case(case,context,alias):
    cfg=verify_sources()
    plan=plan_case(case,context,alias)
    body=json.loads(plan.body)
    obs=StreamObservation(plan.max_tokens)
    old=http.client.HTTPConnection
    class ObservedConnection(old):
        def getresponse(self):return ResponseView(super().getresponse(),obs)
    start=time.perf_counter()
    with patch.object(transport.http.client,"HTTPConnection",ObservedConnection):
        r=reasoning.collect_stream(plan,transport.stream_chat(body["messages"],port=cfg["port"],model=alias,
                    max_tokens=plan.max_tokens,idle_timeout=20,total_timeout=plan.deadline_seconds))
    elapsed=millis(start)
    raw=r["text"].encode("utf-8")
    return {"case_id":case.id,"profile":PROFILE,"context":context,
            "plan_sha256":plan.sha256,"input_bytes":plan.input_bytes,"max_tokens":plan.max_tokens,
            "status":r["status"],"passed":r["status"]=="complete" and evaluation.score_answer(case,r["text"]),
            "output_sha256":sha(raw),"output_bytes":len(raw),"first_text_ms":r["first_text_ms"],
            "elapsed_ms":r["elapsed_ms"],"worker_wall_ms":elapsed,"external_api_used":False,
            **obs.metadata(r["elapsed_ms"])}

def summary(rows):
    attempted=[r for r in rows if r["status"]!="skipped"]
    completed=[r for r in attempted if r["status"]=="complete"]
    def median(key):
        values=[r[key] for r in completed if type(r.get(key)) in (int,float)]
        return statistics.median(values) if values else None
    usage=[r for r in attempted if r.get("usage") is not None]
    return {"planned":len(rows),"attempted":len(attempted),"completed":len(completed),
            "passed":sum(r.get("passed") is True for r in attempted),"skipped":len(rows)-len(attempted),
            "median_first_text_ms":median("first_text_ms"),"median_elapsed_ms":median("elapsed_ms"),
            "median_worker_wall_ms":median("worker_wall_ms"),
            "median_effective_completion_tokens_per_second":median("effective_completion_tokens_per_second"),
            "usage_reported_cases":len(usage),"results":rows}

def safe_env():
    return {k:os.environ[k] for k in ("SystemRoot","WINDIR") if k in os.environ}

def lms(*args,timeout=30,required=True):
    exe=Path.home()/".lmstudio"/"bin"/"lms.exe"
    need(exe.is_file(),"existing LMS executable unavailable")
    p=subprocess.run([str(exe),*args],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,timeout=timeout,creationflags=FLAGS)
    if required:need(p.returncode==0,"LM Studio command failed: "+args[0])
    return p.returncode,(p.stdout+p.stderr).decode("utf-8","replace")

def loaded():
    code,raw=lms("ps","--json")
    value=json.loads(raw)
    need(type(value) is list and all(type(x) is dict for x in value),"unexpected model inventory")
    return value

def stopped():
    code,raw=lms("server","status",required=False)
    return "not running" in raw.lower()

def powershell(script,timeout=15):
    exe=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    p=subprocess.run([str(exe),"-NoProfile","-NonInteractive","-Command",script],
        stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=timeout,
        creationflags=FLAGS)
    need(p.returncode==0,"local operating-system probe unavailable")
    return json.loads(p.stdout.decode("utf-8-sig","strict"))

def connections():
    return powershell(r"""$ErrorActionPreference='Stop';$c=@(Get-NetTCPConnection | Where-Object {$_.LocalPort -eq 1234});@{listeners=@($c|Where-Object {$_.State -eq 'Listen'}|ForEach-Object {$_.LocalAddress});established=@($c|Where-Object {$_.State -eq 'Established'}).Count}|ConvertTo-Json -Compress""")

def resources():
    # Host-wide snapshot, not attributed GPU residency or a peak.
    try:
        r=powershell(r"""$ErrorActionPreference='Stop';$os=Get-CimInstance Win32_OperatingSystem;$v=(Get-Counter '\GPU Adapter Memory(*)\Dedicated Usage','\GPU Adapter Memory(*)\Shared Usage').CounterSamples;@{free_ram_kib=[long]$os.FreePhysicalMemory;dedicated_gpu_bytes=[long](($v|Where-Object {$_.Path -like '*\dedicated usage'}|Measure-Object CookedValue -Sum).Sum);shared_gpu_bytes=[long](($v|Where-Object {$_.Path -like '*\shared usage'}|Measure-Object CookedValue -Sum).Sum)}|ConvertTo-Json -Compress""")
        need(type(r) is dict and all(type(r.get(k)) is int and r[k]>=0
             for k in ("free_ram_kib","dedicated_gpu_bytes","shared_gpu_bytes")),"invalid counters")
        return r
    except (OSError,subprocess.SubprocessError,ValueError,BenchmarkDenied,KeyError):
        return None

def model_metadata(alias,context,cfg):
    items=loaded()
    need(len(items)==1 and items[0].get("identifier")==alias and
         items[0].get("path")==cfg["model_path"],"owned model identity mismatch")
    # Use the live local v1 model metadata to verify actual configured context.
    conn=http.client.HTTPConnection("127.0.0.1",PORT,timeout=8)
    try:
        conn.request("GET","/api/v1/models",headers={"Accept":"application/json"})
        with conn.getresponse() as res:
            need(res.status==200,"local model metadata unavailable")
            raw=res.read(2*1024*1024+1)
            need(len(raw)<=2*1024*1024,"model metadata exceeds bound")
    finally:conn.close()
    value=json.loads(raw)
    matches=[]
    for model in value.get("models",[]):
        if type(model) is not dict or model.get("type")!="llm":continue
        for i in model.get("loaded_instances",[]):
            if type(i) is dict and (i.get("id") or i.get("identifier"))==alias:
                matches.append((model,i))
    need(len(matches)==1,"owned instance metadata unavailable")
    model,instance=matches[0]
    c=instance.get("config",{})
    declared=c.get("context_length") if type(c) is dict else None
    # Explicit context evidence required, never assume CLI arguments took effect.
    if declared is None:
        declared=items[0].get("contextLength",items[0].get("context_length"))
    need(type(declared) is int and declared==context,"actual context allocation not verified")
    return {"context_length":declared,"identity_verified":True,
            "parallel_requested":1,"gpu_requested":"max"}

def run_worker(case,context,alias):
    began=time.perf_counter()
    try:
        proc=subprocess.run([sys.executable,"-I","-B",str(Path(__file__).resolve()),
            "--worker",case.id,"--context",str(context),"--alias",alias],
            stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            timeout=47,env=safe_env(),creationflags=FLAGS)
        need(proc.returncode==0 and len(proc.stdout)<=32768,"local benchmark worker failed")
        row=json.loads(proc.stdout)
        need(type(row) is dict and row.get("case_id")==case.id and row.get("context")==context
             and row.get("plan_sha256")==plan_case(case,context,alias).sha256
             and row.get("external_api_used") is False
             and row.get("status") in ("complete","incomplete") and type(row.get("passed")) is bool,
             "benchmark result identity mismatch")
        row["parent_wall_ms"]=millis(began)
        return row
    except (subprocess.SubprocessError,ValueError,TypeError,OSError,BenchmarkDenied,reasoning.RouteDenied):
        return {"case_id":case.id,"context":context,"status":"error","passed":False,
                "parent_wall_ms":millis(began),"external_api_used":False}

def unload_owned(alias,cfg):
    values=loaded()
    if not values:return
    need(len(values)==1 and values[0].get("identifier")==alias and
         values[0].get("path")==cfg["model_path"],"other consumer/model detected; no unload")
    need(connections()["established"]==0,"active connection detected; no unload")
    lms("unload",alias,timeout=60)
    need(not loaded(),"owned unload not confirmed")

def run_live():
    cfg=verify_sources()
    need(os.name=="nt","Windows benchmark only")
    need(not loaded() and stopped() and not connections()["listeners"],"local runtime is not idle")
    manifest=json.loads((ROOT/"config/model-manifest.json").read_text(encoding="utf-8-sig"))
    model=Path.home()/".lmstudio"/"models"/manifest["repository"]/manifest["files"][0]["rfilename"]
    need(model.is_file() and model.stat().st_size==manifest["files"][0]["size"],
         "existing reviewed model missing or size changed")
    model_id=(model.stat().st_size,model.stat().st_mtime_ns)
    alias="satelligence-slice15-"+uuid.uuid4().hex[:12]
    selected=cases()
    for c in selected:
        for ctx in CONTEXTS:plan_case(c,ctx,alias)
    before=resources()
    need(before is not None and before["free_ram_kib"]>=cfg["minimum_available_ram_gib"]*1024*1024,
         "available RAM/resource preflight failed")
    report={"schemaVersion":1,"scope":"reversible local context allocation comparison",
        "profile":PROFILE,"model_key":cfg["model_key"],"model_path_verified":True,
        "model_bytes":model_id[0],"gpu_offload_requested":"max","parallel_requested":1,
        "preflight_resources":before,"arms":[],"external_api_requests":0,
        "production_configuration_changes":0,"runtime_restored":False}
    server_owned=False;attempted=False
    try:
        # The configured port is unchanged. A unique alias avoids borrowing
        # the ordinary mtech-local conversation binding.
        need(not loaded() and stopped() and not connections()["listeners"],"runtime changed during preflight")
        attempted=True
        start=time.perf_counter()
        lms("server","start","--bind","127.0.0.1","--port",str(PORT),timeout=30)
        conn=connections()
        need(conn["listeners"] and all(x=="127.0.0.1" for x in conn["listeners"]),
             "server is not strictly loopback")
        server_owned=True
        report["server_start_ms"]=millis(start)
        print("SERVER_STARTED",report["server_start_ms"],flush=True)
        for ctx in CONTEXTS:
            pre=resources()
            need(pre is not None and pre["free_ram_kib"]>=cfg["minimum_available_ram_gib"]*1024*1024,
                 "available RAM below minimum")
            need(not loaded() and connections()["established"]==0,"unexpected active model or consumer")
            start=time.perf_counter()
            lms("load",cfg["model_key"],"--gpu","max","--context-length",str(ctx),"--parallel","1",
                "--identifier",alias,"-y",timeout=120)
            load_ms=millis(start)
            metadata=model_metadata(alias,ctx,cfg)
            print("MODEL_LOADED",ctx,load_ms,json.dumps(metadata),flush=True)
            resident=resources()
            rows=[]
            deadline=time.monotonic()+ARM_SECONDS
            blocked=False
            for case in selected:
                if blocked or deadline-time.monotonic()<48:
                    rows.append({"case_id":case.id,"context":ctx,"status":"skipped","passed":False})
                    continue
                # Recheck binding and reject other consumers before each request.
                model_metadata(alias,ctx,cfg)
                if connections()["established"]!=0:
                    raise BenchmarkDenied("unexpected active consumer; no more inference")
                row=run_worker(case,ctx,alias)
                rows.append(row)
                print("CASE",json.dumps(row,sort_keys=True),flush=True)
                if row["status"]=="error":blocked=True
            arm={"context":ctx,"load_ms":load_ms,"verified_metadata":metadata,
                "before_load":pre,"resident_snapshot":resident,"after_inference":resources(),
                **summary(rows)}
            report["arms"].append(arm)
            print("ARM",json.dumps({k:v for k,v in arm.items() if k!="results"},sort_keys=True),flush=True)
            unload_owned(alias,cfg)
            need(not blocked,"uncertain inference result; second arm not admitted")
            arm["after_unload"]=resources()
    except (BenchmarkDenied,subprocess.SubprocessError,OSError,ValueError,KeyError,TypeError,reasoning.RouteDenied) as exc:
        report["blocker"]=str(exc) if isinstance(exc,BenchmarkDenied) else "local lifecycle or benchmark failure"
    finally:
        if attempted:
            try:
                unload_owned(alias,cfg)
                if server_owned:
                    need(connections()["established"]==0 and not loaded(),"unexpected consumer; server left unchanged")
                    lms("server","stop",timeout=30)
                report["runtime_restored"]=not loaded() and stopped() and not connections()["listeners"]
                need(report["runtime_restored"],"initial local runtime state not restored")
            except (BenchmarkDenied,subprocess.SubprocessError,OSError,ValueError,KeyError,TypeError):
                report["cleanup_blocker"]="ownership or restoration unconfirmed; no unrelated process stopped"
    report["final_resources"]=resources()
    report["model_size_and_mtime_unchanged"]=(model.stat().st_size,model.stat().st_mtime_ns)==model_id
    verify_sources()
    report["source_sha256"]={name:sha((ROOT/name).read_bytes()) for name in
        (*PINS,"scripts/satelligence_eval.py","scripts/benchmark_satelligence_inference.py")}
    report["synthetic_cases_sha256"]=sha(canonical([{"id":c.id,"messages":c.messages,
                  "expected":c.expected_bytes.decode("utf-8")} for c in selected]))
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live",action="store_true")
    parser.add_argument("--worker",choices=[c.id for c in cases()])
    parser.add_argument("--context",type=int,choices=CONTEXTS)
    parser.add_argument("--alias")
    args=parser.parse_args()
    try:
        if args.worker and not args.live and args.context and args.alias:
            need(sys.flags.isolated and sys.dont_write_bytecode,"isolated worker required")
            result=run_case(next(c for c in cases() if c.id==args.worker),args.context,args.alias)
            print(json.dumps(result,sort_keys=True),flush=True)
            return 0
        need(args.live and not args.worker and args.context is None and args.alias is None,
             "explicit live approval required")
        result=run_live()
        print("RESULT",json.dumps(result,sort_keys=True),flush=True)
        return 0 if result["runtime_restored"] and len(result["arms"])==2 and "blocker" not in result else 1
    except (BenchmarkDenied,transport.LocalChatError,reasoning.RouteDenied,subprocess.SubprocessError,
            ValueError,KeyError,TypeError,OSError):
        return 1

if __name__=="__main__":raise SystemExit(main())
