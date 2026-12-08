#!/usr/bin/env python3
"""Conservative static gate for the original RG35XX native ABI and Java 8 JARs."""
from pathlib import Path
import re
import struct
import subprocess
import sys
import zipfile

def require(ok,msg):
    if not ok: raise RuntimeError(msg)

def readelf(core,*args):
    return subprocess.check_output(["readelf",*args,str(core)],text=True,env={"LC_ALL":"C","PATH":"/usr/bin:/bin"})

def jar_check(path,required):
    with zipfile.ZipFile(path) as z:
        require(z.testzip() is None,"corrupt jar: "+str(path))
        names=set(z.namelist())
        require(set(required)<=names,"missing required classes: "+str(path))
        count=0
        for name in names:
            if not name.endswith(".class"):continue
            with z.open(name) as f:
                header=f.read(8)
            require(len(header)==8 and header[:4]==b"\xca\xfe\xba\xbe","bad class "+name)
            major=struct.unpack(">H",header[6:8])[0]
            require(45<=major<=52,"not Java 8 compatible: "+name+" major="+str(major))
            count+=1
        print("PCM05_JAR_CLASSES",path.name,count)

def main(root):
    core=root/"freej2me_plus_libretro.so"
    header=readelf(core,"-h")
    dynamic=readelf(core,"-d")
    attrs=readelf(core,"-A")
    symbols=readelf(core,"--dyn-syms","--wide")
    print(header,dynamic,attrs,sep="\n")
    require(re.search(r"Class:\s+ELF32",header),"not ELF32")
    require(re.search(r"Data:.*little endian",header),"not little endian")
    require(re.search(r"Machine:\s+ARM\s*$",header,re.M),"not ARM")
    require(re.search(r"Type:\s+DYN",header),"not shared ELF")
    require("Version5 EABI" in header and "soft-float ABI" in header,"not known-good EABI5 soft-float ABI")
    require("VFP registers" not in attrs,"hard-float calling convention")
    needed=set(re.findall(r"\(NEEDED\).*?\[(.*?)\]",dynamic))
    require(needed=={"libc.so.0"},"unexpected native dependencies: "+repr(needed))
    require("(TEXTREL)" not in dynamic,"text relocations")
    for sym in ("retro_init","retro_deinit","retro_run","retro_load_game","retro_unload_game","retro_get_system_av_info"):
        require(any(re.search(r"\b"+sym+r"(?:@@?\S+)?$",x) and " UND " not in x for x in symbols.splitlines()),"missing export "+sym)
    require("pcm04_metrics" not in symbols,"diagnostic-only export leaked into target build")
    jar_check(root/"freej2me_plus-lr.jar",[
        "org/recompile/freej2me/Libretro.class",
        "org/recompile/freej2me/LibretroPcm02.class",
        "org/recompile/freej2me/pcm/PcmMixer.class",
        "org/recompile/freej2me/pcm/PcmMidiBackend.class",
        "org/recompile/freej2me/pcm/PcmClip.class",
        "org/recompile/freej2me/pcm/PcmWavInput.class"])
    jar_check(root/"GervillProbe.jar",["GervillProbe.class"])
    print("PCM05_STATIC_ABI_GATE=PASS")
if __name__=="__main__":
    main(Path(sys.argv[1]).resolve())
