"""Synthetic fixtures for the native media handoff; no personal files or cloud."""
from pathlib import Path
from tempfile import TemporaryDirectory
import base64
import hashlib
import json
import os
import subprocess
import sys
import unittest

from test_satelligence_creative import image_spec
from test_satelligence_multimodal import png

HERE=Path(__file__).resolve().parent
WORKER=HERE/"satelligence_desktop_media.py"
PINS={"workerSha256":"satelligence_desktop_media.py","creativeSha256":"satelligence_creative.py",
      "blenderWorkerSha256":"satelligence_blender_worker.py","intakeSha256":"satelligence_multimodal.py",
      "ocrWorkerSha256":"satelligence_ocr_worker.ps1"}

class DesktopMediaTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.root=Path(self.tmp.name).resolve()
        self.workspace=self.root/"workspace";self.workspace.mkdir()
        self.out=self.root/"output";self.out.mkdir()
        self.config={k:hashlib.sha256((HERE/v).read_bytes()).hexdigest() for k,v in PINS.items()}
        self.config.update(outputRoot=str(self.out),blender=None,ocr=None)
    def tearDown(self): self.tmp.cleanup()
    def call(self,action,args,ok=True):
        q={"workspace":"workspace-a","epoch":"epoch-a","operationId":"op-a",
           "action":action,"args":args,"root":str(self.workspace),"config":self.config}
        env={k:os.environ[k] for k in ("SystemRoot","WINDIR") if k in os.environ}
        result=subprocess.run([sys.executable,"-I","-B",str(WORKER)],
            input=json.dumps(q).encode(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,
            cwd=HERE,env=env,timeout=35)
        if not ok:
            self.assertNotEqual(result.returncode,0)
            self.assertEqual(result.stdout,b"")
            return
        self.assertEqual(result.returncode,0,result.stderr)
        r=json.loads(result.stdout)
        self.assertEqual(r["workspaceId"],"workspace-a")
        self.assertEqual(r["sessionEpoch"],"epoch-a")
        self.assertEqual(r["operationId"],"op-a")
        self.assertEqual(r["action"],action)
        self.assertFalse(r["external_api_used"])
        self.assertTrue(r["untrustedData"])
        return r["data"]
    def plan(self,op,value,ok=True):
        return self.call("media-preview",{"operation":op,"input":value},ok)
    def execute(self,preview,ok=True):
        return self.call("media-execute",{"plan":preview["plan"],"digest":preview["digest"]},ok)
    def test_layered_preview_and_verified_artifacts(self):
        p=self.plan("layered-image",json.dumps(image_spec()))
        self.assertEqual(list(self.out.iterdir()),[])
        self.assertEqual(p["preview"]["editable_layers"],3)
        result=self.execute(p)
        folder=Path(result["directory"])
        self.assertTrue(folder.is_relative_to(self.out/"workspace-a"))
        self.assertTrue((folder/"artwork.ora").is_file())
        self.assertEqual(hashlib.sha256((folder/"artwork.ora").read_bytes()).hexdigest(),
                         result["artifacts"]["artwork.ora"]["sha256"])
        self.assertEqual(hashlib.sha256(base64.b64decode(result["thumbnail_png_base64"])).hexdigest(),
                         result["thumbnail_sha256"])
    def test_intake_preview_and_source_mutation(self):
        path=self.workspace/"fixture.txt";path.write_text("Synthetic ORCHID",encoding="utf-8")
        p=self.plan("document.extract_text","fixture.txt")
        self.assertNotIn("Synthetic ORCHID",json.dumps(p))
        result=self.execute(p)
        self.assertIn("Synthetic ORCHID",json.dumps(result["data"]))
        self.assertEqual(result["source"]["sha256"],p["plan"]["sha256"])
        path.write_text("CHANGED",encoding="utf-8")
        self.execute(p,False)
    def test_image_metadata(self):
        path=self.workspace/"fixture.png";path.write_bytes(png(size=(128,128)))
        p=self.plan("image.metadata","fixture.png")
        r=self.execute(p)
        self.assertEqual(r["data"]["metadata"]["width"],128)
    def test_reject_unsupported_and_outside_paths(self):
        (self.root/"outside.txt").write_text("synthetic",encoding="utf-8")
        for name in ("../outside.txt",str(self.root/"outside.txt"),"a/../b.txt","missing.txt"):
            self.plan("document.extract_text",name,False)
        self.plan("shell","echo no",False)
        self.plan("scene",json.dumps(image_spec()),False)
        self.plan("layered-image",json.dumps(dict(image_spec(),command="echo no")),False)
    def test_tampered_plan_and_pins(self):
        p=self.plan("layered-image",json.dumps(image_spec()))
        p["plan"]["spec"]["width"]=256
        self.execute(p,False)
        self.assertEqual(list(self.out.iterdir()),[])
        self.config["creativeSha256"]="0"*64
        self.plan("layered-image",json.dumps(image_spec()),False)
    def test_existing_output_workspace_identity_change_denied(self):
        folder=self.out/"workspace-a";folder.mkdir()
        (folder/"sentinel.txt").write_text("preserve")
        p=self.plan("layered-image",json.dumps(image_spec()))
        folder.rename(self.out/"previous")
        folder.mkdir()
        self.execute(p,False)
        self.assertEqual(list(folder.iterdir()),[])
        self.assertEqual((self.out/"previous"/"sentinel.txt").read_text(),"preserve")

    def test_output_workspace_appearing_after_review_requires_new_preview(self):
        p=self.plan("layered-image",json.dumps(image_spec()))
        folder=self.out/"workspace-a";folder.mkdir()
        self.execute(p,False)
        self.assertEqual(list(folder.iterdir()),[])
        self.assertTrue(Path(self.execute(self.plan("layered-image",json.dumps(image_spec())))["directory"]).is_dir())

    def test_no_arbitrary_execution_or_write_during_preview(self):
        self.call("media-execute",{"operation":"layered-image","input":json.dumps(image_spec())},False)
        self.config["outputRoot"]=str(self.workspace)
        self.plan("layered-image",json.dumps(image_spec()),False)
        self.assertEqual(list(self.workspace.iterdir()),[])
        self.assertEqual(list(self.out.iterdir()),[])

if __name__=="__main__":unittest.main(verbosity=2)
