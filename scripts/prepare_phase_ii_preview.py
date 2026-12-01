"""Build/recover an unsigned, isolated Phase II local preview on this machine.

Only the explicitly reviewed commits and already-installed runtime pins are
admitted. No network, installation of dependencies, model startup, private
data migration, release publishing or production deployment. The manifest
detects drift; it is not a signature or an adversarial same-user sandbox.
"""
from __future__ import annotations
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys

SAT_COMMIT="b0a9786dae4ea69ec8690bc544df09f99f842d55"
TRANSPORT_COMMIT="faf285a3760ae51f73fd7463f5b7b7b7953536e9"
GUI_COMMIT="146a768da1ff3dc5850bff2f3618e59a0863a9d4"
CLI_COMMIT="ae13ea5bbf0a797e20a4ea9b17763306ef66468e"
NATIVE_EXE_SHA256="f338531f3c422c9d2210aba73e22ec223ab641f1ce2a32f6fbf50e701d97099a"
PINS={
"config/deployment.json":"3ae61a579c03acd3223f2bb3354dfc210dedb51258faeb29b3f0599ccd1a5455",
"scripts/satelligence_local_chat.py":"043d0a5a0e228200434841cec381d83769c1607856ed0cec39f0db39bba3d3b5",
"scripts/satelligence_desktop_controls.py":"1e916a9cf27b0d2e36e4e629e16a0897d5179d341f7a939c5efa2db7a2740702",
"scripts/satelligence_memory.py":"091244bd922e355126d10249088a243c083beb25047ed84edf7ec0e9b00e281f",
"scripts/satelligence_mterm_readonly.py":"dc6edd80270e1f7105f1d9efbf1ea42f91514f8ccb62c8d4a84e7252499a503b",
"scripts/satelligence_desktop_media.py":"db4be4780bcf7457f6fb258aab41d05f4a801c0e80ccd3ec17c191cf13fc145b",
"scripts/satelligence_creative.py":"1494aafdd53b2528a801779c8886b523720cb2eba8fdaabff6d894f6b32774fd",
"scripts/satelligence_blender_worker.py":"1594b778cc114364dda2670108ab221d945bbee18fa6b2e5b89dc8e0dbe7d5d9",
"scripts/satelligence_multimodal.py":"a68d424eedafa044f001f82cd053442859d129f9929f67fecce136b4860ca367",
"scripts/satelligence_ocr_worker.ps1":"56e070814547acb5a40d6665fb50f6ab68ca46aa0ff67de8454c317be184265c",
}
TRANSPORT_PINS={**PINS,
"scripts/satelligence_local_chat.py":"871f367282f998e42c227d80695f907cedb2fa941225c953225c6af7d0d0e1f2",
}
LEGACY_SOURCES={"satelligence":SAT_COMMIT,"gui":GUI_COMMIT,"cli_reference":CLI_COMMIT}
TRANSPORT_SOURCES={"satelligence":TRANSPORT_COMMIT,"gui":GUI_COMMIT,"cli_reference":CLI_COMMIT}
EXTERNAL_PINS={
"python":"4d6f5f81a4bca11191c4c7c6b43632694d0a4ce74e068619d8fdc161d469859a",
"node":"88769901875e13e26ee712839fdf316c3182711f27ce9e328dd02fd56d8500bc",
"cli":"40913566b2d549f022ca27b4603537744fa5fc2d659367e7d00010f61195544b",
"blender":"739a8167f81fc3dbcabaa448bb5335923b04c91f9a2408fd979c778e14d3d642",
"ocr":"d8f182560210d43baaf767d482ad1dc1207372522e91413b9d5e515a875e552d",
}
MAX_FILES=512
MAX_TOTAL=512*1024*1024
MAX_FILE=256*1024*1024
HEX=re.compile(r"[0-9a-f]{64}",re.ASCII)

class PreviewDenied(RuntimeError):pass

def need(ok,message):
    if not ok:raise PreviewDenied(message)

