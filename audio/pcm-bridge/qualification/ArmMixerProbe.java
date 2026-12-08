import com.sun.media.sound.AudioSynthesizer;
import javax.sound.midi.*;
import javax.sound.sampled.*;
import java.util.*;
import java.io.*;
import org.recompile.freej2me.pcm.PcmMixer;
import org.recompile.freej2me.pcm.PcmStreamSource;

/** Bounded target diagnostic, no device audio or emulator launch. */
public final class ArmMixerProbe {
    static final int WARM=120, N=600;
    static final long BUDGET=1000000000L/60;
    static void check(boolean ok,String msg){if(!ok)throw new AssertionError(msg);}
    static void memory(String phase){
        try(BufferedReader r=new BufferedReader(new FileReader("/proc/self/status"))){
            for(String s;(s=r.readLine())!=null;)
                if(s.startsWith("VmRSS:")||s.startsWith("VmHWM:")||s.startsWith("VmSize:"))
                    System.out.println("PCM05_MEMORY "+phase+" "+s);
        }catch(IOException e){System.out.println("PCM05_MEMORY_UNAVAILABLE "+e);}
        Runtime vm=Runtime.getRuntime();
        System.out.println("PCM05_HEAP "+phase+" used_bytes="+(vm.totalMemory()-vm.freeMemory())+" committed_bytes="+vm.totalMemory());
    }
    static int sample(byte[] out,int i){return (short)((out[2*i]&255)|((out[2*i+1]&255)<<8));}
    public static void main(String[] args)throws Exception{
        memory("before");
        long init=System.nanoTime();
        Synthesizer synth=MidiSystem.getSynthesizer();
        check(synth instanceof AudioSynthesizer,"Gervill missing");
        AudioFormat f=new AudioFormat(44100,16,2,true,false);
        Map<String,Object> opts=new HashMap<String,Object>();
        opts.put("max polyphony",16);opts.put("reverb",false);opts.put("chorus",false);
        try(PcmMixer m=new PcmMixer()){
            m.add(new PcmStreamSource(((AudioSynthesizer)synth).openStream(f,opts)),100);
            check(synth.getDefaultSoundbank()!=null&&synth.getMaxPolyphony()==16,"soundbank/polyphony");
            short[] wave=new short[44100*4*2];
            for(int i=0;i<wave.length/2;i++){
                short x=(short)(8000*Math.sin(2*Math.PI*1000*i/44100));
                wave[2*i]=x;wave[2*i+1]=(short)-x;
            }
            int fx=m.addClip(wave,-1,100);
            m.startClip(fx);
            MidiChannel ch=synth.getChannels()[0];
            ch.programChange(19);
            byte[] out=new byte[PcmMixer.BYTES];
            long[] times=new long[N];
            System.out.printf(Locale.ROOT,"PCM05_INIT_MS=%.3f%n",(System.nanoTime()-init)/1e6);
            int note=69;
            ch.noteOn(note,100);
            for(int i=0;i<WARM;i++){
                if(i%30==0){ch.noteOff(note);note=69+(i/30)%4;ch.noteOn(note,100);}
                m.render(out);m.dispatchEvents();
            }
            memory("warm");
            long start=System.nanoTime(),total=0,sideEnergy=0,midEnergy=0,over=0;
            long oldClipped=m.clippedSamples(),mixed=0;
            for(int i=0;i<N;i++){
                long a=System.nanoTime();
                if(i%30==0){ch.noteOff(note);note=69+(i/30)%4;ch.noteOn(note,100);}
                m.render(out);m.dispatchEvents();
                long dt=System.nanoTime()-a;times[i]=dt;total+=dt;if(dt>BUDGET)over++;
                long se=0,me=0;
                for(int j=0;j<PcmMixer.FRAMES;j++){
                    int l=sample(out,2*j),r=sample(out,2*j+1);
                    long side=(l-r)/2,mid=(l+r)/2;
                    se+=side*side;me+=mid*mid;
                }
                sideEnergy+=se;midEnergy+=me;
                if(se>100L*100*PcmMixer.FRAMES&&me>50L*50*PcmMixer.FRAMES)mixed++;
            }
            long elapsed=System.nanoTime()-start;
            Arrays.sort(times);
            double avg=total/(N*1e6),p95=times[(N*95/100)-1]/1e6;
            double srms=Math.sqrt(sideEnergy/(double)(N*PcmMixer.FRAMES));
            double mrms=Math.sqrt(midEnergy/(double)(N*PcmMixer.FRAMES));
            memory("active_end");
            System.out.printf(Locale.ROOT,"PCM05_RENDER blocks=%d audio_seconds=10.0 wall_ms=%.3f mean_ms=%.3f p50_ms=%.3f p95_ms=%.3f p99_ms=%.3f max_ms=%.3f over_budget=%d realtime_factor=%.3f%n",
                N,elapsed/1e6,avg,times[N/2-1]/1e6,p95,times[N*99/100-1]/1e6,times[N-1]/1e6,over,1e10/elapsed);
            System.out.printf(Locale.ROOT,"PCM05_SIGNAL mixed=%d side_rms=%.2f mid_rms=%.2f clipped_samples=%d failures=%d%n",
                mixed,srms,mrms,m.clippedSamples()-oldClipped,m.failures());
            check(m.renderedBlocks()==WARM+N&&m.failures()==0&&mixed>=N*80/100&&srms>100&&mrms>50,"signal/mixer failure");
            m.stopClip(fx);ch.allSoundOff();
            for(int i=0;i<120;i++)m.render(out);
            for(byte b:out)check(b==0,"not silent after stop");
            check(m.failures()==0,"stop failure");
            System.out.println("PCM05_MIXER_FUNCTION_GATE=PASS");
            // Provisional isolated throughput screen, not a guarantee of game performance.
            if(avg< BUDGET/1e6&&p95<=BUDGET/1e6&&elapsed<=10000000000L&&over<=N*2/100)
                System.out.println("PCM05_MIXER_TIMING_GATE=PASS");
            else{
                System.out.println("PCM05_MIXER_TIMING_GATE=FAIL");
                throw new AssertionError("isolated render exceeds real-time screen");
            }
        }finally{synth.close();}
        check(!synth.isOpen(),"synth not closed");
        System.out.println("PCM05_ARM_MIXER_PROBE=PASS");
    }
}
