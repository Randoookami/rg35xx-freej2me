import org.recompile.freej2me.pcm.PcmMixer;
import org.recompile.freej2me.pcm.PcmStreamSource;
import com.sun.media.sound.AudioSynthesizer;
import javax.sound.midi.*;
import javax.sound.sampled.*;
import java.util.*;

/** Wall-clock MIDI sequencer feeding a pull-based mixer, without audio device. */
public final class SequencerTest {
    static void check(boolean ok,String message){if(!ok)throw new AssertionError(message);}
    static void event(Track track,int cmd,int a,int b,long tick)throws Exception{
        ShortMessage m=new ShortMessage();m.setMessage(cmd,0,a,b);track.add(new MidiEvent(m,tick));
    }
    static double rms(byte[] block){
        long energy=0;
        for(int i=0;i<block.length;i+=2){
            int s=(short)((block[i]&255)|((block[i+1]&255)<<8));energy+=(long)s*s;
        }
        return Math.sqrt(energy/(block.length/2.0));
    }
    public static void main(String[] args)throws Exception{
        check(args.length==1 && ("release".equals(args[0]) || "hard".equals(args[0])),"mode");
        final boolean hard="hard".equals(args[0]);
        Synthesizer synth=MidiSystem.getSynthesizer();
        Sequencer seq=MidiSystem.getSequencer(false);
        Map<String,Object> opts=new HashMap<>();
        opts.put("max polyphony",16);opts.put("reverb",false);opts.put("chorus",false);
        AudioFormat format=new AudioFormat(44100,16,2,true,false);
        byte[] block=new byte[PcmMixer.BYTES];
        try(PcmMixer mixer=new PcmMixer()){
            mixer.add(new PcmStreamSource(((AudioSynthesizer)synth).openStream(format,opts)),100);
            seq.open();
            try(Transmitter tx=seq.getTransmitter();Receiver rx=synth.getReceiver()){
                final java.util.concurrent.atomic.AtomicLong eventStart=new java.util.concurrent.atomic.AtomicLong();
                final java.util.concurrent.atomic.AtomicLong onNs=new java.util.concurrent.atomic.AtomicLong(-1), offNs=new java.util.concurrent.atomic.AtomicLong(-1);
                tx.setReceiver(new Receiver(){
                    public void send(MidiMessage msg,long timestamp){
                        if(msg instanceof ShortMessage){
                            ShortMessage sm=(ShortMessage)msg;
                            int cmd=sm.getCommand();
                            long elapsed=System.nanoTime()-eventStart.get();
                            if(cmd==ShortMessage.NOTE_ON && sm.getData1()==69 && sm.getData2()>0) onNs.compareAndSet(-1,elapsed);
                            if((hard && cmd==ShortMessage.CONTROL_CHANGE && sm.getData1()==120) || (!hard && cmd==ShortMessage.NOTE_OFF && sm.getData1()==69)) offNs.compareAndSet(-1,elapsed);
                            if((cmd==ShortMessage.NOTE_ON || cmd==ShortMessage.NOTE_OFF) && sm.getData1()==69 || cmd==ShortMessage.CONTROL_CHANGE && sm.getData1()==120)
                                System.out.printf(Locale.ROOT,"PCM03_MIDI_EVENT cmd=%d data1=%d data2=%d wall_ms=%.2f timestamp=%d%n",cmd,sm.getData1(),sm.getData2(),elapsed/1000000.0,timestamp);
                        }
                        rx.send(msg,timestamp);
                    }
                    public void close(){}
                });
                Sequence sequence=new Sequence(Sequence.PPQ,24);
                Track tr=sequence.createTrack();
                MetaMessage tempo=new MetaMessage();tempo.setMessage(0x51,new byte[]{7,(byte)0xa1,0x20},3);
                tr.add(new MidiEvent(tempo,0));
                event(tr,ShortMessage.PROGRAM_CHANGE,0,0,0);
                event(tr,ShortMessage.NOTE_ON,69,100,12);
                if(hard) event(tr,ShortMessage.CONTROL_CHANGE,120,0,36);
                else event(tr,ShortMessage.NOTE_OFF,69,0,36);
                MetaMessage end=new MetaMessage();end.setMessage(0x2f,new byte[0],0);
                tr.add(new MidiEvent(end,72));
                seq.setSequence(sequence);
                for(int i=0;i<12;i++)mixer.render(block);
                eventStart.set(System.nanoTime());
                seq.start();
                long start=eventStart.get();
                double pre=0,active=0,post=0,tail=0;
                int npre=0,nactive=0,npost=0,ntail=0,late=0;
                long maxRender=0;
                for(int i=0;i<120;i++){
                    long deadline=start+i*1000000000L/60;
                    long left;
                    while((left=deadline-System.nanoTime())>0)
                        Thread.sleep(left/1000000L,(int)(left%1000000L));
                    long before=System.nanoTime();
                    if(before-deadline>16666667L)late++;
                    mixer.render(block);
                    maxRender=Math.max(maxRender,System.nanoTime()-before);
                    double ms=(before-start)/1000000.0;
                    double level=rms(block);
                    if(i%6==0)System.out.printf(Locale.ROOT,"PCM03_MIDI_WINDOW ms=%.1f tick=%d rms=%.2f%n",ms,seq.getTickPosition(),level);
                    if(ms>=30&&ms<150){pre=Math.max(pre,level);npre++;}
                    if(ms>=400&&ms<650){active=Math.max(active,level);nactive++;}
                    if(ms>=1000&&ms<1400){post=Math.max(post,level);npost++;}
                    if(ms>=1600&&ms<1900){tail=Math.max(tail,level);ntail++;}
                }
                System.out.printf(Locale.ROOT,"PCM03_SEQUENCER pre=%.2f active=%.2f post=%.2f windows=%d/%d/%d late_blocks=%d max_render_ms=%.3f%n",pre,active,post,npre,nactive,npost,late,maxRender/1000000.0);
                check(npre>=3&&nactive>=5&&npost>=5,"insufficient time window coverage");
                double onMs=onNs.get()/1000000.0, offMs=offNs.get()/1000000.0;
                System.out.printf(Locale.ROOT,"PCM03_STOP_MODE=%s on_ms=%.2f off_ms=%.2f tail_rms=%.2f tail_windows=%d%n",args[0],onMs,offMs,tail,ntail);
                check(Math.abs(onMs-250)<50 && Math.abs(offMs-750)<50,"MIDI event timing");
                check(pre<5 && active>100 && ntail>=5 && tail<Math.max(5,active/100),"onset or final silence");
                if(hard) check(post<Math.max(5,active/100),"CC120 failed to silence");
                else check(post<active*0.2 && tail<Math.max(5,post*0.1),"release did not decay");
                check(!seq.isRunning(),"sequencer did not finish");
                check(mixer.failures()==0,"mixer source failure");

            }finally{seq.close();}
        }finally{synth.close();}
        check(!seq.isOpen()&&!synth.isOpen(),"device close");
        System.out.println("PCM03_SEQUENCER_GATE=PASS "+args[0]);
    }
}
