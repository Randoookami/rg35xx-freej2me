#!/usr/bin/env python3
"""Apply synthetic PCM02 integration only to a disposable pinned checkout."""
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "audio/pcm-bridge/integration"
PIN = "52b25f75824d247c23e352625be45157bfe87620"


def replace(s, old, new):
    if s.count(old) != 1:
        raise RuntimeError("expected exactly one anchor: " + repr(old[:100]))
    return s.replace(old, new)


def main(upstream, dest):
    if dest.exists() or not upstream.is_dir():
        raise RuntimeError("new disposable destination required")
    head = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip()
    if head != PIN:
        raise RuntimeError("wrong pinned upstream")
    subprocess.run(["git", "clone", "--local", "--no-hardlinks", "--quiet", str(upstream), str(dest)], check=True)
    subprocess.run(["git", "-C", str(dest), "checkout", "--detach", "--quiet", PIN], check=True)
    subprocess.run([sys.executable, str(ROOT / "scripts/apply-midlet-exit-experiment.py"), str(dest)], check=True)
    with (ROOT / "patches/0001-rg35xx-rgb565.patch").open("rb") as f:
        subprocess.run(["patch", "--batch", "-d", str(dest), "-p1"], stdin=f, check=True)
    native = dest / "src/libretro"
    core = native / "freej2me_libretro.c"
    s = core.read_text()
    changes = [
        ('#include "libretro.h"', '#include "libretro.h"\n#include "pcm02_session.h"\nstatic struct pcm02_session pcm_session = PCM02_SESSION_INIT;'),
        ('void retro_unload_game(void) { /* FreeJ2ME closes the game by itself */ }',
         'void retro_unload_game(void) { pcm02_session_close(&pcm_session); }'),
        ('void retro_run(void)\n{', 'void retro_run(void)\n{\n\tif (booted) {\n\t\tint16_t pcm[PCM02_SAMPLES];\n\t\tpcm02_session_tick(&pcm_session, pcm);\n\t\tif (AudioBatch) (void)AudioBatch(pcm, PCM02_FRAMES);\n\t}'),
        ('info->timing.fps = DEFAULT_FPS;', 'info->timing.fps = DEFAULT_FPS;\n\tinfo->timing.sample_rate = PCM02_RATE;'),
        ('void retro_deinit(void)\n{', 'void retro_deinit(void)\n{\n\tpcm02_session_close(&pcm_session);'),
        ('\tpipe(pRead); /* 0: pRead, 1: pWrite */', '\tif (!pcm02_session_open(&pcm_session)) return false;\n\tpipe(pRead); /* 0: pRead, 1: pWrite */'),
        ('\t\tchdir(systemPath);\n\n\t\texecvp(cmd, params);', '\t\tif (!pcm02_session_child_env(&pcm_session)) _exit(127);\n\t\tchdir(systemPath);\n\n\t\texecvp(cmd, params);'),
        ('\t\t/* execvp failure! */\n\t\tretro_deinit();', '\t\t/* execvp failure in child: never run parent cleanup. */\n\t\t_exit(127);'),
        ('\tif(pid<0) /* error */\n\t{\n\t\tEnviron(RETRO_ENVIRONMENT_SET_MESSAGE_EXT, (void*)&messages[IMPROPER_CHILDPROC_MSG]);\n\t}', '\tif(pid<0) /* error */\n\t{\n\t\tpcm02_session_close(&pcm_session);\n\t\tclose(pRead[0]); close(pRead[1]); close(pWrite[0]); close(pWrite[1]);\n\t\tEnviron(RETRO_ENVIRONMENT_SET_MESSAGE_EXT, (void*)&messages[IMPROPER_CHILDPROC_MSG]);\n\t\treturn false;\n\t}'),
        ('\tif(!isRunning()) { return false; }\n\telse', '\tif(!isRunning()) { pcm02_session_close(&pcm_session); return false; }\n\telse'),
    ]
    for old, new in changes:
        s = replace(s, old, new)
    core.write_text(s)
    make = native / "Makefile.common"
    with make.open("a") as f:
        f.write("\nSOURCES_C += pcm02_transport.c pcm02_session.c\n")
    for name in ("transport.h", "transport.c"):
        original = ROOT / "audio/pcm-bridge/transport" / name
        (native / ("pcm02_" + name)).write_text(original.read_text().replace('"transport.h"', '"pcm02_transport.h"'))
    for name in ("pcm02_session.h", "pcm02_session.c"):
        shutil.copyfile(SRC / name, native / name)
    java_dir = dest / "src/org/recompile/freej2me"
    libretro = java_dir / "Libretro.java"
    s = replace(libretro.read_text(), "\t\tlio.start();", "\t\tlio.start();\n\t\tLibretroPcm02.start();")
    libretro.write_text(s)
    shutil.copyfile(SRC / "LibretroPcm02.java", java_dir / "LibretroPcm02.java")
    print("PCM02_INTEGRATION_PATCH=PASS")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
