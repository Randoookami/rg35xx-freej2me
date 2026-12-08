#!/usr/bin/env python3
"""Build an isolated native-only diagnostics overlay on the existing mixed backend."""
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "audio/pcm-bridge/diagnostics"

def replace(s, a, b):
    if s.count(a) != 1:
        raise RuntimeError("PCM08 anchor mismatch: " + repr(a))
    return s.replace(a, b)

def main(upstream, dest):
    subprocess.run([sys.executable, str(ROOT / "scripts/apply-pcm03-ima.py"), str(upstream), str(dest)], check=True)
    subprocess.run([sys.executable, str(ROOT / "scripts/apply-pcm04-lifecycle.py"), str(dest)], check=True)
    native = dest / "src/libretro"
    core = native / "freej2me_libretro.c"
    s = core.read_text()
    s = replace(s, '#include "pcm02_session.h"', '#include "pcm02_session.h"\n#include "pcm08_diag.h"\nstatic struct pcm08_diag pcm08;')
    s = replace(s, 'pcm02_session_tick(&pcm_session, pcm);\n\t\tif (AudioBatch) (void)AudioBatch(pcm, PCM02_FRAMES);',
                'pcm08_tick(&pcm08, &pcm_session, pcm, AudioBatch);')
    s = replace(s, 'if (!pcm02_session_open(&pcm_session)) return false;',
                'memset(&pcm08, 0, sizeof(pcm08));\n\tif (!pcm02_session_open(&pcm_session)) return false;')
    s = replace(s, 'void retro_unload_game(void) { pcm02_session_close(&pcm_session); }',
                'void retro_unload_game(void) { pcm08_report(&pcm08, &pcm_session); pcm02_session_close(&pcm_session); }')
    s = replace(s, 'void retro_deinit(void)\n{',
                'void retro_deinit(void)\n{\n\tpcm08_report(&pcm08, &pcm_session);')
    core.write_text(s)
    for name in ("pcm08_diag.h", "pcm08_diag.c"):
        shutil.copyfile(SRC / name, native / name)
    with (native / "Makefile.common").open("a") as f:
        f.write("\nSOURCES_C += pcm08_diag.c\n")
    print("PCM08_OVERLAY_GATE=PASS")

if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
