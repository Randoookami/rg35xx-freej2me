package org.recompile.freej2me.pcm;

import java.io.IOException;
import javax.sound.sampled.AudioFormat;
import javax.sound.sampled.AudioInputStream;

/** Bounded offline normalizer; never opens an audio output device. */
public final class PcmNormalize {
    private PcmNormalize() {}
    public static final int RATE=44100;

    public static short[] read(AudioInputStream stream, int maxOutputBytes) throws IOException {
        AudioFormat f=stream.getFormat();
        boolean signed=AudioFormat.Encoding.PCM_SIGNED.equals(f.getEncoding());
        boolean unsigned=AudioFormat.Encoding.PCM_UNSIGNED.equals(f.getEncoding());
        int bits=f.getSampleSizeInBits(), channels=f.getChannels();
        float sourceRate=f.getSampleRate();
        int rate=(int)sourceRate;
        int stride=channels*(bits/8);
        long frames=stream.getFrameLength();
        if(!(signed||unsigned) || (bits!=8&&bits!=16) || (channels!=1&&channels!=2)
                || rate<4000 || rate>192000 || rate!=sourceRate
                || f.getFrameRate()!=sourceRate || f.getFrameSize()!=stride
                || frames<=0 || frames>Integer.MAX_VALUE/stride
                || maxOutputBytes<4 || maxOutputBytes>PcmMixer.MAX_CLIP_BYTES)
            throw new IOException("unsupported PCM format or frame length");
        long outputFrames=(frames*RATE+rate-1)/rate;
        if(outputFrames>maxOutputBytes/4 || frames*stride>PcmMixer.MAX_CLIP_BYTES)
            throw new IOException("PCM normalization budget exceeded");
        byte[] raw=new byte[(int)frames*stride];
        int offset=0;
        while(offset<raw.length){
            int n=stream.read(raw,offset,raw.length-offset);
            if(n<=0 || n%stride!=0)throw new IOException("truncated or stalled PCM stream");
            offset+=n;
        }
        short[] output=new short[(int)outputFrames*2];
        for(int i=0;i<outputFrames;i++){
            long position=(long)i*rate;
            int a=(int)(position/RATE), b=(int)Math.min(frames-1,a+1L);
            int fraction=(int)(position%RATE);
            for(int ch=0;ch<2;ch++){
                int sourceCh=channels==1?0:ch;
                int x=sample(raw,a*stride+sourceCh*(bits/8),bits,signed,f.isBigEndian());
                int y=sample(raw,b*stride+sourceCh*(bits/8),bits,signed,f.isBigEndian());
                // Use long: signed difference times fraction can exceed int32.
                output[2*i+ch]=(short)(x+((long)(y-x)*fraction)/RATE);
            }
        }
        return output;
    }
    private static int sample(byte[] raw,int offset,int bits,boolean signed,boolean big){
        if(bits==8)return (signed?raw[offset]:(raw[offset]&255)-128)*256;
        int low=raw[offset+(big?1:0)]&255, high=raw[offset+(big?0:1)]&255;
        int v=low|(high<<8);
        return signed?(short)v:v-32768;
    }
}
