#!/usr/bin/env python3
"""One isolated Bounce probe, original PCM10 Java unchanged."""
import argparse
import importlib.util
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
def backend(art):
    spec=importlib.util.spec_from_file_location("pcm10_device",ROOT/"scripts/pcm10-device.py")
    p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
    m=p.backend()
    m.s.safe_local(art)
    core=m.d.checked(art,m.CORE);jar=m.d.checked(art,m.JAR)
    source=subprocess.check_output(["git","-C",str(ROOT),"rev-parse","HEAD"],text=True).strip()
    m.require((art/"PCM10_PROBE_SOURCE").read_text("ascii").strip()==source,"probe source mismatch")
    m.require(m.s.digest(jar)==p.JAR_HASH,"Java artifact differs from PCM10")
    spec=importlib.util.spec_from_file_location("verify",ROOT/"scripts/verify-pcm10-arm.py")
    v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
    v.old.inspect(core)
    m.require(b"PCM10_PROBE_FIRST_FRAME" in core.read_bytes(),"not a probe core")
    pins={m.CORE:m.s.digest(core),m.JAR:p.JAR_HASH}
    m.require((art/"SHA256SUMS").read_text("ascii")=="".join(h+"  "+n+"\n" for n,h in pins.items()),"build manifest mismatch")
    m.PREFIX="J2ME/pcm10-startup-probe-v1"
    m.BASE=m.CARD+"/"+m.PREFIX
    m.DIRS=tuple(x.replace(m.OLD,m.PREFIX) for x in m.d.DIRS)
    m.SOURCE=source;m.SOURCE_MARKER="PCM10_PROBE_SOURCE";m.PINS=pins
    rom,h,res,_=m.GAMES["bounce"]
    m.GAMES={"bounce":(rom,h,res,"J2ME_PCM10_Probe_Bounce.sh")}
    return m

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("original",type=Path)
    ap.add_argument("artifacts",type=Path)
    ap.add_argument("stage",type=Path)
    ap.add_argument("--install",action="store_true")
    args=ap.parse_args()
    m=backend(args.artifacts.resolve())
    adb=m.d.Adb(m.d.DEFAULT_ADB)
    if not args.stage.exists():
        m.stage(args.original,args.artifacts,args.stage,adb)
    m.require(len(m.validate(args.stage)[0])==8,"wrong probe payload size")
    m.install(args.stage,adb,write=args.install)
    print("PCM10_PROBE_INSTALL=PASS" if args.install else "PCM10_PROBE_PREFLIGHT=PASS")
if __name__=="__main__": main()
