"""Owner-controlled native media handoff. No model dispatch or remote API.

The native host keeps the preview plan and consumes the exact expiring
approval before starting the execution worker. The worker revalidates the
plan, source digest and reviewed local engine pins. Trust the local host and
interpreter; this is not an independent authorization server or OS sandbox.
"""
from pathlib import Path
from io import BytesIO
import base64
import hashlib
import json
import os
import re
import sys

HERE=Path(__file__).resolve().parent
PINS={"workerSha256":"satelligence_desktop_media.py","creativeSha256":"satelligence_creative.py",
      "blenderWorkerSha256":"satelligence_blender_worker.py","intakeSha256":"satelligence_multimodal.py",
      "ocrWorkerSha256":"satelligence_ocr_worker.ps1"}
CREATIVE=("scene","layered-image")
INTAKE=("image.metadata","image.ocr","document.extract_text")

def need(value):
    if not value: raise ValueError("media admission denied")

def exact(obj,keys):
    return type(obj) is dict and set(obj)==set(keys)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")

def pairs(items):
    d={}
    for k,v in items:
        need(k not in d)
        d[k]=v
    return d

def invalid(_):
    raise ValueError("invalid number")

def decode(raw):
    return json.loads(raw.decode("utf-8","strict"),object_pairs_hook=pairs,parse_constant=invalid)

def pin(v):
    return type(v) is str and re.fullmatch("[0-9a-f]{64}",v) is not None

def identity(v):
    return type(v) is str and re.fullmatch("[A-Za-z0-9_-]{1,96}",v) is not None

def runtime(obj):
    need(exact(obj,("executable","exe_sha256")) and type(obj["executable"]) is str
         and Path(obj["executable"]).is_absolute() and pin(obj["exe_sha256"]))
    return Path(obj["executable"]),obj["exe_sha256"]

def context(q):
    need(exact(q,("workspace","epoch","operationId","action","args","root","config")))
    need(all(identity(q[k]) for k in ("workspace","epoch","operationId")))
    cfg=q["config"]
    need(exact(cfg,(*PINS,"outputRoot","blender","ocr")))
    for key,name in PINS.items():
        p=HERE/name
        need(pin(cfg[key]) and p.is_file() and not p.is_symlink() and p.stat().st_size<=1048576
             and sha(p.read_bytes())==cfg[key])
    sys.path.insert(0,str(HERE))
    import satelligence_creative as c
    import satelligence_multimodal as m
    root=m._root(Path(q["root"]))
    out=c._root(Path(cfg["outputRoot"]))
    need(not root.is_relative_to(out) and not out.is_relative_to(root))
    need(not HERE.is_relative_to(out))
    blender=None
    ocr=None
    if cfg["blender"] is not None:
        exe,h=runtime(cfg["blender"])
        blender=c.BlenderRuntime(exe,h,HERE/"satelligence_blender_worker.py",cfg["blenderWorkerSha256"])
    if cfg["ocr"] is not None:
        exe,h=runtime(cfg["ocr"])
        ocr=m.OcrRuntime(exe,h,cfg["ocrWorkerSha256"])
    return c,m,root,out,blender,ocr

def output_workspace_identity(c,out,workspace):
    # Native workspace IDs are lowercase SHA-256 strings; keep compatibility
    # with synthetic IDs while rejecting Windows device and case aliases.
    need(re.fullmatch(r"[a-z0-9_-]{1,96}",workspace) is not None and
         not re.fullmatch(r"(?:con|prn|aux|nul|com[1-9]|lpt[1-9])",workspace))
    folder=out/workspace
    if not os.path.lexists(folder):
        return None
    actual=c._root(folder)
    need(actual.parent==out)
    st=actual.stat()
    return [str(st.st_dev),str(st.st_ino)]

def binding(root,out,q):
    a,b=root.stat(),out.stat()
    return {"workspace":q["workspace"],"epoch":q["epoch"],
            "root_id":[str(a.st_dev),str(a.st_ino)],"output_id":[str(b.st_dev),str(b.st_ino)],
            "config_sha256":sha(canonical(q["config"]))}

