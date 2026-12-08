import javax.microedition.midlet.MIDlet;
import javax.microedition.lcdui.*;
import javax.microedition.media.*;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;

/** Original 80 second MIDI and looping four-second WAV; no game assets. */
public final class StressSmoke extends MIDlet {
    private Player player,wave;
    private int stage;
    private static byte[] midi() {
        ByteArrayOutputStream track=new ByteArrayOutputStream();
        int[] header={0,0xff,0x51,3,7,0xa1,0x20,0,0xc0,19};
        for(int x:header)track.write(x);
        for(int i=0;i<160;i++){
            int note=69+(i%4);
            int[] event={0,0x90,note,100,48,0x80,note,0};
            for(int x:event)track.write(x);
        }
        for(int x:new int[]{0,0xff,0x2f,0})track.write(x);
        byte[] t=track.toByteArray(), b=new byte[22+t.length];
        int[] prefix={0x4d,0x54,0x68,0x64,0,0,0,6,0,0,0,1,0,48,0x4d,0x54,0x72,0x6b};
        for(int i=0;i<prefix.length;i++)b[i]=(byte)prefix[i];
        for(int i=0;i<4;i++)b[18+i]=(byte)(t.length>>(24-8*i));
        System.arraycopy(t,0,b,22,t.length);return b;
    }
    private static void le(byte[] b,int p,int v,int n){for(int i=0;i<n;i++)b[p+i]=(byte)(v>>(8*i));}
    private static void tag(byte[] b,int p,String s){for(int i=0;i<s.length();i++)b[p+i]=(byte)s.charAt(i);}
    private static byte[] wav(){
        int rate=22050,frames=88200;
        byte[] b=new byte[44+frames*4];
        tag(b,0,"RIFF");le(b,4,b.length-8,4);tag(b,8,"WAVE");tag(b,12,"fmt ");
        le(b,16,16,4);le(b,20,1,2);le(b,22,2,2);le(b,24,rate,4);
        le(b,28,rate*4,4);le(b,32,4,2);le(b,34,16,2);
        tag(b,36,"data");le(b,40,frames*4,4);
        for(int i=0;i<frames;i++){
            int v=(int)(8000*Math.sin(2*Math.PI*1000*i/rate));
            le(b,44+i*4,v,2);le(b,46+i*4,-v,2);
        }
        return b;
    }
    protected void startApp() {
        Canvas screen=new Canvas(){
            protected void paint(Graphics g){
                int w=getWidth(),h=getHeight();
                g.setColor(0xff0000);g.fillRect(0,0,w/3,h);
                g.setColor(0x00ff00);g.fillRect(w/3,0,w/3,h);
                g.setColor(0x0000ff);g.fillRect(2*(w/3),0,w-2*(w/3),h);
            }
            public void showNotify(){repaint();}
            public void keyPressed(int key){
                try {
                    if(stage==0){
                        player=Manager.createPlayer(new ByteArrayInputStream(midi()),"audio/midi");
                        wave=Manager.createPlayer(new ByteArrayInputStream(wav()),"audio/x-wav");
                        player.realize();player.prefetch();wave.realize();wave.prefetch();
                        if(Math.abs(wave.getDuration()-4000000L)>2000)throw new IllegalStateException("WAV duration");
                        wave.setLoopCount(-1);player.start();wave.start();
                        if(player.getState()!=Player.STARTED||wave.getState()!=Player.STARTED)throw new IllegalStateException("not started");
                        stage=1;System.err.println("PCM04_STRESS_STARTED");
                    }else if(stage==1){
                        if(player.getState()!=Player.STARTED||wave.getState()!=Player.STARTED)throw new IllegalStateException("premature end");
                        wave.stop();player.stop();wave.close();player.close();
                        stage=2;System.err.println("PCM04_STRESS_STOPPED");
                    }else{notifyDestroyed();}
                }catch(Exception e){System.err.println("PCM03_MIDLET_ERROR "+e);e.printStackTrace();}
            }
        };
        screen.setFullScreenMode(true);
        Display.getDisplay(this).setCurrent(screen);
    }
    protected void pauseApp(){}
    protected void destroyApp(boolean unconditional){if(wave!=null)wave.close();if(player!=null)player.close();}
}
