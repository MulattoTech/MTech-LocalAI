"""Explicit opt-in actual local benchmark. No model, network or production changes."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import argparse
import hashlib
import json
import statistics
import time

import satelligence_mterm_readonly as m
import satelligence_mterm_session as s


def ms(start):
    return round((time.perf_counter()-start)*1000,3)


def trial(installation,root,batch,workers=1):
    counts={"spawns":0,"frames_sent":0,"frames_received":0,"request_bytes":0,"response_bytes":0,
            "initialize":0,"tools/list":0,"mterm_capabilities":0,"mterm_system_info":0}
    init,send,receive,call=m._Rpc.__init__,m._Rpc.send,m._Rpc._receive,m._Rpc.call
    def counted_init(self,*args,**kwargs):
        counts["spawns"]+=1
        return init(self,*args,**kwargs)
    def counted_send(self,value):
        counts["frames_sent"]+=1
        counts["request_bytes"]+=len(m._canonical(value))+1
        return send(self,value)
    def counted_receive(self):
        result=receive(self)
        if result is not None:
            counts["frames_received"]+=1
            counts["response_bytes"]+=len(result)
        return result
    def counted_call(self,method,params):
        key=params["name"] if method=="tools/call" else method
        counts[key]=counts.get(key,0)+1
        return call(self,method,params)
    samples=[]
    with patch.object(m._Rpc,"__init__",counted_init),patch.object(m._Rpc,"send",counted_send), \
         patch.object(m._Rpc,"_receive",counted_receive),patch.object(m._Rpc,"call",counted_call):
        began=time.perf_counter()
        if batch:
            with s.DiagnosticBatch(installation,root,"synthetic-benchmark","slice14b",workers=workers,
                                   timeout_seconds=15,lifetime_seconds=30) as bridge:
                for _ in range(5):
                    t=time.perf_counter()
                    p=bridge.propose("system.info",{})
                    ack=bridge.stage_from_host(p,bridge.approve_from_host(p))
                    assert ack["status"]=="staged_not_published" and "data" not in ack
                    samples.append(ms(t))
                t=time.perf_counter()
                results=bridge.finish_from_host()
                finish=ms(t)
        else:
            bridge=m.ReadOnlyBridge(installation,root,"synthetic-benchmark","slice14b",{},timeout_seconds=15)
            results=[]
            try:
                for _ in range(5):
                    t=time.perf_counter()
                    p=bridge.propose("system.info",{})
                    results.append(bridge.execute(p,bridge.approve_from_host(p)))
                    samples.append(ms(t))
                finish=0
            finally:
                bridge.invalidate()
        wall=ms(began)
    assert len(results)==5 and len({r["requestId"] for r in results})==5
    assert all(r["status"]=="complete" and r["tool"]=="system.info" and
               r["external_api_used"] is False for r in results)
    data=[r["data"] for r in results]
    assert all(row==data[0] for row in data)
    return {"samples_ms":samples,"median_ms":statistics.median(samples),"finish_ms":finish,
            "total_publication_ms":wall,"amortized_publication_ms":round(wall/5,3),
            "warm_median_staging_ms":statistics.median(samples[1:]) if batch else None,
            "counts":counts,"results":len(results)},data[0]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--live",action="store_true",required=True)
    p.add_argument("--profile",required=True,type=Path)
    args=p.parse_args()
    cfg=json.loads(args.profile.read_text(encoding="utf-8-sig"))
    assert set(cfg)=={"node","node_sha256","install_root","runtime_sha256"}
    installation=m.Installation(Path(cfg["node"]),cfg["node_sha256"],
                               Path(cfg["install_root"]),cfg["runtime_sha256"])
    # Two rounds, reverse the order in the second to reduce order effects.
    timings={str(n):[] for n in (1,2,4)}
    for order in ((1,2,4),(4,2,1)):
        for workers in order:
            t=time.perf_counter()
            s.verify_installation(installation,workers)
            timings[str(workers)].append(ms(t))
        print("HASH_ROUND",json.dumps(timings),flush=True)
    medians={n:statistics.median(v) for n,v in timings.items()}
    selected=int(min(medians,key=lambda n:(medians[n],int(n))))
    print("HASH_SELECTED",selected,flush=True)
    with TemporaryDirectory(prefix="satelligence-slice14b-") as d:
        root=Path(d).resolve()
        baseline,data=trial(installation,root,False)
        print("BASELINE",json.dumps(baseline,sort_keys=True),flush=True)
        candidate,other=trial(installation,root,True,selected)
        assert data==other
        print("CANDIDATE",json.dumps(candidate,sort_keys=True),flush=True)
    here=Path(__file__).resolve().parent
    report={"schemaVersion":1,"scope":"isolated pinned read-only system.info, five calls per arm",
            "hash_verification_trials_ms":timings,"hash_verification_medians_ms":medians,
            "selected_workers":selected,"baseline":baseline,"candidate":candidate,
            "equal_normalized_inventory":True,"external_api_requests":0,
            "production_enabled":False,"source_sha256":{
                name:hashlib.sha256((here/name).read_bytes()).hexdigest()
                for name in ("satelligence_mterm_readonly.py","satelligence_mterm_session.py",
                             "test_satelligence_mterm_session.py","benchmark_satelligence_mterm_session.py")}}
    print("RESULT",json.dumps(report,sort_keys=True),flush=True)

if __name__=="__main__":
    main()
