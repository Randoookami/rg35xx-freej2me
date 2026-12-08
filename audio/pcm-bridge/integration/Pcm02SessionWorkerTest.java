package org.recompile.freej2me;

/** Host-only entry point for the exact worker compiled into the patched JAR. */
public final class Pcm02SessionWorkerTest {
    public static void main(String[] args) throws Exception {
        LibretroPcm02.start();
        for (Thread t : Thread.getAllStackTraces().keySet()) {
            if ("PCM02-synthetic".equals(t.getName())) {
                t.join();
                return;
            }
        }
        throw new IllegalStateException("PCM02 worker not started");
    }
}
