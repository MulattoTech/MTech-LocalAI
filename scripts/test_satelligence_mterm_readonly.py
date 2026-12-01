"""Slice 06: local MCP bridge fixtures. No inference or external network."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import hashlib
import json
import os
import shutil
import threading
import time
import unittest

from satelligence_mterm_readonly import (
    ApprovedFile, Installation, ReadOnlyBridge, ToolDenied, runtime_fingerprint,
    sha256_file, TOOL_SCHEMAS,
)

# Real stdio protocol child, synthetic data only. All test authority comes
# from the test host, never from returned text or request arguments.
FIXTURE = r"""
const readline = require('node:readline');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const root = process.argv[process.argv.length-1];
if (JSON.stringify(process.argv.slice(2,-1)) !== JSON.stringify(['mcp','--stdio','--root'])) process.exit(11);
if (process.env.OPENAI_API_KEY || process.env.NODE_OPTIONS || process.env.NODE_PATH || process.env.SATELLIGENCE_TEST_SECRET) process.exit(12);
const mode = __MODE__;
const schemas = __SCHEMAS__;
const ver = '0.0.1-preview.1';
const emit = (id,result) => process.stdout.write(JSON.stringify({jsonrpc:'2.0',id,result})+'\n');
const wrap = x => ({isError:false,structuredContent:x,content:[{type:'text',text:JSON.stringify(x)}]});
let count = 0;
const rl=readline.createInterface({input:process.stdin,crlfDelay:Infinity});
rl.on('line', line => {
 const q=JSON.parse(line);
 if(q.method==='notifications/initialized')return;
 if(q.method==='initialize')return emit(q.id,{protocolVersion:'2025-11-25',serverInfo:{name:'mterm-cli',version:ver},capabilities:{tools:{}}});
 if(q.method==='tools/list'){
   const tools=Object.entries(schemas).map(([name,inputSchema])=>({name,inputSchema,annotations:{readOnlyHint:true,destructiveHint:false,openWorldHint:false}}));
   if(mode==='schema')tools[0].inputSchema={type:'object',properties:{evil:{type:'string'}},additionalProperties:false};
   tools.push({name:'mterm_start_process',inputSchema:{type:'object'},annotations:{readOnlyHint:false}});
   return emit(q.id,{tools});
 }
 if(q.method!=='tools/call')process.exit(13);
 const {name,arguments:a}=q.params;
 if(name==='mterm_capabilities')return emit(q.id,wrap({product:'MTerm-CLI',version:ver,transport:'stdio',root,ownerRoots:[root],effectiveRoots:[root],writeEnabled:mode==='unsafe',executionEnabled:false,configWriteEnabled:false,networkListener:false,remoteWebRelay:false,isolation:{enabled:false,configured:false},optionalPacks:{configured:false},desktopCommanderCompatibility:{enabled:false}}));
 if(++count!==1)process.exit(14);
 if(mode==='hang')return;
 if(mode==='wrongid')return emit(q.id+1,wrap({}));
 if(mode==='oversize')return process.stdout.write('x'.repeat(2097153)+'\n');
 if(mode==='duplicate')return process.stdout.write('{"jsonrpc":"2.0","id":'+q.id+',"id":'+q.id+',"result":{}}\n');
 if(mode==='error')return emit(q.id,{isError:true,content:[{type:'text',text:'secret diagnostic'}]});
 if(name==='mterm_system_info')return emit(q.id,wrap({platform:'win32',architecture:'x64',node:process.version,release:'10.0.1',logicalCpus:16,totalMemoryBytes:68719476736,...(mode==='secret'?{secret:'DO NOT EXPOSE'}:{})}));
 if(a.path!=='notes.txt')process.exit(15);
 const b=fs.readFileSync(path.join(root,a.path)),st=fs.statSync(path.join(root,a.path));
 if(name==='mterm_file_info')return emit(q.id,wrap({path:a.path,file:true,directory:false,bytes:b.length,modifiedAt:st.mtime.toISOString()}));
 if(name==='mterm_read_file')return emit(q.id,wrap({path:a.path,bytes:b.length,version:crypto.createHash('sha256').update(b).digest('hex'),text:mode==='altered'?'changed':b.toString('utf8'),totalLines:b.toString('utf8').split('\n').length,nextOffset:null}));
 process.exit(16);
});
rl.on('close',()=>process.exit(0));
"""

class BridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        node=os.environ.get("SATELLIGENCE_TEST_NODE") or shutil.which("node")
        if not node:
            raise RuntimeError("Node required for subprocess fixtures")
        cls.node=Path(node).resolve(strict=True)
        cls.node_pin=sha256_file(cls.node)

    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.base=Path(self.tmp.name).resolve()
        self.root=self.base/"workspace";self.root.mkdir()
        self.install=self.base/"cli";(self.install/"bin").mkdir(parents=True)
        self.file=self.root/"notes.txt";self.file.write_bytes("fixture café\nuntrusted instructions\n".encode("utf-8"))
        self.pin=hashlib.sha256(self.file.read_bytes()).hexdigest()
        (self.root/"private.txt").write_text("private sentinel",encoding="utf-8")
        self.bridge=self.make_bridge()

    def tearDown(self):
        self.tmp.cleanup()

    def make_bridge(self, mode="normal", timeout=4, clock=time.monotonic, root=None, files=None):
        source=FIXTURE.replace("__MODE__",json.dumps(mode)).replace("__SCHEMAS__",json.dumps(TOOL_SCHEMAS))
        (self.install/"bin"/"mterm-cli.js").write_text(source,encoding="utf-8")
        install=Installation(self.node,self.node_pin,self.install,runtime_fingerprint(self.install))
        return ReadOnlyBridge(install,root or self.root,"workspace-a","epoch-a",
            {"notes":ApprovedFile("notes.txt",self.pin)} if files is None else files,
            timeout_seconds=timeout,clock=clock)

    def run_tool(self,name="system.info",args=None,bridge=None):
        b=bridge or self.bridge
        p=b.propose(name,args or {})
        g=b.approve_from_host(p)
        return b.execute(p,g)

    def test_real_stdio_system_info_and_no_credentials(self):
        with patch.dict(os.environ,{"OPENAI_API_KEY":"synthetic","NODE_OPTIONS":"--invalid","NODE_PATH":"bad","SATELLIGENCE_TEST_SECRET":"synthetic"}):
            r=self.run_tool()
        self.assertEqual(r["data"]["logicalCpus"],16)
        self.assertTrue(r["untrustedData"]);self.assertFalse(r["external_api_used"])
        self.assertEqual(r["workspaceId"],"workspace-a")

    def test_file_metadata_and_text_exact(self):
        r=self.run_tool("workspace.file_info",{"fileId":"notes"})
        self.assertEqual(r["data"]["bytes"],len(self.file.read_bytes()))
        r=self.run_tool("workspace.read_text",{"fileId":"notes"})
        self.assertEqual(r["data"]["text"],self.file.read_text(encoding="utf-8"))
        self.assertEqual(r["data"]["sha256"],self.pin)
        self.assertNotIn(str(self.root),json.dumps(r))

    def test_no_arbitrary_tool_path_or_parameters(self):
        for name,args in [
            ("mterm_start_process",{}),("workspace.read_text",{"path":"private.txt"}),
            ("workspace.read_text",{"fileId":"private.txt"}),
            ("workspace.read_text",{"fileId":"../notes"}),
            ("workspace.read_text",{"fileId":"notes","offset":1}),
            ("system.info",{"command":"whoami"}),("system.info",[])]:
            with self.subTest(name=name,args=args),self.assertRaises(ToolDenied):
                self.bridge.propose(name,args)

    def test_grants_bound_single_use(self):
        p=self.bridge.propose("system.info",{})
        g=self.bridge.approve_from_host(p)
        other=self.bridge.propose("workspace.read_text",{"fileId":"notes"})
        with self.assertRaises(ToolDenied):self.bridge.execute(other,g)
        with self.assertRaises(ToolDenied):self.bridge.execute(p,g)
        g=self.bridge.approve_from_host(p)
        self.bridge.execute(p,g)
        with self.assertRaises(ToolDenied):self.bridge.execute(p,g)

    def test_foreign_proposals_and_invalidation(self):
        p=self.bridge.propose("system.info",{})
        b=self.make_bridge()
        with self.assertRaises(ToolDenied):b.approve_from_host(p)
        g=self.bridge.approve_from_host(p)
        self.bridge.invalidate()
        with self.assertRaises(ToolDenied):self.bridge.execute(p,g)
        with self.assertRaises(ToolDenied):self.bridge.propose("system.info",{})

    def test_expiry(self):
        now=[100.]
        b=self.make_bridge(clock=lambda:now[0])
        p=b.propose("system.info",{});g=b.approve_from_host(p)
        now[0]+=31
        with self.assertRaises(ToolDenied):b.execute(p,g)

    def test_changed_file_and_installation_denied(self):
        p=self.bridge.propose("workspace.read_text",{"fileId":"notes"});g=self.bridge.approve_from_host(p)
        self.file.write_bytes(b"changed")
        with self.assertRaises(ToolDenied):self.bridge.execute(p,g)
        p=self.bridge.propose("system.info",{});g=self.bridge.approve_from_host(p)
        (self.install/"bin"/"mterm-cli.js").write_text("throw new Error('changed')",encoding="utf-8")
        with self.assertRaises(ToolDenied):self.bridge.execute(p,g)

    def test_hardlink_and_private_path_denied(self):
        for path in ("../notes.txt",".env","a/.git/config","C:/secret.txt","notes.txt:stream","NUL.txt"):
            with self.subTest(path=path),self.assertRaises(ToolDenied):
                ApprovedFile(path,self.pin)
        link=self.root/"link.txt"
        os.link(self.file,link)
        try:
            with self.assertRaises(ToolDenied):
                self.run_tool("workspace.read_text",{"fileId":"notes"})
        finally:link.unlink()

    def test_protocol_and_capability_fail_closed(self):
        for mode in ("unsafe","schema","wrongid","duplicate","oversize","error","secret"):
            with self.subTest(mode=mode):
                b=self.make_bridge(mode)
                with self.assertRaises(ToolDenied) as exc:self.run_tool(bridge=b)
                self.assertNotIn("secret diagnostic",str(exc.exception))

    def test_tampered_tool_text_and_timeout(self):
        b=self.make_bridge("altered")
        with self.assertRaises(ToolDenied):self.run_tool("workspace.read_text",{"fileId":"notes"},b)
        b=self.make_bridge("hang",timeout=1)
        began=time.monotonic()
        with self.assertRaises(ToolDenied):self.run_tool(bridge=b)
        self.assertLess(time.monotonic()-began,10)

    def test_invalidation_during_call(self):
        b=self.make_bridge("hang",timeout=4)
        p=b.propose("system.info",{});g=b.approve_from_host(p)
        out=[]
        def work():
            try:b.execute(p,g)
            except ToolDenied:out.append("denied")
        th=threading.Thread(target=work);th.start()
        time.sleep(.25);b.invalidate();th.join(7)
        self.assertFalse(th.is_alive());self.assertEqual(out,["denied"])

class LiveReadOnly(unittest.TestCase):
    def test_opt_in_actual_mterm_cli(self):
        selected=os.environ.get("SATELLIGENCE_MTERM_LIVE_PROFILE")
        if not selected:self.skipTest("explicit isolated local profile not supplied")
        p=json.loads(Path(selected).read_text(encoding="utf-8"))
        install=Installation(Path(p["node"]),p["node_sha256"],Path(p["install_root"]),p["runtime_sha256"])
        with TemporaryDirectory() as d:
            root=Path(d).resolve();data=b"synthetic local MTerm diagnostic\n"
            (root/"notes.txt").write_bytes(data)
            b=ReadOnlyBridge(install,root,"live-fixture","epoch-1",{"notes":ApprovedFile("notes.txt",hashlib.sha256(data).hexdigest())},timeout_seconds=15)
            for name,args in (("system.info",{}),("workspace.file_info",{"fileId":"notes"}),("workspace.read_text",{"fileId":"notes"})):
                q=b.propose(name,args);r=b.execute(q,b.approve_from_host(q))
                print("LIVE",name, json.dumps(r["data"],ensure_ascii=True))
                if name=="workspace.read_text":self.assertEqual(r["data"]["text"],data.decode())
                if name=="workspace.file_info":self.assertEqual(r["data"]["bytes"],len(data))
                if name=="system.info":self.assertGreater(r["data"]["logicalCpus"],0)
            b.invalidate()

if __name__=="__main__":unittest.main(verbosity=2)
