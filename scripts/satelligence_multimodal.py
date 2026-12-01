"""Slice 12: scoped local image/document intake. No model vision or cloud calls.

Trusted host owns the approved root, file IDs, hashes and consent. Parsers run
as bounded direct children. Outputs are untrusted evidence, never instructions.
No URL fetch, recursive file discovery, automatic recall or persistent ingestion.
"""
from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType
from xml.etree import ElementTree as ET
from zipfile import ZipFile, BadZipFile
import base64
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import threading
import time
import uuid


class IntakeDenied(RuntimeError):
    """Sanitized intake failure; never returns raw parser errors or paths."""


_SCRIPT = Path(__file__).resolve()
_OCR_SCRIPT = _SCRIPT.with_name("satelligence_ocr_worker.ps1")
_MAX_SOURCE = 2 * 1024 * 1024
_MAX_TEXT = 16384
_MAX_UNITS = 128
_MAX_PIXELS = 2097152
_MAX_DIM = 2048
_MAX_WIRE = 4 * 1024 * 1024
_MAX_DOCX_EXPANSION = 8 * 1024 * 1024
_ID = re.compile(r"[A-Za-z0-9_-]{1,96}", re.ASCII)
_SEGMENT = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9._-]{0,119}", re.ASCII)
_DEVICE = re.compile(r"(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)", re.I)
_HASH = re.compile(r"[a-f0-9]{64}", re.ASCII)
_FORMATS = MappingProxyType({
    ".png":"PNG", ".jpg":"JPEG", ".jpeg":"JPEG",
    ".txt":"UTF8", ".md":"UTF8", ".pdf":"PDF", ".docx":"DOCX",
})
_OPERATIONS = MappingProxyType({
    "image.metadata":frozenset(("PNG","JPEG")),
    "image.ocr":frozenset(("PNG","JPEG")),
    "document.extract_text":frozenset(("UTF8","PDF","DOCX")),
})


def _need(condition, reason):
    if not condition:
        raise IntakeDenied(reason)


def _match(pattern, value):
    return type(value) is str and pattern.fullmatch(value) is not None


def _int(value, lo, hi):
    return type(value) is int and lo <= value <= hi


def _json(value):
    try:
        return json.dumps(value, ensure_ascii=True, sort_keys=True,
                          separators=(",",":"), allow_nan=False).encode("ascii")
    except (ValueError, TypeError, RecursionError, UnicodeError, OverflowError):
        raise IntakeDenied("invalid intake data") from None


def _pairs(pairs):
    d={}
    for k,v in pairs:
        _need(k not in d, "duplicate intake JSON member")
        d[k]=v
    return d


def _constant(_):
    raise IntakeDenied("nonfinite intake JSON")


def _decode(raw):
    try:
        return json.loads(raw.decode("utf-8","strict"), object_pairs_hook=_pairs,
                          parse_constant=_constant)
    except (ValueError, TypeError, UnicodeError, RecursionError, OverflowError):
        raise IntakeDenied("malformed intake JSON") from None


def _text(value):
    _need(type(value) is str and "\0" not in value, "invalid extracted text")
    try:
        raw=value.encode("utf-8","strict")
    except UnicodeError:
        raise IntakeDenied("invalid extracted text encoding") from None
    _need(len(raw)<=_MAX_TEXT, "extracted text exceeds bound")
    return len(raw)


def _unlinked(path, directory=False, maximum=_MAX_SOURCE, *, trusted_system_executable=False):
    try:
        s=path.lstat()
        _need(not stat.S_ISLNK(s.st_mode) and not
              (getattr(s,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0x400)),
              "linked intake path denied")
        if directory:
            _need(stat.S_ISDIR(s.st_mode),"invalid intake directory")
        else:
            _need(stat.S_ISREG(s.st_mode) and (s.st_nlink==1 or trusted_system_executable) and 0<s.st_size<=maximum,
                  "invalid or oversized intake file")
        return s
    except OSError:
        raise IntakeDenied("intake path unavailable") from None


