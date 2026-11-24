"""Slice 06: narrow, owner-authorized read-only MTerm-CLI MCP bridge.

The host owns installation pins, workspace root, approved file IDs and grants.
A model may propose an operation but may never approve it, select a process,
supply paths, or consume a grant directly. No inference or external API.
Not an OS sandbox; trusted same-user runtime and filesystem are prerequisites.
"""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
import hashlib
import json
import os
import queue
import re
import stat
import subprocess
import threading
import time
import uuid


class ToolDenied(RuntimeError):
    """Sanitized denial; provider-controlled output is never included."""


def _need(condition, reason):
    if not condition:
        raise ToolDenied(reason)


_ID = re.compile(r"[A-Za-z0-9_-]{1,96}", re.ASCII)
_HEX = re.compile(r"[0-9a-f]{64}", re.ASCII)
_SEG = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9._-]{0,119}", re.ASCII)
_DEVICE = re.compile(r"(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)", re.I)
_MAX_FILE = 16384
_MAX_FRAME = 2097152
_MAX_STREAM = 4194304
_MAX_TREE_FILES = 20000
_MAX_TREE_BYTES = 512*1024*1024
_VERSION = "0.0.1-preview.1"
_PROTOCOL = "2025-11-25"
_SCHEMA = "https://json-schema.org/draft/2020-12/schema"


def _match(pattern, value):
    return type(value) is str and pattern.fullmatch(value) is not None


def _int(value, low, high):
    return type(value) is int and low <= value <= high


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        _need(key not in result, "duplicate MCP JSON member")
        result[key] = value
    return result


def _nonfinite(_):
    raise ToolDenied("nonfinite MCP JSON value")


def _decode(raw):
    try:
        return json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=_pairs,
                          parse_constant=_nonfinite)
    except (ValueError, UnicodeError, RecursionError, OverflowError):
        raise ToolDenied("invalid MCP JSON") from None


def _unlinked(path, *, directory=False, single_link=False):
    try:
        s = path.lstat()
        _need(not stat.S_ISLNK(s.st_mode) and not
              (getattr(s, "st_file_attributes", 0) &
               getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)),
              "linked or reparse path denied")
        _need(stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode),
              "unexpected local file type")
        if single_link and not directory:
            _need(s.st_nlink == 1, "multiply linked file denied")
        return s
    except OSError:
        raise ToolDenied("local path unavailable") from None


def _canonical_dir(value):
    _need(isinstance(value, Path) and value.is_absolute(), "absolute owner root required")
    try:
        resolved = value.resolve(strict=True)
        _need(os.path.normcase(str(resolved)) == os.path.normcase(str(value)),
              "owner root must be canonical")
        for p in (resolved, *resolved.parents):
            _unlinked(p, directory=True)
        return resolved
    except OSError:
        raise ToolDenied("owner root unavailable") from None


def _identity(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_nlink)


def sha256_file(path, *, maximum=256*1024*1024, single_link=False):
    p = Path(path)
    before = _unlinked(p, single_link=single_link)
    _need(0 <= before.st_size <= maximum, "local file exceeds pinning bound")
    h = hashlib.sha256()
    total = 0
    try:
        with p.open("rb") as f:
            _need(_identity(os.fstat(f.fileno())) == _identity(before), "local file changed")
            while True:
                block = f.read(1024*1024)
                if not block:
                    break
                total += len(block)
                _need(total <= maximum, "local file exceeds pinning bound")
                h.update(block)
            _need(total == before.st_size and _identity(os.fstat(f.fileno())) == _identity(before),
                  "local file changed")
        _need(_identity(_unlinked(p, single_link=single_link)) == _identity(before),
              "local file changed")
    except OSError:
        raise ToolDenied("local file unavailable") from None
    return h.hexdigest()


