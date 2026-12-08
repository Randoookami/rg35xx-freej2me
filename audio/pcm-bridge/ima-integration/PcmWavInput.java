package org.recompile.freej2me.pcm;

import java.io.*;
import javax.sound.sampled.*;
import javax.microedition.media.decoders.WAVImaADPCMDecoder;

/** Experimental bounded RIFF input. Standard PCM, G.711 or complete mono/stereo IMA blocks. */
public final class PcmWavInput {
    private PcmWavInput(){}
    private static final int MAX_FILE=4*1024*1024;
    private static void check(boolean valid,String why)throws IOException{
        if(!valid)throw new IOException("WAV: "+why);
    }
    private static boolean tag(byte[] b,int p,String s){
        if(p<0||p>b.length-4)return false;
        for(int i=0;i<4;i++)if((b[p+i]&255)!=s.charAt(i))return false;
        return true;
    }
    private static int u16(byte[] b,int p){return (b[p]&255)|((b[p+1]&255)<<8);}
    private static long u32(byte[] b,int p){return u16(b,p)|((long)u16(b,p+2)<<16);}
    public static byte[] readBounded(InputStream stream)throws IOException{
        byte[] b;
        try(InputStream in=stream;ByteArrayOutputStream buffer=new ByteArrayOutputStream()){
            byte[] temp=new byte[8192];
            int n;
            while((n=in.read(temp))!=-1){
                check(n>0 && n<=MAX_FILE-buffer.size(),"file limit or stalled read");
                buffer.write(temp,0,n);
            }
            b=buffer.toByteArray();
        }
        return b;
    }
    public static AudioInputStream open(InputStream stream,int budget)throws IOException,UnsupportedAudioFileException{
        return open(readBounded(stream),budget);
    }
    public static AudioInputStream open(byte[] b,int budget)throws IOException,UnsupportedAudioFileException{
        check(b!=null&&b.length<=MAX_FILE,"file limit");
        check(b.length>=12 && tag(b,0,"RIFF") && tag(b,8,"WAVE"),"RIFF/WAVE");
        long riffEnd=8+u32(b,4);
        check(riffEnd>=12 && riffEnd<=b.length,"RIFF length");
        int fmt=-1,fmtLen=0,data=-1,dataLen=0;
        long fact=-1;
        for(int p=12;p<riffEnd;){
            check(p+8L<=riffEnd,"chunk header");
            long size=u32(b,p+4), rawEnd=p+8L+size, next=rawEnd+(size&1);
            // Accept only a missing final pad on complete unsigned 8-bit mono PCM.
            // Never accept missing payload, non-final padding or compressed truncation.
            if(next>riffEnd && (size&1)==1 && rawEnd==riffEnd && riffEnd==b.length
                && tag(b,p,"data") && fmt>=0 && u16(b,fmt)==1
                && u16(b,fmt+2)==1 && u16(b,fmt+12)==1 && u16(b,fmt+14)==8) next=rawEnd;
            check(next<=riffEnd,"chunk length");
            if(tag(b,p,"fmt ")){check(fmt<0&&size>=16,"fmt");fmt=p+8;fmtLen=(int)size;}
            else if(tag(b,p,"data")){check(data<0,"duplicate data");data=p+8;dataLen=(int)size;}
            else if(tag(b,p,"fact")){check(size>=4&&fact<0,"fact");fact=u32(b,p+8);}
            p=(int)next;
        }
        check(fmt>=0&&data>=0&&dataLen>0,"missing chunks");
        int codec=u16(b,fmt);
        if(codec==1)return AudioSystem.getAudioInputStream(new ByteArrayInputStream(b));
        int channels=u16(b,fmt+2),align=u16(b,fmt+12),bits=u16(b,fmt+14);
        long rate=u32(b,fmt+4);
        check((channels==1||channels==2)&&rate>=4000&&rate<=192000,"channel count or sample rate");
        if(codec==6||codec==7){
            check(bits==8&&align==channels&&dataLen%align==0,"G.711 geometry");
            long frames=dataLen/channels;
            check(fact<0||fact==frames,"G.711 fact count");
            check(frames*channels*2<=PcmMixer.MAX_CLIP_BYTES && (frames*44100+rate-1)/rate<=budget/4,"G.711 budget");
            AudioFormat encoded=new AudioFormat(codec==6?AudioFormat.Encoding.ALAW:AudioFormat.Encoding.ULAW,
                (int)rate,8,channels,align,(int)rate,false);
            AudioFormat decoded=new AudioFormat((int)rate,16,channels,true,false);
            AudioInputStream raw=new AudioInputStream(new ByteArrayInputStream(b,data,dataLen),encoded,frames);
            if(!AudioSystem.isConversionSupported(decoded,encoded)){raw.close();throw new IOException("G.711 conversion unavailable");}
            return AudioSystem.getAudioInputStream(decoded,raw);
        }
        check(codec==17&&bits==4,"unsupported codec or IMA bits "+codec);
        check(fmtLen>=20&&u16(b,fmt+16)>=2&&u16(b,fmt+16)<=fmtLen-18,"IMA extra format");
        check(align>=4*channels+1&&dataLen%align==0&&(channels==1||(align-8)%8==0),"complete IMA blocks");
        int perBlock=1+2*(align-4*channels)/channels;
        check(u16(b,fmt+18)==perBlock,"samples per block");
        long frames=(long)(dataLen/align)*perBlock;
        if(fact>=0){check(fact>frames-perBlock&&fact<=frames,"fact sample count");frames=fact;}
        check(frames*channels*2<=PcmMixer.MAX_CLIP_BYTES && (frames*44100+rate-1)/rate<=budget/4,"decoded budget");
        byte[] pcm=channels==1?WAVImaADPCMDecoder.decodeMonoBlocksNative(b,data,dataLen,align,(int)frames)
            :WAVImaADPCMDecoder.decodeStereoBlocksNative(b,data,dataLen,align,(int)frames);
        return new AudioInputStream(new ByteArrayInputStream(pcm),new AudioFormat((int)rate,16,channels,true,false),frames);
    }
}
