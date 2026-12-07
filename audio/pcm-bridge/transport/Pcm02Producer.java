import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.Socket;

/** Synthetic Java 8 producer; not yet the FreeJ2ME mixer.
 * All blocking I/O belongs to this worker/process, never the video thread.
 */
public final class Pcm02Producer {
    private static final int FRAMES = 735;
    public static void main(String[] args) throws Exception {
        int port = Integer.parseInt(args[0]);
        if (port < 1 || port > 65535) throw new IllegalArgumentException("port");
        try (Socket socket = new Socket()) {
            socket.connect(new InetSocketAddress("127.0.0.1", port), 5000);
            socket.setTcpNoDelay(true);
            InputStream in = socket.getInputStream();
            OutputStream out = socket.getOutputStream();
            byte[] block = new byte[FRAMES * 4];
            int sequence = 0;
            int credit;
            while ((credit = in.read()) != -1) {
                if (credit != 1) throw new IllegalStateException("invalid credit");
                for (int i = 0; i < FRAMES; ++i) {
                    int v = (sequence % 100) * 100 + i - 367;
                    int j = i * 4;
                    block[j] = (byte)v;
                    block[j+1] = (byte)(v >> 8);
                    block[j+2] = (byte)-v;
                    block[j+3] = (byte)((-v) >> 8);
                }
                out.write(block);
                out.flush();
                sequence = (sequence + 1) % 100;
            }
            System.out.println("PCM02_JAVA_CLEAN_EOF");
        }
    }
}
