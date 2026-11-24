"""Bounded host-owned creative artifact broker; no arbitrary script execution.

Only original synthetic primitives and raster layers are admitted. There is no
model/tool registration, arbitrary input/output path, existing project edit,
network adapter, or automatic grant. Application limits are not an OS sandbox.
"""
from __future__ import annotations
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
import hashlib
import json
import os
import re
import stat
import subprocess
import threading
import time
import uuid


class CreativeDenied(RuntimeError):
    """Sanitized creative admission or artifact verification failure."""


_ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,47}", re.ASCII)
_SCOPE = re.compile(r"[A-Za-z0-9_-]{1,96}", re.ASCII)
_HASH = re.compile(r"[a-f0-9]{64}", re.ASCII)
_MAX_SPEC = 16384
_MAX_ARTIFACT = 16*1024*1024
_MAX_ARCHIVE_EXPANSION = 8*1024*1024
_MAX_JOBS = 32
_MAX_ATTEMPTS = 16
_WORKER = Path(__file__).with_name("satelligence_blender_worker.py").resolve()


def _need(condition, reason):
    if not condition:
        raise CreativeDenied(reason)


def _matches(regex, value):
    return type(value) is str and regex.fullmatch(value) is not None


def _int(value, low, high):
    return type(value) is int and low <= value <= high


def _canonical(value):
    try:
        return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",",":"),
                          allow_nan=False).encode("ascii")
    except (ValueError, TypeError, UnicodeError, RecursionError, OverflowError):
        raise CreativeDenied("invalid creative data") from None


def _pairs(items):
    result={}
    for key,value in items:
        _need(key not in result,"duplicate creative JSON key")
        result[key]=value
    return result


def _constant(_):
    raise CreativeDenied("nonfinite creative JSON number")


def _decode(raw):
    try:
        return json.loads(raw.decode("utf-8","strict"),object_pairs_hook=_pairs,
                          parse_constant=_constant)
    except (ValueError,UnicodeError,TypeError,RecursionError,OverflowError):
        raise CreativeDenied("invalid creative JSON") from None


def _vector(v,n,lo,hi):
    return type(v) is list and len(v)==n and all(_int(x,lo,hi) for x in v)


def validate_spec(spec):
    """Return immutable canonical bytes after strict shape and resource checks."""
    if type(spec) is bytes:
        _need(0<len(spec)<=_MAX_SPEC,"creative input exceeds bound")
        spec=_decode(spec)
    _need(type(spec) is dict and spec.get("kind") in ("scene","layered-image"),
          "unsupported creative kind")
    kind=spec["kind"]
    fields={"kind","width","height"}|({"objects"} if kind=="scene" else {"base","layers"})
    _need(set(spec)==fields and _int(spec["width"],128,512) and
          _int(spec["height"],128,512),"invalid creative canvas or fields")
    if kind=="scene":
        objects=spec["objects"]
        _need(type(objects) is list and 1<=len(objects)<=6,"scene object limit")
        ids=set()
        for obj in objects:
            _need(type(obj) is dict and set(obj)=={"id","primitive","xy","size","rgb"}
                  and _matches(_ID,obj["id"]) and obj["id"].lower() not in ids
                  and obj["primitive"] in ("cube","sphere")
                  and _vector(obj["xy"],2,-220,220)
                  and _int(obj["size"],40,140) and _vector(obj["rgb"],3,0,255),
                  "invalid bounded primitive")
            ids.add(obj["id"].lower())
    else:
        _need(_vector(spec["base"],3,0,255),"invalid base color")
        layers=spec["layers"]
        _need(type(layers) is list and 1<=len(layers)<=3,"editable layer limit")
        ids=set()
        for layer in layers:
            _need(type(layer) is dict and set(layer)=={"id","shape","bounds","rgba"}
                  and _matches(_ID,layer["id"]) and layer["id"].lower() not in ids
                  and layer["id"].lower()!="base"
                  and layer["shape"] in ("rectangle","ellipse")
                  and _vector(layer["bounds"],4,0,511)
                  and _vector(layer["rgba"],4,0,255) and layer["rgba"][3]>0,
                  "invalid bounded editable layer")
            x0,y0,x1,y1=layer["bounds"]
            _need(0<=x0<x1<spec["width"] and 0<=y0<y1<spec["height"],
                  "shape exceeds canvas")
            ids.add(layer["id"].lower())
    raw=_canonical(spec)
    _need(len(raw)<=_MAX_SPEC,"creative input exceeds bound")
    return raw


