import java.lang.reflect.Field;
import java.lang.reflect.Method;
import org.recompile.freej2me.Libretro;
import org.recompile.mobile.Mobile;
import org.recompile.mobile.MobilePlatform;

public final class PauseProbeTest {
    private static void check(boolean b, String why) {
        if (!b) throw new AssertionError(why);
    }
    private static Field field(String name) throws Exception {
        Field f=Libretro.class.getDeclaredField(name); f.setAccessible(true); return f;
    }
    public static void main(String[] args) throws Exception {
        long expected=Long.parseLong(args[0]);
        check(field("PAUSE_DELAY_MS").getLong(null)==expected,"threshold");
        Method expired=Libretro.class.getDeclaredMethod("pcm09Expired",long.class);
        expired.setAccessible(true);
        for(long n:new long[]{-1,0,99,100,350,999,1000,2000})
            check((Boolean)expired.invoke(null,n)==(n>=expected),"boundary "+n);
        Method timer=Libretro.class.getDeclaredMethod("updatePauseTimer");
        timer.setAccessible(true);
        Field armed=field("canPause"),last=field("lastCoreUpdateTime");
        final int[] paints={0};
        MobilePlatform.painter=()->paints[0]++;
        Mobile.isPaused=false;
        last.setLong(null,System.currentTimeMillis()-2000);
        armed.setBoolean(null,false);
        timer.invoke(null);
        check(!Mobile.isPaused && paints[0]==0,"unarmed");
        armed.setBoolean(null,true);
        timer.invoke(null);
        check(Mobile.isPaused && paints[0]==1,"real timer pauses");
        timer.invoke(null);
        check(Mobile.isPaused && paints[0]==1,"already paused");
        MobilePlatform.pauseResumeApp();
        check(!Mobile.isPaused && paints[0]==2,"resume");
        System.out.println("PCM09_PAUSE_POLICY_GATE=PASS threshold_ms="+expected);
    }
}
