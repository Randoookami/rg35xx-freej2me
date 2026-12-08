#!/usr/bin/env python3
"""Compare regenerated source trees before any compilation."""
from pathlib import Path
import sys

def inventory(root):
    return {p.relative_to(root).as_posix(): p for p in root.rglob("*") if p.is_file()}

def check(reference,candidate):
    a,b=map(inventory,(reference,candidate))
    if a.keys()!=b.keys():
        raise RuntimeError("PCM09 source inventory differs")
    changed={p for p in a if a[p].read_bytes()!=b[p].read_bytes()}
    if changed!={"org/recompile/freej2me/Libretro.java"}:
        raise RuntimeError("Unexpected PCM09 source delta: "+repr(sorted(changed)))
    print("PCM09_JAVA_DELTA_GATE=PASS")

if __name__=="__main__":
    check(Path(sys.argv[1]),Path(sys.argv[2]))
