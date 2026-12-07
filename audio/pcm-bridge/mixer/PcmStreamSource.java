package org.recompile.freej2me.pcm;

import java.io.IOException;
import javax.sound.sampled.AudioFormat;
import javax.sound.sampled.AudioInputStream;

/** Adapter for a pull-based normalized stream (e.g. Gervill openStream). */
public final class PcmStreamSource implements PcmMixer.Source {
    private final AudioInputStream stream;
    private final byte[] bytes = new byte[PcmMixer.BYTES];
    public PcmStreamSource(AudioInputStream stream) {
        AudioFormat f = stream.getFormat();
        if (!AudioFormat.Encoding.PCM_SIGNED.equals(f.getEncoding()) || f.getSampleRate() != 44100
                || f.getFrameRate() != 44100 || f.getSampleSizeInBits() != 16 || f.getChannels() != 2
                || f.getFrameSize() != 4 || f.isBigEndian()) throw new IllegalArgumentException("PCM format");
        this.stream = stream;
    }
    public int pull(short[] dst) throws IOException {
        int n = 0;
        while (n < bytes.length) {
            int got = stream.read(bytes, n, bytes.length - n);
            if (got < 0) break;
            if (got == 0 || got % 4 != 0) throw new IOException("invalid stream progress");
            n += got;
        }
        for (int j = 0; j < n / 2; j++)
            dst[j] = (short)((bytes[2*j] & 255) | ((bytes[2*j+1] & 255) << 8));
        return n / 4;
    }
    public void close() throws IOException { stream.close(); }
}