def _unlinked(path, directory=False, maximum=_MAX_ARTIFACT):
    try:
        st=path.lstat()
        _need(not stat.S_ISLNK(st.st_mode) and not
              (getattr(st,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0x400)),
              "creative path link rejected")
        if directory:
            _need(stat.S_ISDIR(st.st_mode),"invalid creative directory")
        else:
            _need(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and 0<st.st_size<=maximum,
                  "invalid or oversized creative file")
        return st
    except OSError:
        raise CreativeDenied("creative storage unavailable") from None


def _root(path):
    _need(isinstance(path,Path) and path.is_absolute(),"absolute host directory required")
    try:
        real=path.resolve(strict=True)
        _need(os.path.normcase(str(path))==os.path.normcase(str(real)),
              "canonical host directory required")
        for component in (real,*real.parents):
            _unlinked(component,directory=True)
        return real
    except OSError:
        raise CreativeDenied("creative directory unavailable") from None


def _read(path,maximum=_MAX_ARTIFACT):
    before=_unlinked(path,maximum=maximum)
    try:
        with path.open("rb") as f:
            raw=f.read(maximum+1)
        after=_unlinked(path,maximum=maximum)
        _need(len(raw)==before.st_size<=maximum and
              (before.st_dev,before.st_ino,before.st_mtime_ns,before.st_size)==
              (after.st_dev,after.st_ino,after.st_mtime_ns,after.st_size),
              "creative file changed while reading")
        return raw
    except OSError:
        raise CreativeDenied("creative file unavailable") from None


def _file_sha(path,maximum):
    return hashlib.sha256(_read(path,maximum)).hexdigest()


def _write(path,raw):
    try:
        with path.open("xb") as f:
            f.write(raw)
    except OSError:
        raise CreativeDenied("cannot create new creative artifact") from None


def _pil():
    try:
        from PIL import Image, ImageDraw
        return Image,ImageDraw
    except ImportError:
        raise CreativeDenied("existing Pillow runtime unavailable") from None


def _png(image):
    buf=BytesIO()
    image.save(buf,format="PNG")
    return buf.getvalue()


def _decode_png(raw, size):
    Image,_=_pil()
    _need(0<len(raw)<=4*1024*1024,"PNG size bound exceeded")
    try:
        with Image.open(BytesIO(raw)) as im:
            _need(im.format=="PNG" and im.size==tuple(size) and
                  getattr(im,"n_frames",1)==1 and im.mode in ("RGB","RGBA"),
                  "unexpected PNG shape")
            im.load()
            return im.convert("RGBA")
    except (OSError,ValueError,Image.DecompressionBombError):
        raise CreativeDenied("invalid creative PNG") from None


def _raster(spec):
    Image,ImageDraw=_pil()
    size=(spec["width"],spec["height"])
    base=Image.new("RGBA",size,(*spec["base"],255))
    images=[base]
    for layer in spec["layers"]:
        im=Image.new("RGBA",size,(0,0,0,0))
        draw=ImageDraw.Draw(im)
        operation=draw.rectangle if layer["shape"]=="rectangle" else draw.ellipse
        operation(tuple(layer["bounds"]),fill=tuple(layer["rgba"]))
        images.append(im)
    return images


def _layer_paths(spec):
    return ["data/base.png"]+["data/layer-%d.png"%i for i in range(1,len(spec["layers"])+1)]


def _stack_xml(spec):
    root=ET.Element("image",{"w":str(spec["width"]),"h":str(spec["height"]),
                    "name":"Satelligence synthetic artwork","version":"0.0.3"})
    stack=ET.SubElement(root,"stack")
    names=["Base (unchanged)"]+[l["id"] for l in spec["layers"]]
    for name,src in reversed(list(zip(names,_layer_paths(spec)))):
        ET.SubElement(stack,"layer",{"name":name,"src":src,"opacity":"1.0",
            "visibility":"visible","composite-op":"svg:src-over","x":"0","y":"0"})
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)


def _composite(layers):
    Image,_=_pil()
    merged=layers[0].copy()
    for layer in layers[1:]:
        merged=Image.alpha_composite(merged,layer)
    return merged


