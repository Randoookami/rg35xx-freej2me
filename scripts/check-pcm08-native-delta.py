#!/usr/bin/env python3
"""Compare freshly generated native trees; only the diagnostic overlay may differ."""
import argparse
from pathlib import Path

def files(root):
    return {p.relative_to(root).as_posix(): p for p in root.rglob("*") if p.is_file()}

def check(baseline, candidate):
    a, b = files(baseline), files(candidate)
    added = set(b) - set(a)
    removed = set(a) - set(b)
    changed = {name for name in set(a) & set(b) if a[name].read_bytes() != b[name].read_bytes()}
    if added != {"pcm08_diag.c", "pcm08_diag.h"} or removed or changed != {"freej2me_libretro.c", "Makefile.common"}:
        raise ValueError(f"Unexpected native delta: added={sorted(added)} removed={sorted(removed)} changed={sorted(changed)}")
    print("PCM08_NATIVE_DELTA", "added=" + ",".join(sorted(added)), "changed=" + ",".join(sorted(changed)))
    print("PCM08_NATIVE_DELTA_GATE=PASS")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("baseline", type=Path)
    ap.add_argument("candidate", type=Path)
    args = ap.parse_args()
    check(args.baseline, args.candidate)
