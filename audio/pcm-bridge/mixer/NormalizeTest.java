import org.recompile.freej2me.pcm.PcmMixer;
import org.recompile.freej2me.pcm.PcmNormalize;
import org.recompile.freej2me.pcm.PcmStreamSource;
import javax.sound.sampled.*;
import javax.sound.midi.*;
import com.sun.media.sound.AudioSynthesizer;
import java.io.*;
import java.util.*;

public final class NormalizeTest {
    static void check(boolean ok,String s){if(!ok)throw new AssertionError(s);}
    static void same(short[] actual,int...expected){
        check(actual.length==expected.length,"length "+actual.length);
        for(int i=0;i<expected.length;i++)check(actual[i]==expected[i],"sample "+i+"="+actual[i]);
    }
    static AudioInputStream pcm(byte[] bytes,AudioFormat f,long frames){
        return new AudioInputStream(new ByteArrayInputStream(bytes),f,frames);
    }
    static short[] convert(byte[] bytes,AudioFormat f)throws Exception{
        try(AudioInputStream s=pcm(bytes,f,bytes.length/f.getFrameSize())){
            return PcmNormalize.read(s,PcmMixer.MAX_CLIP_BYTES);
        }
    }
    static void reject(AudioInputStream s,int budget)throws Exception{
        try(AudioInputStream close=s){
            try{PcmNormalize.read(close,budget);}catch(IOException ex){return;}
            throw new AssertionError("expected rejected stream");
        }
    }
    static void exact()throws Exception{
        same(convert(new byte[]{0,(byte)128,(byte)255},new AudioFormat(22050,8,1,false,false)),
            -32768,-32768,-16384,-16384,0,0,16256,16256,32512,32512,32512,32512);
        byte[] stereo={0, (byte)128,(byte)255,127,(byte)255,127,0,(byte)128};
        same(convert(stereo,new AudioFormat(22050,16,2,true,false)),
            -32768,32767,-1,0,32767,-32768,32767,-32768);
        same(convert(new byte[]{(byte)128,0,127,(byte)255},new AudioFormat(44100,16,2,true,true)),-32768,32767);
        same(convert(new byte[]{0,0,(byte)255,(byte)255},new AudioFormat(44100,16,2,false,false)),-32768,32767);
        same(convert(new byte[]{-128,127},new AudioFormat(44100,8,2,true,false)),-32768,32512);
        short[] down=convert(new byte[]{0,1,2,3,4,5,6,7},new AudioFormat(88200,8,1,true,false));
        same(down,0,0,512,512,1024,1024,1536,1536);
        AudioFormat f=new AudioFormat(44100,16,2,true,false);
        reject(pcm(new byte[4],f,2),PcmMixer.MAX_CLIP_BYTES);
        reject(pcm(new byte[4],f,AudioSystem.NOT_SPECIFIED),PcmMixer.MAX_CLIP_BYTES);
        reject(pcm(new byte[4],f,Long.MAX_VALUE),PcmMixer.MAX_CLIP_BYTES);
        reject(pcm(new byte[8],f,2),4);
        reject(pcm(new byte[6],new AudioFormat(44100,16,3,true,false),1),1024);
        System.out.println("PCM03_NORMALIZE_EXACT_GATE=PASS");
    }
    static void wavAndMidi()throws Exception{
        // Real RIFF/WAVE written and read by Java Sound, no physical mixer.
        AudioFormat mono=new AudioFormat(8000,8,1,false,false);
        byte[] raw=new byte[8000];
        for(int i=0;i<raw.length;i++)raw[i]=(byte)(128+32*Math.sin(2*Math.PI*1000*i/8000));
        ByteArrayOutputStream file=new ByteArrayOutputStream();
        try(AudioInputStream src=pcm(raw,mono,raw.length)){AudioSystem.write(src,AudioFileFormat.Type.WAVE,file);}
        short[] wave;
        try(AudioInputStream s=AudioSystem.getAudioInputStream(new ByteArrayInputStream(file.toByteArray()))){
            wave=PcmNormalize.read(s,PcmMixer.MAX_CLIP_BYTES);
        }
        check(wave.length==88200,"one second normalized");
        double sine=0,cosine=0,energy=0;
        for(int i=0;i<44100;i++){
            int v=wave[2*i];check(v==wave[2*i+1],"mono duplication");
            double angle=2*Math.PI*1000*i/44100;
            sine+=v*Math.sin(angle);cosine+=v*Math.cos(angle);energy+=(double)v*v;
        }
        double rms=Math.sqrt(energy/44100),tone=Math.hypot(sine,cosine)*Math.sqrt(2)/44100;
        check(rms>4000&&rms<6500&&tone/rms>.98,"WAV frequency/amplitude");
        Synthesizer synth=MidiSystem.getSynthesizer();
        Map<String,Object> opts=new HashMap<>();
        opts.put("max polyphony",16);opts.put("reverb",false);opts.put("chorus",false);
        byte[] out=new byte[PcmMixer.BYTES];
        try(PcmMixer mixer=new PcmMixer()){
            int midi=mixer.add(new PcmStreamSource(((AudioSynthesizer)synth).openStream(
                new AudioFormat(44100,16,2,true,false),opts)),50);
            int fx=mixer.addClip(wave,-1,50);mixer.startClip(fx);
            mixer.render(out);
            for(int i=0;i<PcmMixer.SAMPLES;i++)check((short)((out[2*i]&255)|((out[2*i+1]&255)<<8))==wave[i]/2,"WAV-only sample");
            synth.getChannels()[0].noteOn(69,100);
            long residual=0;
            for(int b=1;b<60;b++){
                mixer.render(out);
                for(int i=0;i<PcmMixer.SAMPLES;i++){
                    int actual=(short)((out[2*i]&255)|((out[2*i+1]&255)<<8));
                    long delta=actual-wave[b*PcmMixer.SAMPLES+i]/2;residual+=delta*delta;
                }
            }
            double midiRms=Math.sqrt(residual/(59.0*PcmMixer.SAMPLES));
            check(midiRms>50,"actual MIDI contribution absent");
            mixer.setGain(midi,0);mixer.render(out);
            for(int i=0;i<PcmMixer.SAMPLES;i++)check((short)((out[2*i]&255)|((out[2*i+1]&255)<<8))==wave[i]/2,"independent MIDI mute");
            mixer.stopClip(fx);mixer.render(out);
            for(byte b:out)check(b==0,"both muted/stopped");
            System.out.printf(Locale.ROOT,"PCM03_WAV_MIX wav_rms=%.2f tone_ratio=%.4f midi_residual_rms=%.2f%n",rms,tone/rms,midiRms);
        }finally{synth.close();}
        System.out.println("PCM03_WAV_NORMALIZE_MIX_GATE=PASS");
    }
    public static void main(String[] args)throws Exception{exact();wavAndMidi();}
}
