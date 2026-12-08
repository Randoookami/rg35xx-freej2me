import javax.microedition.midlet.MIDlet;
import javax.microedition.lcdui.*;
import javax.microedition.media.*;
import java.io.ByteArrayInputStream;

/** Original test MIDI: A4, program 0, eight seconds; no bundled game assets. */
public final class MidiSmoke extends MIDlet {
    private Player player;
    private int stage;
    private static byte[] midi() {
        int[] raw={0x4d,0x54,0x68,0x64,0,0,0,6,0,0,0,1,0,48,
            0x4d,0x54,0x72,0x6b,0,0,0,23,
            0,0xff,0x51,3,7,0xa1,0x20,0,0xc0,0,0,0x90,69,100,
            0x86,0,0x80,69,0,0,0xff,0x2f,0};
        byte[] b=new byte[raw.length];
        for(int i=0;i<b.length;i++)b[i]=(byte)raw[i];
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
                        player.realize();player.prefetch();player.start();
                        if(player.getState()!=Player.STARTED)throw new IllegalStateException("not started");
                        stage=1;System.err.println("PCM03_MIDLET_STARTED");
                    }else if(stage==1){
                        player.stop();
                        if(player.getState()!=Player.PREFETCHED)throw new IllegalStateException("not stopped");
                        player.close();
                        stage=2;System.err.println("PCM03_MIDLET_STOPPED_CLOSED");
                    }else{notifyDestroyed();}
                }catch(Exception e){System.err.println("PCM03_MIDLET_ERROR "+e);e.printStackTrace();}
            }
        };
        screen.setFullScreenMode(true);
        Display.getDisplay(this).setCurrent(screen);
    }
    protected void pauseApp(){}
    protected void destroyApp(boolean unconditional){if(player!=null)player.close();}
}
