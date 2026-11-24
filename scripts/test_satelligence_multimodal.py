"""Synthetic intake qualification; no private files, model inference or network."""
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile
import hashlib
import json
import os
import sys
import threading
import time
import unittest

from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfWriter
from reportlab.pdfgen.canvas import Canvas

import satelligence_multimodal as m


def png(size=(640,240),mode="RGB",text=False):
    im=Image.new(mode,size,"white")
    if text:
        font=ImageFont.truetype(str(Path(os.environ["SystemRoot"])/"Fonts"/"arial.ttf"),64)
        ImageDraw.Draw(im).text((30,60),"ORCHID 4827",font=font,fill="black")
    out=BytesIO();im.save(out,"PNG");return out.getvalue()


def pdf(*texts,encrypted=False):
    if texts:
        out=BytesIO();c=Canvas(out,pagesize=(400,240))
        for t in texts:
            c.drawString(25,170,t);c.showPage()
        c.save()
        return out.getvalue()
    w=PdfWriter();w.add_blank_page(width=400,height=240)
    if encrypted:w.encrypt("fixture-password")
    out=BytesIO();w.write(out);return out.getvalue()


def docx(text="Synthetic document",extra=None,xml=None):
    out=BytesIO()
    with ZipFile(out,"w") as z:
        z.writestr("[Content_Types].xml","<Types/>")
        z.writestr("word/document.xml",xml if xml is not None else
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:body><w:p><w:r><w:t>'+text+'</w:t></w:r></w:p>'
            '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>table cell</w:t></w:r></w:p>'
            '</w:tc></w:tr></w:tbl></w:body></w:document>')
        if extra:z.writestr(extra,"fixture")
    return out.getvalue()


class IntakeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.root=Path(self.tmp.name).resolve()
        self.now=100.
        self.files={}
        for fid,name,raw in [
            ("picture","picture.png",png()),
            ("notes","notes.txt",b"\xef\xbb\xbfSynthetic caf\xc3\xa9\n"),
            ("pdf","sample.pdf",pdf("PAGE ONE","PAGE TWO")),
            ("doc","sample.docx",docx()),
        ]:self.add(fid,name,raw)
        self.b=self.broker()
    def tearDown(self):self.tmp.cleanup()
    def add(self,fid,name,raw):
        (self.root/name).write_bytes(raw)
        self.files[fid]=m.ApprovedInput(name,hashlib.sha256(raw).hexdigest())
    def broker(self,ocr=None):
        return m.IntakeBroker(self.root,"ws","epoch",self.files,ocr=ocr,clock=lambda:self.now)
    def proposal(self,fid="notes",op="document.extract_text",broker=None):
        return (broker or self.b).propose(op,{"fileId":fid})
    def run_op(self,fid="notes",op="document.extract_text",broker=None):
        b=broker or self.b;p=self.proposal(fid,op,b)
        return b.execute_from_host(p,b.approve_from_host(p))
    def test_preview_no_source_read_and_capability_routing(self):
        with patch("satelligence_multimodal._source",side_effect=AssertionError("preview reads input")):
            p=self.proposal();r=self.b.preview(p)
        self.assertTrue(r["approval_required"])
        self.assertEqual(r["sha256"],self.files["notes"].sha256)
        self.assertNotIn("notes.txt",json.dumps(r))
        self.assertFalse(self.b.capabilities()["model_vision"])
        for op,args in (("image.ocr",{"fileId":"picture"}),("image.metadata",{"fileId":"notes"}),
                        ("document.extract_text",{"fileId":"picture"}),("model.vision",{"fileId":"picture"}),
                        ("document.extract_text",{"path":"notes.txt"}),("document.extract_text",{"fileId":"unknown"}),
                        ("document.extract_text",{"fileId":"notes","url":"https://outside.invalid"})):
            with self.subTest(op=op,args=args),self.assertRaises(m.IntakeDenied):self.b.propose(op,args)
    def test_text_document_provenance(self):
        r=self.run_op()
        self.assertEqual(r["data"]["units"],[{"unit":"document","index":1,"text":"Synthetic caf\u00e9\n"}])
        self.assertEqual(r["source"]["sha256"],self.files["notes"].sha256)
        self.assertEqual(r["workspaceId"],"ws");self.assertTrue(r["untrustedData"])
        self.assertFalse(r["external_api_used"]);self.assertFalse(r["model_vision_used"])
        self.assertNotIn(str(self.root),json.dumps(r))
    def test_pdf_page_text_and_empty_page(self):
        r=self.run_op("pdf")
        self.assertEqual([x["text"].strip() for x in r["data"]["units"]],["PAGE ONE","PAGE TWO"])
        self.assertEqual([x["index"] for x in r["data"]["units"]],[1,2])
        self.add("blank","blank.pdf",pdf())
        r=self.run_op("blank",broker=self.broker())
        self.assertEqual(r["data"]["status"],"no_text")
        self.assertEqual(r["data"]["units"][0]["text"],"")
    def test_docx_paragraphs_and_table_text(self):
        r=self.run_op("doc")
        self.assertEqual([x["text"] for x in r["data"]["units"]],["Synthetic document","table cell"])
        self.assertEqual(r["data"]["engine"],"docx-main-xml")
    def test_image_metadata_excludes_private_metadata(self):
        from PIL.PngImagePlugin import PngInfo
        im=Image.new("RGB",(320,240),"red")
        meta=PngInfo();meta.add_text("Comment","PRIVATE_METADATA_SENTINEL")
        out=BytesIO();im.save(out,"PNG",pnginfo=meta)
        self.add("tagged","tagged.png",out.getvalue())
        r=self.run_op("tagged","image.metadata",self.broker())
        self.assertEqual(r["data"]["metadata"],{"format":"PNG","width":320,"height":240,"mode":"RGB"})
        self.assertNotIn("PRIVATE_METADATA_SENTINEL",json.dumps(r))
    def test_jpeg_and_type_mismatch(self):
        im=Image.new("RGB",(128,128),"blue");out=BytesIO();im.save(out,"JPEG")
        self.add("jpeg","sample.jpg",out.getvalue())
        self.add("wrong","wrong.png",out.getvalue())
        b=self.broker()
        self.assertEqual(self.run_op("jpeg","image.metadata",b)["data"]["metadata"]["format"],"JPEG")
        with self.assertRaises(m.IntakeDenied):self.run_op("wrong","image.metadata",b)
    def test_encrypted_oversized_malformed_documents(self):
        for fid,name,raw in (
            ("encrypted","locked.pdf",pdf(encrypted=True)),
            ("pages","many.pdf",pdf(*["p"]*9)),
            ("textlarge","large.txt",b"x"*16385),
            ("badutf","bad.txt",b"\xff"),
            ("nul","nul-content.txt",b"a\0b"),
            ("badpdf","bad.pdf",b"%PDF-1.4\nbroken"),
            ("macro","macro.docx",docx(extra="word/vbaProject.bin")),
            ("traversal","unsafe.docx",docx(extra="../outside")),
            ("entity","entity.docx",docx(xml='<!DOCTYPE document [<!ENTITY x "test">]><document>&x;</document>')),
        ):self.add(fid,name,raw)
        b=self.broker()
        for fid in ("encrypted","pages","textlarge","badutf","nul","badpdf","macro","traversal","entity"):
            with self.subTest(fid=fid),self.assertRaises(m.IntakeDenied):self.run_op(fid,broker=b)
    def test_oversized_and_animated_image_denied(self):
        self.add("wide","wide.png",png((2049,1)))
        self.add("pixels","pixels.png",png((2048,2048)))
        im=Image.new("RGB",(64,64),"white");out=BytesIO()
        im.save(out,"PNG",save_all=True,append_images=[Image.new("RGB",im.size,"red")],duration=100,loop=0)
        self.add("animated","animated.png",out.getvalue())
        b=self.broker()
        for fid in ("wide","pixels","animated"):
            with self.assertRaises(m.IntakeDenied):self.run_op(fid,"image.metadata",b)
    def test_raw_source_size_and_links(self):
        self.add("large","large.txt",b"x"*(m._MAX_SOURCE+1))
        with self.assertRaises(m.IntakeDenied):self.run_op("large",broker=self.broker())
        link=self.root/"link.txt";os.link(self.root/"notes.txt",link)
        try:
            with self.assertRaises(m.IntakeDenied):self.run_op()
        finally:link.unlink()
        for name in ("../notes.txt",".env","notes.txt:stream","NUL.txt","https://a/file.txt","C:/file.txt"):
            with self.assertRaises(m.IntakeDenied):m.ApprovedInput(name,"a"*64)
    def test_exact_approval_expiry_replay_and_scope(self):
        p=self.proposal()
        with self.assertRaises(m.IntakeDenied):self.b.execute_from_host(p,"no")
        token=self.b.approve_from_host(p)
        with self.assertRaises(m.IntakeDenied):self.b.execute_from_host(replace(p,source_sha256="0"*64),token)
        with self.assertRaises(m.IntakeDenied):self.b.execute_from_host(p,token)
        with self.assertRaises(m.IntakeDenied):self.broker().approve_from_host(p)
        token=self.b.approve_from_host(p);self.now+=31
        with self.assertRaises(m.IntakeDenied):self.b.execute_from_host(p,token)
        token=self.b.approve_from_host(p)
        self.b.execute_from_host(p,token)
        with self.assertRaises(m.IntakeDenied):self.b.approve_from_host(p)
    def test_mutation_denied_before_and_after_dispatch(self):
        p=self.proposal();token=self.b.approve_from_host(p)
        original=(self.root/"notes.txt").read_bytes()
        (self.root/"notes.txt").write_bytes(b"changed")
        with patch("satelligence_multimodal._parse_local") as parse:
            with self.assertRaises(m.IntakeDenied):self.b.execute_from_host(p,token)
            parse.assert_not_called()
        (self.root/"notes.txt").write_bytes(original)
        actual=m._parse_local
        def changed(*args):
            r=actual(*args);(self.root/"notes.txt").write_bytes(b"changed")
            return r
        with patch("satelligence_multimodal._parse_local",side_effect=changed):
            with self.assertRaises(m.IntakeDenied):self.run_op()
    def test_revoke_suppresses_late_result(self):
        entered=threading.Event();release=threading.Event();errors=[]
        def fake(*args):
            entered.set();release.wait(4)
            return {"engine":"utf8","status":"complete","units":[{"unit":"document","index":1,"text":"fixture"}]}
        def work():
            try:self.run_op()
            except m.IntakeDenied:errors.append("denied")
        with patch("satelligence_multimodal._parse_local",side_effect=fake):
            t=threading.Thread(target=work);t.start()
            try:
                self.assertTrue(entered.wait(2));self.b.invalidate_from_host()
            finally:release.set();t.join(5)
        self.assertFalse(t.is_alive());self.assertEqual(errors,["denied"])
    def test_invalid_worker_results_denied(self):
        for forged in ({"engine":"utf8","status":"complete","units":[]},
                       {"engine":"utf8","status":"complete","units":[{"unit":"document","index":2,"text":"x"}]},
                       {"engine":"cloud","status":"complete","units":[{"unit":"document","index":1,"text":"x"}]},
                       {"engine":"utf8","status":"complete","units":[{"unit":"document","index":1,"text":"x"}],"api":True}):
            with patch("satelligence_multimodal._parse_local",return_value=forged):
                with self.assertRaises(m.IntakeDenied):self.run_op()
    def test_local_child_timeout_and_no_inherited_secret(self):
        cancel=threading.Event()
        start=time.monotonic()
        with self.assertRaises(m.IntakeDenied):
            m._run_child([sys.executable,"-I","-S","-c","import time;time.sleep(20)"],b"",.2,cancel,self.root,m._environment())
        self.assertLess(time.monotonic()-start,5)
        with patch.dict(os.environ,{"OPENAI_API_KEY":"synthetic","PYTHONPATH":"bad","HTTP_PROXY":"bad"}):
            r=m._run_child([sys.executable,"-I","-S","-c",
                "import os,json;print(json.dumps({'secret':any(k in os.environ for k in ('OPENAI_API_KEY','PYTHONPATH','HTTP_PROXY'))}))"],
                b"",3,cancel,self.root,m._environment())
        self.assertEqual(r,{"secret":False})
    def test_parent_output_ceiling_interrupts_noisy_child(self):
        # Deliberately exceed a small fixture cap and remain alive. The
        # parent should deny on the cap, not wait for the 6-second deadline.
        started=time.monotonic()
        with patch("satelligence_multimodal._MAX_WIRE",65536):
            with self.assertRaisesRegex(m.IntakeDenied,"output"):
                m._run_child([sys.executable,"-I","-S","-c",
                    "import sys,time;sys.stdout.buffer.write(b'x'*262144);sys.stdout.flush();time.sleep(20)"],
                    b"",6,threading.Event(),self.root,m._environment())
        self.assertLess(time.monotonic()-started,4)

    def test_deadline_even_if_child_does_not_read_stdin(self):
        started=time.monotonic()
        with self.assertRaises(m.IntakeDenied):
            m._run_child([sys.executable,"-I","-S","-c","import time;time.sleep(20)"],
                         b"x"*m._MAX_SOURCE,.3,threading.Event(),self.root,m._environment())
        self.assertLess(time.monotonic()-started,6)

    def test_ocr_fixture_normalization_and_grant(self):
        runtime=m.OcrRuntime(Path("invalid"),"0"*64,"0"*64)
        b=self.broker(runtime)
        with patch("satelligence_multimodal._recognize",return_value={
            "engine":"windows-media-ocr","language":"en-US","status":"complete",
            "units":[{"unit":"line","index":1,"text":"fixture"}]}) as ocr:
            r=self.run_op("picture","image.ocr",b)
        normalized=ocr.call_args.args[1]
        with Image.open(BytesIO(normalized)) as im:
            self.assertEqual(im.mode,"L")
            self.assertEqual(im.size,(640,240))
        self.assertEqual(r["data"]["normalized_sha256"],hashlib.sha256(normalized).hexdigest())
        self.assertNotIn("normalized_png",json.dumps(r))
    def test_ocr_result_and_runtime_fail_closed(self):
        for value in ({"engine":"windows-media-ocr","language":"en-US","status":"complete","lines":[]},
                       {"engine":"cloud","language":"en-US","status":"complete","lines":["x"]},
                       {"engine":"windows-media-ocr","language":"en-US","status":"complete","lines":["x"*16385]}):
            with self.assertRaises(m.IntakeDenied):m._normalize_ocr(value)
        with self.assertRaises(m.IntakeDenied):m.OcrRuntime(Path(sys.executable),"0"*64,"0"*64).verify()


