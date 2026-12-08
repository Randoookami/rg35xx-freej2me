#!/usr/bin/env python3
"""Full repaired backend plus unload-time diagnostic counters for real frontend test."""
from pathlib import Path
import sys
import subprocess
ROOT=Path(__file__).resolve().parents[1]
def main(upstream,dest):
    subprocess.run([sys.executable,str(ROOT/"scripts/apply-pcm04-stress.py"),str(upstream),str(dest)],check=True)
    core=dest/"src/libretro/freej2me_libretro.c"
    old=core.read_text()
    anchor="void retro_unload_game(void) { pcm02_session_close(&pcm_session); }"
    if old.count(anchor)!=1: raise RuntimeError("unload anchor mismatch")
    core.write_text(old.replace(anchor,"""void retro_unload_game(void) {
    fprintf(stderr, "PCM04_FRONTEND_TRANSPORT ticks=%llu delivered=%llu silent=%llu dropped=%llu errors=%llu\\n",
        (unsigned long long)pcm_session.stream.ticks,
        (unsigned long long)pcm_session.stream.delivered,
        (unsigned long long)pcm_session.stream.silent,
        (unsigned long long)pcm_session.stream.dropped,
        (unsigned long long)pcm_session.stream.errors);
    pcm02_session_close(&pcm_session);
}"""))
    print("PCM04_FRONTEND_PATCH=PASS")
if __name__=="__main__":
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
