#!/usr/bin/env python3
"""Software WAV lifecycle correction after the full PCM03 overlay."""
from pathlib import Path
import sys

def replace(s,a,b):
    if s.count(a)!=1:raise RuntimeError("PCM06 anchor mismatch "+repr(a[:100]))
    return s.replace(a,b)

def main(dest):
    f=dest/"src/org/recompile/mobile/players/WAVPlayer.java"
    s=f.read_text()
    s=replace(s,"public Clip wavClip;","public volatile Clip wavClip;\n\tprivate final boolean softwareWav = org.recompile.freej2me.pcm.PcmMidiBackend.wavEnabled();\n\tprivate byte[] softwareInput;\n\tprivate boolean prepareAttempted;")
    a=s.index("\t\t\tif (org.recompile.freej2me.pcm.PcmMidiBackend.wavEnabled())")
    b=s.index("\t\t\tstream.mark(stream.available());",a)
    s=s[:a]+"""\t\t\tif (softwareWav)
\t\t\t{
\t\t\t\ttry { softwareInput = org.recompile.freej2me.pcm.PcmWavInput.readBounded(stream); }
\t\t\t\tcatch (Exception e) { System.err.println("PCM06 WAV input rejected: " + e.getMessage()); }
\t\t\t\tprepareSoftware();
\t\t\t\treturn;
\t\t\t}
"""+s[b:]
    s=replace(s,"\tpublic void realize() { platform.state = Player.REALIZED; }", """\tprivate void prepareSoftware()
\t{
\t\tif (wavClip != null || softwareInput == null || prepareAttempted) return;
\t\tprepareAttempted = true;
\t\tClip clip = org.recompile.freej2me.pcm.PcmMidiBackend.newClip();
\t\ttry (AudioInputStream decoded = org.recompile.freej2me.pcm.PcmWavInput.open(softwareInput, org.recompile.freej2me.pcm.PcmMidiBackend.remainingClipBytes()))
\t\t{
\t\t\tclip.open(decoded);
\t\t\tclip.addLineListener(this);
\t\t\twavClip = clip;
\t\t}
\t\tcatch (Exception e)
\t\t{
\t\t\tclip.close();
\t\t\tSystem.err.println("PCM06 WAV prepare rejected: " + e.getClass().getSimpleName() + ": " + e.getMessage());
\t\t}
\t}

\tpublic void realize() { platform.state = Player.REALIZED; }""")
    s=replace(s,"public void prefetch() { platform.state = Player.PREFETCHED; }","public void prefetch() { if (softwareWav) prepareSoftware(); platform.state = Player.PREFETCHED; }")
    s=replace(s,"\t\tisExplicitStop = false;\n\n\t\tif(getMediaTime()", "\t\tfinal Clip clip = wavClip;\n\t\tif (clip == null) return;\n\t\tisExplicitStop = false;\n\n\t\tif(getMediaTime()")
    s=replace(s,"\t\twavClip.start();","""\t\tif (softwareWav)
\t\t{
\t\t\ttry { clip.start(); }
\t\t\tcatch (RuntimeException e)
\t\t\t{
\t\t\t\tplatform.state = Player.PREFETCHED;
\t\t\t\tSystem.err.println("PCM06 WAV start rejected: " + e.getMessage());
\t\t\t\treturn;
\t\t\t}
\t\t}
\t\telse clip.start();""")
    s=replace(s,"\t\twavClip.stop();","\t\tfinal Clip clip = wavClip;\n\t\tif (clip != null) clip.stop();")
    s=replace(s,"\tpublic void deallocate() { }","""\tpublic void deallocate()
\t{
\t\tif (!softwareWav) return;
\t\tisExplicitStop = true;
\t\tManager.runningPlayers.remove(this);
\t\tfinal Clip clip = wavClip;
\t\twavClip = null;
\t\tif (clip != null)
\t\t{
\t\t\tclip.removeLineListener(this);
\t\t\tclip.close();
\t\t}
\t\t// Retain bounded source bytes for the next prefetch, not decoded PCM.
\t\tprepareAttempted = false;
\t}""")
    s=replace(s,"\t\tfinal Clip clip = this.wavClip;","""\t\tif (softwareWav)
\t\t{
\t\t\tdeallocate();
\t\t\tsoftwareInput = null;
\t\t\treturn;
\t\t}
\t\tfinal Clip clip = this.wavClip;""")
    s=replace(s,"\t\tif(now >= getDuration()) { wavClip.setMicrosecondPosition(getDuration()); }\n\t\telse if(now < 0) { wavClip.setMicrosecondPosition(0); }\n\t\telse { wavClip.setMicrosecondPosition(now);  }",
        "\t\tfinal Clip clip = wavClip;\n\t\tif (clip == null) return Player.TIME_UNKNOWN;\n\t\tif(now >= clip.getMicrosecondLength()) { clip.setMicrosecondPosition(clip.getMicrosecondLength()); }\n\t\telse if(now < 0) { clip.setMicrosecondPosition(0); }\n\t\telse { clip.setMicrosecondPosition(now); }")
    s=replace(s,"public long getMediaTime() { return wavClip.getMicrosecondPosition(); }","public long getMediaTime() { Clip c=wavClip; return c==null?Player.TIME_UNKNOWN:c.getMicrosecondPosition(); }")
    s=replace(s,"public long getDuration() { return  wavClip.getMicrosecondLength(); }","public long getDuration() { Clip c=wavClip; return c==null?Player.TIME_UNKNOWN:c.getMicrosecondLength(); }")
    s=replace(s,"public boolean isRunning() { return wavClip.isRunning(); }","public boolean isRunning() { Clip c=wavClip; return c!=null && c.isRunning(); }")
    s=replace(s,"\t\t\t\t\tplatform.state = Player.PREFETCHED;","""\t\t\t\t\tfinal Clip current = wavClip;
\t\t\t\t\tif (softwareWav && (current == null || event.getLine() != current || isExplicitStop || Mobile.isPaused || current.isRunning())) return;
\t\t\t\t\tplatform.state = Player.PREFETCHED;""")
    f.write_text(s)
    print("PCM06_WAV_LIFECYCLE_PATCH=PASS")
if __name__=="__main__":
    main(Path(sys.argv[1]).resolve())