def unlinked(p,directory=False,system_file=False):
    s=p.lstat()
    need(not stat.S_ISLNK(s.st_mode) and not
         (getattr(s,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0x400)),
         "linked preview path denied")
    if directory:need(stat.S_ISDIR(s.st_mode),"not a directory")
    else:need(stat.S_ISREG(s.st_mode) and (s.st_nlink==1 or system_file)
              and 0<s.st_size<=MAX_FILE,"invalid preview file")
    return s

def root(p):
    need(isinstance(p,Path) and p.is_absolute(),"absolute directory required")
    r=p.resolve(strict=True)
    need(os.path.normcase(str(r))==os.path.normcase(str(p)),"canonical directory required")
    for x in (r,*r.parents):unlinked(x,True)
    return r

def hash_file(p,system_file=False):
    a=unlinked(p,system_file=system_file)
    with p.open("rb") as f:
        st=os.fstat(f.fileno())
        need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)==
             (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns),"file changed")
        h=hashlib.file_digest(f,"sha256").hexdigest()
    b=unlinked(p,system_file=system_file)
    need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)==
         (b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns),"file changed")
    return {"bytes":a.st_size,"sha256":h}

def require_reviewed_native_executable(digest):
    need(digest==NATIVE_EXE_SHA256,"native executable is not the reviewed GUI build")

def canonical(v):
    return json.dumps(v,sort_keys=True,ensure_ascii=True,indent=2,allow_nan=False).encode("ascii")+b"\n"

def remove_created_file(p,identity):
    try:
        s=p.lstat()
        if (s.st_dev,s.st_ino)==identity and stat.S_ISREG(s.st_mode) and not (
            getattr(s,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0x400)):
            p.unlink()
    except OSError:
        pass

def write_new(p,v):
    identity=None
    try:
        with p.open("xb") as f:
            s=os.fstat(f.fileno());identity=(s.st_dev,s.st_ino)
            f.write(canonical(v))
    except Exception:
        if identity is not None:remove_created_file(p,identity)
        raise
    return identity

def read_json(p,max_size=65536):
    need(unlinked(p).st_size<=max_size,"metadata bound")
    def pairs(rows):
        d={}
        for k,v in rows:
            need(k not in d,"duplicate metadata key");d[k]=v
        return d
    return json.loads(p.read_bytes().decode("utf-8-sig","strict"),object_pairs_hook=pairs)