def plan(q,ctx,op,value):
    c,m,root,out,blender,ocr=ctx
    need(op in CREATIVE+INTAKE and type(value) is str)
    p={"operation":op,"binding":binding(root,out,q)}
    if op in CREATIVE:
        need(len(value.encode("utf-8"))<=16384 and (op!="scene" or blender is not None))
        spec=decode(c.validate_spec(value.encode("utf-8")))
        need(spec["kind"]==op)
        p["binding"]["workspace_output_id"]=output_workspace_identity(c,out,q["workspace"])
        b=c.CreativeBroker(out,q["workspace"],q["epoch"],blender=blender)
        proposal=b.propose(spec)
        summary=b.preview(proposal)
        p["spec"]=spec
        summary["spec"]=spec
    else:
        # Fingerprint the one explicitly selected workspace file. No parse,
        # directory scan, model ingestion or extraction occurs at preview.
        approved=m.ApprovedInput(value,"0"*64)
        path=root
        for segment in approved.relative_path.split("/")[:-1]:
            path/=segment
            m._unlinked(path,True)
        raw=m._read(path/approved.relative_path.split("/")[-1])
        approved=m.ApprovedInput(value,sha(raw))
        b=m.IntakeBroker(root,q["workspace"],q["epoch"],{"selected":approved},ocr=ocr)
        proposal=b.propose(op,{"fileId":"selected"})
        summary=b.preview(proposal)
        summary.update(relative_path=value,bytes=len(raw))
        p.update(relative_path=value,sha256=approved.sha256)
    return {"plan":p,"digest":sha(canonical(p)),"preview":summary}

def execute(q,ctx,p,digest):
    c,m,root,out,blender,ocr=ctx
    need(type(p) is dict and pin(digest) and sha(canonical(p))==digest)
    op=p.get("operation")
    need(op in CREATIVE+INTAKE)
    value=canonical(p["spec"]).decode("ascii") if op in CREATIVE else p["relative_path"]
    fresh=plan(q,ctx,op,value)
    need(fresh["plan"]==p and fresh["digest"]==digest)
    if op in CREATIVE:
        folder=out/q["workspace"]
        expected=p["binding"]["workspace_output_id"]
        need(output_workspace_identity(c,out,q["workspace"])==expected)
        if expected is None:
            need(sum(1 for _ in out.iterdir())<32)
            folder.mkdir(exist_ok=False)
        folder=c._root(folder)
        need(folder.parent==out)
        if expected is not None:
            need(output_workspace_identity(c,out,q["workspace"])==expected)
        b=c.CreativeBroker(folder,q["workspace"],q["epoch"],blender=blender)
        try:
            proposal=b.propose(p["spec"])
            r=b.execute_from_host(proposal,b.approve_from_host(proposal))
        finally:
            b.invalidate_from_host()
        # Only the independently verified generated preview, never an
        # arbitrary path or user image, is delivered as a bounded thumbnail.
        raw=c._read(Path(r["directory"])/"preview.png",4*1024*1024)
        need(sha(raw)==r["artifacts"]["preview.png"]["sha256"])
        from PIL import Image
        with Image.open(BytesIO(raw),formats=["PNG"]) as im:
            need(im.size==(p["spec"]["width"],p["spec"]["height"]))
            im.load()
            thumb=im.convert("RGB");thumb.thumbnail((128,128))
            dst=BytesIO();thumb.save(dst,"PNG")
        preview=dst.getvalue()
        need(0<len(preview)<=65536)
        r.update(thumbnail_png_base64=base64.b64encode(preview).decode("ascii"),
                 thumbnail_sha256=sha(preview),approved_plan_sha256=digest)
        return r
    approved=m.ApprovedInput(p["relative_path"],p["sha256"])
    b=m.IntakeBroker(root,q["workspace"],q["epoch"],{"selected":approved},ocr=ocr)
    try:
        proposal=b.propose(op,{"fileId":"selected"})
        r=b.execute_from_host(proposal,b.approve_from_host(proposal))
    finally:
        b.invalidate_from_host()
    r.update(relative_path=p["relative_path"],approved_plan_sha256=digest)
    return r

def main():
    try:
        need(sys.flags.isolated and sys.dont_write_bytecode)
        raw=sys.stdin.buffer.read(65537)
        need(0<len(raw)<=65536)
        q=decode(raw)
        ctx=context(q)
        args=q["args"]
        if q["action"]=="media-preview":
            need(exact(args,("operation","input")))
            data=plan(q,ctx,args["operation"],args["input"])
        elif q["action"]=="media-execute":
            need(exact(args,("plan","digest")))
            data=execute(q,ctx,args["plan"],args["digest"])
        else:
            raise ValueError("unknown action")
        result=canonical({"workspaceId":q["workspace"],"sessionEpoch":q["epoch"],
            "operationId":q["operationId"],"action":q["action"],"status":"complete",
            "external_api_used":False,"untrustedData":True,"data":data})
        need(len(result)+1<=131072)
        sys.stdout.buffer.write(result+b"\n")
        sys.stdout.buffer.flush()
        return 0
    except Exception:
        # No raw file contents, paths or parser diagnostics on failure.
        return 1

if __name__=="__main__":
    raise SystemExit(main())
