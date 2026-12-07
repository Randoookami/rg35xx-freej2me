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
    static void le(byte[] b,int p,int v,int n){for(int i=0;i<n;i++)b[p+i]=(byte)(v>>(8*i));}
    static void tag(byte[] b,int p,String s){for(int i=0;i<s.length();i++)b[p+i]=(byte)s.charAt(i);}
    static void law(int codec,byte[] codes,int[] expected)throws Exception{
        byte[] b=new byte[58+codes.length];
        tag(b,0,"RIFF");le(b,4,b.length-8,4);tag(b,8,"WAVE");tag(b,12,"fmt ");
        le(b,16,18,4);le(b,20,codec,2);le(b,22,2,2);le(b,24,44100,4);
        le(b,28,88200,4);le(b,32,2,2);le(b,34,8,2);le(b,36,0,2);
        tag(b,38,"fact");le(b,42,4,4);le(b,46,codes.length/2,4);
        tag(b,50,"data");le(b,54,codes.length,4);System.arraycopy(codes,0,b,58,codes.length);
        try(AudioInputStream s=PcmWavInput.open(new ByteArrayInputStream(b),PcmMixer.MAX_CLIP_BYTES)){
            short[] samples=PcmNormalize.read(s,PcmMixer.MAX_CLIP_BYTES);
            check(samples.length==expected.length,"law length");
            for(int i=0;i<samples.length;i++)check(samples[i]==expected[i],"law "+codec+" sample "+i+"="+samples[i]);
        }
        reject(b,4);
    }
    static void stereo()throws Exception{
        // One group: left positive 1-nibbles, right negative 1-nibbles.
        byte[] block=new byte[16];le(block,0,4736,2);le(block,4,-4736,2);
        for(int i=8;i<12;i++)block[i]=0x11;
        for(int i=12;i<16;i++)block[i]=(byte)0x99;
        byte[] p=WAVImaADPCMDecoder.decodeStereoBlocksNative(block,0,16,16,9);
        for(int i=0;i<9;i++){check(sample(p,2*i)==4736+2*i,"left nibble "+i);check(sample(p,2*i+1)==-4736-2*i,"right nibble "+i);}
        byte[] file=StereoImaSmoke.wav();
        try(AudioInputStream s=PcmWavInput.open(new ByteArrayInputStream(file),PcmMixer.MAX_CLIP_BYTES)){
            check(s.getFrameLength()==4040&&s.getFormat().getChannels()==2,"stereo geometry");
            byte[] raw=new byte[16160];new DataInputStream(s).readFully(raw);
            for(int i=0;i<4040;i++){
                int v=(i/505)%2==0?4736:-4736;
                check(sample(raw,2*i)==v&&sample(raw,2*i+1)==-v,"stereo predictor "+i);
            }
        }
        byte[] trim=file.clone();le(trim,48,4037,4);
        try(AudioInputStream s=PcmWavInput.open(new ByteArrayInputStream(trim),PcmMixer.MAX_CLIP_BYTES)){
            check(s.getFrameLength()==4037,"fact trim");
            byte[] raw=new byte[4037*4];new DataInputStream(s).readFully(raw);
            check(s.read(raw,0,4)==-1,"fact EOF");
        }
        byte[] bad=file.clone();bad[66]=89;reject(bad,PcmMixer.MAX_CLIP_BYTES);
        reject(file,4);
        System.out.println("PCM03_STEREO_IMA_NATIVE_GATE=PASS");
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
        stereo();
        law(6,new byte[]{(byte)0xd5,0x55,(byte)0xaa,0x2a},new int[]{8,-8,32256,-32256});
        law(7,new byte[]{(byte)0xff,0x7f,(byte)0x80,0},new int[]{0,0,32124,-32124});
        System.out.println("PCM03_G711_GATE=PASS");
    }
}
