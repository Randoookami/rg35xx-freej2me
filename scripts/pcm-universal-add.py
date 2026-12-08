#!/usr/bin/env python3
"""Add JARs and their profiles to the installed PCM Universal, never replace it."""
import argparse
import importlib.util
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("pcm07_deploy",ROOT/"scripts/deploy-pcm07-universal.py")
d=importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)
s=d.s
require=d.require
SHARED={s.PREFIX+"/core/"+s.CORE,s.PREFIX+"/"+s.BIN+"/"+s.JAR,
        s.PREFIX+"/"+s.BIN+"/java",s.PREFIX+"/dispatch.sh"}
DEST_DIRS=("Roms/JAVA","Roms/PORTS",s.PREFIX+"/options",
           s.PREFIX+"/launcher-config",s.PREFIX+"/config/FreeJ2ME-Plus")

def validate_jar(p):
    require(p.is_file() and not p.is_symlink(),"not a regular JAR: "+str(p))
    with zipfile.ZipFile(p) as z:
        require("META-INF/MANIFEST.MF" in z.namelist(),"missing manifest: "+p.name)
        require(any(n.endswith(".class") for n in z.namelist()),"missing classes: "+p.name)
        require(z.testzip() is None,"invalid JAR CRC: "+p.name)

def validate(original, root):
    original,root=original.resolve(),root.resolve()
    s.safe_local(root)
    old_files,old_hashes,old_roms=d.validate_stage(original)
    require({p.name for p in root.iterdir()}=={"generated","JAVA"},"unexpected addition contents")
    require(all(p.is_dir() and not p.is_symlink() for p in root.iterdir()),"unsafe addition directory")
    files,hashes,roms=d.validate_stage(root/"generated")
    require(SHARED <= hashes.keys(),"missing shared files")
    require(all(hashes[p]==old_hashes[p] for p in SHARED),"generated shared backend differs")
    new=set(files)-SHARED
    require(not ({p.casefold() for p in new}&{p.casefold() for p in old_files}),"profile already in original stage")
    require(not ({p.casefold() for p in roms}&{p.casefold() for p in old_roms}),"ROM already in original stage")
    local={p.name:p for p in (root/"JAVA").iterdir()}
    require(set(local)=={Path(p).name for p in roms},"ROM snapshot mismatch")
    payload={}
    for remote,h in roms.items():
        p=local[Path(remote).name]
        validate_jar(p)
        require(s.digest(p)==h,"ROM hash mismatch: "+p.name)
        payload[remote.removeprefix(d.CARD+"/")]=(p,h)
    for rel in new:
        payload[rel]=(d.checked(root/"generated",rel),hashes[rel])
    require(len(payload)==5*len(roms),"unexpected additions count")
    return payload,{p:old_hashes[p] for p in SHARED},roms

def stage(original,root,jars):
    original,root=original.resolve(),root.resolve()
    s.safe_local(root)
    require(not root.exists(),"output exists")
    require(not root.is_relative_to(original) and not original.is_relative_to(root),"overlapping workspace")
    _,_,old_roms=d.validate_stage(original)
    g=s.load("stage-universal-launcher")
    require(0<len(jars)<=200,"expected 1..200 new JARs")
    names=set()
    for p in jars:
        require(g.SAFE_JAR.fullmatch(p.name),"unsupported JAR name")
        require(p.name.casefold() not in names,"duplicate filename")
        require((d.CARD+"/Roms/JAVA/"+p.name).casefold() not in {k.casefold() for k in old_roms},"ROM already in original stage")
        validate_jar(p)
        names.add(p.name.casefold())
    root.mkdir()
    try:
        (root/"JAVA").mkdir()
        with tempfile.TemporaryDirectory(prefix="pcm-add-snapshot-",dir=Path.home()) as t:
            snap=Path(t)
            (snap/"artifacts").mkdir()
            for n,rel in ((s.CORE,s.PREFIX+"/core/"+s.CORE),(s.JAR,s.PREFIX+"/"+s.BIN+"/"+s.JAR)):
                shutil.copyfile(d.checked(original,rel),snap/"artifacts"/n)
            for p in jars:
                shutil.copyfile(p,root/"JAVA"/p.name)
            shutil.copytree(root/"JAVA",snap/"JAVA")
            s.stage(snap,root/"generated")
        payload,_,roms=validate(original,root)
        for rel,(_,h) in sorted(payload.items()):
            print(h,rel)
    except BaseException:
        shutil.rmtree(root)
        raise
    print("PCM_ADD_STAGE_GATE=PASS",len(roms),"games",len(payload),"new files")

def deploy(original,root,adb,*,install=False,resume=False):
    require(not resume or install,"--resume requires --install")
    payload,shared,roms=validate(original,root)
    adb.preflight()
    with tempfile.TemporaryDirectory(prefix="pcm-add-readback-",dir=Path.home()) as scratch:
        def verify(rel,h):
            remote=d.CARD+"/"+rel
            require(adb.state(remote)=="FILE" and d.remote_hash(adb,remote,scratch)==h,
                    "device hash mismatch: "+rel)
        for rel in DEST_DIRS:
            require(adb.state(d.CARD+"/"+rel)=="DIR","missing existing directory: "+rel)
        for rel,h in sorted(shared.items()):
            verify(rel,h)
        for rel,(_,h) in sorted(payload.items()):
            state=adb.state(d.CARD+"/"+rel)
            if resume and state=="FILE":
                verify(rel,h)
            else:
                require(state=="MISSING","destination exists: "+rel)
        print("PCM_ADD_PREFLIGHT_GATE=PASS",len(payload),"files")
        if not install:
            print("DRY_RUN_ONLY: no device writes")
            return
        for group in (sorted(p for p in payload if not p.startswith("Roms/PORTS/")),
                      sorted(p for p in payload if p.startswith("Roms/PORTS/"))):
            for rel in group:
                p,h=payload[rel]
                require(s.digest(p)==h,"local file changed: "+rel)
                remote=d.CARD+"/"+rel
                state=adb.state(remote)
                if state=="MISSING":
                    adb.push(p,remote)
                else:
                    require(resume and state=="FILE","destination appeared: "+rel)
                verify(rel,h)
            for rel in group:
                verify(rel,payload[rel][1])
        for i,(rel,(_,h)) in enumerate(sorted(payload.items()),1):
            verify(rel,h)
            print("VERIFIED",str(i)+"/"+str(len(payload)),rel)
        for rel,h in shared.items():
            verify(rel,h)
        adb.sync()
    print("PCM_ADD_DEPLOY_GATE=PASS",len(roms),"games",len(payload),"files")

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--adb",default=d.DEFAULT_ADB)
    sub=ap.add_subparsers(dest="command",required=True)
    a=sub.add_parser("stage")
    a.add_argument("original",type=Path)
    a.add_argument("output",type=Path)
    a.add_argument("jars",type=Path,nargs="+")
    b=sub.add_parser("deploy")
    b.add_argument("original",type=Path)
    b.add_argument("stage",type=Path)
    b.add_argument("--install",action="store_true")
    b.add_argument("--resume",action="store_true")
    args=ap.parse_args()
    try:
        if args.command=="stage":
            stage(args.original,args.output,args.jars)
        else:
            deploy(args.original,args.stage,d.Adb(args.adb),install=args.install,resume=args.resume)
    except (ValueError,OSError,KeyError,TypeError,RuntimeError,zipfile.BadZipFile,subprocess.SubprocessError) as exc:
        ap.exit(1,"ABORT: "+str(exc)+"\n")

if __name__=="__main__":
    main()
