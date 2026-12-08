import java.io.*;
import java.util.Arrays;
import java.util.concurrent.TimeUnit;
import javax.sound.sampled.*;
import javax.microedition.media.*;
import org.recompile.freej2me.pcm.*;
import org.recompile.mobile.Mobile;
import org.recompile.mobile.PlatformPlayer;

public final class Pcm06Regression {
    private static void check(boolean ok,String msg){if(!ok)throw new AssertionError(msg);}
    private static void le(byte[] b,int p,int v,int n){for(int i=0;i<n;i++)b[p+i]=(byte)(v>>(8*i));}
    private static void tag(byte[] b,int p,String s){for(int i=0;i<s.length();i++)b[p+i]=(byte)s.charAt(i);}
    // Original synthesized unsigned PCM, no commercial game bytes.
    private static byte[] wav(int n,boolean pad){
        byte[] b=new byte[44+n+(pad?(n&1):0)];
        tag(b,0,"RIFF");le(b,4,b.length-8,4);tag(b,8,"WAVE");tag(b,12,"fmt ");
        le(b,16,16,4);le(b,20,1,2);le(b,22,1,2);le(b,24,8000,4);le(b,28,8000,4);
        le(b,32,1,2);le(b,34,8,2);tag(b,36,"data");le(b,40,n,4);
        Arrays.fill(b,44,44+n,(byte)200);return b;
    }
    private static void odd(boolean baseline)throws Exception{
        byte[] b=wav(505,false);
        try(AudioInputStream s=PcmWavInput.open(new ByteArrayInputStream(b),PcmMixer.MAX_CLIP_BYTES)){
            check(!baseline,"old parser unexpectedly accepted");
            short[] pcm=PcmNormalize.read(s,PcmMixer.MAX_CLIP_BYTES);
            check(pcm.length==2*2784,"odd length normalization");
            for(short v:pcm)check(v==18432,"unsigned PCM sample "+v);
        }catch(IOException e){
            check(baseline&&"WAV: chunk length".equals(e.getMessage()),"unexpected odd parser error "+e);
            System.out.println("PCM06_BASELINE_ODD_REJECT=REPRODUCED");return;
        }
        // Valid padding remains supported.
        try(AudioInputStream s=PcmWavInput.open(new ByteArrayInputStream(wav(505,true)),PcmMixer.MAX_CLIP_BYTES)){
            check(s.getFrameLength()==505,"padded PCM");
        }
        byte[] truncated=Arrays.copyOf(b,b.length-1);
        le(truncated,4,truncated.length-8,4);
        try(AudioInputStream ignored=PcmWavInput.open(new ByteArrayInputStream(truncated),PcmMixer.MAX_CLIP_BYTES)){
            throw new AssertionError("missing payload accepted");
        }catch(IOException expected){}
        System.out.println("PCM06_ODD_PCM_GATE=PASS");
    }
    private static Player player(byte[] b)throws Exception{
        Player p=Manager.createPlayer(new ByteArrayInputStream(b),"audio/x-wav");
        p.realize();p.prefetch();return p;
    }
    private static void failed(boolean baseline)throws Exception{
        Player p=player(new byte[12]);
        try{
            p.deallocate();
            check(!baseline,"old null player did not fail");
            check(p.getState()==Player.REALIZED,"failed player deallocation");
            p.prefetch();p.start();
            check(p.getState()!=Player.STARTED,"invalid player started");
            p.close();check(p.getState()==Player.CLOSED,"failed player close");
        }catch(NullPointerException ex){
            check(baseline&&ex.getStackTrace()[0].getClassName().endsWith(".WAVPlayer")&&ex.getStackTrace()[0].getMethodName().equals("isRunning"),"unexpected null failure");
            System.out.println("PCM06_BASELINE_NULL_DEALLOCATE=REPRODUCED");return;
        }
        System.out.println("PCM06_FAILED_PLAYER_GATE=PASS");
    }
    private static final AudioFormat FORMAT=new AudioFormat(44100,16,2,true,false);
    private static void preload(boolean baseline)throws Exception{
        try(PcmMixer m=new PcmMixer()){
            m.add(new PcmMixer.Source(){public int pull(short[] d){return 0;}public void close(){}},100);
            PcmClip[] clips=new PcmClip[16];byte[] b=new byte[800*4],out=new byte[PcmMixer.BYTES];
            for(int i=0;i<800*2;i++){b[i*2]=(byte)0xe8;b[i*2+1]=3;}
            try{
                for(int i=0;i<clips.length;i++){
                    clips[i]=new PcmClip(m);clips[i].open(FORMAT,b,0,b.length);
                }
            }catch(LineUnavailableException ex){
                check(baseline&&"source limit".equals(ex.getMessage()),"unexpected clip preparation error "+ex);
                System.out.println("PCM06_BASELINE_PRELOAD_LIMIT=REPRODUCED");return;
            }
            check(!baseline,"old clip capacity unexpectedly passed");
            check(m.clipBytes()==16*3200,"decoded reservation");
            // Seven active clips plus a stream; the eighth clip must wait.
            for(int i=0;i<7;i++)clips[i].start();
            try{clips[7].start();throw new AssertionError("active limit bypassed");}
            catch(IllegalStateException expected){check(!clips[7].isRunning(),"failed start active");}
            clips[0].stop();clips[7].start();check(clips[7].isRunning(),"stop did not release slot");
            for(PcmClip c:clips)c.stop();
            for(PcmClip c:clips){
                c.setFramePosition(0);c.start();m.render(out);m.dispatchEvents();
                check((short)((out[0]&255)|(out[1]<<8))==1000,"missing PCM");
                m.render(out);m.dispatchEvents();check(!c.isRunning(),"natural EOF");
            }
            // After natural EOF, all seven live slots must be available again.
            for(int i=0;i<7;i++){clips[i].setFramePosition(0);clips[i].start();}
            for(PcmClip c:clips)c.close();
            check(m.clipBytes()==0&&m.failures()==0,"owned payload leak or mixer error");
        }
        System.out.println("PCM06_PRELOADED_VS_ACTIVE_GATE=PASS");
    }
    private static void mmapi(boolean baseline)throws Exception{
        int initial=PcmMidiBackend.remainingClipBytes();
        if(baseline){
            Player p=player(wav(504,true));check(p.getDuration()>0,"baseline valid PCM");
            check(PcmMidiBackend.remainingClipBytes()<initial,"baseline allocation missing");
            p.deallocate();
            check(PcmMidiBackend.remainingClipBytes()<initial,"old deallocate released payload");
            System.out.println("PCM06_BASELINE_DEALLOCATE_RETAINS_PCM=REPRODUCED");
            p.close();return;
        }
        byte[] out=new byte[PcmMixer.BYTES];Player[] ps=new Player[12];
        for(int cycle=0;cycle<3;cycle++){
            for(int i=0;i<ps.length;i++){
                if(ps[i]==null)ps[i]=player(wav(505+i,false));
                else ps[i].prefetch();
                check(ps[i].getState()==Player.PREFETCHED&&ps[i].getDuration()>0,"prepared "+i);
            }
            check(PcmMidiBackend.remainingClipBytes()<initial,"payload reservation");
            for(Player p:ps){
                p.start();check(p.getState()==Player.STARTED,"start");
                PcmMidiBackend.render(out);
                boolean audible=false;for(byte v:out)if(v!=0){audible=true;break;}
                check(audible,"silent prepared player");
                p.stop();p.deallocate();
                check(p.getState()==Player.REALIZED,"realized after deallocate");
                PcmMidiBackend.render(out);for(byte v:out)check(v==0,"deallocated player audible");
            }
            check(PcmMidiBackend.remainingClipBytes()==initial,"payload retained after deallocate cycle "+cycle);
            check(Manager.runningPlayers.isEmpty(),"running player retained");
        }
        // Release all prepared-but-never-started clips and verify idempotent close.
        for(Player p:ps){p.prefetch();p.close();p.close();check(p.getState()==Player.CLOSED,"close state");}
        check(PcmMidiBackend.remainingClipBytes()==initial,"payload retained after close");
        PlatformPlayer.ASYNC_DISPATCHER.submit(()->{}).get(2,TimeUnit.SECONDS);
        check(Manager.runningPlayers.isEmpty(),"stale async event");
        System.out.println("PCM06_MMAPI_REPREFETCH_GATE=PASS cycles=3 players=12");
    }
    public static void main(String[] args)throws Exception{
        boolean baseline=args.length==1&&args[0].equals("baseline");
        Mobile.sound=true;
        check(PcmMidiBackend.wavEnabled(),"mixed mode required");
        try{
            odd(baseline);failed(baseline);preload(baseline);mmapi(baseline);
            System.out.println(baseline?"PCM06_BASELINE_REPRODUCTION=PASS":"PCM06_REGRESSION_GATE=PASS");
        }finally{PcmMidiBackend.close();PlatformPlayer.ASYNC_DISPATCHER.shutdownNow();}
    }
}
