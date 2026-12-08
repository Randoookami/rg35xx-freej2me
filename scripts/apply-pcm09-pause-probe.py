#!/usr/bin/env python3
"""Opt-in Java-only probe of the shared frontend auto-pause heuristic."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

def replace(s,a,b):
    if s.count(a)!=1:
        raise RuntimeError("PCM09 anchor mismatch: "+repr(a))
    return s.replace(a,b)

def main(upstream,dest):
    subprocess.run([sys.executable,str(ROOT/"scripts/apply-pcm03-ima.py"),str(upstream),str(dest)],check=True)
    subprocess.run([sys.executable,str(ROOT/"scripts/apply-pcm04-lifecycle.py"),str(dest)],check=True)
    p=dest/"src/org/recompile/freej2me/Libretro.java"
    raw=p.read_bytes()
    nl="\r\n" if b"\r\n" in raw else "\n"
    s=raw.decode("utf-8").replace("\r\n","\n")
    s=replace(s,"private static final long PAUSE_DELAY_MS = 100;",
        """private static final long PAUSE_DELAY_MS = pcm09PauseDelay();
    private static final boolean PCM09_TRACE = Boolean.getBoolean("freej2me.diag.pauseTrace");
    private static final java.util.concurrent.atomic.AtomicInteger PCM09_EVENTS =
        new java.util.concurrent.atomic.AtomicInteger();

    private static long pcm09PauseDelay()
    {
        String value = System.getProperty("freej2me.diag.pauseDelayMs", "100");
        if ("100".equals(value)) return 100;
        if ("1000".equals(value)) return 1000;
        throw new IllegalArgumentException("Unsupported diagnostic pause delay: " + value);
    }

    private static boolean pcm09Expired(long elapsed)
    {
        return elapsed >= PAUSE_DELAY_MS;
    }

    private static void pcm09Trace(String action, long elapsed)
    {
        if (!PCM09_TRACE) return;
        int n = PCM09_EVENTS.incrementAndGet();
        if (n <= 128)
            System.err.println("PCM09_AUTOPAUSE action=" + action + " elapsed_ms=" + elapsed
                + " threshold_ms=" + PAUSE_DELAY_MS + " paused=" + Mobile.isPaused);
        else if (n == 129)
            System.err.println("PCM09_AUTOPAUSE_TRACE_LIMIT=128");
    }""")
    s=replace(s,"if (System.currentTimeMillis() - lastCoreUpdateTime >= PAUSE_DELAY_MS)\n\t\t{\n\t\t\tMobilePlatform.pauseResumeApp(); // Call to pause the app",
        """long elapsed = System.currentTimeMillis() - lastCoreUpdateTime;
        if (pcm09Expired(elapsed))
        {
            MobilePlatform.pauseResumeApp(); // Call to pause the app
            pcm09Trace("pause", elapsed);""")
    s=replace(s,"MobilePlatform.pauseResumeApp();\n\t\t\t\t\t\t\t\t\t}\n\t\t\t\t\t\t\t\t}",
        """MobilePlatform.pauseResumeApp();
                                        pcm09Trace("resume", System.currentTimeMillis() - lastCoreUpdateTime);
                                    }
                                }""")
    p.write_bytes(s.replace("\n",nl).encode("utf-8"))
    print("PCM09_PAUSE_OVERLAY_GATE=PASS")

if __name__=="__main__":
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
