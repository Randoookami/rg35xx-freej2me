#!/usr/bin/env python3
"""Opt-in host WAV+MIDI checkpoint. No changes to existing installation."""
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/"audio/pcm-bridge/wav-integration"

def replace(s,a,b):
    if s.count(a)!=1:
        raise RuntimeError("anchor mismatch: "+a)
    return s.replace(a,b)

def main(upstream,dest):
    subprocess.run([sys.executable,str(ROOT/"scripts/apply-pcm03-midi.py"),str(upstream),str(dest)],check=True)
    pcm=dest/"src/org/recompile/freej2me/pcm"
    for name in ("PcmNormalize.java","PcmClip.java"):
        shutil.copyfile(ROOT/"audio/pcm-bridge/mixer"/name,pcm/name)
    shutil.copyfile(SRC/"PcmMidiBackend.java",pcm/"PcmMidiBackend.java")
    wav=dest/"src/org/recompile/mobile/players/WAVPlayer.java"
    s=replace(wav.read_text(),"\t\t\tstream.mark(stream.available());",
        "\t\t\tif (org.recompile.freej2me.pcm.PcmMidiBackend.wavEnabled())\n"
        "\t\t\t{\n"
        "\t\t\t\t// Host-only standard PCM WAV; compressed decoders are a separate gate.\n"
        "\t\t\t\ttry (AudioInputStream decoded = AudioSystem.getAudioInputStream(stream))\n"
        "\t\t\t\t{\n"
        "\t\t\t\t\tClip clip = org.recompile.freej2me.pcm.PcmMidiBackend.newClip();\n"
        "\t\t\t\t\tclip.addLineListener(this);\n"
        "\t\t\t\t\tclip.open(decoded);\n"
        "\t\t\t\t\twavClip = clip;\n"
        "\t\t\t\t}\n"
        "\t\t\t\treturn;\n"
        "\t\t\t}\n"
        "\t\t\tstream.mark(stream.available());")
    # Upstream's Runnable uses its own this, not WAVPlayer.this. Fix only in this experiment.
    s=replace(s,"\t\t\t\t\t\tManager.runningPlayers.remove(this);",
        "\t\t\t\t\t\tif (wavClip instanceof org.recompile.freej2me.pcm.PcmClip) Manager.runningPlayers.remove(WAVPlayer.this);\n"
        "\t\t\t\t\t\telse Manager.runningPlayers.remove(this);")
    s=replace(s,"if(!Mobile.isPaused) { Manager.runningPlayers.add(this); }",
        "if(!Mobile.isPaused) { if (!(wavClip instanceof org.recompile.freej2me.pcm.PcmClip) || !Manager.runningPlayers.contains(this)) Manager.runningPlayers.add(this); }")
    wav.write_text(s)
    print("PCM03_WAV_INTEGRATION_PATCH=PASS")

if __name__=="__main__":
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