def build_image(out,spec):
    """Generate a synthetic base, separate overlay layers and editable ORA."""
    spec=json.loads(validate_spec(spec))
    _need(spec["kind"]=="layered-image","invalid image operation")
    images=_raster(spec)
    merged=_composite(images)
    source=_png(images[0]);preview=_png(merged)
    _write(out/"source.png",source)
    _write(out/"preview.png",preview)
    thumb=merged.copy();thumb.thumbnail((128,128))
    with ZipFile(out/"artwork.ora","x",compression=ZIP_DEFLATED) as z:
        z.writestr("mimetype","image/openraster",compress_type=ZIP_STORED)
        z.writestr("stack.xml",_stack_xml(spec))
        for path,image in zip(_layer_paths(spec),images):
            z.writestr(path,source if path=="data/base.png" else _png(image))
        z.writestr("mergedimage.png",preview)
        z.writestr("Thumbnails/thumbnail.png",_png(thumb))


def verify_image(out,spec):
    """Reopen archive; verify exact allowed entries, editable layers and pixels."""
    spec=json.loads(validate_spec(spec))
    _need(spec["kind"]=="layered-image","invalid image verification")
    expected=_raster(spec)
    size=(spec["width"],spec["height"])
    paths=_layer_paths(spec)
    expected_names={"mimetype","stack.xml","mergedimage.png","Thumbnails/thumbnail.png",*paths}
    source=_read(out/"source.png",4*1024*1024)
    preview=_read(out/"preview.png",4*1024*1024)
    archive=_read(out/"artwork.ora")
    try:
        with ZipFile(BytesIO(archive)) as z:
            info=z.infolist()
            _need(len(info)==len(expected_names) and {x.filename for x in info}==expected_names
                  and info[0].filename=="mimetype" and info[0].compress_type==ZIP_STORED
                  and all(not x.is_dir() and not x.flag_bits&1 and
                          x.compress_type in (ZIP_STORED,ZIP_DEFLATED) and
                          not stat.S_ISLNK(x.external_attr>>16)
                          for x in info)
                  and sum(x.file_size for x in info)<=_MAX_ARCHIVE_EXPANSION,
                  "unexpected ORA entries or expansion bound")
            _need(z.testzip() is None and z.read("mimetype")==b"image/openraster"
                  and z.read("stack.xml")==_stack_xml(spec),"ORA metadata mismatch")
            _need(z.read(paths[0])==source and z.read("mergedimage.png")==preview,
                  "ORA source or preview bytes changed")
            layers=[_decode_png(z.read(path),size) for path in paths]
            _need(all(a.tobytes()==b.tobytes() for a,b in zip(layers,expected)),
                  "editable layer pixels differ from specification")
            rebuilt=_composite(layers)
            _need(rebuilt.tobytes()==_decode_png(preview,size).tobytes(),
                  "composite differs from editable layers")
            thumb=rebuilt.copy();thumb.thumbnail((128,128))
            _need(thumb.tobytes()==_decode_png(z.read("Thumbnails/thumbnail.png"),thumb.size).tobytes(),
                  "thumbnail mismatch")
    except CreativeDenied:
        raise
    except (OSError,ValueError,RuntimeError,KeyError,EOFError):
        raise CreativeDenied("invalid OpenRaster archive") from None
    except Exception as exc:
        # zipfile.BadZipFile is not an OSError in all supported runtimes.
        from zipfile import BadZipFile
        if isinstance(exc,BadZipFile):
            raise CreativeDenied("invalid OpenRaster archive") from None
        raise
    return {"layers":len(layers),"size":list(size),"source_sha256":hashlib.sha256(source).hexdigest(),
            "composite_verified":True}


@dataclass(frozen=True)
class BlenderRuntime:
    executable:Path
    exe_sha256:str
    worker:Path
    worker_sha256:str

    def verify(self):
        _need(isinstance(self.executable,Path) and self.executable.is_absolute()
              and self.executable.name.lower() in ("blender.exe","blender")
              and self.worker==_WORKER and _matches(_HASH,self.exe_sha256)
              and _matches(_HASH,self.worker_sha256),"invalid reviewed Blender runtime")
        try:
            _need(self.executable.resolve(strict=True)==self.executable,"noncanonical Blender path")
        except OSError:
            raise CreativeDenied("Blender runtime unavailable") from None
        _root(self.executable.parent)
        _need(_file_sha(self.executable,256*1024*1024)==self.exe_sha256 and
              _file_sha(self.worker,128*1024)==self.worker_sha256,
              "reviewed Blender runtime pin changed")


