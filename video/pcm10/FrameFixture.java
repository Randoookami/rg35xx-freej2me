import java.io.*;
import org.recompile.freej2me.video.Rgb565;

public final class FrameFixture {
    public static void main(String[] args) throws Exception {
        int w=Integer.parseInt(args[0]),h=Integer.parseInt(args[1]);
        int[] rgb=new int[w*h];
        int s=0x12345678;
        for(int i=0;i<rgb.length;i++){
            s^=s<<13;s^=s>>>17;s^=s<<5;
            rgb[i]=s;
        }
        int[] corners={0x000000,0xffffff,0xff0000,0x00ff00,0x0000ff,0x123456,0x808080,0xffff00};
        System.arraycopy(corners,0,rgb,0,Math.min(corners.length,rgb.length));
        byte[] old=new byte[rgb.length*3],candidate=new byte[rgb.length*2];
        for(int i=0,j=0;i<rgb.length;i++,j+=3){
            old[j]=(byte)(rgb[i]>>16);old[j+1]=(byte)(rgb[i]>>8);old[j+2]=(byte)rgb[i];
        }
        if(Rgb565.encode(rgb,rgb.length,candidate)!=candidate.length)throw new AssertionError("length");
        try { Rgb565.encode(rgb,rgb.length,new byte[candidate.length-1]); throw new AssertionError("short accepted"); }
        catch(IllegalArgumentException expected) {}
        try(OutputStream out=new FileOutputStream(args[2])){out.write(old);}
        try(OutputStream out=new FileOutputStream(args[3])){out.write(candidate);}
    }
}
