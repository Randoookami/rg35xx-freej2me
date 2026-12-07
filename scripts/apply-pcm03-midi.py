#!/usr/bin/env python3
"""Build-only opt-in MIDI integration, on a new disposable upstream checkout."""
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "audio/pcm-bridge/midi-integration"

def replace(s, a, b):
    if s.count(a) != 1:
        raise RuntimeError("unexpected anchor: " + a)
    return s.replace(a,b)

def main(upstream,dest):
    subprocess.run([sys.executable,str(ROOT/"scripts/apply-pcm02-integration.py"),str(upstream),str(dest)],check=True)
    pkg = dest/"src/org/recompile/freej2me"
    pcm = pkg/"pcm"
    pcm.mkdir()
    for name in ("PcmMixer.java","PcmStreamSource.java"):
        shutil.copyfile(ROOT/"audio/pcm-bridge/mixer"/name,pcm/name)
    shutil.copyfile(SRC/"PcmMidiBackend.java",pcm/"PcmMidiBackend.java")
    shutil.copyfile(SRC/"LibretroPcm02.java",pkg/"LibretroPcm02.java")
    manager = dest/"src/javax/microedition/media/Manager.java"
    manager.write_text(replace(manager.read_text(),"\t\tsynth.open();",
        "\t\tif (org.recompile.freej2me.pcm.PcmMidiBackend.enabled())\n"
        "\t\t\torg.recompile.freej2me.pcm.PcmMidiBackend.open(synth);\n"
        "\t\telse synth.open();"))
    build = dest/"build.xml"
    build.write_text(replace(build.read_text(),'<compilerarg value="-Xlint:unchecked"/>',
        '<compilerarg value="-XDignore.symbol.file"/>\n\t\t\t<compilerarg value="-Xlint:unchecked"/>'))
    print("PCM03_MIDI_INTEGRATION_PATCH=PASS")

if __name__=="__main__":
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