def run(argv,cwd=None,env=None,timeout=120):
    p=subprocess.run([str(x) for x in argv],cwd=cwd,env=env,stdin=subprocess.DEVNULL,
                     stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
    need(p.returncode==0,"reviewed local command failed: "+Path(str(argv[0])).name)
    return p.stdout

def git(repo,*args):
    return run(["git","-C",repo,*args],timeout=20)

def source_clean(repo,commit):
    need(git(repo,"rev-parse","HEAD").decode().strip()==commit and
         not git(repo,"status","--porcelain","--untracked-files=no"),
         "reviewed source checkout changed")

def pins_for_sources(sources):
    if sources==LEGACY_SOURCES:return PINS
    if sources==TRANSPORT_SOURCES:return TRANSPORT_PINS
    raise PreviewDenied("unreviewed preview source binding")

def fixed_profile(p,external,pins=PINS):
    return {
       "python":external["python"],"installRoot":str(p/"backend"),
       "pythonSha256":EXTERNAL_PINS["python"],
       "scriptSha256":pins["scripts/satelligence_local_chat.py"],
       "configSha256":pins["config/deployment.json"],"model":"mtech-local","timeoutMs":190000,
       "controls":{"workerSha256":pins["scripts/satelligence_desktop_controls.py"],
                   "memorySha256":pins["scripts/satelligence_memory.py"],
                   "bridgeSha256":pins["scripts/satelligence_mterm_readonly.py"],
                   "memoryPath":str(p/"data"/"satelligence-memory.sqlite"),
                   "cli":{"node":external["node"],"node_sha256":EXTERNAL_PINS["node"],
                          "install_root":external["cli"],"runtime_sha256":EXTERNAL_PINS["cli"]}},
       "media":{"workerSha256":pins["scripts/satelligence_desktop_media.py"],
                "creativeSha256":pins["scripts/satelligence_creative.py"],
                "blenderWorkerSha256":pins["scripts/satelligence_blender_worker.py"],
                "intakeSha256":pins["scripts/satelligence_multimodal.py"],
                "ocrWorkerSha256":pins["scripts/satelligence_ocr_worker.ps1"],
                "outputRoot":str(p/"outputs"),
                "blender":{"executable":external["blender"],"exe_sha256":EXTERNAL_PINS["blender"]},
                "ocr":{"executable":external["ocr"],"exe_sha256":EXTERNAL_PINS["ocr"]}}
    }

def inventory(p):
    result={};total=0
    for name in ("app","backend"):
        base=root(p/name)
        for directory,dirs,files in os.walk(base,followlinks=False):
            here=Path(directory);unlinked(here,True)
            for d in dirs:unlinked(here/d,True)
            for f in files:
                file=here/f;key=file.relative_to(p).as_posix()
                need(key.casefold() not in {x.casefold() for x in result},"case alias")
                entry=hash_file(file)
                total+=entry["bytes"]
                need(len(result)<MAX_FILES and total<=MAX_TOTAL,"preview inventory bound")
                result[key]=entry
    result["owner-profile.json"]=hash_file(p/"owner-profile.json")
    return result

def restricted_env():
    base=os.environ["SystemRoot"]
    # Only the reviewed OS path and temporary path; no inherited API keys or
    # development PATH / Qt plugin overrides. Child has ordinary user access.
    return {"SystemRoot":base,"WINDIR":base,"PATH":str(Path(base)/"System32")+";"+base,
            "TEMP":os.environ["TEMP"],"TMP":os.environ["TEMP"]}

def verify_external(p,profile):
    # All hashes in this command come from the reviewed exact source table.
    for key,filename in (("python",profile["python"]),("node",profile["controls"]["cli"]["node"]),
                         ("blender",profile["media"]["blender"]["executable"]),
                         ("ocr",profile["media"]["ocr"]["executable"])):
        file=Path(filename);root(file.parent)
        need(file.resolve(strict=True)==file and
             hash_file(file,system_file=key=="ocr")["sha256"]==EXTERNAL_PINS[key],
             "external runtime pin changed")
    need(Path(sys.executable).resolve()==Path(profile["python"]),"reviewed interpreter required")
    check="""import sys,json
from pathlib import Path
p=json.loads(Path(sys.argv[1]).read_text(encoding='ascii'))
sys.path.insert(0,str(Path(p['installRoot'])/'scripts'))
from satelligence_mterm_readonly import Installation
from satelligence_creative import BlenderRuntime
from satelligence_multimodal import OcrRuntime
c=p['controls']['cli']; Installation(Path(c['node']),c['node_sha256'],Path(c['install_root']),c['runtime_sha256']).verify()
b=p['media']['blender']; BlenderRuntime(Path(b['executable']),b['exe_sha256'],Path(p['installRoot'])/'scripts/satelligence_blender_worker.py',p['media']['blenderWorkerSha256']).verify()
o=p['media']['ocr']; OcrRuntime(Path(o['executable']),o['exe_sha256'],p['media']['ocrWorkerSha256']).verify()
print('PINNED_RUNTIME_OK')
"""
    need(run([profile["python"],"-I","-S","-B","-c",check,p/"owner-profile.json"],
             cwd=p,env=restricted_env(),timeout=45).strip()==b"PINNED_RUNTIME_OK",
         "companion runtime verification failed")

def verify(p,expected,*,external=True):
    p=root(p)
    need(type(expected) is str and HEX.fullmatch(expected),"explicit manifest digest required")
    need(hash_file(p/"manifest.json")["sha256"]==expected,"manifest pin mismatch")
    m=read_json(p/"manifest.json",512*1024)
    need(set(m)=={"schemaVersion","kind","sources","external","files"} and m["schemaVersion"]==1 and
         m["kind"]=="unsigned-local-development-preview","invalid preview manifest")
    pins=pins_for_sources(m["sources"])
    e=m["external"]
    need(type(e) is dict and set(e)==set(EXTERNAL_PINS) and all(type(v) is str and Path(v).is_absolute() for v in e.values()),
         "invalid external runtime binding")
    for name in ("data","workspace","outputs"):root(p/name)
    actual=inventory(p)
    need(actual==m["files"],"preview immutable inventory changed")
    backend={k[8:]:v["sha256"] for k,v in actual.items() if k.startswith("backend/")}
    need(backend==pins,"reviewed companion content changed")
    need("app/mterm.exe" in actual and "app/platforms/qwindows.dll" in actual and
         "app/sqldrivers/qsqlite.dll" in actual,"packaged native prerequisites absent")
    require_reviewed_native_executable(actual["app/mterm.exe"]["sha256"])
    profile=read_json(p/"owner-profile.json")
    need(profile==fixed_profile(p,e,pins),"owner profile is not the reviewed binding")
    if external:verify_external(p,profile)
    return m

def new_target(p):
    need(p.is_absolute() and not os.path.lexists(p),"fresh preview destination required")
    parent=root(p.parent)
    need(p.parent==parent,"noncanonical preview parent")
    p.mkdir(exist_ok=False)
    for name in ("app","backend","data","workspace","outputs"):
        (p/name).mkdir(exist_ok=False)
    return root(p)

def _finish(p,e,sources=LEGACY_SOURCES):
    pins=pins_for_sources(sources)
    write_new(p/"owner-profile.json",fixed_profile(p,e,pins))
    # Only immutable program/config files enter the manifest, never user data.
    m={"schemaVersion":1,"kind":"unsigned-local-development-preview",
       "sources":sources,
       "external":e,"files":inventory(p)}
    manifest=p/"manifest.json"
    identity=None
    try:
        identity=write_new(manifest,m)
        digest=hash_file(manifest)["sha256"]
        verify(p,digest)
    except Exception:
        if identity is not None:remove_created_file(manifest,identity)
        raise
    return digest,identity

def finish(p,e,sources=LEGACY_SOURCES):
    return _finish(p,e,sources)[0]

def copy_payload(source,target,files,replacements=None,replacement_pins=None):
    replacements=replacements or {}
    replacement_pins=replacement_pins or {}
    need(set(replacements)==set(replacement_pins) and
         set(replacements).issubset(set(files)-{"owner-profile.json"}),
         "invalid immutable payload replacement set")
    for name,entry in files.items():
        if name=="owner-profile.json":continue
        dst=target/name
        dst.parent.mkdir(parents=True,exist_ok=True)
        if name in replacements:
            blob=replacements[name]
            need(hashlib.sha256(blob).hexdigest()==replacement_pins[name],
                 "replacement payload pin mismatch")
            with dst.open("xb") as out:out.write(blob)
            need(hash_file(dst)["sha256"]==replacement_pins[name],"replacement copy mismatch")
        else:
            with (source/name).open("rb") as src,dst.open("xb") as out:
                shutil.copyfileobj(src,out)
            need(hash_file(dst)==entry,"preview recovery copy mismatch")

def prepare(sat,gui,qt,compiler,target):
    sat,gui,qt,compiler=map(root,(sat,gui,qt,compiler))
    source_clean(sat,SAT_COMMIT);source_clean(gui,GUI_COMMIT)
    # Extract reviewed blobs, not arbitrary current checkout files.
    blobs={}
    for name,h in PINS.items():
        blob=git(sat,"show",SAT_COMMIT+":"+name)
        need(hashlib.sha256(blob).hexdigest()==h,"reviewed git blob hash mismatch: "+name)
        blobs[name]=blob
    old=read_json(gui/"out/satelligence-protocol/owner-local-profile.json")
    cli=read_json(sat/".state/slice06-mterm-live-profile.json")
    b=read_json(sat/".state/slice11-creative-profile.json")
    o=read_json(sat/".state/slice12-ocr-profile-bgra8.json")
    need(old["pythonSha256"]==EXTERNAL_PINS["python"] and cli["node_sha256"]==EXTERNAL_PINS["node"]
         and cli["runtime_sha256"]==EXTERNAL_PINS["cli"] and b["exe_sha256"]==EXTERNAL_PINS["blender"]
         and o["exe_sha256"]==EXTERNAL_PINS["ocr"],"prior reviewed runtime profile changed")
    e={"python":old["python"],"node":cli["node"],"cli":cli["install_root"],
       "blender":b["executable"],"ocr":o["executable"]}
    target=new_target(target)
    for name,blob in blobs.items():
        f=target/"backend"/name;f.parent.mkdir(parents=True,exist_ok=True)
        with f.open("xb") as out:out.write(blob)
    exe=gui/"out/satelligence-protocol/native/mterm.exe"
    root(exe.parent);h=hash_file(exe)
    require_reviewed_native_executable(h["sha256"])
    shutil.copyfile(exe,target/"app/mterm.exe")
    need(hash_file(target/"app/mterm.exe")==h,"native executable copy mismatch")
    deploy=qt/"bin/windeployqt.exe";unlinked(deploy)
    env=restricted_env();env["PATH"]=str(compiler/"bin")+";"+str(qt/"bin")+";"+env["PATH"]
    run([deploy,"--release","--compiler-runtime","--no-translations","--no-opengl-sw",
        "--no-system-d3d-compiler","--no-system-dxc-compiler",
        "--skip-plugin-types","generic,networkinformation,tls",
        "--exclude-plugins","qsqlmimer,qsqlodbc,qsqlpsql",
        "--dir",target/"app",target/"app/mterm.exe"],cwd=target/"app",env=env,timeout=120)
    # windeployqt selects the Windows platform plugin by default. Include
    # the matching installed offscreen plugin for isolated startup tests.
    plugin=qt/"plugins/platforms/qoffscreen.dll"
    unlinked(plugin)
    shutil.copyfile(plugin,target/"app/platforms/qoffscreen.dll")
    need(hash_file(plugin)==hash_file(target/"app/platforms/qoffscreen.dll"),
         "offscreen platform plugin copy mismatch")
    for source,name in ((gui/"LICENSE","LICENSE-MTerm.txt"),
                        (gui/"native/third_party/libvterm/LICENSE","LICENSE-libvterm.txt")):
        shutil.copyfile(source,target/"app"/name)
    need(not any("webengine" in p.name.lower() or p.name.lower() in ("node.exe","electron.exe")
                 for p in (target/"app").rglob("*")),"unexpected bundled runtime")
    source_clean(sat,SAT_COMMIT);source_clean(gui,GUI_COMMIT)
    return finish(target,e)

def recover(source,expected,target):
    source=root(source)
    m=verify(source,expected)
    target=new_target(target)
    # Copy only the immutable inventory; never copy source data/workspace/outputs.
    copy_payload(source,target,m["files"])
    return finish(target,m["external"],m["sources"])

def upgrade_transport(source,expected,sat_repo,target):
    source=root(source)
    m=verify(source,expected)
    need(m["sources"]==LEGACY_SOURCES,"transport upgrade requires a legacy preview")
    sat_repo=root(sat_repo)
    chat_blob=None
    for name,digest in TRANSPORT_PINS.items():
        blob=git(sat_repo,"show",TRANSPORT_COMMIT+":"+name)
        need(hashlib.sha256(blob).hexdigest()==digest,
             "reviewed transport source blob hash mismatch: "+name)
        if name=="scripts/satelligence_local_chat.py":chat_blob=blob
    need(chat_blob is not None,"reviewed transport module is missing")
    target=new_target(target)
    chat_path="backend/scripts/satelligence_local_chat.py"
    copy_payload(source,target,m["files"],
                 {chat_path:chat_blob},
                 {chat_path:TRANSPORT_PINS["scripts/satelligence_local_chat.py"]})
    digest,manifest_identity=_finish(target,m["external"],TRANSPORT_SOURCES)
    try:
        install_versioned_launcher(target,digest)
        verify(target,digest)
    except Exception:
        remove_created_file(target/"manifest.json",manifest_identity)
        raise
    return digest

def install_versioned_launcher(p,manifest_digest):
    source=Path(__file__).resolve(strict=True)
    unlinked(source)
    helper=p/"prepare_phase_ii_preview.py"
    with source.open("rb") as src,helper.open("xb") as dst:
        shutil.copyfileobj(src,dst)
    helper_digest=hash_file(helper)["sha256"]
    need(hash_file(source)["sha256"]==helper_digest,"versioned helper copy mismatch")
    profile=read_json(p/"owner-profile.json")
    def quote(value):return str(value).replace("'","''")
    wrapper=("[CmdletBinding()]\nparam([switch]$Check)\n$ErrorActionPreference='Stop'\n"
        f"$python='{quote(profile['python'])}'\n"
        "$script=Join-Path $PSScriptRoot 'prepare_phase_ii_preview.py'\n"
        f"$expected='{manifest_digest}'\n"
        f"if((Get-FileHash -LiteralPath $python -Algorithm SHA256).Hash.ToLowerInvariant() -ne '{EXTERNAL_PINS['python']}'){{throw 'Reviewed interpreter changed; do not launch'}}\n"
        f"if((Get-FileHash -LiteralPath $script -Algorithm SHA256).Hash.ToLowerInvariant() -ne '{helper_digest}'){{throw 'Reviewed launcher implementation changed; do not launch'}}\n"
        "$action=if($Check){'verify'}else{'launch'}\n"
        "& $python -I -B $script $action --source $PSScriptRoot --manifest-sha256 $expected\n"
        "if($LASTEXITCODE){throw 'Preview verification or execution failed'}\n")
    with (p/"Start-Satelligence-Preview.ps1").open("x",encoding="utf-8",newline="\n") as out:
        out.write(wrapper)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    a=sub.add_parser("prepare")
    for k in ("sat","gui","qt","compiler","target"):a.add_argument("--"+k,required=True,type=Path)
    for name in ("verify","launch","recover","upgrade-transport"):
        a=sub.add_parser(name)
        a.add_argument("--source",required=True,type=Path)
        a.add_argument("--manifest-sha256",required=True)
        if name in ("recover","upgrade-transport"):a.add_argument("--target",required=True,type=Path)
        if name=="upgrade-transport":a.add_argument("--sat-repo",required=True,type=Path)
    args=p.parse_args()
    try:
        if args.action=="prepare":
            digest=prepare(args.sat,args.gui,args.qt,args.compiler,args.target)
            print("PREVIEW_MANIFEST_SHA256="+digest,flush=True)
        elif args.action=="recover":
            digest=recover(args.source,args.manifest_sha256,args.target)
            print("RECOVERY_MANIFEST_SHA256="+digest,flush=True)
        elif args.action=="upgrade-transport":
            digest=upgrade_transport(args.source,args.manifest_sha256,args.sat_repo,args.target)
            print("TRANSPORT_UPGRADE_MANIFEST_SHA256="+digest,flush=True)
        else:
            m=verify(args.source,args.manifest_sha256)
            print("PREVIEW_VERIFIED "+str(len(m["files"]))+" pinned files",flush=True)
            if args.action=="launch":
                p=root(args.source)
                # Explicit owner action. No server start, background jobs or
                # fallback. This is an unsigned dev UI, not a sandbox.
                return subprocess.call([str(p/"app/mterm.exe"),"--workspace",str(p/"workspace"),
                    "--data-dir",str(p/"data"),"--satelligence-installation",str(p/"owner-profile.json")],
                    cwd=p/"app",env=restricted_env())
        return 0
    except (PreviewDenied,OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError) as e:
        print("Preview denied: "+(str(e) if isinstance(e,PreviewDenied) else "local prerequisite or verification failure"),file=sys.stderr)
        return 1

if __name__=="__main__":raise SystemExit(main())