def runtime_fingerprint(root):
    """Digest all staged installation files, not an automatic trust/enrollment step."""
    root = _canonical_dir(Path(root))
    h = hashlib.sha256(b"satelligence-mterm-runtime-v1\0")
    count = total = directories = 0

    def on_error(_):
        raise ToolDenied("installation inventory unavailable")

    for directory, dirs, files in os.walk(root, topdown=True, followlinks=False,
                                         onerror=on_error):
        here = Path(directory)
        _unlinked(here, directory=True)
        dirs.sort()
        files.sort()
        for name in dirs:
            directories += 1
            _need(directories <= _MAX_TREE_FILES, "installation directory budget exceeded")
            _unlinked(here/name, directory=True)
            h.update(_canonical(["directory",(here/name).relative_to(root).as_posix()])+b"\n")
        for name in files:
            p = here/name
            st = _unlinked(p, single_link=True)
            count += 1
            total += st.st_size
            _need(count <= _MAX_TREE_FILES and total <= _MAX_TREE_BYTES,
                  "installation inventory exceeds budget")
            digest = sha256_file(p, maximum=min(_MAX_TREE_BYTES, st.st_size), single_link=True)
            h.update(_canonical(["file",p.relative_to(root).as_posix(),st.st_size,digest])+b"\n")
    _need(count > 0, "empty installation")
    return h.hexdigest()


@dataclass(frozen=True)
class Installation:
    node: Path
    node_sha256: str
    install_root: Path
    runtime_sha256: str

    def verify(self):
        _need(isinstance(self.node, Path) and self.node.is_absolute() and
              self.node.name.lower() in ("node", "node.exe") and
              _match(_HEX,self.node_sha256) and _match(_HEX,self.runtime_sha256),
              "invalid owner installation pins")
        try:
            _need(self.node.resolve(strict=True) == self.node, "noncanonical Node path")
            _canonical_dir(self.node.parent)
        except OSError:
            raise ToolDenied("Node runtime unavailable") from None
        root = _canonical_dir(self.install_root)
        _need(sha256_file(self.node) == self.node_sha256, "Node runtime pin mismatch")
        _need(runtime_fingerprint(root) == self.runtime_sha256, "CLI installation pin mismatch")
        entry = root/"bin"/"mterm-cli.js"
        _unlinked(entry, single_link=True)
        return entry


@dataclass(frozen=True)
class ApprovedFile:
    relative_path: str
    sha256: str

    def __post_init__(self):
        p = self.relative_path
        _need(type(p) is str and len(p) <= 512 and _match(_HEX, self.sha256),
              "invalid owner-approved file")
        parts = p.split("/")
        _need(all(_match(_SEG,x) and not x.endswith(".") and not _DEVICE.match(x)
                  for x in parts) and Path(p).suffix.lower() in (".txt",".md",".json"),
              "unsupported owner-approved relative text path")


def _approved_bytes(root, approved):
    _canonical_dir(root)
    p = root
    for part in approved.relative_path.split("/")[:-1]:
        p /= part
        _unlinked(p, directory=True)
    p /= approved.relative_path.split("/")[-1]
    before = _unlinked(p, single_link=True)
    _need(before.st_size <= _MAX_FILE, "approved file exceeds text limit")
    try:
        with p.open("rb") as f:
            _need(_identity(os.fstat(f.fileno())) == _identity(before), "approved file changed")
            raw = f.read(_MAX_FILE+1)
            _need(_identity(os.fstat(f.fileno())) == _identity(before), "approved file changed")
        _need(_identity(_unlinked(p,single_link=True)) == _identity(before) and
              len(raw) == before.st_size and len(raw) <= _MAX_FILE and
              hashlib.sha256(raw).hexdigest() == approved.sha256,
              "approved file pin mismatch")
        text = raw.decode("utf-8","strict")
        _need("\0" not in text and not text.startswith("\ufeff"), "unsupported text encoding")
        return raw, text
    except (OSError, UnicodeError):
        raise ToolDenied("approved file unavailable or invalid UTF-8") from None


def _schema(properties, required=()):
    result = {"type":"object","$schema":_SCHEMA,"properties":properties,
              "additionalProperties":False}
    if required:
        result["required"] = list(required)
    return result


_PATH = {"type":"string","minLength":1,"maxLength":4096}
TOOL_SCHEMAS = {
    "mterm_capabilities":_schema({}),
    "mterm_system_info":_schema({}),
    "mterm_file_info":_schema({"path":dict(_PATH)},("path",)),
    "mterm_read_file":_schema({"path":dict(_PATH),
        "offset":{"default":0,"type":"integer","minimum":0,"maximum":1000000},
        "length":{"type":"integer","minimum":1,"maximum":1000000}},("path",)),
}
_PUBLIC = MappingProxyType({"system.info":"mterm_system_info",
                            "workspace.file_info":"mterm_file_info",
                            "workspace.read_text":"mterm_read_file"})


