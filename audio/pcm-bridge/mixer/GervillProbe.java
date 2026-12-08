import com.sun.media.sound.AudioSynthesizer;
import javax.sound.midi.MidiSystem;
import javax.sound.midi.MidiChannel;
import javax.sound.midi.Synthesizer;
import javax.sound.sampled.AudioFormat;
import javax.sound.sampled.AudioInputStream;
import java.util.HashMap;
import java.util.Map;

/** Isolated Java 8 software synthesis feasibility test, not a game mixer. */
public final class GervillProbe {
    private static final int BLOCK_BYTES = 735 * 4;
    private static void check(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }
    private static double render(AudioInputStream stream, int blocks) throws Exception {
        byte[] block = new byte[BLOCK_BYTES];
        long sum = 0, count = 0;
        for (int i = 0; i < blocks; i++) {
            int off = 0;
            while (off < block.length) {
                int n = stream.read(block, off, block.length - off);
                check(n > 0, "short render");
                off += n;
            }
            for (int j = 0; j < block.length; j += 2) {
                int sample = (short)((block[j] & 255) | ((block[j+1] & 255) << 8));
                sum += (long)sample * sample;
                count++;
            }
        }
        return Math.sqrt((double)sum / count);
    }
    public static void main(String[] args) throws Exception {
        Synthesizer synth = MidiSystem.getSynthesizer();
        check(synth instanceof AudioSynthesizer, "Gervill AudioSynthesizer not available");
        AudioFormat format = new AudioFormat(44100, 16, 2, true, false);
        Map<String,Object> options = new HashMap<String,Object>();
        options.put("max polyphony", 16);
        options.put("reverb", false);
        options.put("chorus", false);
        try {
            try (AudioInputStream pcm = ((AudioSynthesizer)synth).openStream(format, options)) {
                check(pcm.getFormat().matches(format), "unexpected PCM format");
                check(synth.getDefaultSoundbank() != null, "missing default soundbank");
                MidiChannel ch = synth.getChannels()[0];
                ch.programChange(0);
                double idle = render(pcm, 12);
                ch.noteOn(69, 100);
                double playing = render(pcm, 60);
                ch.noteOff(69);
                ch.allSoundOff();
                render(pcm, 60);
                double stopped = render(pcm, 12);
                System.out.printf(java.util.Locale.ROOT,
                    "PCM03_GERVILL idle=%.2f playing=%.2f stopped=%.2f polyphony=%d%n",
                    idle, playing, stopped, synth.getMaxPolyphony());
                check(playing > 100 && playing > 10 * (idle + 1), "missing note");
                check(stopped < Math.max(5, playing / 100), "note did not stop");
                check(synth.getMaxPolyphony() == 16, "polyphony option not applied");
            }
        } finally { synth.close(); }
        check(!synth.isOpen(), "synth not closed");
        System.out.println("PCM03_GERVILL_GATE=PASS");
    }
}
