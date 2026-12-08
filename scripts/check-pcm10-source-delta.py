#!/usr/bin/env python3
"""Compare the generated candidate with both historical accepted source trees."""
from pathlib import Path
import sys

def inventory(root, native):
    root=root/"src"
    if not root.is_dir(): raise ValueError("missing source root: "+str(root))
    return {p.relative_to(root).as_posix():p for p in root.rglob("*")
            if p.is_file() and (p.relative_to(root).parts[0]=="libretro")==native}

def check(ref, candidate, native, added, changed):
    a,b=inventory(ref,native),inventory(candidate,native)
    actual_added=set(b)-set(a)
    removed=set(a)-set(b)
    actual_changed={p for p in a.keys()&b.keys() if a[p].read_bytes()!=b[p].read_bytes()}
    if actual_added!=added or removed or actual_changed!=changed:
        raise ValueError(f"unexpected {'native' if native else 'Java/non-native'} source delta: added={sorted(actual_added)} removed={sorted(removed)} changed={sorted(actual_changed)}")
    print("PCM10_DELTA", "native" if native else "Java/non-native",
          "added="+",".join(sorted(actual_added)), "changed="+",".join(sorted(actual_changed)))

def verify(native_ref,java_ref,candidate):
    check(native_ref,candidate,True,{"libretro/pcm10_"+p for p in ("rgb565.c","rgb565.h","wire.c","wire.h")},
          {"libretro/freej2me_libretro.c","libretro/Makefile.common"})
    check(java_ref,candidate,False,{"org/recompile/freej2me/video/Rgb565.java"},
          {"org/recompile/freej2me/Libretro.java"})
    if (java_ref/"build.xml").read_bytes()!=(candidate/"build.xml").read_bytes():
        raise ValueError("unexpected build.xml change")
    print("PCM10_SOURCE_DELTA_GATE=PASS")

if __name__=="__main__":
    verify(*(Path(p) for p in sys.argv[1:]))