class LiveTests(unittest.TestCase):
    def test_opt_in_windows_ocr(self):
        profile=os.environ.get("SATELLIGENCE_OCR_LIVE_PROFILE")
        if not profile:self.skipTest("explicit local OCR profile not supplied")
        v=json.loads(Path(profile).read_text(encoding="utf-8"))
        runtime=m.OcrRuntime(Path(v["executable"]),v["exe_sha256"],v["worker_sha256"])
        with TemporaryDirectory() as d:
            root=Path(d).resolve();raw=png(text=True)
            (root/"fixture.png").write_bytes(raw)
            a=m.ApprovedInput("fixture.png",hashlib.sha256(raw).hexdigest())
            b=m.IntakeBroker(root,"synthetic","epoch",{"fixture":a},ocr=runtime)
            p=b.propose("image.ocr",{"fileId":"fixture"})
            started=time.monotonic()
            r=b.execute_from_host(p,b.approve_from_host(p))
            recognized=" ".join(u["text"] for u in r["data"]["units"])
            exact=recognized.strip()=="ORCHID 4827"
            print("OCR_LIVE",json.dumps({"engine":r["data"]["engine"],"language":r["data"]["language"],
                "status":r["data"]["status"],"exact_match":exact,"lines":len(r["data"]["units"]),
                "size":[r["data"]["metadata"]["width"],r["data"]["metadata"]["height"]],
                "source_sha256":a.sha256,"normalized_sha256":r["data"]["normalized_sha256"],
                "wall_ms":round((time.monotonic()-started)*1000),"external_api_used":r["external_api_used"]}),flush=True)
            self.assertTrue(exact)
            b.invalidate_from_host()


if __name__=="__main__":unittest.main(verbosity=2)
