#!/usr/bin/env python3
"""PCM11.6: discover JARs already on TF2, add only missing profiles and shortcuts."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import shlex
import subprocess
import tempfile
import zipfile
import importlib.util

spec = importlib.util.spec_from_file_location("pcm11", Path(__file__).with_name("pcm11-universal.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
p,d,s = m.p,m.d,m.s
require = m.require
g = p.load("stage-universal-launcher")
a = p.load("pcm-archive-ports")
BASE = m.PREFIX
TARGET = d.CARD + "/" + BASE
ROM = "Roms/JAVA"
PORTS = "Roms/PORTS"
TAG = "J2ME_PCM11_"
# FAT-safe ASCII, including ampersand; generated shell arguments are quoted.
SAFE_JAR = re.compile(r"[A-Za-z0-9 _().+&-]+\.jar", re.I)
CONFIG = BASE + "/config/FreeJ2ME-Plus"
OPT = BASE + "/options"
CFG = BASE + "/launcher-config"
TEMPLATE_ID = "auto-bounce-tales-a4ef5a26"
TEMPLATE = OPT + "/" + TEMPLATE_ID + ".opt"
CFG_TEMPLATE = CFG + "/" + TEMPLATE_ID + ".cfg"
PINS = {BASE + "/" + rel:m.PINS[name] for name,rel in m.PAIR.items()}
PINS.update({
    BASE + "/dispatch.sh":"f45937efc50720dcf0b06c0aa9c73890c9ff27ea1fc5480627e7e33279d1a074",
    BASE + "/" + s.BIN + "/java":"13f1daaa6782462bd52de3ced0ef651efedf03f96aaec45d958f0fd7f2169e7f",
})
TEMPLATE_PINS = {
    TEMPLATE:"92ab9d9ef4d4df7d44babc9e9a7264d41f5db7d2b2624ad04d364a1ed3ede224",
    CFG_TEMPLATE:"d67a0c32d7e8af5868784c3efeb50ef0fa1b6ae18c13b731663df9f249a23b0a",
}
DIRS = (ROM, PORTS, OPT, CFG, CONFIG)

def shortcut(ident, name):
    return "#!/bin/sh\nexec /bin/sh " + shlex.quote(TARGET + "/dispatch.sh") + " " + shlex.quote(ident) + " " + shlex.quote(d.CARD + "/" + ROM + "/" + name) + "\n"

def decode_shortcut(filename, content):
    lines = content.splitlines()
    require(len(lines)==2 and lines[0]=="#!/bin/sh", "unexpected shortcut format: " + filename)
    parts = shlex.split(lines[1])
    require(len(parts)==5 and parts[:3]==["exec","/bin/sh",TARGET+"/dispatch.sh"], "unexpected shortcut command: " + filename)
    ident, path = parts[3:]
    name = Path(path).name
    require(g.SAFE_ID.fullmatch(ident) and SAFE_JAR.fullmatch(name)
            and path == d.CARD+"/"+ROM+"/"+name
            and filename == TAG+ident.replace("-","_")+".sh"
            and content == shortcut(ident,name), "invalid shortcut mapping: "+filename)
    return ident,name

def checked_jar(path):
    """Read archive only, never extract or execute. Java ZipCoder expects UTF-8."""
    with zipfile.ZipFile(path) as z:
        infos=z.infolist()
        require(0 < len(infos) <= 20000 and sum(i.file_size for i in infos)<=256*1024*1024,
                "JAR expansion limit")
        for i in infos:
            if not i.flag_bits & 0x800:
                try:
                    i.orig_filename.encode("cp437").decode("utf-8")
                except UnicodeError:
                    raise ValueError("non-UTF8 ZIP entry name (Java MALFORMED risk)") from None
        manifest=z.read("META-INF/MANIFEST.MF")
        require(any(i.filename.endswith(".class") for i in infos), "missing classes")
        require(any(line.lower().startswith(b"midlet-1:") for line in manifest.splitlines()),
                "missing MIDlet-1")
        require(z.testzip() is None, "JAR CRC failure")

def unique_names(names):
    require(len(names)==len({n.casefold() for n in names}), "FAT case collision")

def discover(roms, registered):
    """roms: name -> sha256; registered: id -> name. Keep registered ids unchanged."""
    unique_names(list(roms))
    unique_names(list(registered.values()))
    known={name:ident for ident,name in registered.items()}
    require(known.keys() <= roms.keys(), "registered ROM missing")
    seen={roms[name] for name in known}
    used=set(registered)
    result=[]
    for name,h in sorted(roms.items(),key=lambda item:item[0].casefold()):
        if name in known:
            continue
        if h in seen:
            result.append((name,"DUPLICATE",None))
            continue
        if not SAFE_JAR.fullmatch(name):
            result.append((name,"UNSUPPORTED_FILENAME",None))
            continue
        ident="auto-"+g.slug(Path(name).stem)+"-"+hashlib.sha256(name.encode("utf-8")).hexdigest()[:8]
        require(ident not in used,"generated ID collision")
        used.add(ident)
        # A malformed first copy must not hide a subsequent valid copy; duplicates
        # of new content are resolved only after archive validation in scan().
        result.append((name,"CANDIDATE",ident))
    return result

def read_templates(stage):
    s.safe_local(stage)
    out={}
    for rel,h in TEMPLATE_PINS.items():
        path=d.checked(stage,rel)
        require(s.digest(path)==h,"template mismatch: "+rel)
        out[rel]=path.read_text("ascii")
    values=s.parse_options(out[TEMPLATE])
    require(len(values)==47 and values["freej2me_resolution"]=="240x320"
            and values["freej2me_sound"]=="on" and values["freej2me_fps"]=="60",
            "unexpected default profile")
    return out

def payload(ident,name,templates):
    opts=templates[TEMPLATE]
    cfg=templates[CFG_TEMPLATE]
    token=TARGET+"/options/"+TEMPLATE_ID+".opt"
    require(cfg.count(token)==1,"template options path mismatch")
    return {OPT+"/"+ident+".opt":opts,
            CONFIG+"/"+Path(name).stem+".opt":opts,
            CFG+"/"+ident+".cfg":cfg.replace(token,TARGET+"/options/"+ident+".opt"),
            PORTS+"/"+TAG+ident.replace("-","_")+".sh":shortcut(ident,name)}

def scan(stage, adb, scratch):
    templates=read_templates(stage)
    adb.preflight()
    inv={}
    for directory in DIRS:
        inv[directory]=a.inventory(adb,d.CARD+"/"+directory)
        unique_names(inv[directory])
    def verify(rel,h):
        remote=d.CARD+"/"+rel
        require(adb.state(remote)=="FILE" and d.remote_hash(adb,remote,scratch)==h,
                "immutable file mismatch: "+rel)
    for rel,h in PINS.items():
        verify(rel,h)
    registered={}
    protected=dict(PINS)
    for filename in inv[PORTS]:
        if not filename.casefold().startswith(TAG.casefold()):
            continue
        rel=PORTS+"/"+filename
        require(adb.state(d.CARD+"/"+rel)=="FILE","invalid shortcut file type: "+filename)
        with tempfile.TemporaryDirectory(dir=scratch) as tmp:
            f=Path(tmp)/"shortcut"
            adb.pull(d.CARD+"/"+rel,f)
            ident,name=decode_shortcut(filename,f.read_text("ascii"))
            protected[rel]=s.digest(f)
        require(ident not in registered,"duplicate registered ID")
        registered[ident]=name
        for dest in payload(ident,name,templates):
            if dest==rel:
                continue
            require(adb.state(d.CARD+"/"+dest)=="FILE","missing registered profile: "+dest)
            protected[dest]=d.remote_hash(adb,d.CARD+"/"+dest,scratch)
    for ident,(name,h) in p.GAMES.items():
        require(registered.get(ident)==name,"accepted registration missing: "+ident)
    names=[n for n in inv[ROM] if n.lower().endswith(".jar")]
    require(len(names)<=200,"maximum 200 JARs per scan")
    roms={}
    jar_dir=scratch/"jars"
    jar_dir.mkdir()
    local={}
    for i,name in enumerate(names):
        remote=d.CARD+"/"+ROM+"/"+name
        require(adb.state(remote)=="FILE","not a regular JAR: "+name)
        # Neutral local filename avoids unsupported FAT/Windows name handling.
        f=jar_dir/(str(i)+".jar")
        adb.pull(remote,f)
        roms[name]=s.digest(f)
        local[name]=f
    for _,(name,h) in p.GAMES.items():
        require(roms.get(name)==h,"accepted ROM changed: "+name)
    print("REGISTERED",len(registered),"JAR_FILES",len(roms))
    seen={roms[name] for name in registered.values()}
    additions={}
    selected={}
    for name,status,ident in discover(roms,registered):
        if status!="CANDIDATE":
            print("SKIP",status,repr(name))
            continue
        if roms[name] in seen:
            print("SKIP DUPLICATE",repr(name))
            continue
        try:
            checked_jar(local[name])
        except (ValueError,KeyError,OSError,RuntimeError,NotImplementedError,zipfile.BadZipFile) as exc:
            print("SKIP INVALID_JAR",repr(name),str(exc))
            continue
        files=payload(ident,name,templates)
        for rel,content in files.items():
            directory,filename=rel.rsplit("/",1)
            require(filename.casefold() not in {n.casefold() for n in inv[directory]},
                    "existing destination: "+rel)
            require(rel.casefold() not in {n.casefold() for n in additions},"planned collision: "+rel)
            additions[rel]=content
        selected[name]=roms[name]
        seen.add(roms[name])
        print("NEW",ident,repr(name),"240x320 sound=on fps=60")
    return inv,protected,roms,selected,additions

def run(stage,adb,*,apply=False):
    with tempfile.TemporaryDirectory(prefix="pcm11-library-",dir=Path.home()) as tmp:
        scratch=Path(tmp)
        inv,protected,roms,selected,additions=scan(stage,adb,scratch)
        print("PCM11_LIBRARY_PLAN_GATE=PASS",len(selected),"new games",len(additions),"new files")
        if not apply:
            print("DRY_RUN_ONLY: no device writes")
            return
        if not additions:
            print("PCM11_LIBRARY_GATE=PASS 0 new games 0 new files")
            return
        for directory,names in inv.items():
            require(a.inventory(adb,d.CARD+"/"+directory)==names,"inventory changed: "+directory)
        def verify(rel,h):
            require(adb.state(d.CARD+"/"+rel)=="FILE" and
                    d.remote_hash(adb,d.CARD+"/"+rel,scratch)==h,"readback mismatch: "+rel)
        for rel,h in protected.items():
            verify(rel,h)
        for name,h in roms.items():
            verify(ROM+"/"+name,h)
        for rel in additions:
            require(adb.state(d.CARD+"/"+rel)=="MISSING","destination exists: "+rel)
        stage_out=scratch/"stage"
        stage_out.mkdir()
        for rel,content in additions.items():
            s.write(stage_out,rel,content)
        hashes={rel:s.digest(stage_out/rel) for rel in additions}
        for group in (sorted(k for k in additions if not k.startswith(PORTS+"/")),
                      sorted(k for k in additions if k.startswith(PORTS+"/"))):
            for rel in group:
                require(adb.state(d.CARD+"/"+rel)=="MISSING","destination appeared: "+rel)
                adb.push(stage_out/rel,d.CARD+"/"+rel)
                verify(rel,hashes[rel])
                print("VERIFIED",rel)
            for rel in group:
                verify(rel,hashes[rel])
        for rel,h in {**protected,**hashes}.items():
            verify(rel,h)
        for name,h in roms.items():
            verify(ROM+"/"+name,h)
        for directory,names in inv.items():
            added={rel.rsplit("/",1)[1] for rel in additions if rel.rsplit("/",1)[0]==directory}
            require(set(a.inventory(adb,d.CARD+"/"+directory))==set(names)|added,"final inventory mismatch: "+directory)
        adb.sync()
        print("PCM11_LIBRARY_GATE=PASS",len(selected),"new games",len(additions),"new files")

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("stage",type=Path,help="accepted PCM11.2 host stage (templates only)")
    ap.add_argument("--adb",default=d.DEFAULT_ADB)
    ap.add_argument("--apply",action="store_true")
    args=ap.parse_args()
    try:
        run(args.stage.resolve(),d.Adb(args.adb),apply=args.apply)
    except (ValueError,OSError,KeyError,TypeError,RuntimeError,subprocess.SubprocessError) as exc:
        ap.exit(1,"PCM11_LIBRARY_GATE=FAIL: "+str(exc)+"\n")

if __name__=="__main__":
    main()
