"""Synthetic native control worker contract tests (no private data)."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import hashlib
import json
import os
import subprocess
import sys
import unittest

from satelligence_memory import MemoryStore, MemoryDenied

HERE=Path(__file__).resolve().parent
WORKER=HERE/"satelligence_desktop_controls.py"
def pin(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

class ControlsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.root=Path(self.tmp.name).resolve()
        self.workspace=self.root/"workspace";self.workspace.mkdir()
        self.database=self.root/"fixture.sqlite"
        self.config={"workerSha256":pin(WORKER),
                     "memorySha256":pin(HERE/"satelligence_memory.py"),
                     "bridgeSha256":pin(HERE/"satelligence_mterm_readonly.py"),
                     "memoryPath":str(self.database),"cli":{}}
    def tearDown(self):
        self.tmp.cleanup()
    def envelope(self,action,args,workspace="workspace-a"):
        return {"workspace":workspace,"epoch":"epoch-a","operationId":"test-operation",
                "action":action,"args":args,"root":str(self.workspace),"config":self.config}
    def call(self,action,args,workspace="workspace-a",ok=True):
        q=self.envelope(action,args,workspace)
        env={k:os.environ[k] for k in ("SystemRoot","WINDIR") if k in os.environ}
        result=subprocess.run([sys.executable,"-I","-S","-B",str(WORKER)],
            input=json.dumps(q).encode(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,
            cwd=HERE,env=env,timeout=25)
        if not ok:
            self.assertNotEqual(result.returncode,0);self.assertEqual(result.stdout,b"")
            return None
        self.assertEqual(result.returncode,0,result.stderr)
        r=json.loads(result.stdout)
        self.assertEqual(r["workspaceId"],workspace);self.assertEqual(r["sessionEpoch"],"epoch-a")
        self.assertEqual(r["operationId"],"test-operation");self.assertEqual(r["action"],action)
        self.assertFalse(r["external_api_used"]);self.assertTrue(r["untrustedData"])
        return r["data"]
    def enable(self,workspace="workspace-a"):
        return self.call("memory-enable",{"days":7},workspace)["session"]
    @staticmethod
    def turn():
        return {"conversation_id":"chat","turn_id":"turn","user":"Synthetic orchid",
                "assistant":"Orchid acknowledged","provider":"lm-studio-local",
                "model":"fixture-local","status":"complete"}
    def test_default_denial_and_exact_shape(self):
        self.call("memory-search",{"query":"orchid"},ok=False)
        self.call("memory-enable",{"days":True},ok=False)
        self.call("memory-enable",{"days":7,"command":"whoami"},ok=False)
        self.call("shell",{},ok=False)
        self.assertFalse(self.database.exists())
    def test_opt_in_save_search_and_scoped_clear(self):
        a=self.enable();b=self.enable("workspace-b")
        self.assertEqual(self.call("memory-search",{"session":a,"query":"orchid"})["items"],[])
        saved=self.call("memory-save",{"session":a,"turn":self.turn()})
        self.assertEqual(saved["source"]["turnId"],"turn")
        self.assertNotIn("user",saved)
        r=self.call("memory-search",{"session":a,"query":"orchid"})
        self.assertEqual(r["matched"],1)
        self.assertEqual(r["items"][0]["record"]["user"],"Synthetic orchid")
        self.assertEqual(self.call("memory-search",{"session":b,"query":"orchid"},"workspace-b")["items"],[])
        self.call("memory-clear",{"session":a},"workspace-b",ok=False)
        self.assertEqual(self.call("memory-clear",{"session":a})["removed"],1)
        self.call("memory-search",{"session":a,"query":"orchid"},ok=False)
        self.assertEqual(self.call("memory-search",{"session":b,"query":"orchid"},"workspace-b")["items"],[])
    def test_stale_clear_cannot_delete_new_session(self):
        old=self.enable();new=self.enable()
        self.call("memory-save",{"session":new,"turn":self.turn()})
        self.call("memory-clear",{"session":old},ok=False)
        self.assertEqual(self.call("memory-search",{"session":new,"query":"orchid"})["matched"],1)
    def test_source_pin_and_private_path_denied(self):
        self.config["memorySha256"]="0"*64
        self.call("memory-enable",{"days":7},ok=False)
        self.assertFalse(self.database.exists())
        self.config["memorySha256"]=pin(HERE/"satelligence_memory.py")
        self.config["memoryPath"]=str(self.workspace/"not-allowed.sqlite")
        self.call("memory-enable",{"days":7},ok=False)
        self.assertFalse((self.workspace/"not-allowed.sqlite").exists())
    def test_incomplete_cloud_or_extra_turn_denied(self):
        s=self.enable()
        for changes in ({"status":"incomplete"},{"provider":"cloud"},{"path":"anything"}):
            t=self.turn();t.update(changes)
            self.call("memory-save",{"session":s,"turn":t},ok=False)
        self.assertEqual(self.call("memory-search",{"session":s,"query":"orchid"})["matched"],0)

if __name__=="__main__":unittest.main(verbosity=2)
