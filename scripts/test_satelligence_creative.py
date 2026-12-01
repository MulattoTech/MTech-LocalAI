"""Synthetic creative broker tests. Blender live smoke requires explicit host opt-in."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import hashlib
import json
import os
import sys
import threading
import time
import unittest
from zipfile import ZipFile

import satelligence_creative as creative

def image_spec():
    return {"kind":"layered-image","width":192,"height":128,"base":[26,44,70],
            "layers":[{"id":"accent","shape":"rectangle","bounds":[12,14,110,90],"rgba":[24,200,180,100]},
                      {"id":"sun","shape":"ellipse","bounds":[70,35,165,105],"rgba":[250,170,40,220]}]}

def scene_spec():
    return {"kind":"scene","width":320,"height":240,"objects":[
        {"id":"cube","primitive":"cube","xy":[-100,0],"size":100,"rgb":[36,100,220]},
        {"id":"sphere","primitive":"sphere","xy":[100,0],"size":120,"rgb":[240,150,45]}]}

class CreativeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.root=Path(self.tmp.name).resolve()
        self.out=self.root/"outputs";self.out.mkdir()
        self.now=100.
        self.b=creative.CreativeBroker(self.out,"ws","epoch",clock=lambda:self.now)
    def tearDown(self):
        self.tmp.cleanup()
    def proposal(self,spec=None):
        return self.b.propose(image_spec() if spec is None else spec)
    def execute(self,p=None):
        p=p or self.proposal()
        return self.b.execute_from_host(p,self.b.approve_from_host(p))
    def test_preview_is_side_effect_free(self):
        p=self.proposal()
        v=self.b.preview(p)
        self.assertEqual(v["kind"],"layered-image")
        self.assertEqual(v["editable_layers"],3)
        self.assertEqual(v["size"],[192,128])
        self.assertTrue(v["approval_required"])
        self.assertEqual(list(self.out.iterdir()),[])
    def test_invalid_schema_rejected_before_output(self):
        bad=[]
        for key,val in (("width",True),("height",513),("base",[256,0,0]),("kind","script"),
                        ("path","../private"),("command","python")):
            s=image_spec();s[key]=val;bad.append(s)
        for changes in ({"id":"../bad"},{"shape":"python"},{"bounds":[0,0,192,128]},
                        {"rgba":[1,2,3,0]},{"rgba":[True,2,3,1]}):
            s=image_spec();s["layers"][0].update(changes);bad.append(s)
        s=image_spec();s["layers"][1]["id"]="accent";bad.append(s)
        s=scene_spec();s["objects"][0]["primitive"]="import";bad.append(s)
        s=scene_spec();s["objects"][0]["xy"]=[999,0];bad.append(s)
        s=scene_spec();s["objects"][0]["size"]=0;bad.append(s)
        for s in bad:
            with self.subTest(kind=s.get("kind")),self.assertRaises(creative.CreativeDenied):
                self.b.propose(s)
        self.assertEqual(list(self.out.iterdir()),[])
    def test_duplicate_json_and_unknown_fields(self):
        raw=json.dumps(image_spec()).encode()
        self.assertEqual(creative.validate_spec(raw),self.proposal().payload)
        for raw in (b'{"kind":"scene","kind":"scene"}',b"\xff",b"x"*16385,b"[]"):
            with self.assertRaises(creative.CreativeDenied):creative.validate_spec(raw)
    def test_explicit_one_use_grant_and_exact_digest(self):
        p=self.proposal()
        with self.assertRaises(creative.CreativeDenied):self.b.execute_from_host(p,"none")
        token=self.b.approve_from_host(p)
        with self.assertRaises(creative.CreativeDenied):
            self.b.execute_from_host(replace(p,digest="0"*64),token)
        with self.assertRaises(creative.CreativeDenied):self.b.execute_from_host(p,token)
        r=self.execute(p)
        with self.assertRaises(creative.CreativeDenied):self.b.approve_from_host(p)
        self.assertEqual(r["status"],"complete")
    def test_other_broker_epoch_and_expiry(self):
        p=self.proposal();t=self.b.approve_from_host(p)
        b=creative.CreativeBroker(self.out,"ws","other",clock=lambda:self.now)
        with self.assertRaises(creative.CreativeDenied):b.approve_from_host(p)
        self.now+=31
        with self.assertRaises(creative.CreativeDenied):self.b.execute_from_host(p,t)
        self.assertEqual(list(self.out.iterdir()),[])
    def test_input_mutation_does_not_change_approved_plan(self):
        s=image_spec();p=self.b.propose(s);s["layers"][0]["rgba"][0]=255
        self.assertNotEqual(p.payload,creative.validate_spec(s))
        result=self.execute(p)
        actual=json.loads((Path(result["directory"])/"spec.json").read_bytes())
        self.assertEqual(actual,image_spec())
    def test_editable_ora_source_layers_and_preview(self):
        r=self.execute();out=Path(r["directory"])
        self.assertEqual(out.parent,self.out)
        self.assertTrue(out.name.startswith("job-"))
        self.assertEqual(set(r["artifacts"]),{"artwork.ora","source.png","preview.png","spec.json"})
        self.assertEqual(r["verification"]["layers"],3)
        self.assertFalse(r["external_api_used"])
        for name,info in r["artifacts"].items():
            self.assertEqual(hashlib.sha256((out/name).read_bytes()).hexdigest(),info["sha256"])
        with ZipFile(out/"artwork.ora") as z:
            self.assertEqual(z.read("data/base.png"),(out/"source.png").read_bytes())
            self.assertEqual(z.read("mergedimage.png"),(out/"preview.png").read_bytes())
        self.assertEqual(creative.verify_image(out,image_spec()),r["verification"])
    def test_corrupt_archive_cannot_verify(self):
        r=self.execute();out=Path(r["directory"])
        with ZipFile(out/"artwork.ora","a") as z:z.writestr("../outside","bad")
        with self.assertRaises(creative.CreativeDenied):creative.verify_image(out,image_spec())
    def test_changed_preview_cannot_verify(self):
        r=self.execute();out=Path(r["directory"])
        (out/"preview.png").write_bytes((out/"source.png").read_bytes())
        with self.assertRaises(creative.CreativeDenied):creative.verify_image(out,image_spec())
    def test_failure_not_published_and_no_retry(self):
        p=self.proposal();g=self.b.approve_from_host(p)
        with patch("satelligence_creative.verify_image",side_effect=creative.CreativeDenied("fixture failed")):
            with self.assertRaises(creative.CreativeDenied):self.b.execute_from_host(p,g)
        self.assertFalse(any(x.name.startswith("job-") for x in self.out.iterdir()))
        with self.assertRaises(creative.CreativeDenied):self.b.approve_from_host(p)
    def test_revocation_before_dispatch(self):
        p=self.proposal();g=self.b.approve_from_host(p);self.b.invalidate_from_host()
        with self.assertRaises(creative.CreativeDenied):self.b.execute_from_host(p,g)
        self.assertEqual(list(self.out.iterdir()),[])
    def test_invalidation_during_build_suppresses_publish(self):
        p=self.proposal();g=self.b.approve_from_host(p)
        entered=threading.Event();release=threading.Event();errors=[]
        build=creative.build_image
        def wait(out,spec):
            entered.set();release.wait(4);build(out,spec)
        def task():
            try:self.b.execute_from_host(p,g)
            except creative.CreativeDenied:errors.append("denied")
        with patch("satelligence_creative.build_image",side_effect=wait):
            th=threading.Thread(target=task);th.start()
            try:
                self.assertTrue(entered.wait(2))
                self.b.invalidate_from_host()
            finally:release.set();th.join(5)
        self.assertFalse(th.is_alive());self.assertEqual(errors,["denied"])
        self.assertFalse(any(x.name.startswith("job-") for x in self.out.iterdir()))
    def test_scene_unavailable_without_reviewed_runtime(self):
        p=self.proposal(scene_spec())
        self.assertEqual(self.b.preview(p)["mesh_objects"],3)
        with self.assertRaises(creative.CreativeDenied):self.execute(p)
        self.assertEqual(list(self.out.iterdir()),[])
    def test_direct_owned_child_deadline(self):
        cancel=threading.Event()
        start=time.monotonic()
        with self.assertRaises(creative.CreativeDenied):
            creative._run_child([sys.executable,"-I","-S","-c","import time;time.sleep(20)"],
                                self.out,.3,cancel)
        self.assertLess(time.monotonic()-start,5)
    def test_direct_owned_child_cancel(self):
        cancel=threading.Event();timer=threading.Timer(.2,cancel.set);timer.start()
        try:
            with self.assertRaises(creative.CreativeDenied):
                creative._run_child([sys.executable,"-I","-S","-c","import time;time.sleep(20)"],
                                    self.out,10,cancel)
        finally:timer.cancel();timer.join()
    def test_runtime_pin_mismatch(self):
        exe=Path(sys.executable).resolve()
        worker=Path(creative.__file__).with_name("satelligence_blender_worker.py").resolve()
        runtime=creative.BlenderRuntime(exe,"0"*64,worker,"0"*64)
        with self.assertRaises(creative.CreativeDenied):runtime.verify()
    def test_root_link_or_noncanonical_rejected(self):
        with self.assertRaises(creative.CreativeDenied):
            creative.CreativeBroker(self.out/".."/"outputs","ws","ep")
    def test_distinct_jobs_never_overwrite_existing(self):
        a=self.execute();b=self.execute()
        self.assertNotEqual(a["directory"],b["directory"])
        self.assertTrue(Path(a["directory"]).is_dir())
        self.assertEqual(a["artifacts"]["source.png"],b["artifacts"]["source.png"])

class LiveTests(unittest.TestCase):
    def test_opt_in_real_blender_and_ora(self):
        selected=os.environ.get("SATELLIGENCE_CREATIVE_LIVE_PROFILE")
        if not selected:self.skipTest("explicit isolated local creative profile not supplied")
        v=json.loads(Path(selected).read_text(encoding="utf-8"))
        runtime=creative.BlenderRuntime(Path(v["executable"]),v["exe_sha256"],
                    Path(v["worker"]),v["worker_sha256"])
        root=Path(v["output_root"]).resolve(strict=True)
        broker=creative.CreativeBroker(root,"synthetic","live",blender=runtime)
        for spec in (scene_spec(),image_spec()):
            p=broker.propose(spec);r=broker.execute_from_host(p,broker.approve_from_host(p))
            self.assertEqual(r["status"],"complete")
            self.assertFalse(r["external_api_used"])
            print("CREATIVE_LIVE",json.dumps(r,sort_keys=True),flush=True)
            if spec["kind"]=="scene":
                self.assertEqual(r["verification"]["mesh_objects"],3)
                self.assertEqual(r["verification"]["materials"],3)
            else:self.assertEqual(r["verification"]["layers"],3)
        broker.invalidate_from_host()

if __name__=="__main__":unittest.main(verbosity=2)
