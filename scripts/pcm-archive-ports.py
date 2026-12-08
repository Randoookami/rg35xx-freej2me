#!/usr/bin/env python3
"""Archive known obsolete J2ME shortcuts only; verify stable library first."""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import uuid

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("pcm_add",ROOT/"scripts/pcm-universal-add.py")
a=importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)
d,s=a.d,a.s
require=d.require
PORTS=d.CARD+"/Roms/PORTS"
JAVA=d.CARD+"/Roms/JAVA"

def inventory(adb, directory):
    # Use relative paths and explicitly skip dot entries. The target shell's
    # absolute hidden glob expansion did not pass the original strict parser.
    # A framed protocol preserves spaces and detects unexpected output.
    q=shlex.quote(directory)
    raw=adb.shell('cd '+q+' || exit 1; echo PCM_LIST_BEGIN; '
                  'for p in ./* ./.*; do '
                  'case "$p" in ./.|./..) continue ;; esac; '
                  'if test -e "$p"; then echo "PCM_ENTRY:$p"; fi; '
                  'done; echo PCM_LIST_OK')
    # Windows ADB / target terminal can introduce extra empty lines.
    # Ignore only empty LF records, never whitespace-only or malformed records.
    # FAT filenames cannot contain newline characters.
    lines=[row for row in raw.split("\n") if row != ""]
    require(len(lines)>=2 and lines[0]=="PCM_LIST_BEGIN" and lines[-1]=="PCM_LIST_OK",
            "inventory framing failed for "+directory+": "+repr(raw[:4000]))
    names=[]
    for row in lines[1:-1]:
        prefix="PCM_ENTRY:./"
        require(row.startswith(prefix),"invalid inventory record for "+directory+": "+repr(row))
        name=row[len(prefix):]
        require(name not in ("",".","..") and "/" not in name and "\\" not in name
                and all(ord(c)>=32 and c!="\x7f" for c in name) and "\ufffd" not in name,
                "invalid inventory name for "+directory+": "+repr(row))
        names.append(name)
    require(len(names)==len(set(names)),"duplicate inventory names for "+directory+": "+repr(names))
    return sorted(names)

def launcher(namespace,ident,rom,comment="",flags=""):
    return ("#!/bin/sh\n"+comment+("export JAVA_TOOL_OPTIONS="+shlex.quote(flags)+"\n" if flags else "")+
            "exec /bin/sh "+shlex.quote(d.CARD+"/J2ME/"+namespace+"/dispatch.sh")+" "+
            shlex.quote(ident)+" "+shlex.quote(JAVA+"/"+rom)+"\n").encode("ascii")

def expected(original):
    plan=json.loads(d.checked(original,".host-only/plan.json").read_text("ascii"))
    games={g["id"]:g["rom_file"] for g in plan["games"]}
    out={}
    for ident,rom in games.items():
        suffix=ident.replace("-","_")+".sh"
        out["J2ME_"+suffix]={launcher("universal-v1",ident,rom,c) for c in (
            "# Generated entry; all runtime logic lives in one dispatcher.\n",
            "# Auto-generated incremental entry for the already-installed universal dispatcher.\n")}
        out["J2ME_AUDIO_"+suffix]={launcher("audio-dmix-v1",ident,rom)}
        if ident in ("bounce","diamond-rush"):
            for n in ("05","06"):
                out["J2ME_PCM"+n+"_"+suffix]={launcher("pcm"+n+"-hardware-01",ident,rom)}
        if ident=="bounce":
            out["J2ME_PCM08_Bounce.sh"]={launcher("pcm08-diagnostics-v1",ident,rom)}
        if ident=="auto-the-sims-bowling-c00b0e66":
            out["J2ME_PCM08_Sims.sh"]={launcher("pcm08-diagnostics-v1",ident,rom)}
            for mode in (100,1000):
                out["J2ME_PCM09_Sims_"+str(mode)+".sh"]={launcher("pcm09-pause-"+str(mode),ident,rom,
                    flags="-Dfreej2me.diag.pauseDelayMs="+str(mode)+" -Dfreej2me.diag.pauseTrace=true")}
    return out

def stable(original,addition,adb,scratch):
    files,hashes,roms=d.validate_stage(original)
    payload,shared,new_roms=a.validate(original,addition)
    adb.preflight()
    for rel,h in {**shared,**{p:hashes[p] for p in files if p.startswith("Roms/PORTS/")},
                  **{p:h for p,(_,h) in payload.items() if p.startswith("Roms/PORTS/")}}.items():
        remote=d.CARD+"/"+rel
        require(adb.state(remote)=="FILE" and d.remote_hash(adb,remote,scratch)==h,"stable file differs: "+rel)
    for remote,h in {**roms,**new_roms}.items():
        require(adb.state(remote)=="FILE" and d.remote_hash(adb,remote,scratch)==h,"stable ROM differs: "+remote)
    # User-edited options are intentionally not compared to initial hashes.
    for rel in set(files)|set(payload):
        if rel.endswith((".opt",".cfg")):
            require(adb.state(d.CARD+"/"+rel)=="FILE","missing stable profile: "+rel)
    keep={Path(p).name for p in set(files)|set(payload) if p.startswith("Roms/PORTS/")}
    require(len(keep)==len(roms)+len(new_roms),"stable shortcut count mismatch")
    print("PCM_ARCHIVE_STABLE_GATE=PASS",len(keep),"games")
    return keep

