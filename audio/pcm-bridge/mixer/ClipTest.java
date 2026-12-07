import org.recompile.freej2me.pcm.*;
import javax.sound.sampled.*;
import java.util.*;

public final class ClipTest {
    static void check(boolean ok,String s){if(!ok)throw new AssertionError(s);}
    static int sample(byte[] b,int i){return (short)((b[2*i]&255)|((b[2*i+1]&255)<<8));}
    static final AudioFormat F=new AudioFormat(44100,16,2,true,false);
    static byte[] signal(int frames){byte[] b=new byte[frames*4];for(int i=0;i<frames;i++){b[4*i]=(byte)0xe8;b[4*i+1]=3;b[4*i+2]=0x18;b[4*i+3]=(byte)0xfc;}return b;}
    static void render(PcmMixer m,byte[] b){m.render(b);m.dispatchEvents();}
    public static void main(String[] args)throws Exception{
        try(PcmMixer m=new PcmMixer()){
            PcmClip c=new PcmClip(m);
            List<LineEvent.Type> events=new ArrayList<>();
            c.addLineListener(e->{check(!Thread.holdsLock(m),"callback under render lock");events.add(e.getType());});
            byte[] pcm=signal(800),out=new byte[PcmMixer.BYTES];
            c.open(F,pcm,0,pcm.length);check(m.clipBytes()==3200,"owned bytes");
            check(c.getFrameLength()==800&&c.getMicrosecondLength()==18140,"duration");
            c.start();render(m,out);check(c.getFramePosition()==735&&c.isRunning(),"first block");
            for(int i=0;i<PcmMixer.FRAMES;i++)check(sample(out,2*i)==1000&&sample(out,2*i+1)==-1000,"stereo");
            c.stop();render(m,out);check(c.getFramePosition()==735,"stop position");
            for(byte b:out)check(b==0,"stopped silence");
            c.setFramePosition(0);((FloatControl)c.getControl(FloatControl.Type.MASTER_GAIN)).setValue(-6.0206f);
            c.start();render(m,out);check(sample(out,0)==500&&sample(out,1)==-500,"gain");
            m.render(out);check(events.get(events.size()-1)==LineEvent.Type.START,"deferred event");
            check(!c.isRunning()&&c.getFramePosition()==800,"natural finish");
            m.dispatchEvents();check(events.get(events.size()-1)==LineEvent.Type.STOP,"natural STOP");
            for(int i=65*2;i<PcmMixer.SAMPLES;i++)check(sample(out,i)==0,"tail padded");
            int count=events.size();m.dispatchEvents();check(events.size()==count,"event exactly once");
            c.setMicrosecondPosition(0);c.loop(-1);render(m,out);render(m,out);
            check(c.isRunning()&&c.getFramePosition()==670,"loop wraps");
            c.close();c.close();check(m.clipBytes()==0&&!c.isOpen(),"close");
            PcmClip other=new PcmClip(m);other.open(F,pcm,0,pcm.length);other.start();
            c.close();render(m,out);check(other.isRunning()&&sample(out,0)==1000,"stale close");
            other.close();check(m.clipBytes()==0,"released all");
        }
        System.out.println("PCM03_CLIP_GATE=PASS");
    }
}