def _environment():
    # Do not inherit NODE_OPTIONS/NODE_PATH, proxy, API, authentication or
    # app-profile variables. Windows requires its own system root.
    if os.name == "nt":
        system = os.environ.get("SystemRoot","")
        _need(bool(system) and Path(system).is_absolute(), "Windows system root unavailable")
        return {"SystemRoot":system,"WINDIR":system,"PATH":str(Path(system)/"System32")}
    return {"PATH":"/usr/bin:/bin","LANG":"C.UTF-8"}


class _Rpc:
    """Private bounded sequential stdio exchange with one direct trusted child."""
    def __init__(self, installation, entry, root, timeout, cancelled):
        self.deadline = time.monotonic()+timeout
        self.cancelled = cancelled
        self._queue = queue.Queue(maxsize=4)
        self._overflow = threading.Event()
        self._next = 0
        try:
            self.p = subprocess.Popen([str(installation.node),str(entry),"mcp","--stdio",
                                       "--root",str(root)], shell=False,
                                      cwd=str(installation.install_root),env=_environment(),
                                      stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL,
                                      creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        except OSError:
            raise ToolDenied("trusted CLI could not start") from None
        self.reader = threading.Thread(target=self._read,daemon=True)
        self.reader.start()

    def _put(self, value):
        try:
            self._queue.put_nowait(value)
            return True
        except queue.Full:
            self._overflow.set()
            return False

    def _read(self):
        total = 0
        try:
            while True:
                raw = self.p.stdout.readline(_MAX_FRAME+1)
                if not raw:
                    self._put(None)
                    return
                total += len(raw)
                if len(raw)>_MAX_FRAME or total>_MAX_STREAM or not raw.endswith(b"\n"):
                    self._overflow.set()
                    return
                if not self._put(raw):
                    return
        except (OSError,ValueError):
            self._overflow.set()

    def _remaining(self):
        _need(not self.cancelled.is_set(), "local tool cancelled or revoked")
        _need(not self._overflow.is_set(), "MCP output bound or framing failure")
        remaining = self.deadline-time.monotonic()
        _need(remaining>0, "local tool timed out")
        return remaining

    def _receive(self):
        while True:
            wait = min(.05,self._remaining())
            try:
                v = self._queue.get(timeout=wait)
                self._remaining()
                return v
            except queue.Empty:
                continue

    def send(self, value):
        self._remaining()
        payload = _canonical(value)+b"\n"
        _need(len(payload)<=4096,"MCP request exceeds bound")
        try:
            self.p.stdin.write(payload)
            self.p.stdin.flush()
        except (OSError,ValueError):
            raise ToolDenied("MCP input unavailable") from None

    def call(self,method,params):
        self._next += 1
        self.send({"jsonrpc":"2.0","id":self._next,"method":method,"params":params})
        raw = self._receive()
        _need(raw is not None,"MCP child exited before response")
        response = _decode(raw)
        _need(type(response) is dict and set(response)=={"jsonrpc","id","result"} and
              response["jsonrpc"]=="2.0" and type(response["id"]) is int and
              response["id"]==self._next and type(response["result"]) is dict,
              "unexpected MCP response")
        return response["result"]

    def tool(self,name,args):
        result = self.call("tools/call",{"name":name,"arguments":args})
        _need(result.get("isError") is False and type(result.get("structuredContent")) is dict,
              "MTerm tool denied or returned invalid result")
        return result["structuredContent"]

    def finish(self):
        try:
            self.p.stdin.close()
        except OSError:
            raise ToolDenied("MCP input close failed") from None
        _need(self._receive() is None,"unexpected trailing MCP output")
        try:
            _need(self.p.wait(timeout=self._remaining())==0,"MCP child failed")
        except subprocess.TimeoutExpired:
            raise ToolDenied("MCP child shutdown timed out") from None

    def close(self):
        if self.p.poll() is None:
            self.p.kill()
        try:
            self.p.wait(timeout=3)
        except subprocess.TimeoutExpired:
            raise ToolDenied("owned CLI child cleanup unconfirmed") from None
        self.reader.join(timeout=1)
        if self.reader.is_alive():
            raise ToolDenied("owned CLI output cleanup unconfirmed")
        for stream in (self.p.stdin,self.p.stdout):
            if not stream.closed:
                stream.close()


def _handshake(rpc,root,tool):
    init=rpc.call("initialize",{"protocolVersion":_PROTOCOL,"capabilities":{},
                                "clientInfo":{"name":"satelligence-readonly","version":"0.1"}})
    _need(init.get("protocolVersion")==_PROTOCOL and
          init.get("serverInfo")=={"name":"mterm-cli","version":_VERSION} and
          type(init.get("capabilities")) is dict and
          "tools" in init["capabilities"],"MCP identity or protocol mismatch")
    rpc.send({"jsonrpc":"2.0","method":"notifications/initialized"})
    listing=rpc.call("tools/list",{})
    tools=listing.get("tools")
    _need(not listing.get("nextCursor") and type(tools) is list and len(tools)<=256,
          "unexpected MCP tool catalog")
    catalog={}
    for item in tools:
        _need(type(item) is dict and type(item.get("name")) is str and
              item["name"] not in catalog,"invalid or duplicate MCP tool")
        catalog[item["name"]]=item
    for name in ("mterm_capabilities",tool):
        item=catalog.get(name)
        _need(type(item) is dict and item.get("inputSchema")==TOOL_SCHEMAS[name],
              "MTerm tool schema drift")
        hints=item.get("annotations")
        _need(type(hints) is dict and hints.get("readOnlyHint") is True and
              hints.get("destructiveHint") is False and hints.get("openWorldHint") is False,
              "MTerm tool annotations mismatch")
    cap=rpc.tool("mterm_capabilities",{})
    _need(cap.get("product")=="MTerm-CLI" and cap.get("version")==_VERSION and
          cap.get("transport")=="stdio","MTerm capabilities identity mismatch")
    for field in ("writeEnabled","executionEnabled","configWriteEnabled",
                  "networkListener","remoteWebRelay"):
        _need(cap.get(field) is False,"MTerm host is not read-only local stdio")
    for key, fields in (("isolation",("enabled","configured")),
                        ("optionalPacks",("configured",)),
                        ("desktopCommanderCompatibility",("enabled",))):
        _need(type(cap.get(key)) is dict and all(cap[key].get(f) is False for f in fields),
              "unexpected MTerm execution or compatibility mode")
    def same(value):
        return type(value) is str and os.path.normcase(value)==os.path.normcase(str(root))
    _need(same(cap.get("root")) and all(type(cap.get(field)) is list and
          len(cap[field])==1 and same(cap[field][0]) for field in ("ownerRoots","effectiveRoots")),
          "MTerm root mismatch")


def _system_data(value):
    fields={"platform","architecture","node","release","logicalCpus","totalMemoryBytes"}
    _need(set(value)==fields and value["platform"] in ("win32","linux","darwin") and
          value["architecture"] in ("x64","arm64","ia32","arm","ppc64","s390x","riscv64") and
          _match(re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+(?:[-+][A-Za-z0-9._+-]{1,80})?"),value["node"]) and
          _match(re.compile(r"[A-Za-z0-9._+-]{1,128}"),value["release"]) and
          _int(value["logicalCpus"],1,65536) and
          _int(value["totalMemoryBytes"],1,2**60),"invalid system information")
    return dict(value)


def _file_data(name,value,approved,file_id,raw,expected):
    common=value.get("path")==approved.relative_path and _int(value.get("bytes"),0,_MAX_FILE) and value["bytes"]==len(raw)
    _need(common,"approved file result mismatch")
    result={"fileId":file_id,"bytes":len(raw),"sha256":approved.sha256}
    if name=="workspace.file_info":
        _need(set(value)=={"path","file","directory","bytes","modifiedAt"} and
              value.get("file") is True and value.get("directory") is False and
              _match(re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z"),value.get("modifiedAt")),
              "invalid file metadata")
        result["modifiedAt"]=value["modifiedAt"]
    else:
        _need(set(value)=={"path","bytes","version","text","totalLines","nextOffset"} and
              value.get("version")==approved.sha256 and value.get("text")==expected and
              type(value.get("totalLines")) is int and value["totalLines"]==len(expected.split("\n")) and
              value.get("nextOffset") is None,"approved text result mismatch")
        result["text"]=expected
    return result


@dataclass(frozen=True)
class Proposal:
    broker_id: str
    workspace_id: str
    epoch: str
    request_id: str
    name: str
    file_id: str | None


class ReadOnlyBridge:
    """One host-created workspace/session, one outstanding approval and one call.

    This is a host API, not a model tool registration. The model may provide
    name/arguments for propose(); host code alone calls approve_from_host()
    and execute(). Invalidation revokes queued grants and suppresses late data.
    """
    def __init__(self,installation,root,workspace_id,epoch,approved_files=None,
                 *,timeout_seconds=10,clock=time.monotonic):
        _need(type(installation) is Installation and _match(_ID,workspace_id) and
              _match(_ID,epoch) and type(timeout_seconds) in (int,float) and
              1<=timeout_seconds<=30 and callable(clock),"invalid host bridge settings")
        self._installation=installation
        self._root=_canonical_dir(Path(root))
        install_root=_canonical_dir(installation.install_root)
        _need(not self._root.is_relative_to(install_root) and
              not install_root.is_relative_to(self._root),"workspace and CLI installation must be separate")
        files={} if approved_files is None else approved_files
        _need(type(files) is dict and len(files)<=16 and all(
              _match(_ID,k) and type(v) is ApprovedFile for k,v in files.items()),
              "invalid approved file catalog")
        self._files=MappingProxyType(dict(files))
        self._workspace,self._epoch=workspace_id,epoch
        self._broker=uuid.uuid4().hex
        self._timeout,self._clock=timeout_seconds,clock
        self._lock=threading.Lock()
        self._cancel=threading.Event()
        self._proposals=OrderedDict()
        self._grant=None
        self._busy=False

    def propose(self,name,args):
        with self._lock:
            _need(not self._cancel.is_set(),"workspace session revoked")
            _need(type(name) is str and name in _PUBLIC and type(args) is dict,
                  "tool is not in read-only allowlist")
            if name=="system.info":
                _need(not args,"system.info takes no arguments")
                fid=None
            else:
                _need(set(args)=={"fileId"} and _match(_ID,args["fileId"]) and args["fileId"] in self._files,
                      "only owner-approved file IDs are allowed")
                fid=args["fileId"]
            p=Proposal(self._broker,self._workspace,self._epoch,uuid.uuid4().hex,name,fid)
            self._proposals[p.request_id]=p
            while len(self._proposals)>32:
                self._proposals.popitem(last=False)
            return p

    def _known(self,p):
        return type(p) is Proposal and type(p.request_id) is str and self._proposals.get(p.request_id)==p

    def approve_from_host(self,p):
        with self._lock:
            _need(not self._cancel.is_set() and not self._busy and self._known(p),
                  "unknown or inactive proposal")
            token=uuid.uuid4().hex
            self._grant=(token,p,self._clock()+30)
            return token

    def invalidate(self):
        with self._lock:
            self._cancel.set()
            self._grant=None
            self._proposals.clear()

    def execute(self,p,token):
        with self._lock:
            grant,self._grant=self._grant,None
            _need(not self._cancel.is_set() and not self._busy and self._known(p) and
                  grant is not None and type(token) is str and
                  (token,p)==grant[:2] and self._clock()<grant[2],
                  "missing, expired, consumed or mismatched owner grant")
            self._busy=True
        try:
            entry=self._installation.verify()
            _need(not self._cancel.is_set() and self._clock()<grant[2],
                  "owner grant expired or revoked before dispatch")
            _canonical_dir(self._root)
            approved=self._files[p.file_id] if p.file_id is not None else None
            raw=expected=None
            args={}
            if approved:
                raw,expected=_approved_bytes(self._root,approved)
                args={"path":approved.relative_path}
            rpc=_Rpc(self._installation,entry,self._root,self._timeout,self._cancel)
            try:
                native=_PUBLIC[p.name]
                _handshake(rpc,self._root,native)
                _need(not self._cancel.is_set() and self._clock()<grant[2],
                      "owner grant expired or revoked before tool dispatch")
                value=rpc.tool(native,args)
                rpc.finish()
            finally:
                rpc.close()
            if approved:
                after,_=_approved_bytes(self._root,approved)
                _need(after==raw,"approved file changed during call")
                data=_file_data(p.name,value,approved,p.file_id,raw,expected)
            else:
                data=_system_data(value)
            with self._lock:
                _need(not self._cancel.is_set(),"workspace session revoked")
                return {"workspaceId":self._workspace,"sessionEpoch":self._epoch,
                        "requestId":p.request_id,"tool":p.name,"status":"complete",
                        "untrustedData":True,"external_api_used":False,"data":data}
        except ToolDenied:
            raise
        except (OSError,ValueError,TypeError,KeyError,OverflowError,RecursionError):
            raise ToolDenied("local read-only tool failed") from None
        finally:
            with self._lock:
                self._busy=False
