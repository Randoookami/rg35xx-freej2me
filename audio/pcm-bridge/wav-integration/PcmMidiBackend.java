package org.recompile.freej2me.pcm;

import com.sun.media.sound.AudioSynthesizer;
import javax.sound.midi.MidiUnavailableException;
import javax.sound.midi.Synthesizer;
import javax.sound.sampled.AudioFormat;
import javax.sound.sampled.AudioInputStream;
import java.util.HashMap;
import java.util.Map;
import java.util.Arrays;
import org.recompile.mobile.Mobile;

/** Host-only opt-in MIDI backend. Existing Manager owns synthesizer/sequence state. */
public final class PcmMidiBackend {
    private static final PcmMixer MIXER = new PcmMixer();
    private PcmMidiBackend() {}
    public static boolean enabled() {
        return ("midi".equals(System.getenv("FREEJ2ME_PCM03_MODE")) || "mixed".equals(System.getenv("FREEJ2ME_PCM03_MODE")))
            && System.getenv("FREEJ2ME_PCM02_PORT") != null
            && System.getenv("FREEJ2ME_PCM02_TOKEN") != null;
    }
    public static boolean wavEnabled() {
        return enabled() && "mixed".equals(System.getenv("FREEJ2ME_PCM03_MODE"));
    }
    public static javax.sound.sampled.Clip newClip() { return new PcmClip(MIXER); }
    public static void open(Synthesizer synth) throws MidiUnavailableException {
        if (!(synth instanceof AudioSynthesizer))
            throw new MidiUnavailableException("PCM requires Gervill");
        AudioFormat format = new AudioFormat(44100,16,2,true,false);
        Map<String,Object> opts = new HashMap<String,Object>();
        opts.put("max polyphony",16);
        opts.put("reverb",false);
        opts.put("chorus",false);
        AudioInputStream pcm = null;
        try {
            pcm = ((AudioSynthesizer)synth).openStream(format,opts);
            MIXER.add(new PcmStreamSource(pcm),100);
        } catch (MidiUnavailableException | RuntimeException ex) {
            if (pcm != null) try { pcm.close(); } catch (java.io.IOException ignored) {}
            synth.close();
            MidiUnavailableException failure = new MidiUnavailableException("PCM synth initialization failed");
            failure.initCause(ex);
            throw failure;
        }
    }
    public static void render(byte[] block) {
        // Advance only from the dedicated PCM socket worker, never the native video thread.
        MIXER.render(block);
        MIXER.dispatchEvents();
        if (!Mobile.sound) Arrays.fill(block,(byte)0);
    }
    public static void close() { MIXER.close(); }
}
