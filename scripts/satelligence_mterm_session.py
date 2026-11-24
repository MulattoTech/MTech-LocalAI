"""Slice 14B experimental bounded diagnostic batch, not a production dispatcher.

Every dispatch retains full content hashing and current capability/catalog
checks. Only initialize and child ownership are reused. Results are withheld
until clean EOF, final verification and host publication. No assumption that a
mutable installation is immutable, no cached authorization, no model tools.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import os
import threading
import time
import uuid

import satelligence_mterm_readonly as m


def parallel_runtime_fingerprint(root, workers=4):
    """Compute the identical v1 fingerprint; no timestamp/hash cache.

    Same traversal, bounds, link checks, and checked full-byte hash per file.
    At most four hashing threads, deterministic ordered digest reduction.
    This does not turn the trusted local tree into an OS sandbox.
    """
    m._need(type(workers) is int and 1 <= workers <= 4, "invalid hash worker count")
    if workers == 1:
        return m.runtime_fingerprint(root)
    root = m._canonical_dir(Path(root))
    h = hashlib.sha256(b"satelligence-mterm-runtime-v1\0")
    count = total = directories = 0

    def on_error(_):
        raise m.ToolDenied("installation inventory unavailable")

    def hash_item(item):
        p, rel, size = item
        digest = m.sha256_file(p, maximum=min(m._MAX_TREE_BYTES, size), single_link=True)
        return m._canonical(["file", rel, size, digest])+b"\n"

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for directory, dirs, files in os.walk(root, topdown=True, followlinks=False,
                                              onerror=on_error):
            here = Path(directory)
            m._unlinked(here, directory=True)
            dirs.sort(); files.sort()
            for name in dirs:
                directories += 1
                m._need(directories <= m._MAX_TREE_FILES, "installation directory budget exceeded")
                m._unlinked(here/name, directory=True)
                h.update(m._canonical(["directory", (here/name).relative_to(root).as_posix()])+b"\n")
            # Bound the pending jobs, and preserve the v1 ordering.
            items = []
            for name in files:
                p = here/name
                st = m._unlinked(p, single_link=True)
                count += 1; total += st.st_size
                m._need(count <= m._MAX_TREE_FILES and total <= m._MAX_TREE_BYTES,
                        "installation inventory exceeds budget")
                items.append((p, p.relative_to(root).as_posix(), st.st_size))
                if len(items) == 32:
                    for piece in pool.map(hash_item, items):
                        h.update(piece)
                    items.clear()
            for piece in pool.map(hash_item, items):
                h.update(piece)
    m._need(count > 0, "empty installation")
    return h.hexdigest()


def verify_installation(installation, workers):
    if workers == 1:
        return installation.verify()
    # Same pinned executable and tree verification contract as Installation.
    m._need(type(installation) is m.Installation and
            isinstance(installation.node, Path) and installation.node.is_absolute() and
            installation.node.name.lower() in ("node","node.exe") and
            m._match(m._HEX,installation.node_sha256) and m._match(m._HEX,installation.runtime_sha256),
            "invalid owner installation pins")
    try:
        m._need(installation.node.resolve(strict=True)==installation.node, "noncanonical Node path")
        m._canonical_dir(installation.node.parent)
    except OSError:
        raise m.ToolDenied("Node runtime unavailable") from None
    root=m._canonical_dir(installation.install_root)
    m._need(m.sha256_file(installation.node)==installation.node_sha256,"Node runtime pin mismatch")
    m._need(parallel_runtime_fingerprint(root,workers)==installation.runtime_sha256,
            "CLI installation pin mismatch")
    entry=root/"bin"/"mterm-cli.js"
    m._unlinked(entry,single_link=True)
    return entry


class _HandshakeView:
    """Reuse only the initialize exchange of one owned, live child.

    Invoke the original strict handshake validator every time. Its listing
    and capability RPCs are never cached, so schema/root/permission drift is
    checked at every dispatch. No independent provider/child is substituted.
    """
    def __init__(self,rpc):
        self.rpc=rpc
        self.initial=None
        self.initial_params=None
        self.notified=False

    def call(self,method,params):
        if method=="initialize":
            if self.initial is None:
                self.initial=self.rpc.call(method,params)
                self.initial_params=m._canonical(params)
            else:
                m._need(m._canonical(params)==self.initial_params,
                        "MCP initialization contract changed")
            return self.initial
        m._need(method=="tools/list","unexpected handshake operation")
        return self.rpc.call(method,params)

    def send(self,value):
        m._need(value=={"jsonrpc":"2.0","method":"notifications/initialized"},
                "unexpected initialization notification")
        if not self.notified:
            self.rpc.send(value)
            self.notified=True

    def tool(self,name,args):
        m._need(name=="mterm_capabilities" and args=={},"unexpected handshake tool")
        return self.rpc.tool(name,args)


class DiagnosticBatch:
    """Explicit host-only, one workspace/epoch, maximum five diagnostics.

    Start on the first authorized stage; at most 30 seconds total lifetime.
    Each stage consumes an exact 30-second grant and fully verifies the
    installation. Stage acknowledgements contain no diagnostic values.
    finish_from_host closes the owned process, verifies the runtime again,
    and publishes the batch only if every check passed. No retry or fallback.
    """
    def __init__(self,installation,root,workspace,epoch,*,workers=1,
                 lifetime_seconds=30,timeout_seconds=15,clock=time.monotonic):
        m._need(type(installation) is m.Installation and m._match(m._ID,workspace)
                and m._match(m._ID,epoch) and type(workers) is int and 1<=workers<=4
                and type(lifetime_seconds) in (int,float) and 1<=lifetime_seconds<=30
                and type(timeout_seconds) in (int,float) and 1<=timeout_seconds<=15
                and callable(clock),"invalid diagnostic batch configuration")
        self._install=installation
        self._root=m._canonical_dir(Path(root))
        install=m._canonical_dir(installation.install_root)
        m._need(not self._root.is_relative_to(install) and not install.is_relative_to(self._root),
                "workspace and CLI installation must be separate")
        st=m._unlinked(self._root,directory=True)
        self._root_id=(st.st_dev,st.st_ino)
        self._workspace,self._epoch=workspace,epoch
        self._broker=uuid.uuid4().hex
        self._workers,self._lifetime,self._timeout,self._clock=workers,lifetime_seconds,timeout_seconds,clock
        self._lock=threading.Lock()
        self._cancel=threading.Event()
        self._busy=False
        self._proposals={}
        self._grant=None
        self._rpc=None
        self._view=None
        self._timer=None
        self._deadline=None
        self._staged=[]
        self._cleanup_failed=False

    def __enter__(self): return self

    def __exit__(self,*_): self.invalidate()

    def _active(self):
        m._need(not self._cancel.is_set() and not self._cleanup_failed and
                (self._deadline is None or time.monotonic()<self._deadline),
                "diagnostic batch revoked or expired")

    def _root_check(self):
        r=m._canonical_dir(self._root)
        s=m._unlinked(r,directory=True)
        m._need((s.st_dev,s.st_ino)==self._root_id,"workspace root identity changed")

    def _known(self,p):
        return type(p) is m.Proposal and type(p.request_id) is str and self._proposals.get(p.request_id)==p

    def propose(self,name,args):
        with self._lock:
            self._active()
            m._need(not self._busy and len(self._staged)<5 and len(self._proposals)<8 and
                    name=="system.info" and type(args) is dict and not args,
                    "only bounded system.info proposals are supported")
            p=m.Proposal(self._broker,self._workspace,self._epoch,uuid.uuid4().hex,name,None)
            self._proposals[p.request_id]=p
            return p

    def approve_from_host(self,p):
        with self._lock:
            self._active()
            m._need(not self._busy and self._known(p),"unknown or inactive diagnostic proposal")
            g=uuid.uuid4().hex
            self._grant=(g,p,self._clock()+30)
            return g

    def _close(self,rpc):
        if rpc is not None:
            try: rpc.close()
            except BaseException:
                with self._lock:self._cleanup_failed=True
                raise

    def invalidate(self):
        rpc=None
        with self._lock:
            self._cancel.set()
            self._grant=None;self._proposals.clear();self._staged.clear()
            if self._timer is not None:self._timer.cancel()
            if not self._busy:
                rpc,self._rpc=self._rpc,None
                self._view=None
        self._close(rpc)

    def _expire(self):
        try:self.invalidate()
        except Exception:
            # Never publish after an uncertain cleanup. Host may inspect.
            with self._lock:self._cleanup_failed=True

    def _failed_operation(self):
        self.invalidate()
        rpc=None
        with self._lock:
            rpc,self._rpc=self._rpc,None
            self._view=None
        self._close(rpc)

    def _stage(self,p,grant):
        entry=verify_installation(self._install,self._workers)
        self._root_check()
        self._active()
        m._need(self._clock()<grant[2],"diagnostic approval expired before dispatch")
        if self._rpc is None:
            self._rpc=m._Rpc(self._install,entry,self._root,self._timeout,self._cancel)
            self._view=_HandshakeView(self._rpc)
        rpc=self._rpc
        rpc.deadline=min(self._deadline,time.monotonic()+self._timeout)
        m._need(rpc.p.poll() is None and rpc._queue.empty(),"owned MCP child unavailable or unexpected output")
        m._handshake(self._view,self._root,"mterm_system_info")
        self._active()
        m._need(self._clock()<grant[2],"diagnostic approval expired before dispatch")
        data=m._system_data(rpc.tool("mterm_system_info",{}))
        self._root_check()
        self._active()
        m._need(self._clock()<grant[2],"diagnostic approval expired before staging")
        return {"workspaceId":self._workspace,"sessionEpoch":self._epoch,
                "requestId":p.request_id,"tool":"system.info","status":"complete",
                "untrustedData":True,"external_api_used":False,"data":data}

    def stage_from_host(self,p,token):
        with self._lock:
            grant,self._grant=self._grant,None
            self._active()
            m._need(not self._busy and len(self._staged)<5 and self._known(p) and
                    grant is not None and type(token) is str and (token,p)==grant[:2] and
                    self._clock()<grant[2],"missing, expired, consumed or mismatched diagnostic approval")
            del self._proposals[p.request_id]
            self._busy=True
            if self._deadline is None:
                self._deadline=time.monotonic()+self._lifetime
                self._timer=threading.Timer(self._lifetime,self._expire)
                self._timer.daemon=True; self._timer.start()
        try:
            row=self._stage(p,grant)
            with self._lock:
                self._active()
                self._staged.append(row)
                return {"requestId":p.request_id,"status":"staged_not_published",
                        "count":len(self._staged)}
        except BaseException as exc:
            self._failed_operation()
            if isinstance(exc,m.ToolDenied):raise
            if isinstance(exc,(OSError,ValueError,TypeError,KeyError,OverflowError,RecursionError)):
                raise m.ToolDenied("diagnostic batch failed; no retry") from None
            raise
        finally:
            # If invalidation arrived after staging, close even if the
            # invalidator saw busy=True and left cleanup to this thread.
            rpc=None
            with self._lock:
                self._busy=False
                if self._cancel.is_set():
                    rpc,self._rpc=self._rpc,None
                    self._view=None
            self._close(rpc)

    def finish_from_host(self):
        with self._lock:
            self._active()
            m._need(not self._busy and bool(self._staged) and self._rpc is not None,
                    "no complete diagnostic batch to publish")
            self._busy=True
            self._grant=None;self._proposals.clear()
        try:
            rpc=self._rpc
            rpc.deadline=min(self._deadline,time.monotonic()+self._timeout)
            rpc.finish()
            # Keep the original clean-exit criterion for every result, and
            # strengthen the batch with final full content verification.
            self._close(rpc)
            with self._lock:
                self._rpc=None;self._view=None
            verify_installation(self._install,self._workers)
            self._root_check()
            with self._lock:
                self._active()
                rows=tuple(self._staged)
                self._staged.clear()
                self._cancel.set()
                if self._timer is not None:self._timer.cancel()
                return rows
        except BaseException as exc:
            self._failed_operation()
            if isinstance(exc,m.ToolDenied):raise
            if isinstance(exc,(OSError,ValueError,TypeError,KeyError,OverflowError,RecursionError)):
                raise m.ToolDenied("diagnostic batch not published") from None
            raise
        finally:
            with self._lock:self._busy=False
