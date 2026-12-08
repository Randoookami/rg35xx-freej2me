#!/usr/bin/env python3
"""Static qualification of a matched PCM10 ARM/Java8 pair."""
import importlib.util
from pathlib import Path
import sys
import zipfile

spec=importlib.util.spec_from_file_location("pcm08",Path(__file__).with_name("verify-pcm08-arm.py"))
old=importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
abi=old.abi
CLASS="org/recompile/freej2me/Libretro.class"
ENCODER="org/recompile/freej2me/video/Rgb565.class"

def java_delta(reference,candidate):
    abi.jar_check(candidate,[CLASS,ENCODER,"org/recompile/freej2me/LibretroPcm02.class",
        "org/recompile/freej2me/pcm/PcmMixer.class","org/recompile/freej2me/pcm/PcmWavInput.class",
        "org/recompile/freej2me/pcm/PcmMidiBackend.class","org/recompile/freej2me/pcm/PcmClip.class"])
    with zipfile.ZipFile(reference) as a,zipfile.ZipFile(candidate) as b:
        for z in (a,b):
            abi.require(len(z.namelist())==len(set(z.namelist())),"duplicate JAR entries")
        ac={n for n in a.namelist() if n.endswith(".class")}
        bc={n for n in b.namelist() if n.endswith(".class")}
        abi.require(bc-ac=={ENCODER} and not ac-bc,"unexpected class inventory delta")
        data=b.read(CLASS)
        abi.require(all(x in data for x in (b"PCM10-RGB565LE-1",b"+PCM10:RGB565LE:1")),"Java startup wire markers missing")
        io="org/recompile/freej2me/Libretro$LibretroIO.class"
        abi.require(io in bc and b"org/recompile/freej2me/video/Rgb565" in b.read(io),"Java IO encoder reference missing")
        changed={n for n in ac if a.read(n)!=b.read(n)}
        outside={n for n in changed if n!=CLASS and not n.startswith("org/recompile/freej2me/Libretro$")}
        abi.require(CLASS in changed and not outside,"unexpected bytecode delta: "+repr(sorted(outside)))
        print("PCM10_CLASS_DELTA",len(changed),"added=1 outside_libretro=0")
    print("PCM10_JAVA_STATIC_GATE=PASS")

def core_delta(reference,candidate,arm):
    a,b=map(lambda p:old.exports(abi.readelf(p,"--dyn-syms","--wide")),(reference,candidate))
    if arm:
        a,b=map(old.inspect,(reference,candidate))
    abi.require(a==b,"export delta: "+repr((a-b,b-a)))
    abi.require(not any(n.startswith("pcm10_") for n in b),"private wire symbols exported")
    data=candidate.read_bytes()
    abi.require(all(x in data for x in (b"PCM10-RGB565LE-1",b"PCM10:RGB565LE:1",b"PCM10_VIDEO_PROTOCOL_ERROR")),"native wire markers missing")
    print("PCM10_LIBRETRO_EXPORTS",len(b))
    print("PCM10_CORE_STATIC_GATE=PASS")

def main(core,jar,art):
    abi.require(old.digest(core)==old.CORE_HASH and old.digest(jar)==old.JAR_HASH,"accepted binary pins differ")
    newcore=art/"freej2me_plus_libretro.so"
    newjar=art/"freej2me_plus-lr.jar"
    abi.require(old.digest(newcore)!=old.CORE_HASH and old.digest(newjar)!=old.JAR_HASH,"both paired artifacts must change")
    core_delta(core,newcore,True)
    java_delta(jar,newjar)
    print("PCM10_STATIC_ABI_GATE=PASS")

if __name__=="__main__":
    main(*(Path(p) for p in sys.argv[1:]))