def _root(path):
    _need(isinstance(path,Path) and path.is_absolute(),"absolute owner root required")
    try:
        real=path.resolve(strict=True)
        _need(os.path.normcase(str(real))==os.path.normcase(str(path)),
              "canonical owner root required")
        for p in (real,*real.parents):
            _unlinked(p,True)
        return real
    except OSError:
        raise IntakeDenied("owner root unavailable") from None


def _identity(s):
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_nlink)


def _read(path, maximum=_MAX_SOURCE, *, trusted_system_executable=False):
    before=_unlinked(path,maximum=maximum,trusted_system_executable=trusted_system_executable)
    try:
        with path.open("rb") as f:
            _need(_identity(os.fstat(f.fileno()))==_identity(before),"source changed")
            raw=f.read(maximum+1)
            _need(_identity(os.fstat(f.fileno()))==_identity(before),"source changed")
        _need(len(raw)==before.st_size and _identity(_unlinked(path,maximum=maximum,trusted_system_executable=trusted_system_executable))==_identity(before),
              "source changed")
        return raw
    except OSError:
        raise IntakeDenied("source unavailable") from None


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class ApprovedInput:
    relative_path:str
    sha256:str

    def __post_init__(self):
        p=self.relative_path
        _need(type(p) is str and len(p)<=512 and _match(_HASH,self.sha256),
              "invalid owner input entry")
        parts=p.split("/")
        _need(all(_match(_SEGMENT,x) and not x.endswith(".") and not _DEVICE.match(x)
                  for x in parts) and Path(p).suffix.lower() in _FORMATS,
              "unsupported owner-relative file path")

    @property
    def format(self):
        return _FORMATS[Path(self.relative_path).suffix.lower()]


def _source(root, approved):
    _root(root)
    p=root
    for segment in approved.relative_path.split("/")[:-1]:
        p/=segment
        _unlinked(p,True)
    raw=_read(p/approved.relative_path.split("/")[-1])
    _need(_sha(raw)==approved.sha256,"approved source digest changed")
    return raw


def _image(raw, format, prepare=False):
    from PIL import Image
    import PIL
    _need(PIL.__version__=="13.0.0","unreviewed image library version")
    with Image.open(BytesIO(raw), formats=[format]) as im:
        w,h=im.size
        _need(im.format==format and _int(w,1,_MAX_DIM) and _int(h,1,_MAX_DIM)
              and w*h<=_MAX_PIXELS and getattr(im,"n_frames",1)==1
              and im.mode in ("RGB","RGBA","L"),"unsupported image dimensions or mode")
        im.load()
        meta={"format":format,"width":w,"height":h,"mode":im.mode}
        if not prepare:
            return {"engine":"pillow","metadata":meta}
        # Re-encode pixel data only; strip EXIF, ICC, comments and other metadata.
        # No orientation adjustment, scaling, or implicit external resource access.
        rgba=im.convert("RGBA")
        white=Image.new("RGBA",im.size,(255,255,255,255))
        gray=Image.alpha_composite(white,rgba).convert("L")
        fresh=Image.frombytes("L",gray.size,gray.tobytes())
        b=BytesIO()
        fresh.save(b,format="PNG")
        data=b.getvalue()
        _need(len(data)<=_MAX_SOURCE+65536,"normalized image exceeds bound")
        return {"engine":"pillow","metadata":meta,
                "normalized_png":base64.b64encode(data).decode("ascii")}


def _units(values, kind):
    _need(type(values) is list and len(values)<=_MAX_UNITS,"extracted unit limit exceeded")
    out=[]
    total=0
    for i,t in enumerate(values,1):
        total+=_text(t)
        _need(total<=_MAX_TEXT,"aggregate extracted text exceeds bound")
        out.append({"unit":kind,"index":i,"text":t})
    return out


