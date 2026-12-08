package org.recompile.freej2me.video;

/** Host prototype. Wire order is explicitly little-endian, not JVM native order. */
public final class Rgb565 {
    private Rgb565() {}
    public static int pack(int rgb) {
        return ((rgb >>> 8) & 0xf800) | ((rgb >>> 5) & 0x07e0) | ((rgb >>> 3) & 0x001f);
    }
    public static int encode(int[] pixels, int count, byte[] out) {
        if (count < 0 || count > pixels.length || count > out.length / 2)
            throw new IllegalArgumentException("invalid RGB565 buffer size");
        for (int i=0,j=0;i<count;i++,j+=2) {
            int p=pack(pixels[i]);
            out[j]=(byte)p;
            out[j+1]=(byte)(p >>> 8);
        }
        return count*2;
    }
}
