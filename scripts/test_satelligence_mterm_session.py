"""Slice 14B tests: real synthetic stdio child, no model or remote calls."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import os
import shutil
import threading
import time
import unittest

import satelligence_mterm_readonly as m
import satelligence_mterm_session as s
from test_satelligence_mterm_readonly import FIXTURE

class BatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.node=Path(os.environ.get("SATELLIGENCE_TEST_NODE") or shutil.which("node")).resolve(strict=True)
        cls.node_pin=m.sha256_file(cls.node)

    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.base=Path(self.tmp.name).resolve()
        self.root=self.base/"workspace";self.root.mkdir()
        self.install=self.base/"cli";(self.install/"bin").mkdir(parents=True)
        self.entry=self.install/"bin"/"mterm-cli.js"
        self.batches=[]
    def tearDown(self):
        try:
            for b in self.batches:b.invalidate()
        finally:self.tmp.cleanup()
    def make(self,mode="normal",**kw):
        source=FIXTURE.replace("__MODE__",json.dumps(mode)).replace("__SCHEMAS__",json.dumps(m.TOOL_SCHEMAS))
        source=source.replace("if(++count!==1)process.exit(14);","++count;")
        source=source.replace("if(mode==='schema')","if(mode==='schema'||(mode==='schema2'&&count===1))")
        source=source.replace("writeEnabled:mode==='unsafe'","writeEnabled:mode==='unsafe'||(mode==='unsafe2'&&count===1)")
        source=source.replace("if(mode==='wrongid')","if(mode==='wrongid'||(mode==='wrongid2'&&count===2))")
        source=source.replace("if(mode==='hang')","if(mode==='hang'||(mode==='hang2'&&count===2))")
        source=source.replace("rl.on('close',()=>process.exit(0));","rl.on('close',()=>process.exit(mode==='badexit'?9:0));")
        self.entry.write_text(source,encoding="utf-8")
        pin=m.runtime_fingerprint(self.install)
        b=s.DiagnosticBatch(m.Installation(self.node,self.node_pin,self.install,pin),
                             self.root,"ws","epoch",**kw)
        self.batches.append(b)
        return b
    def stage(self,b):
        p=b.propose("system.info",{})
        return b.stage_from_host(p,b.approve_from_host(p))

    def test_same_child_and_full_checks_before_every_call_and_publish(self):
        b=self.make()
        with patch.object(s,"verify_installation",wraps=s.verify_installation) as verify:
            a=self.stage(b);child=b._rpc.p
            self.assertEqual(a["status"],"staged_not_published")
            self.assertNotIn("data",a)
            self.stage(b);self.stage(b)
            self.assertIs(b._rpc.p,child)
            self.assertEqual(verify.call_count,3)
            rows=b.finish_from_host()
            self.assertEqual(verify.call_count,4)
        self.assertEqual(child.returncode,0)
        self.assertEqual(len(rows),3)
        self.assertEqual(len({r["requestId"] for r in rows}),3)
        self.assertTrue(all(r["data"]["logicalCpus"]==16 and r["external_api_used"] is False for r in rows))
        with self.assertRaises(m.ToolDenied):b.finish_from_host()

    def test_parallel_hash_identical_and_no_timestamp_shortcut(self):
        (self.install/"nested").mkdir()
        (self.install/"nested"/"a.txt").write_bytes(b"alpha")
        for i in range(40):(self.install/f"f{i:02}.txt").write_bytes(str(i).encode())
        b=self.make(workers=4)
        old=m.runtime_fingerprint(self.install)
        self.assertEqual(s.parallel_runtime_fingerprint(self.install,2),old)
        self.assertEqual(s.parallel_runtime_fingerprint(self.install,4),old)
        self.stage(b)
        p=self.install/"nested"/"a.txt";st=p.stat()
        p.write_bytes(b"omega");os.utime(p,ns=(st.st_atime_ns,st.st_mtime_ns))
        self.assertNotEqual(s.parallel_runtime_fingerprint(self.install,4),old)
        child=b._rpc.p
        with self.assertRaises(m.ToolDenied):self.stage(b)
        self.assertIsNotNone(child.poll())
        with self.assertRaises(m.ToolDenied):b.finish_from_host()

    def test_link_rejected_parallel(self):
        b=self.make(workers=4)
        link=self.install/"alias.js";os.link(self.entry,link)
        try:
            with self.assertRaises(m.ToolDenied):self.stage(b)
        finally:link.unlink()

    def test_final_verification_detects_late_change(self):
        b=self.make();self.stage(b);child=b._rpc.p
        (self.install/"new.txt").write_bytes(b"changed tree")
        with self.assertRaises(m.ToolDenied):b.finish_from_host()
        self.assertIsNotNone(child.poll())
        with self.assertRaises(m.ToolDenied):b.finish_from_host()

    def test_grant_scope_replay_and_expiry(self):
        now=[100.]
        b=self.make(clock=lambda:now[0])
        p=b.propose("system.info",{})
        other=replace(p,workspace_id="other")
        g=b.approve_from_host(p)
        with self.assertRaises(m.ToolDenied):b.stage_from_host(other,g)
        with self.assertRaises(m.ToolDenied):b.stage_from_host(p,g)
        g=b.approve_from_host(p);now[0]+=31
        with self.assertRaises(m.ToolDenied):b.stage_from_host(p,g)
        self.assertIsNone(b._rpc)
        g=b.approve_from_host(p);b.stage_from_host(p,g)
        with self.assertRaises(m.ToolDenied):b.approve_from_host(p)
        with self.assertRaises(m.ToolDenied):b.stage_from_host(p,g)
        self.assertEqual(len(b.finish_from_host()),1)

    def test_other_broker_and_disallowed_operations(self):
        b=self.make();p=b.propose("system.info",{})
        foreign=self.make()
        with self.assertRaises(m.ToolDenied):foreign.approve_from_host(p)
        for name,args in (("workspace.read_text",{"fileId":"notes"}),
                          ("system.info",{"command":"whoami"}),("mterm_start_process",{})):
            with self.assertRaises(m.ToolDenied):b.propose(name,args)
        self.assertIsNone(b._rpc)

    def test_second_dispatch_rechecks_catalog_capabilities_and_id(self):
        for mode in ("schema2","unsafe2","wrongid2"):
            with self.subTest(mode=mode):
                b=self.make(mode);self.stage(b);child=b._rpc.p
                with self.assertRaises(m.ToolDenied):self.stage(b)
                self.assertIsNotNone(child.poll())
                with self.assertRaises(m.ToolDenied):b.finish_from_host()

    def test_bad_exit_withholds_all_data(self):
        b=self.make("badexit");self.stage(b);self.stage(b)
        with self.assertRaises(m.ToolDenied):b.finish_from_host()
        with self.assertRaises(m.ToolDenied):b.finish_from_host()

    def test_timeout_on_second_call_and_no_retry(self):
        b=self.make("hang2",timeout_seconds=1);self.stage(b);child=b._rpc.p
        start=time.monotonic()
        with self.assertRaises(m.ToolDenied):self.stage(b)
        self.assertLess(time.monotonic()-start,6)
        self.assertIsNotNone(child.poll())
        with self.assertRaises(m.ToolDenied):self.stage(b)

    def test_revoke_while_busy_suppresses_staged_data(self):
        b=self.make("hang2",timeout_seconds=4);self.stage(b);child=b._rpc.p
        errors=[]
        def run():
            try:self.stage(b)
            except m.ToolDenied:errors.append("denied")
        th=threading.Thread(target=run);th.start()
        time.sleep(.25);b.invalidate();th.join(7)
        self.assertFalse(th.is_alive());self.assertEqual(errors,["denied"])
        self.assertIsNotNone(child.poll())
        with self.assertRaises(m.ToolDenied):b.finish_from_host()

    def test_idle_lifetime_revokes_owned_child(self):
        b=self.make(lifetime_seconds=2);self.stage(b);child=b._rpc.p
        deadline=time.monotonic()+4
        while child.poll() is None and time.monotonic()<deadline:time.sleep(.05)
        self.assertIsNotNone(child.poll())
        with self.assertRaises(m.ToolDenied):b.finish_from_host()

    def test_maximum_five_and_context_exit(self):
        b=self.make(workers=2)
        with b:
            for _ in range(5):self.stage(b)
            child=b._rpc.p
            with self.assertRaises(m.ToolDenied):self.stage(b)
        self.assertIsNotNone(child.poll())
        with self.assertRaises(m.ToolDenied):b.finish_from_host()

    def test_root_replacement_denied(self):
        b=self.make();self.stage(b)
        self.root.rename(self.base/"old-workspace")
        self.root.mkdir()
        with self.assertRaises(m.ToolDenied):self.stage(b)
        with self.assertRaises(m.ToolDenied):b.finish_from_host()

    def test_extra_runtime_fields_fail_closed(self):
        b=self.make("secret")
        with self.assertRaises(m.ToolDenied):self.stage(b)
        with self.assertRaises(m.ToolDenied):b.finish_from_host()

if __name__=="__main__":unittest.main(verbosity=2)