def _docx(raw):
    # Extract only main-body paragraph text, including paragraphs inside tables.
    # Never unpack a ZIP, follow links, load macros or resolve external XML.
    with ZipFile(BytesIO(raw)) as z:
        entries=z.infolist()
        names=[e.filename for e in entries]
        _need(1<=len(entries)<=128 and len({n.casefold() for n in names})==len(names),
              "DOCX package entry limit or duplicate")
        for entry in entries:
            n=entry.filename
            _need(not n.startswith(("/", "\\")) and "\\" not in n and ":" not in n
                  and all(part not in ("",".","..") for part in n.rstrip("/").split("/"))
                  and not entry.flag_bits&1 and not stat.S_ISLNK(entry.external_attr>>16)
                  and entry.compress_type in (0,8)
                  and "vbaproject" not in n.casefold() and not n.startswith("word/embeddings/"),
                  "unsupported DOCX package member")
        _need(sum(e.file_size for e in entries)<=_MAX_DOCX_EXPANSION
              and "[Content_Types].xml" in names and "word/document.xml" in names,
              "invalid or oversized DOCX package")
        info=z.getinfo("word/document.xml")
        _need(info.file_size<=512*1024,"DOCX main text part exceeds bound")
        xml=z.read(info).decode("utf-8-sig","strict")
        _need("<!DOCTYPE" not in xml.upper() and "<!ENTITY" not in xml.upper()
              and "\0" not in xml,"unsupported XML declaration")
        root=ET.fromstring(xml)
        ns="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        _need(root.tag==ns+"document","unsupported DOCX main part")
        body=root.find(ns+"body")
        _need(body is not None,"missing DOCX body")
        values=[]
        for p in body.iter(ns+"p"):
            values.append("".join(t.text or "" for t in p.iter(ns+"t")))
            _need(len(values)<=_MAX_UNITS,"DOCX paragraph bound exceeded")
        return _units(values,"paragraph")


def _document(raw,format):
    if format=="UTF8":
        values=_units([raw.decode("utf-8-sig","strict")],"document")
        engine="utf8"
    elif format=="PDF":
        from pypdf import PdfReader
        import pypdf
        _need(pypdf.__version__=="7.1.1","unreviewed PDF parser version")
        _need(raw.startswith(b"%PDF-"),"PDF signature mismatch")
        reader=PdfReader(BytesIO(raw),strict=True)
        _need(not reader.is_encrypted,"encrypted PDF not supported")
        _need(1<=len(reader.pages)<=8,"PDF page limit exceeded")
        values=_units([p.extract_text() or "" for p in reader.pages],"page")
        engine="pypdf"
    elif format=="DOCX":
        values=_docx(raw)
        engine="docx-main-xml"
    else:
        raise IntakeDenied("unsupported document parser")
    return {"engine":engine,"units":values,
            "status":"complete" if any(u["text"].strip() for u in values) else "no_text"}


def _worker(mode,format,raw):
    if mode in ("metadata","prepare_ocr") and format in ("PNG","JPEG"):
        return _image(raw,format,prepare=mode=="prepare_ocr")
    if mode=="text" and format in ("UTF8","PDF","DOCX"):
        return _document(raw,format)
    raise IntakeDenied("unqualified parser route")


def _environment(temp=None):
    if os.name=="nt":
        root=os.environ.get("SystemRoot","")
        _need(Path(root).is_absolute(),"Windows runtime unavailable")
        env={"SystemRoot":root,"WINDIR":root,"PATH":str(Path(root)/"System32")}
    else:
        env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8"}
    if temp:
        env.update(TEMP=str(temp),TMP=str(temp),TMPDIR=str(temp))
    return env


