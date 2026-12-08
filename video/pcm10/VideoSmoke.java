import javax.microedition.midlet.MIDlet;
import javax.microedition.lcdui.*;

/** Synthetic redraw workload; no game assets. */
public final class VideoSmoke extends MIDlet {
    private volatile boolean running;
    private Canvas screen;
    protected void startApp() {
        screen=new Canvas() {
            protected void paint(Graphics g) {
                int w=getWidth(),h=getHeight();
                g.setColor(0xff0000);g.fillRect(0,0,w/2,h/2);
                g.setColor(0x00ff00);g.fillRect(w/2,0,w-w/2,h/2);
                g.setColor(0x0000ff);g.fillRect(0,h/2,w/2,h-h/2);
                g.setColor(0xffff00);g.fillRect(w/2,h/2,w-w/2,h-h/2);
            }
            public void keyPressed(int key) { running=false;notifyDestroyed(); }
        };
        screen.setFullScreenMode(true);
        Display.getDisplay(this).setCurrent(screen);
        running=true;
        Thread painter=new Thread(new Runnable() {
            public void run() {
                while(running) {
                    screen.repaint();
                    screen.serviceRepaints();
                    try { Thread.sleep(16); }
                    catch(InterruptedException e) { return; }
                }
            }
        },"PCM10-test-painter");
        painter.setDaemon(true);painter.start();
    }
    protected void pauseApp(){}
    protected void destroyApp(boolean unconditional){running=false;}
}
