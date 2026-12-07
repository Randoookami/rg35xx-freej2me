import java.io.*;
import javax.sound.sampled.*;
import javax.microedition.media.decoders.WAVImaADPCMDecoder;
import org.recompile.freej2me.pcm.*;

public final class ImaInputTest {
    static void check(boolean ok,String s){if(!ok)throw new AssertionError(s);}
    static int sample(byte[] b,int i){return (short)((b[2*i]&255)|((b[2*i+1]&255)<<8));}
    static void reject(byte[] b,int budget)throws Exception{
        try(AudioInputStream s=PcmWavInput.open(new ByteArrayInputStream(b),budget)){
            throw new AssertionError("accepted invalid WAV");
        }catch(IOException expected){}
    }
    public static void main(String[] args)throws Exception{
        byte[] b={(byte)0x80,0x12,0,0,0x11,(byte)0x99};
        byte[] p=WAVImaADPCMDecoder.decodeMonoBlocksNative(b,0,6,6,5);
        int[] expected={4736,4738,4740,4738,4736};
        for(int i=0;i<5;i++)check(sample(p,i)==expected[i],"nibble "+i);
        byte[] file=ImaSmoke.wav();
        try(AudioInputStream s=PcmWavInput.open(new ByteArrayInputStream(file),PcmMixer.MAX_CLIP_BYTES)){
            check(s.getFrameLength()==4040&&s.getFormat().getSampleRate()==8000,"native geometry");
            byte[] raw=new byte[8080];new DataInputStream(s).readFully(raw);
            for(int i=0;i<4040;i++)check(sample(raw,i)==((i/505)%2==0?4736:-4736),"predictor or padding "+i);
            check(s.read(raw,0,2)==-1,"exact length");
        }
        try(AudioInputStream s=PcmWavInput.open(new ByteArrayInputStream(file),PcmMixer.MAX_CLIP_BYTES)){
            short[] norm=PcmNormalize.read(s,PcmMixer.MAX_CLIP_BYTES);
            check(norm.length==44542,"normalized frame length");
            for(int i=0;i<norm.length;i+=2)check(norm[i]==norm[i+1],"mono to stereo");
        }
        byte[] bad=file.clone();bad[62]=89;reject(bad,PcmMixer.MAX_CLIP_BYTES);
        bad=file.clone();bad[22]=2;reject(bad,PcmMixer.MAX_CLIP_BYTES);
        bad=file.clone();bad[38]=0;reject(bad,PcmMixer.MAX_CLIP_BYTES);
        reject(java.util.Arrays.copyOf(file,file.length-1),PcmMixer.MAX_CLIP_BYTES);
        reject(file,4);
        System.out.println("PCM03_IMA_NATIVE_GATE=PASS");
    }
}