def _run_child(argv,raw,timeout,cancel,cwd,env):
    """Direct trusted child only; no inherited credentials, shell, or raw errors."""
    _need(not cancel.is_set(),"intake revoked")
    try:
        p=subprocess.Popen(argv,cwd=str(cwd),env=env,shell=False,
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    except OSError:
        raise IntakeDenied("local parser unavailable") from None
    deadline=time.monotonic()+timeout
    data=bytearray()
    overflow=threading.Event()
    failed=threading.Event()
    # Separate bounded output drain and input writer from the controller.
    # A misbehaving parser cannot make communicate() allocate an unbounded
    # capture, nor block the controller by refusing to read stdin.
    def send():
        try:
            p.stdin.write(raw)
            p.stdin.close()
        except (OSError,ValueError):
            failed.set()
    def receive():
        try:
            while True:
                remaining=_MAX_WIRE-len(data)
                chunk=p.stdout.read1(min(65536,remaining+1))
                if not chunk:break
                if len(chunk)>remaining:
                    overflow.set()
                    break
                data.extend(chunk)
        except (OSError,ValueError):
            failed.set()
    threads=(threading.Thread(target=send,daemon=True),
             threading.Thread(target=receive,daemon=True))
    for th in threads:th.start()
    try:
        while any(th.is_alive() for th in threads) or p.poll() is None:
            _need(not overflow.is_set(),"local parser exceeded output bounds")
            _need(not cancel.is_set() and not failed.is_set(),"local parser failed or revoked")
            remaining=deadline-time.monotonic()
            _need(remaining>0,"local parser deadline exceeded")
            cancel.wait(min(.025,remaining))
        _need(not overflow.is_set(),"local parser exceeded output bounds")
        _need(not cancel.is_set() and not failed.is_set() and
              time.monotonic()<=deadline and p.returncode==0,
              "local parser failed, cancelled or timed out")
        _need(0<len(data)<=_MAX_WIRE,"local parser exceeded output bounds")
        return _decode(bytes(data))
    finally:
        if p.poll() is None:
            try:
                p.kill()
                p.wait(timeout=5)
            except (OSError,subprocess.TimeoutExpired):
                raise IntakeDenied("owned parser cleanup unconfirmed") from None
        for th in threads:th.join(timeout=2)
        _need(not any(th.is_alive() for th in threads),"owned parser I/O cleanup unconfirmed")
        for f in (p.stdin,p.stdout):
            if f is not None and not f.closed:
                f.close()


def _parse_local(mode,format,raw,cancel):
    return _run_child([sys.executable,"-I","-B",str(_SCRIPT),"--worker",mode,format],
                      raw,15,cancel,_SCRIPT.parent,_environment())


@dataclass(frozen=True)
class OcrRuntime:
    executable:Path
    exe_sha256:str
    worker_sha256:str

    def verify(self):
        expected=Path(os.environ.get("SystemRoot",""))/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
        _need(os.name=="nt" and isinstance(self.executable,Path)
              and self.executable==expected and _match(_HASH,self.exe_sha256)
              and _match(_HASH,self.worker_sha256),"invalid reviewed OCR runtime")
        _root(self.executable.parent)
        _need(_sha(_read(self.executable,16*1024*1024,trusted_system_executable=True))==self.exe_sha256
              and _sha(_read(_OCR_SCRIPT,128*1024))==self.worker_sha256,
              "reviewed OCR runtime pin changed")


def _validate_meta(value,format):
    _need(type(value) is dict and set(value)=={"format","width","height","mode"}
          and value["format"]==format and _int(value["width"],1,_MAX_DIM)
          and _int(value["height"],1,_MAX_DIM) and value["width"]*value["height"]<=_MAX_PIXELS
          and value["mode"] in ("RGB","RGBA","L"),"invalid image metadata result")
    return value


def _validate_units(value,kind):
    _need(type(value) is list and len(value)<=_MAX_UNITS,"invalid extracted units")
    _need(all(type(u) is dict and set(u)=={"unit","index","text"} and
              u["unit"]==kind and type(u["index"]) is int and u["index"]==i
              for i,u in enumerate(value,1)),"invalid unit provenance")
    return _units([u["text"] for u in value],kind)


def _normalize_document(value,format):
    engine,unit={"UTF8":("utf8","document"),"PDF":("pypdf","page"),"DOCX":("docx-main-xml","paragraph")}[format]
    _need(type(value) is dict and set(value)=={"engine","units","status"}
          and value["engine"]==engine,"invalid document result identity")
    units=_validate_units(value["units"],unit)
    _need((format!="PDF" or 1<=len(units)<=8) and
          (format!="UTF8" or len(units)==1),"document unit bound exceeded")
    status="complete" if any(u["text"].strip() for u in units) else "no_text"
    _need(value["status"]==status,"document result status mismatch")
    return {"engine":engine,"units":units,"status":status}


def _normalize_ocr(value):
    _need(type(value) is dict and set(value)=={"engine","language","status","lines"}
          and value["engine"]=="windows-media-ocr" and value["language"]=="en-US",
          "invalid OCR result identity")
    units=_units(value["lines"],"line")
    status="complete" if units else "no_text"
    _need(value["status"]==status,"OCR result status mismatch")
    return {"engine":value["engine"],"language":"en-US","status":status,"units":units}


def _recognize(runtime,normalized,cancel):
    runtime.verify()
    with TemporaryDirectory(prefix="satelligence-ocr-") as temp:
        root=Path(temp).resolve(strict=True)
        image=root/"normalized.png"
        with image.open("xb") as f:
            f.write(normalized)
        argv=[str(runtime.executable),"-NoProfile","-NonInteractive","-File",
              str(_OCR_SCRIPT),"-InputPath",str(image)]
        return _normalize_ocr(_run_child(argv,b"",15,cancel,root,_environment(root)))


@dataclass(frozen=True)
class Proposal:
    broker_id:str
    workspace:str
    epoch:str
    request_id:str
    file_id:str
    operation:str
    source_sha256:str


class IntakeBroker:
    """One owner-selected root, one active operation, exact expiring grants."""
    def __init__(self,root,workspace,epoch,files,*,ocr=None,clock=time.monotonic):
        _need(_match(_ID,workspace) and _match(_ID,epoch) and type(files) is dict
              and 1<=len(files)<=16 and all(_match(_ID,k) and type(v) is ApprovedInput
                  for k,v in files.items()) and (ocr is None or type(ocr) is OcrRuntime)
              and callable(clock),"invalid owner intake settings")
        self._root=_root(root)
        s=_unlinked(self._root,True)
        self._root_id=(s.st_dev,s.st_ino)
        self._files=MappingProxyType(dict(files))
        self._workspace,self._epoch=workspace,epoch
        self._ocr,self._clock=ocr,clock
        self._broker=uuid.uuid4().hex
        self._lock=threading.Lock()
        self._cancel=threading.Event()
        self._busy=False
        self._proposals={}
        self._grant=None
        self._attempts=0

    def _active(self):
        _need(not self._cancel.is_set(),"intake session revoked")

    def _known(self,p):
        return type(p) is Proposal and type(p.request_id) is str and self._proposals.get(p.request_id)==p

    def capabilities(self):
        return {"image_metadata":True,"document_text_formats":["UTF8","PDF","DOCX"],
                "ocr_language":"en-US" if self._ocr is not None else None,
                "ocr_configured_not_health_checked":self._ocr is not None,
                "model_vision":False,"external_api":False}

    def propose(self,operation,args):
        with self._lock:
            self._active()
            _need(type(operation) is str and operation in _OPERATIONS
                  and type(args) is dict and set(args)=={"fileId"}
                  and _match(_ID,args["fileId"]) and args["fileId"] in self._files
                  and len(self._proposals)<32,"intake operation or approved file denied")
            a=self._files[args["fileId"]]
            _need(a.format in _OPERATIONS[operation] and
                  (operation!="image.ocr" or self._ocr is not None),"intake capability unavailable")
            p=Proposal(self._broker,self._workspace,self._epoch,uuid.uuid4().hex,
                       args["fileId"],operation,a.sha256)
            self._proposals[p.request_id]=p
            return p

    def preview(self,p):
        with self._lock:
            self._active()
            _need(self._known(p),"unknown intake proposal")
            return {"fileId":p.file_id,"operation":p.operation,"format":self._files[p.file_id].format,
                    "sha256":p.source_sha256,"approval_required":True,"external_api_used":False}

    def approve_from_host(self,p):
        with self._lock:
            self._active()
            _need(not self._busy and self._known(p) and self._attempts<32,"intake approval unavailable")
            token=uuid.uuid4().hex
            self._grant=(token,p,self._clock()+30)
            return token

    def invalidate_from_host(self):
        with self._lock:
            self._cancel.set()
            self._grant=None
            self._proposals.clear()

    def _read_source(self,a):
        st=_unlinked(_root(self._root),True)
        _need((st.st_dev,st.st_ino)==self._root_id,"owner root changed")
        return _source(self._root,a)

    def execute_from_host(self,p,token):
        with self._lock:
            grant,self._grant=self._grant,None
            self._active()
            _need(not self._busy and self._known(p) and grant is not None and
                  type(token) is str and (token,p)==grant[:2] and self._clock()<grant[2]
                  and self._attempts<32,"missing, expired or consumed intake approval")
            del self._proposals[p.request_id]
            self._attempts+=1
            self._busy=True
        try:
            a=self._files[p.file_id]
            raw=self._read_source(a)
            self._active()
            _need(self._clock()<grant[2],"approval expired before parser dispatch")
            if p.operation=="document.extract_text":
                data=_normalize_document(_parse_local("text",a.format,raw,self._cancel),a.format)
            else:
                value=_parse_local("prepare_ocr" if p.operation=="image.ocr" else "metadata",
                                   a.format,raw,self._cancel)
                fields={"engine","metadata"}|({"normalized_png"} if p.operation=="image.ocr" else set())
                _need(type(value) is dict and set(value)==fields and value["engine"]=="pillow",
                      "invalid image parser result")
                meta=_validate_meta(value["metadata"],a.format)
                if p.operation=="image.metadata":
                    data={"engine":"pillow","metadata":meta,"status":"complete"}
                else:
                    _need(type(value["normalized_png"]) is str,"missing normalized OCR pixels")
                    normalized=base64.b64decode(value["normalized_png"],validate=True)
                    _need(0<len(normalized)<=_MAX_SOURCE+65536 and
                          normalized.startswith(b"\x89PNG\r\n\x1a\n"),"invalid normalized OCR image")
                    self._active()
                    _need(self._clock()<grant[2],"approval expired before OCR dispatch")
                    data=_recognize(self._ocr,normalized,self._cancel)
                    data["metadata"]=meta
                    data["normalized_sha256"]=_sha(normalized)
            _need(self._read_source(a)==raw,"approved source changed during intake")
            with self._lock:
                self._active()
                return {"workspaceId":self._workspace,"sessionEpoch":self._epoch,
                        "requestId":p.request_id,"operation":p.operation,
                        "source":{"fileId":p.file_id,"format":a.format,"bytes":len(raw),"sha256":a.sha256},
                        "untrustedData":True,"external_api_used":False,"model_vision_used":False,
                        "data":data}
        except IntakeDenied:
            raise
        except (OSError,ValueError,TypeError,KeyError,OverflowError,RecursionError):
            raise IntakeDenied("local intake failed; no retry") from None
        finally:
            with self._lock:
                self._busy=False


def main():
    if len(sys.argv)!=4 or sys.argv[1]!="--worker":
        return 2
    try:
        raw=sys.stdin.buffer.read(_MAX_SOURCE+1)
        _need(0<len(raw)<=_MAX_SOURCE,"input exceeds bound")
        result=_json(_worker(sys.argv[2],sys.argv[3],raw))
        _need(len(result)+1<=_MAX_WIRE,"worker output exceeds bound")
        sys.stdout.buffer.write(result+b"\n")
        sys.stdout.buffer.flush()
        return 0
    except Exception:
        # No parser diagnostics or source contents on failure.
        return 1


if __name__=="__main__":
    raise SystemExit(main())