def _environment(temp=None):
    if os.name=="nt":
        root=os.environ.get("SystemRoot","")
        _need(Path(root).is_absolute(),"Windows runtime unavailable")
        env={"SystemRoot":root,"WINDIR":root,"PATH":str(Path(root)/"System32")}
    else:
        env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8"}
    if temp is not None:
        env.update(TEMP=str(temp),TMP=str(temp),TMPDIR=str(temp),
                   BLENDER_USER_RESOURCES=str(temp/"resources"),
                   BLENDER_USER_CONFIG=str(temp/"config"),
                   BLENDER_USER_SCRIPTS=str(temp/"scripts"))
    return env


def _run_child(argv,cwd,timeout,cancel,env=None):
    """Private fixed-command child helper. Direct child only; no shell or raw logs."""
    _need(not cancel.is_set(),"creative operation cancelled")
    try:
        p=subprocess.Popen(argv,cwd=str(cwd),env=_environment() if env is None else env,
             shell=False,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
             creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    except OSError:
        raise CreativeDenied("local creative runtime unavailable") from None
    deadline=time.monotonic()+timeout
    try:
        while p.poll() is None:
            _need(not cancel.is_set(),"creative operation cancelled")
            _need(time.monotonic()<deadline,"creative runtime deadline exceeded")
            cancel.wait(.05)
        _need(not cancel.is_set() and p.returncode==0,"creative worker failed or cancelled")
    finally:
        if p.poll() is None:
            try:
                p.kill()
                p.wait(timeout=5)
            except (OSError,subprocess.TimeoutExpired):
                raise CreativeDenied("owned creative child cleanup unconfirmed") from None


def _scene_worker(runtime,out,mode,timeout,cancel):
    runtime.verify()
    with TemporaryDirectory(prefix=".runtime-",dir=out) as d:
        argv=[str(runtime.executable),"--factory-startup","--disable-autoexec","--background",
              "--python-exit-code","1","--python",str(runtime.worker),"--",mode,str(out)]
        _run_child(argv,out,timeout,cancel,env=_environment(Path(d)))


def verify_scene(runtime,out,spec,cancel):
    # Separate trusted Blender process reopens the actual saved project.
    _read(out/"scene.blend")
    image=_decode_png(_read(out/"preview.png",4*1024*1024),(spec["width"],spec["height"]))
    _need(len(image.getcolors(maxcolors=256))>1 if image.getcolors(maxcolors=256) is not None else True,
          "scene preview is uniform")
    _scene_worker(runtime,out,"verify",30,cancel)
    result=_decode(_read(out/"verification.json",8192))
    expected={"mesh_objects":len(spec["objects"])+1,"materials":len(spec["objects"])+1,
              "size":[spec["width"],spec["height"]],"blender_version":"5.3.0",
              "render_device":"CPU","scene_verified":True,
              "spec_sha256":hashlib.sha256(validate_spec(spec)).hexdigest()}
    _need(result==expected,"Blender verification evidence mismatch")
    return result


@dataclass(frozen=True)
class Proposal:
    broker_id:str
    workspace:str
    epoch:str
    request_id:str
    payload:bytes
    digest:str


class CreativeBroker:
    """One owner-selected output directory and one active exact approval.

    The trusted host must keep the dedicated root private/ignored. Grants
    are not model tools. No persistent/global scheduler or adversarial OS
    isolation is claimed.
    """
    def __init__(self,root,workspace,epoch,*,blender=None,clock=time.monotonic):
        _need(_matches(_SCOPE,workspace) and _matches(_SCOPE,epoch)
              and (blender is None or type(blender) is BlenderRuntime) and callable(clock),
              "invalid owner creative settings")
        self.root=_root(root)
        s=_unlinked(self.root,directory=True)
        self._root_identity=(s.st_dev,s.st_ino)
        self.workspace,self.epoch=workspace,epoch
        self._blender,self._clock=blender,clock
        self._broker=uuid.uuid4().hex
        self._lock=threading.Lock()
        self._cancel=threading.Event()
        self._busy=False
        self._proposals={}
        self._grant=None
        self._attempts=0

    def _active(self):
        _need(not self._cancel.is_set(),"creative session revoked")

    def _known(self,p):
        return (type(p) is Proposal and type(p.request_id) is str and
                self._proposals.get(p.request_id)==p and
                hashlib.sha256(p.payload).hexdigest()==p.digest)

    def propose(self,spec):
        payload=validate_spec(spec)
        with self._lock:
            self._active()
            _need(len(self._proposals)<_MAX_ATTEMPTS,"pending proposal ceiling")
            p=Proposal(self._broker,self.workspace,self.epoch,uuid.uuid4().hex,
                       payload,hashlib.sha256(payload).hexdigest())
            self._proposals[p.request_id]=p
            return p

    def preview(self,p):
        with self._lock:
            self._active()
            _need(self._known(p),"unknown creative proposal")
            s=json.loads(p.payload)
            info={"kind":s["kind"],"size":[s["width"],s["height"]],
                  "digest":p.digest,"approval_required":True}
            if s["kind"]=="scene":
                info.update(mesh_objects=len(s["objects"])+1,editable_format="blend",
                            artifacts=["scene.blend","preview.png","verification.json","spec.json"])
            else:
                info.update(editable_layers=len(s["layers"])+1,editable_format="ora",
                            artifacts=["artwork.ora","source.png","preview.png","spec.json"])
            return info

    def approve_from_host(self,p):
        with self._lock:
            self._active()
            _need(not self._busy and self._known(p) and self._attempts<_MAX_ATTEMPTS,
                  "creative approval unavailable")
            token=uuid.uuid4().hex
            self._grant=(token,p,self._clock()+30)
            return token

    def invalidate_from_host(self):
        with self._lock:
            self._cancel.set()
            self._grant=None
            self._proposals.clear()

    def _check_root(self):
        s=_unlinked(_root(self.root),directory=True)
        _need((s.st_dev,s.st_ino)==self._root_identity,"creative root identity changed")
        with os.scandir(self.root) as entries:
            _need(sum(1 for _,_entry in zip(range(_MAX_JOBS+1),entries))<_MAX_JOBS,
                  "creative output directory capacity reached")

    def execute_from_host(self,p,token):
        with self._lock:
            grant,self._grant=self._grant,None
            self._active()
            _need(not self._busy and self._known(p) and grant is not None
                  and type(token) is str and (token,p)==grant[:2]
                  and self._clock()<grant[2] and self._attempts<_MAX_ATTEMPTS,
                  "missing, expired, mismatched or consumed creative approval")
            del self._proposals[p.request_id]
            self._attempts+=1
            self._busy=True
        try:
            spec=json.loads(validate_spec(p.payload))
            if spec["kind"]=="scene":
                _need(self._blender is not None,"reviewed Blender runtime required")
                self._blender.verify()
            self._check_root()
            self._active()
            _need(self._clock()<grant[2],"creative grant expired before dispatch")
            stage=self.root/(".pending-"+p.request_id)
            target=self.root/("job-"+p.request_id)
            _need(not os.path.lexists(target),"creative job collision")
            stage.mkdir(exist_ok=False)
            _write(stage/"spec.json",p.payload)
            if spec["kind"]=="scene":
                _scene_worker(self._blender,stage,"build",60,self._cancel)
                self._active()
                verification=verify_scene(self._blender,stage,spec,self._cancel)
                names={"scene.blend","preview.png","verification.json","spec.json"}
            else:
                build_image(stage,spec)
                self._active()
                verification=verify_image(stage,spec)
                names={"artwork.ora","source.png","preview.png","spec.json"}
            _need(_read(stage/"spec.json",_MAX_SPEC)==p.payload,"approved creative specification changed")
            _need({x.name for x in stage.iterdir()}==names,"unexpected creative output")
            artifacts={}
            for name in sorted(names):
                raw=_read(stage/name)
                artifacts[name]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
            _need(sum(x["bytes"] for x in artifacts.values())<=24*1024*1024,"creative output aggregate exceeds limit")
            with self._lock:
                self._active()
                _need(not os.path.lexists(target),"creative job collision")
                stage.rename(target)
                return {"status":"complete","workspaceId":self.workspace,"sessionEpoch":self.epoch,
                        "requestId":p.request_id,"spec_sha256":p.digest,"kind":spec["kind"],
                        "directory":str(target),"artifacts":artifacts,"verification":verification,
                        "external_api_used":False,"untrustedData":True}
        except CreativeDenied:
            raise
        except (OSError,ValueError,TypeError,KeyError,OverflowError,RecursionError):
            raise CreativeDenied("creative execution failed; no automatic retry") from None
        finally:
            with self._lock:
                self._busy=False
