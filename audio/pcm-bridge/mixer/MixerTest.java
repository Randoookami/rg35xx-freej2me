import org.recompile.freej2me.pcm.PcmMixer;
import org.recompile.freej2me.pcm.PcmStreamSource;
import com.sun.media.sound.AudioSynthesizer;
import javax.sound.midi.*;
import javax.sound.sampled.*;
import java.util.*;
import java.io.IOException;
import java.io.ByteArrayInputStream;

public final class MixerTest {
    static final byte[] out = new byte[PcmMixer.BYTES];
    static void check(boolean ok, String reason) { if (!ok) throw new AssertionError(reason); }
    static int sample(int i) { return (short)((out[2*i]&255)|((out[2*i+1]&255)<<8)); }
    static void all(int left, int right) {
        for (int i=0;i<PcmMixer.FRAMES;i++) check(sample(2*i)==left && sample(2*i+1)==right,"frame "+i);
    }
    static void reject(Runnable r) {
        try { r.run(); } catch (IllegalArgumentException | IllegalStateException ex) { return; }
        throw new AssertionError("expected rejection");
    }
    static void deterministic() {
        try (PcmMixer m = new PcmMixer()) {
            int a=m.addClip(new short[]{30000,-30000},-1,100);
            int b=m.addClip(new short[]{10000,-10000},-1,100);
            m.startClip(a); m.startClip(b); m.render(out); all(32767,-32768);
            check(m.clippedSamples()==PcmMixer.SAMPLES,"clip count");
            m.setGain(a,50); m.render(out); all(25000,-25000);
            m.setGain(b,0); m.render(out); all(15000,-15000);
            int pos=m.clipPosition(a);
            m.pause(true); m.render(out); all(0,0);
            check(m.clipPosition(a)==pos,"pause cursor");
            m.pause(false); m.stopClip(a); m.render(out); all(0,0);
            m.remove(a); m.remove(b); check(m.clipBytes()==0,"release");
            int c=m.addClip(new short[]{1,-1,2,-2},1,100);
            m.startClip(c); m.render(out);
            for(int i=0;i<4;i++) check(sample(i*2)==1+i%2 && sample(i*2+1)==-(1+i%2),"finite loop");
            for(int i=8;i<PcmMixer.SAMPLES;i++) check(sample(i)==0,"EOF padding");
            check(!m.clipPlaying(c),"natural stop");
            m.seekClip(c,1); m.startClip(c); m.render(out); check(sample(0)==2,"seek");
            m.remove(c);
            int big=m.addClip(new short[PcmMixer.MAX_CLIP_BYTES/2],0,100);
            reject(()->m.addClip(new short[]{0,0},0,100)); m.remove(big);
            for(int i=0;i<PcmMixer.MAX_SOURCES;i++) m.addClip(new short[]{0,0},0,100);
            reject(()->m.addClip(new short[]{0,0},0,100));
            reject(()->m.setGain(0,101));
        }
        PcmMixer m = new PcmMixer();
        final boolean[] closed={false};
        m.add(new PcmMixer.Source(){
            public int pull(short[] dst) throws IOException { throw new IOException("injected"); }
            public void close(){closed[0]=true;}
        },100);
        m.render(out); all(0,0); check(closed[0] && m.failures()==1,"fault isolation");
        m.close(); m.close(); reject(()->m.render(out));
        System.out.println("PCM03_MIXER_EXACT_GATE=PASS");
    }
    static void stream() throws Exception {
        AudioFormat f = new AudioFormat(44100,16,2,true,false);
        try(PcmMixer m=new PcmMixer()) {
            byte[] raw={1,0,-1,-1,2,0,-2,-1};
            m.add(new PcmStreamSource(new AudioInputStream(new ByteArrayInputStream(raw),f,2)),100);
            m.render(out); check(sample(0)==1 && sample(1)==-1 && sample(2)==2 && sample(3)==-2,"stream endian");
            for(int i=4;i<PcmMixer.SAMPLES;i++)check(sample(i)==0,"stream EOF");
            m.render(out);all(0,0);
        }
        System.out.println("PCM03_STREAM_GATE=PASS");
    }
    static void midi() throws Exception {
        Synthesizer synth=MidiSystem.getSynthesizer();
        Map<String,Object> opts=new HashMap<>();
        opts.put("max polyphony",16); opts.put("reverb",false); opts.put("chorus",false);
        AudioFormat format=new AudioFormat(44100,16,2,true,false);
        try(PcmMixer m=new PcmMixer()){
            int midi=m.add(new PcmStreamSource(((AudioSynthesizer)synth).openStream(format,opts)),50);
            int fx=m.addClip(new short[]{1200,-1200},-1,100);
            m.startClip(fx); m.render(out); all(1200,-1200);
            synth.getChannels()[0].noteOn(69,100);
            long energy=0;
            for(int n=0;n<60;n++){m.render(out);for(int i=0;i<PcmMixer.SAMPLES;i++){
                long diff=sample(i)-(i%2==0?1200:-1200); energy+=diff*diff;
            }}
            double rms=Math.sqrt(energy/(60.0*PcmMixer.SAMPLES));
            check(rms>50,"mixed MIDI missing");
            m.setGain(midi,0);m.render(out);all(1200,-1200);
            m.pause(true);m.render(out);all(0,0);
            m.pause(false);m.remove(fx);m.render(out);all(0,0);
            System.out.printf(Locale.ROOT,"PCM03_MIXED_MIDI_RMS=%.2f%n",rms);
        } finally {synth.close();}
        System.out.println("PCM03_MIXER_GERVILL_GATE=PASS");
    }
    public static void main(String[] args) throws Exception {deterministic();stream();midi();System.out.println("PCM03_MIXER_GATE=PASS");}
}