def prepare(original,addition,backup,adb):
    s.safe_local(backup)
    require(not backup.exists(),"backup exists")
    require(all(not backup.is_relative_to(p) and not p.is_relative_to(backup) for p in (original,addition)),"workspace overlap")
    with tempfile.TemporaryDirectory(dir=Path.home()) as scratch:
        keep=stable(original,addition,adb,scratch)
        names=inventory(adb,PORTS)
        require(keep<=set(names),"stable shortcut missing from inventory")
        roms=inventory(adb,JAVA)
        allow=expected(original)
        require(not keep&allow.keys(),"allowlist overlaps stable")
        backup.mkdir()
        (backup/"shortcuts").mkdir()
        selected={}
        for name in names:
            if name not in allow:
                print("KEEP",name)
                continue
            remote=PORTS+"/"+name
            if adb.state(remote)!="FILE":
                print("KEEP unexpected file type",name)
                continue
            with tempfile.TemporaryDirectory(dir=scratch) as t:
                p=Path(t)/"shortcut"
                adb.pull(remote,p)
                if p.read_bytes() not in allow[name]:
                    print("KEEP unrecognized content",name)
                    continue
                target=backup/"shortcuts"/name
                target.write_bytes(p.read_bytes())
                selected[name]=s.digest(target)
                print("ARCHIVE",name)
        (backup/"ports-before.txt").write_text("\n".join(names)+"\n",encoding="utf-8")
        (backup/"java.txt").write_text("\n".join(roms)+"\n",encoding="utf-8")
        archive="J2ME/ports-archive-"+uuid.uuid4().hex[:12]
        (backup/"plan.json").write_text(json.dumps({"schema":1,"archive":archive,"files":selected},indent=2)+"\n",encoding="ascii")
        (backup/"SHA256SUMS").write_text("".join(h+"  shortcuts/"+n+"\n" for n,h in sorted(selected.items())),encoding="ascii")
    print("PCM_ARCHIVE_PLAN_GATE=PASS",len(selected),"shortcuts; no device writes")
    print("BACKUP="+str(backup))
    print("DEVICE_ARCHIVE="+d.CARD+"/"+archive)

def apply(original,addition,backup,adb):
    s.safe_local(backup)
    plan=json.loads(d.checked(backup,"plan.json").read_text("ascii"))
    require(plan["schema"]==1 and re.fullmatch(r"J2ME/ports-archive-[0-9a-f]{12}",plan["archive"]),"invalid archive plan")
    selected=plan["files"]
    allow=expected(original)
    require(set(selected)<=allow.keys(),"unexpected candidate")
    require({p.name for p in (backup/"shortcuts").iterdir()}==set(selected),"backup inventory differs")
    archive=d.CARD+"/"+plan["archive"]
    with tempfile.TemporaryDirectory(dir=Path.home()) as scratch:
        keep=stable(original,addition,adb,scratch)
        before=inventory(adb,PORTS)
        require(keep<=set(before) and not keep&selected.keys(),"stable shortcut conflict")
        require(adb.state(archive)=="MISSING","archive already exists; inspect previous attempt")
        # Validate the entire local backup and every live candidate before any write.
        for name,h in selected.items():
            p=d.checked(backup,"shortcuts/"+name)
            require(p.read_bytes() in allow[name] and s.digest(p)==h,"backup mismatch: "+name)
            require(adb.state(PORTS+"/"+name)=="FILE" and d.remote_hash(adb,PORTS+"/"+name,scratch)==h,"source changed: "+name)
        if not selected:
            print("PCM_ARCHIVE_GATE=PASS 0 shortcuts; no device writes")
            return
        adb.mkdir(archive)
        for name,h in sorted(selected.items()):
            src,dst=PORTS+"/"+name,archive+"/"+name
            require(d.remote_hash(adb,src,scratch)==h and adb.state(dst)=="MISSING","source/destination changed: "+name)
            qs,qd=map(shlex.quote,(src,dst))
            adb.marker("test -f "+qs+" && test ! -e "+qd+" && mv "+qs+" "+qd+
                       " && test ! -e "+qs+" && test -f "+qd,"MOVE_OK")
            require(adb.state(src)=="MISSING" and d.remote_hash(adb,dst,scratch)==h,"archive readback mismatch: "+name)
            print("ARCHIVED_OK",name)
        adb.sync()
        after=inventory(adb,PORTS)
        require(set(after)==set(before)-selected.keys(),"unexpected PORTS inventory change")
        require(set(inventory(adb,archive))==set(selected),"archive inventory mismatch")
        for name,h in selected.items():
            require(d.remote_hash(adb,archive+"/"+name,scratch)==h,"final archive readback mismatch: "+name)
        stable(original,addition,adb,scratch)
        (backup/"ports-after.txt").write_text("\n".join(after)+"\n",encoding="utf-8")
    print("PCM_ARCHIVE_GATE=PASS",len(selected),"shortcuts")
    print("DEVICE_ARCHIVE="+archive)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("original",type=Path)
    ap.add_argument("addition",type=Path)
    ap.add_argument("backup",type=Path)
    ap.add_argument("--apply",action="store_true")
    ap.add_argument("--adb",default=d.DEFAULT_ADB)
    args=ap.parse_args()
    try:
        (apply if args.apply else prepare)(args.original.resolve(),args.addition.resolve(),args.backup.resolve(),d.Adb(args.adb))
    except (ValueError,OSError,KeyError,TypeError,RuntimeError,subprocess.SubprocessError) as exc:
        ap.exit(1,"ABORT: "+str(exc)+"\n")

if __name__=="__main__":
    main()
