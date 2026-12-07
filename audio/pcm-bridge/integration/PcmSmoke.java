import javax.microedition.midlet.MIDlet;
import javax.microedition.lcdui.Canvas;
import javax.microedition.lcdui.Display;
import javax.microedition.lcdui.Graphics;

/** Original test MIDlet: RGB stripes and normal exit on any key. No audio or RMS. */
public final class PcmSmoke extends MIDlet {
    protected void startApp() {
        Canvas screen = new Canvas() {
            protected void paint(Graphics g) {
                int w = getWidth(), h = getHeight();
                g.setColor(0xff0000); g.fillRect(0, 0, w/3, h);
                g.setColor(0x00ff00); g.fillRect(w/3, 0, w/3, h);
                g.setColor(0x0000ff); g.fillRect(2*(w/3), 0, w-2*(w/3), h);
            }
            @Override public void showNotify() { repaint(); }
            @Override public void keyPressed(int key) { PcmSmoke.this.notifyDestroyed(); }
        };
        screen.setFullScreenMode(true);
        Display.getDisplay(this).setCurrent(screen);
        // setCurrent is asynchronous. showNotify requests paint once visible.
    }
    protected void pauseApp() {}
    protected void destroyApp(boolean unconditional) {}
}
