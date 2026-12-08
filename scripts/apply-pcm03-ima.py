#!/usr/bin/env python3
"""Add native-rate mono IMA to disposable mixed backend."""
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/"audio/pcm-bridge/ima-integration"

def replace(s,a,b):
    if s.count(a)!=1: raise RuntimeError("anchor mismatch: "+a)
    return s.replace(a,b)

def main(upstream,dest):
    subprocess.run([sys.executable,str(ROOT/"scripts/apply-pcm03-wav.py"),str(upstream),str(dest)],check=True)
    pcm=dest/"src/org/recompile/freej2me/pcm"
    shutil.copyfile(SRC/"PcmWavInput.java",pcm/"PcmWavInput.java")
    backend=pcm/"PcmMidiBackend.java"
    backend.write_text(replace(backend.read_text(),"    public static javax.sound.sampled.Clip newClip()", "    public static int remainingClipBytes() { return PcmMixer.MAX_CLIP_BYTES-MIXER.clipBytes(); }\n    public static javax.sound.sampled.Clip newClip()"))
    wav=dest/"src/org/recompile/mobile/players/WAVPlayer.java"
    s=replace(wav.read_text(),"try (AudioInputStream decoded = AudioSystem.getAudioInputStream(stream))",
        "try (AudioInputStream decoded = org.recompile.freej2me.pcm.PcmWavInput.open(stream, org.recompile.freej2me.pcm.PcmMidiBackend.remainingClipBytes()))")
    s=replace(s,"// Host-only standard PCM WAV; compressed decoders are a separate gate.","// Host-only standard PCM and mono IMA WAV.")
    wav.write_text(s)
    ima=dest/"src/javax/microedition/media/decoders/WAVImaADPCMDecoder.java"
    s=replace(ima.read_text(),"public static final byte[] decodeADPCM(","public static synchronized final byte[] decodeADPCM(")
    anchor="\t/* This method will decode a single IMA ADPCM sample to linear PCM_S16LE sample. */"
    s=replace(s,anchor,(SRC/"native-mono-method.txt").read_text()+anchor)
    ima.write_text(s)
    subprocess.run([sys.executable,str(ROOT/"scripts/apply-pcm06-wav-lifecycle.py"),str(dest)],check=True)
    print("PCM03_IMA_INTEGRATION_PATCH=PASS")

if __name__=="__main__":
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
