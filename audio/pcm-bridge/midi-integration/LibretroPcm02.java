package org.recompile.freej2me;

import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

/** Temporary synthetic probe. Does not touch Java Sound or existing stdout protocol. */
public final class LibretroPcm02 {
    private LibretroPcm02() {}
    static void start() {
        final String port = System.getenv("FREEJ2ME_PCM02_PORT");
        final String token = System.getenv("FREEJ2ME_PCM02_TOKEN");
        if (port == null || token == null || !token.matches("[0-9a-f]{32}")) return;
        Thread t = new Thread(new Runnable() {
            public void run() {
                try { produce(Integer.parseInt(port), token); }
                catch (Exception e) { System.err.println("PCM02 worker stopped: " + e.getClass().getSimpleName()); }
            }
        }, "PCM02-synthetic");
        t.setDaemon(true);
        t.start();
    }
    private static void produce(int port, String token) throws Exception {
        boolean midi = org.recompile.freej2me.pcm.PcmMidiBackend.enabled();
        try (Socket socket = new Socket()) {
            socket.connect(new InetSocketAddress("127.0.0.1", port), 5000);
            socket.setTcpNoDelay(true);
            InputStream in = socket.getInputStream();
            OutputStream out = socket.getOutputStream();
            out.write(token.getBytes(StandardCharsets.US_ASCII));
            out.flush();
            byte[] pcm = new byte[2940];
            int phase = 0;
            int credit;
            while ((credit = in.read()) != -1) {
                if (credit != 1) throw new IllegalStateException("invalid credit");
                if (midi) org.recompile.freej2me.pcm.PcmMidiBackend.render(pcm);
                else for (int i = 0; i < 735; i++) {
                    int v = phase < 50 ? -6000 + phase * 240 : 18000 - phase * 240;
                    int r = v / 2;
                    int p = i * 4;
                    pcm[p] = (byte)v; pcm[p+1] = (byte)(v >> 8);
                    pcm[p+2] = (byte)r; pcm[p+3] = (byte)(r >> 8);
                    phase = (phase + 1) % 100;
                }
                out.write(pcm);
                out.flush();
            }
        } finally {
            if (midi) org.recompile.freej2me.pcm.PcmMidiBackend.close();
        }
    }
}
