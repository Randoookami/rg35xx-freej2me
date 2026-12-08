#!/usr/bin/env python3
"""Stage two isolated PCM09 arms using the existing verified PCM08 installer."""
import argparse
import importlib.util
from pathlib import Path
import shlex
import subprocess
import shutil

ROOT=Path(__file__).resolve().parents[1]
MODES=(100,1000)
IDENT="auto-the-sims-bowling-c00b0e66"
ROM="The Sims Bowling.jar"
ROM_HASH="dde9a0629c5d1cee11584b0fe9655bb26e6e3b2095700d017ba0dabefadc135b"
SOURCE="193d0425d5aa00b7747861494c06fedb93618dbb"
CORE_HASH="26bf63483394bc89ddc380cf2f9101a52e856f69d43e267e162ad403f36a37b1"
JAR_HASH="ec05c83d8caa73209226d84e816da885143937f359e1db6adc59768ed54cc291"

def backend(mode):
    if mode not in MODES:
        raise ValueError("invalid arm")
    # Independent module instance for each immutable arm. Never modify the
    # imported PCM08 defaults in another caller or mutate deployed files.
    spec=importlib.util.spec_from_file_location("pcm09_arm_"+str(mode),ROOT/"scripts/pcm08-device.py")
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.PREFIX="J2ME/pcm09-pause-"+str(mode)
    m.BASE=m.CARD+"/"+m.PREFIX
    m.DIRS=tuple(x.replace(m.OLD,m.PREFIX) for x in m.d.DIRS)
    m.SOURCE=SOURCE
    m.SOURCE_MARKER="PCM09_SOURCE"
    m.PINS={m.CORE:CORE_HASH,m.JAR:JAR_HASH}
    m.GAMES={IDENT:(ROM,ROM_HASH,"360x360","J2ME_PCM09_Sims_"+str(mode)+".sh")}
    old_shortcut=m.shortcut_text
    def shortcut(ident,rom):
        flags="-Dfreej2me.diag.pauseDelayMs="+str(mode)+" -Dfreej2me.diag.pauseTrace=true"
        return old_shortcut(ident,rom).replace("#!/bin/sh\n","#!/bin/sh\nexport JAVA_TOOL_OPTIONS="+shlex.quote(flags)+"\n",1)
    m.shortcut_text=shortcut
    return m

def pair():
    return {mode:backend(mode) for mode in MODES}

def verify_pair(root,arms):
    for m in arms.values(): m.s.safe_local(root)
    m0,m1=(arms[k] for k in MODES)
    m0.require({p.name for p in root.iterdir()}=={str(k) for k in MODES},"unexpected pair contents")
    _,h0,live0=m0.validate(root/"100")
    _,h1,live1=m1.validate(root/"1000")
    m0.require(live0==live1,"baseline drift between arms")
    for rel in (m0.SHARED[0],m0.SHARED[1],*m0.profiles(IDENT,ROM)[:2]):
        m0.require(h0[m0.PREFIX+"/"+rel]==h1[m1.PREFIX+"/"+rel],"arm payload differs: "+rel)
    print("PCM09_PAIR_GATE=PASS")

def stage(original,artifacts,root,adb,arms):
    m=arms[100]
    root=root.resolve()
    m.s.safe_local(root)
    m.require(not root.exists(),"pair output exists")
    for src in (original.resolve(),artifacts.resolve()):
        m.require(not root.is_relative_to(src) and not src.is_relative_to(root),"overlapping workspace")
    root.mkdir()
    try:
        for mode in MODES:
            arms[mode].stage(original,artifacts,root/str(mode),adb)
            for p in (root/str(mode)).rglob("*"):
                if p.is_file() and (p.suffix==".sh" or p.name=="java"):
                    subprocess.run(["sh","-n",str(p)],check=True)
        verify_pair(root,arms)
    except BaseException:
        shutil.rmtree(root)
        raise
    print("PCM09_STAGE_GATE=PASS 2 arms 16 files")

def deploy(root,adb,arms,*,write=False):
    root=root.resolve()
    verify_pair(root,arms)
    # Preflight both arms before making any writes. Each actual install
    # repeats all baseline and destination checks. No automatic rollback.
    for mode in MODES:
        arms[mode].install(root/str(mode),adb)
    if not write:
        print("PCM09_PREFLIGHT_GATE=PASS")
        return
    for mode in MODES:
        arms[mode].install(root/str(mode),adb,write=True)
    print("PCM09_DEPLOY_GATE=PASS 16 files")

def main():
    arms=pair()
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--adb",default=arms[100].d.DEFAULT_ADB)
    sub=ap.add_subparsers(dest="command",required=True)
    a=sub.add_parser("stage")
    a.add_argument("original",type=Path)
    a.add_argument("artifacts",type=Path)
    a.add_argument("output",type=Path)
    b=sub.add_parser("deploy")
    b.add_argument("stage",type=Path)
    b.add_argument("--install",action="store_true")
    args=ap.parse_args()
    adb=arms[100].d.Adb(args.adb)
    try:
        if args.command=="stage":
            stage(args.original,args.artifacts,args.output,adb,arms)
        else:
            deploy(args.stage,adb,arms,write=args.install)
    except (ValueError,OSError,KeyError,TypeError,RuntimeError,subprocess.SubprocessError) as exc:
        ap.exit(1,"ABORT: "+str(exc)+"\n")

if __name__=="__main__":
    main()
