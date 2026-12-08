#!/usr/bin/env python3
"""Apply repaired full backend and read-only transport counters to a disposable build."""
from pathlib import Path
import sys
import subprocess

ROOT=Path(__file__).resolve().parents[1]
def main(upstream,dest):
    subprocess.run([sys.executable,str(ROOT/"scripts/apply-pcm03-ima.py"),str(upstream),str(dest)],check=True)
    subprocess.run([sys.executable,str(ROOT/"scripts/apply-pcm04-lifecycle.py"),str(dest)],check=True)
    core=dest/"src/libretro/freej2me_libretro.c"
    with core.open("a") as f:
        f.write("""
/* Host qualification only; read on the same thread as retro_run. */
__attribute__((visibility("default"))) void pcm04_metrics(uint64_t out[6])
{
    out[0]=pcm_session.stream.ticks;
    out[1]=pcm_session.stream.requested;
    out[2]=pcm_session.stream.delivered;
    out[3]=pcm_session.stream.silent;
    out[4]=pcm_session.stream.dropped;
    out[5]=pcm_session.stream.errors;
}
""")
    # The upstream GNU linker version script hides all non-retro symbols.
    # Export only the qualification counter reader, not the whole namespace.
    exports=dest/"src/libretro/link.T"
    old=exports.read_text()
    if old.count("global: retro_*;")!=1:
        raise RuntimeError("unexpected libretro export map")
    exports.write_text(old.replace("global: retro_*;", "global: retro_*; pcm04_metrics;"))
    print("PCM04_STRESS_PATCH=PASS")

if __name__=="__main__":
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
