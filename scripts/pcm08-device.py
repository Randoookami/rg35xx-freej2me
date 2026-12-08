#!/usr/bin/env python3
"""Read-only stage and explicit additive install of two PCM08 diagnostic games."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("pcm07_deploy", ROOT / "scripts/deploy-pcm07-universal.py")
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)
s = d.s
require = d.require
CARD = d.CARD
OLD = s.PREFIX
PREFIX = "J2ME/pcm08-diagnostics-v1"
BASE = CARD + "/" + PREFIX
CORE = s.CORE
JAR = s.JAR
BIN = s.BIN
PINS = {CORE: "7932ca01c36113118d41c856476e9696fbc2388d030101ccbe5662b3925b8148",
        JAR: "1c233f84551f3e141d80a04f71fd59e305d377144a971fe7325a58fbeb4ff9d9"}
SOURCE = "18cae3a33ffdf80508612d98e31d46af21507402"
GAMES = {
    "bounce": ("Bounce.jar", "77a24bf1de10ad8a1c440fc96aa1ed2e4b29f2102771f268eaa93ff910b55ee8", "128x128", "J2ME_PCM08_Bounce.sh"),
    "auto-the-sims-bowling-c00b0e66": ("The Sims Bowling.jar", "dde9a0629c5d1cee11584b0fe9655bb26e6e3b2095700d017ba0dabefadc135b", "360x360", "J2ME_PCM08_Sims.sh"),
}
DIRS = tuple(x.replace(OLD, PREFIX) for x in d.DIRS)
SHARED = ("core/" + CORE, BIN + "/" + JAR, BIN + "/java", "dispatch.sh")

def profiles(ident, rom):
    return ("options/" + ident + ".opt", "config/FreeJ2ME-Plus/" + Path(rom).stem + ".opt",
            "launcher-config/" + ident + ".cfg")

def old_paths():
    return {OLD + "/" + p for p in SHARED} | {
        OLD + "/" + p for ident,(rom,_,_,_) in GAMES.items() for p in profiles(ident, rom)}

def expected_paths():
    return {PREFIX + "/" + p for p in SHARED} | {
        PREFIX + "/" + p for ident,(rom,_,_,_) in GAMES.items() for p in profiles(ident, rom)} | {
        "Roms/PORTS/" + name for _,_,_,name in GAMES.values()}

def roms():
    return {CARD + "/Roms/JAVA/" + rom: h for rom,h,_,_ in GAMES.values()}

def check_remote(adb, rel, h, scratch):
    remote = CARD + "/" + rel
    require(adb.state(remote) == "FILE" and d.remote_hash(adb, remote, scratch) == h,
            "Source differs or missing: " + remote)

def read_options(path, resolution):
    opts = s.parse_options(path.read_text("ascii"))
    for k,v in {"freej2me_resolution": resolution, "freej2me_sound":"on",
                "freej2me_numsynths":"1", "freej2me_midifont":"off", "freej2me_fps":"60"}.items():
        require(opts.get(k) == v, "Profile differs from accepted diagnostic conditions: " + str(path) + " " + k)
    return opts

def stage(original, artifacts, out, adb):
    original, artifacts, out = (p.resolve() for p in (original, artifacts, out))
    for p in (original, artifacts, out):
        s.safe_local(p)
    require(not out.exists(), "Output already exists")
    require(all(not out.is_relative_to(p) and not p.is_relative_to(out) for p in (original, artifacts)), "overlapping workspace")
    _, old_hashes, old_roms = d.validate_stage(original)
    require((artifacts / "PCM08_SOURCE").read_text("ascii").strip() == SOURCE, "wrong diagnostic source")
    for name,h in PINS.items():
        require(s.digest(d.checked(artifacts, name)) == h, "artifact pin mismatch: " + name)
    for path,h in roms().items():
        require(old_roms.get(path) == h, "Original ROM plan mismatch: " + path)
    require(old_paths() <= old_hashes.keys(), "Missing base profiles")
    adb.preflight()
    # Read live options; verify every other base input against accepted host stage.
    with tempfile.TemporaryDirectory(prefix="pcm08-snapshot-", dir=Path.home()) as tmp:
        snap = Path(tmp)
        live = {}
        for rel in sorted(old_paths()):
            if rel.endswith(".opt"):
                p = snap / str(len(live))
                require(adb.state(CARD + "/" + rel) == "FILE", "missing source option: " + rel)
                adb.pull(CARD + "/" + rel, p)
                live[rel] = s.digest(p)
            else:
                check_remote(adb, rel, old_hashes[rel], snap)
                live[rel] = old_hashes[rel]
        for remote,h in roms().items():
            check_remote(adb, remote.removeprefix(CARD + "/"), h, snap)
        out.mkdir()
        try:
            for rel in DIRS:
                (out / rel).mkdir(parents=True, exist_ok=True)
            for name,rel in ((CORE,SHARED[0]),(JAR,SHARED[1])):
                shutil.copyfile(artifacts / name, out / PREFIX / rel)
            for rel in SHARED[2:]:
                value = (original / OLD / rel).read_text("ascii")
                require(OLD in value, "missing old namespace: " + rel)
                s.write(out, PREFIX + "/" + rel, value.replace(OLD, PREFIX))
            # Reopen each exact snapshot file by pulling again, with a hash check.
            for ident,(rom,h,resolution,name) in GAMES.items():
                for rel in profiles(ident, rom):
                    old = OLD + "/" + rel
                    if rel.endswith(".opt"):
                        p = snap / ("option-" + str(len(list(snap.glob("option-*")))))
                        adb.pull(CARD + "/" + old, p)
                        require(s.digest(p) == live[old], "Live profile changed while staging")
                        read_options(p, resolution)
                        shutil.copyfile(p, out / PREFIX / rel)
                    else:
                        value = (original / old).read_text("ascii")
                        require(OLD in value, "missing old config namespace")
                        s.write(out, PREFIX + "/" + rel, value.replace(OLD, PREFIX))
                s.write(out, "Roms/PORTS/" + name,
                        "#!/bin/sh\nexec /bin/sh " + shlex.quote(BASE + "/dispatch.sh") + " " +
                        shlex.quote(ident) + " " + shlex.quote(CARD + "/Roms/JAVA/" + rom) + "\n")
            hashes = {p:s.digest(d.checked(out,p)) for p in sorted(expected_paths())}
            s.write(out, "SHA256SUMS", "".join(h + "  " + p + "\n" for p,h in hashes.items()))
            s.write(out, ".host-only/plan.json",
                    json.dumps({"schema":1,"source":SOURCE,"prefix":PREFIX,"baseline":live}, indent=2)+"\n")
            validate(out)
        except BaseException:
            shutil.rmtree(out)
            raise
    print("PCM08_STAGE_GATE=PASS", len(GAMES), "games", len(expected_paths()), "files")
    print("STAGE=" + str(out))

def validate(root):
    s.safe_local(root)
    expected = expected_paths()
    plan = json.loads(d.checked(root, ".host-only/plan.json").read_text("ascii"))
    require(plan.get("schema")==1 and plan.get("source")==SOURCE and plan.get("prefix")==PREFIX, "bad plan")
    live = plan["baseline"]
    require(set(live)==old_paths() and all(re.fullmatch(r"[0-9a-f]{64}", h) for h in live.values()), "bad baseline manifest")
    require(live[OLD+"/"+SHARED[0]] == s.PINS[CORE] and live[OLD+"/"+SHARED[1]] == s.PINS[JAR], "wrong baseline binaries")
    hashes = {}
    for line in d.checked(root,"SHA256SUMS").read_text("ascii").splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})  (.+)",line)
        require(m is not None, "bad manifest row")
        h,p = m.groups()
        require(p in expected and p not in hashes, "unexpected or duplicate path")
        hashes[p]=h
    require(set(hashes)==expected, "incomplete manifest")
    actual=set()
    for p in root.rglob("*"):
        require(not p.is_symlink(), "symlink not allowed")
        if p.is_file(): actual.add(p.relative_to(root).as_posix())
    require(actual==expected|{"SHA256SUMS",".host-only/plan.json"}, "unexpected stage files")
    for p,h in hashes.items():
        require(s.digest(d.checked(root,p))==h,"stage hash mismatch: "+p)
    require(hashes[PREFIX+"/"+SHARED[0]]==PINS[CORE] and hashes[PREFIX+"/"+SHARED[1]]==PINS[JAR],"candidate pin mismatch")
    for ident,(rom,_,resolution,name) in GAMES.items():
        for rel in profiles(ident,rom):
            if rel.endswith(".opt"):
                read_options(root/PREFIX/rel,resolution)
                require(hashes[PREFIX+"/"+rel]==live[OLD+"/"+rel],"profile snapshot mismatch")
        shortcut = "#!/bin/sh\nexec /bin/sh "+shlex.quote(BASE+"/dispatch.sh")+" "+shlex.quote(ident)+" "+shlex.quote(CARD+"/Roms/JAVA/"+rom)+"\n"
        require((root/"Roms/PORTS"/name).read_text("ascii")==shortcut,"wrong shortcut")
    for rel in (*SHARED[2:], *(profiles(i,v[0])[2] for i,v in GAMES.items())):
        p = root/PREFIX/rel
        text=p.read_text("ascii")
        require(PREFIX in text and OLD not in text,"unsafe namespace")
        require(hashlib.sha256(text.replace(PREFIX, OLD).encode("ascii")).hexdigest()==live[OLD+"/"+rel],
                "unexpected dispatcher/config change")
    return sorted(hashes,key=lambda p:(p.startswith("Roms/"),p)), hashes, live

def install(root,adb,*,write=False,resume=False):
    root=root.resolve()
    require(not resume or write,"--resume requires --install")
    files,hashes,live=validate(root)
    adb.preflight()
    with tempfile.TemporaryDirectory(prefix="pcm08-readback-",dir=Path.home()) as tmp:
        for p,h in sorted(live.items()):
            check_remote(adb,p,h,tmp)
        for p,h in roms().items():
            check_remote(adb,p.removeprefix(CARD+"/"),h,tmp)
        for p in DIRS:
            state=adb.state(CARD+"/"+p)
            require(state=="MISSING" or (resume and state=="DIR"),"directory conflict: "+p)
        for p in files:
            state=adb.state(CARD+"/"+p)
            if resume and state=="FILE":
                check_remote(adb,p,hashes[p],tmp)
            else:
                require(state=="MISSING","destination exists: "+p)
        print("PCM08_PREFLIGHT_GATE=PASS",len(files),"files")
        if not write:
            print("DRY_RUN_ONLY: no device writes")
            return
        for p in DIRS:
            adb.mkdir(CARD+"/"+p)
        # Finish and verify backend before publishing shortcuts.
        for group in ([p for p in files if not p.startswith("Roms/")],
                      [p for p in files if p.startswith("Roms/")]):
            for p in group:
                remote=CARD+"/"+p
                state=adb.state(remote)
                if state=="MISSING":
                    adb.push(d.checked(root,p),remote)
                else:
                    require(resume and state=="FILE","destination appeared: "+p)
                check_remote(adb,p,hashes[p],tmp)
            for p in group:
                check_remote(adb,p,hashes[p],tmp)
        for i,p in enumerate(files,1):
            check_remote(adb,p,hashes[p],tmp)
            print("VERIFIED",str(i)+"/"+str(len(files)),p)
        for p in DIRS:
            require(adb.state(CARD+"/"+p)=="DIR","missing directory: "+p)
        adb.sync()
    print("PCM08_DEPLOY_GATE=PASS",len(files),"files")

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--adb",default=d.DEFAULT_ADB)
    sub=ap.add_subparsers(dest="command",required=True)
    a=sub.add_parser("stage")
    a.add_argument("original",type=Path)
    a.add_argument("artifacts",type=Path)
    a.add_argument("output",type=Path)
    b=sub.add_parser("deploy")
    b.add_argument("stage",type=Path)
    b.add_argument("--install",action="store_true")
    b.add_argument("--resume",action="store_true")
    args=ap.parse_args()
    adb=d.Adb(args.adb)
    try:
        if args.command=="stage":
            stage(args.original,args.artifacts,args.output,adb)
        else:
            install(args.stage,adb,write=args.install,resume=args.resume)
    except (ValueError,OSError,KeyError,TypeError,RuntimeError,subprocess.SubprocessError) as exc:
        ap.exit(1,"ABORT: "+str(exc)+"\n")

if __name__=="__main__":
    main()
