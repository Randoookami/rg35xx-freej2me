#!/usr/bin/env python3
"""Stage and install the exact qualified PCM10 pair for three games."""
import argparse
import importlib.util
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
SOURCE="5bd1faaadb63a68a86c0c682b484c29d8f6b071a"
CORE_HASH="6813083a00777e6e94df5c16ed17b1c7e780c11ad6df255e5d078c704dab4265"
JAR_HASH="490d7d6a4c419688360535f4157f55b40a95c703230f07b80e7cdad49c703060"

def backend():
    spec=importlib.util.spec_from_file_location("pcm10_backend",ROOT/"scripts/pcm08-device.py")
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.PREFIX="J2ME/pcm10-video-v1"
    m.BASE=m.CARD+"/"+m.PREFIX
    m.DIRS=tuple(x.replace(m.OLD,m.PREFIX) for x in m.d.DIRS)
    m.SOURCE=SOURCE
    m.SOURCE_MARKER="PCM10_SOURCE"
    m.PINS={m.CORE:CORE_HASH,m.JAR:JAR_HASH}
    m.GAMES={
        "bounce":("Bounce.jar","77a24bf1de10ad8a1c440fc96aa1ed2e4b29f2102771f268eaa93ff910b55ee8","128x128","J2ME_PCM10_Bounce.sh"),
        "auto-bounce-tales-a4ef5a26":("Bounce Tales.jar","e4b7581500a3b14d5dccbc9b79bfd1b57adee49d6bd635b08eda32d57208dcf4","240x320","J2ME_PCM10_Bounce_Tales.sh"),
        "auto-the-sims-bowling-c00b0e66":("The Sims Bowling.jar","dde9a0629c5d1cee11584b0fe9655bb26e6e3b2095700d017ba0dabefadc135b","360x360","J2ME_PCM10_Sims.sh"),
    }
    return m

def stage(original,artifacts,out,adb,m):
    m.stage(original,artifacts,out,adb)
    for p in out.rglob("*"):
        if p.is_file() and (p.suffix==".sh" or p.name=="java"):
            subprocess.run(["sh","-n",str(p)],check=True)
    m.require(len(m.validate(out)[0])==16,"unexpected payload count")
    print("PCM10_STAGE_GATE=PASS 3 games 16 files")

def deploy(out,adb,m,write=False):
    m.require(len(m.validate(out)[0])==16,"unexpected payload count")
    m.install(out,adb,write=write)
    print("PCM10_DEPLOY_GATE=PASS 16 files" if write else "PCM10_PREFLIGHT_GATE=PASS 16 files")

def main():
    m=backend()
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--adb",default=m.d.DEFAULT_ADB)
    sub=ap.add_subparsers(dest="command",required=True)
    a=sub.add_parser("stage")
    a.add_argument("original",type=Path)
    a.add_argument("artifacts",type=Path)
    a.add_argument("output",type=Path)
    b=sub.add_parser("deploy")
    b.add_argument("stage",type=Path)
    b.add_argument("--install",action="store_true")
    args=ap.parse_args()
    adb=m.d.Adb(args.adb)
    try:
        if args.command=="stage":
            stage(args.original.resolve(),args.artifacts.resolve(),args.output.resolve(),adb,m)
        else:
            deploy(args.stage.resolve(),adb,m,write=args.install)
    except (ValueError,OSError,KeyError,TypeError,RuntimeError,subprocess.SubprocessError) as exc:
        ap.exit(1,"ABORT: "+str(exc)+"\n")

if __name__=="__main__":
    main()
