import javax.microedition.midlet.MIDlet;
import javax.microedition.lcdui.*;
import javax.microedition.media.*;
import java.io.ByteArrayInputStream;

/** Original stereo IMA fixture with opposite channel predictors. */
public final class StereoImaSmoke extends MIDlet {
    private Player wave;
    private volatile int ends;
    private int stage;
    private static void le(byte[] b,int p,int v,int n){for(int i=0;i<n;i++)b[p+i]=(byte)(v>>(8*i));}
    private static void tag(byte[] b,int p,String s){for(int i=0;i<s.length();i++)b[p+i]=(byte)s.charAt(i);}
    public static byte[] wav(){
        int rate=8000,align=512,blocks=8,frames=505*blocks;
        byte[] b=new byte[60+align*blocks];
        tag(b,0,"RIFF");le(b,4,b.length-8,4);tag(b,8,"WAVE");tag(b,12,"fmt ");
        le(b,16,20,4);le(b,20,17,2);le(b,22,2,2);le(b,24,rate,4);
        le(b,28,rate*align/505,4);le(b,32,align,2);le(b,34,4,2);
        le(b,36,2,2);le(b,38,505,2);tag(b,40,"fact");le(b,44,4,4);
        le(b,48,frames,4);tag(b,52,"data");le(b,56,align*blocks,4);
        for(int i=0;i<blocks;i++){int v=i%2==0?4736:-4736;le(b,60+i*align,v,2);le(b,64+i*align,-v,2);}
        return b;
    }
    protected void startApp(){
        Canvas screen=new Canvas(){
            protected void paint(Graphics g){
                int w=getWidth(),h=getHeight();
                g.setColor(0xff0000);g.fillRect(0,0,w/3,h);
                g.setColor(0x00ff00);g.fillRect(w/3,0,w/3,h);
                g.setColor(0x0000ff);g.fillRect(2*(w/3),0,w-2*(w/3),h);
            }
            public void showNotify(){repaint();}
            public void keyPressed(int key){
                try{
                    if(stage==0){
                        wave=Manager.createPlayer(new ByteArrayInputStream(wav()),"audio/x-wav");
                        wave.realize();wave.prefetch();
                        if(Math.abs(wave.getDuration()-505000L)>100)throw new IllegalStateException("duration "+wave.getDuration());
                        wave.addPlayerListener(new PlayerListener(){
                            public void playerUpdate(Player p,String event,Object value){
                                if(PlayerListener.END_OF_MEDIA.equals(event)){ends++;System.err.println("PCM03_IMA_END_EVENT "+ends);}
                            }
                        });
                        wave.setLoopCount(2);wave.start();
                        if(wave.getState()!=Player.STARTED)throw new IllegalStateException("not started");
                        stage=1;System.err.println("PCM03_IMA_STARTED");
                    }else{
                        if(wave.getState()!=Player.PREFETCHED||ends!=2)throw new IllegalStateException("end state "+wave.getState()+" events "+ends);
                        wave.close();System.err.println("PCM03_IMA_LOOP_END_PASS");notifyDestroyed();
                    }
                }catch(Exception e){System.err.println("PCM03_MIDLET_ERROR "+e);e.printStackTrace();}
            }
        };
        screen.setFullScreenMode(true);Display.getDisplay(this).setCurrent(screen);
    }
    protected void pauseApp(){}
    protected void destroyApp(boolean unconditional){if(wave!=null)wave.close();}
}
