#!/usr/bin/env python3
"""Qualify local candidate JAR and retain exact accepted native core."""
import hashlib
import importlib.util
from pathlib import Path
import sys
import zipfile

CORE_HASH="26bf63483394bc89ddc380cf2f9101a52e856f69d43e267e162ad403f36a37b1"
JAR_HASH="1c233f84551f3e141d80a04f71fd59e305d377144a971fe7325a58fbeb4ff9d9"
CLASS="org/recompile/freej2me/Libretro.class"
spec=importlib.util.spec_from_file_location("abi",Path(__file__).with_name("verify-pcm05-arm.py"))
abi=importlib.util.module_from_spec(spec)
spec.loader.exec_module(abi)

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def verify(old,art):
    core=art/"freej2me_plus_libretro.so"
    new=art/"freej2me_plus-lr.jar"
    abi.require(sha(core)==CORE_HASH and sha(old)==JAR_HASH,"accepted pin mismatch")
    abi.require(sha(new)!=JAR_HASH,"candidate JAR unchanged")
    abi.jar_check(new,[CLASS,"org/recompile/freej2me/LibretroPcm02.class",
                       "org/recompile/freej2me/pcm/PcmMixer.class",
                       "org/recompile/freej2me/pcm/PcmMidiBackend.class",
                       "org/recompile/freej2me/pcm/PcmClip.class",
                       "org/recompile/freej2me/pcm/PcmWavInput.class"])
    with zipfile.ZipFile(old) as a, zipfile.ZipFile(new) as b:
        ac={n for n in a.namelist() if n.endswith(".class")}
        bc={n for n in b.namelist() if n.endswith(".class")}
        abi.require(ac==bc,"class inventory differs")
        data=b.read(CLASS)
        abi.require(all(x in data for x in (b"freej2me.diag.pauseDelayMs",b"freej2me.diag.pauseTrace",b"PCM09_AUTOPAUSE")),"missing probe markers")
        changed=sorted(n for n in ac if a.read(n)!=b.read(n))
        abi.require(CLASS in changed,"Libretro.class unchanged")
        # Different JDK builds can change class bytes; report rather than claim equivalence.
        print("PCM09_CLASS_DELTA_COUNT",len(changed))
        print("PCM09_CLASS_DELTA_OUTSIDE_LIBRETRO",sum(not (n==CLASS or n.startswith("org/recompile/freej2me/Libretro$")) for n in changed))
    print("PCM09_STATIC_GATE=PASS")

if __name__=="__main__":
    verify(Path(sys.argv[1]),Path(sys.argv[2]))
