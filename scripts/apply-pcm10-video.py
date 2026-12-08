#!/usr/bin/env python3
"""Host experiment only. Reconstruct accepted PCM source, then change video path."""
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
V=ROOT/"video/pcm10"

def replace(s,a,b):
    if s.count(a)!=1: raise RuntimeError("anchor mismatch: "+repr(a[:100]))
    return s.replace(a,b)

def java(s):
    s=replace(s,"private byte[] frameBuffer = new byte[480*854*3];",
              "private byte[] frameBuffer = new byte[480*854*2];")
    s=replace(s,"private volatile boolean hasRepainted = false;",
              "private volatile boolean hasRepainted = true;")
    s=replace(s,"\t\tMobile.clearOldLog();",
              '''        if(args.length!=3 || !"PCM10-RGB565LE-1".equals(args[2])) {
            System.err.println("PCM10 incompatible native protocol");
            System.exit(2);
            return;
        }
\t\tMobile.clearOldLog();''')
    s=replace(s,'System.out.println("+READY");','System.out.print("+PCM10:RGB565LE:1\\n");')
    s=replace(s,"\tprivate class LibretroIO implements Runnable",
              '''    private void pcm10Geometry() {
        frameHeader[1]=(byte)(lcdWidth>>8);
        frameHeader[2]=(byte)lcdWidth;
        frameHeader[3]=(byte)(lcdHeight>>8);
        frameHeader[4]=(byte)lcdHeight;
    }

    private int pcm10Count(int[] lcd) {
        if(lcdWidth<=0 || lcdHeight<=0 || lcdWidth>854 || lcdHeight>854 ||
           lcdWidth*lcdHeight>frameBuffer.length/2 || lcd.length!=lcdWidth*lcdHeight)
            throw new IllegalStateException("PCM10 invalid LCD geometry");
        return lcd.length;
    }

\tprivate class LibretroIO implements Runnable''')
    s=replace(s,"System.out.write(frameBuffer, 0, lcdData.length*3);",
              "System.out.write(frameBuffer, 0, pcm10Count(lcdData)*2);")
    s=replace(s,"\t\t\t\t\t\t\t\t\t\tSystem.out.write(frameHeader, 0, 16);",
              "\t\t\t\t\t\t\t\t\t\tpcm10Geometry();\n\t\t\t\t\t\t\t\t\t\tpcm10Count(lcdData);\n\t\t\t\t\t\t\t\t\t\tSystem.out.write(frameHeader, 0, 16);")
    a=s.index("\t\t\t\t\t\t\t\t\t\t\tfor(int i=0,j=0; i<lcd.length; i++,j+=3)")
    b=s.index("\t\t\t\t\t\t\t\t\t\t\thasRepainted = false;",a)
    s=s[:a]+"\t\t\t\t\t\t\t\t\t\t\torg.recompile.freej2me.video.Rgb565.encode(lcd, pcm10Count(lcd), fb);\n"+s[b:]
    s=replace(s,"System.out.write(fb, 0, lcd.length*3);","System.out.write(fb, 0, pcm10Count(lcd)*2);")
    s=replace(s,"\t\t\tlcdData = Mobile.getPlatform().getLcdFrontbuffer().getDataBuffer();",
              "\t\t\tlcdData = Mobile.getPlatform().getLcdFrontbuffer().getDataBuffer();\n\t\t\thasRepainted = true;")
    # Retain the existing monitor and request/ack behavior for this comparison.
    return s

def native(s):
    s=replace(s,'#include "libretro.h"','#include "libretro.h"\n#include "pcm10_wire.h"\n#include "pcm10_rgb565.h"')
    s=replace(s,"#define NUM_ARGUMENTS 7","#define NUM_ARGUMENTS 8")
    s=replace(s,"params[6] = NULL; // Null-terminate the array",
              "params[6] = strdup(PCM10_ARG);\n\tparams[7] = NULL; // Null-terminate the array")
    a=s.index("unsigned char readBuffer[PIPE_READ_BUFFER_SIZE];")
    b=s.index("unsigned char frameHeader[15];",a)
    s=s[:a]+'''unsigned int frameWidth = MAX_WIDTH;
unsigned int frameHeight = MAX_HEIGHT;
unsigned int frameSize = MAX_WIDTH * MAX_HEIGHT;
static uint16_t frame[MAX_WIDTH * MAX_HEIGHT];
static uint8_t frameBuffer[MAX_WIDTH * MAX_HEIGHT * 2];

static uint16_t pcm10_color(unsigned int c)
{
    return (uint16_t)(((c>>8)&0xf800u)|((c>>5)&0x07e0u)|((c>>3)&0x001fu));
}

static void submit_frame_rgb565(void)
{
    Video(frame, frameWidth, frameHeight, sizeof(uint16_t)*frameWidth);
}

'''+s[b:]
    s=replace(s,"\tmemset(frame, 0, frameSize);\n\tmemset(frameBuffer, 0, frameBufferSize);",
              "\tmemset(frame, 0, sizeof(frame));\n\tmemset(frameBuffer, 0, sizeof(frameBuffer));")
    s=replace(s,"\tint stat = 0;\n\tint status = 0;","\tint status = 0;")
    # Abort a corrupt/truncated frame, never submit it or send its ACK.
    s=replace(s,"void retro_run(void)\n{",'''static void pcm10_video_failure(void)
{
    log_fn(RETRO_LOG_ERROR, "PCM10_VIDEO_PROTOCOL_ERROR\\n");
    booted=false;
    frameRequested=false;
    stop_java_child();
    stoppedRunning=true;
    pcm02_session_close(&pcm_session);
    Environ(RETRO_ENVIRONMENT_SHUTDOWN,NULL);
}

void retro_run(void)
{''')
    s=replace(s,"\t\ti=0;\n\t\twhile(t!=0xFE && isRunning())",
              "\t\tint64_t deadline=pcm10_deadline(PCM10_FRAME_MS);\n\t\ti=0;\n\t\twhile(t!=0xFE && isRunning())")
    s=replace(s,"\t\t\tstatus = read_from_pipe(pRead[0], &t, 1);",
              '''            uint8_t marker=0;
            if(!pcm10_read_exact(pRead[0],&marker,1,deadline)) {
                pcm10_video_failure(); return;
            }
            t=marker; status=1;''')
    a=s.index("\t\t/* read frame header */")
    b=s.index("\n\t\t/* draw pointer */",a)
    s=s[:a]+'''        /* Read complete header and payload before publishing geometry or pixels. */
        if(t!=0xFE || !pcm10_read_exact(pRead[0],frameHeader,sizeof(frameHeader),deadline)) {
            pcm10_video_failure(); return;
        }
        w=(frameHeader[0]<<8)|frameHeader[1];
        h=(frameHeader[2]<<8)|frameHeader[3];
        r=frameHeader[4];
        size_t bytes=0;
        unsigned ow=0,oh=0;
        if(!pcm10_shape(w,h,r,MAX_WIDTH*MAX_HEIGHT,&bytes) ||
           frameHeader[13]>1 || frameHeader[14]>=sizeof(supported_encodings)/sizeof(supported_encodings[0]) ||
           !pcm10_read_exact(pRead[0],frameBuffer,bytes,deadline) ||
           !pcm10_rgb565(frameBuffer,bytes,frame,MAX_WIDTH*MAX_HEIGHT,w,h,r,&ow,&oh)) {
            pcm10_video_failure(); return;
        }
        frameRequested=false;
        framesDropped=0;
        uint32_t duration=((uint32_t)frameHeader[5]<<24)|((uint32_t)frameHeader[6]<<16)|
                          ((uint32_t)frameHeader[7]<<8)|frameHeader[8];
        rumbleStrength=(unsigned short)(((uint32_t)frameHeader[9]<<24)|((uint32_t)frameHeader[10]<<16)|
                                       ((uint32_t)frameHeader[11]<<8)|frameHeader[12]);
        characterEncoding=frameHeader[14];
        if(frameHeader[13]==1) resetRequested=true;
        if(duration>0 && duration<=2147483647u) rumbleTime=(int)duration;
        if(frameWidth!=ow || frameHeight!=oh) {
            frameWidth=ow; frameHeight=oh; frameSize=ow*oh;
            Geometry.base_width=ow; Geometry.base_height=oh;
            Geometry.max_width=MAX_HEIGHT; Geometry.max_height=MAX_HEIGHT;
            Geometry.aspect_ratio=(float)ow/(float)oh;
            Environ(RETRO_ENVIRONMENT_SET_GEOMETRY,&Geometry);
        }
'''+s[b:]
    s=s.replace("if(t>=0 && t<sizeof(frame))",
                "if(joymouseX+j-6>=0 && (unsigned)(joymouseX+j-6)<frameWidth &&\n                       joymouseY+i-3>=0 && (unsigned)(joymouseY+i-3)<frameHeight &&\n                       t>=0 && (unsigned)t<frameSize)")
    for color in ("pointerOutlineColor","pointerInnerColor","pointerClickedColor"):
        s=s.replace("frame[t] = "+color+";","frame[t] = pcm10_color("+color+");")
    s=replace(s,"if(resetRequested) { retro_reset(); }","if(resetRequested) { retro_reset(); return; }")
    s=replace(s,"info->geometry.max_width    = MAX_WIDTH;","info->geometry.max_width    = MAX_HEIGHT;")
    a=s.index("\t/* wait for java process to respond */")
    b=s.index("\n\tif(!isRunning())",a)
    s=s[:a]+'''    /* Strict version agreement before sending any game/control messages. */
    if(!pcm10_read_ready(pRead[0],pcm10_deadline(PCM10_STARTUP_MS))) {
        log_fn(RETRO_LOG_ERROR,"PCM10 incompatible or missing Java readiness\\n");
        stop_java_child();
        stoppedRunning=true;
        pcm02_session_close(&pcm_session);
        return false;
    }
    log_fn(RETRO_LOG_INFO,"PCM10_WIRE_READY=RGB565LE:1\\n");
'''+s[b:]
    return s

def main(upstream,dest):
    subprocess.run([sys.executable,str(ROOT/"scripts/apply-pcm03-ima.py"),str(upstream),str(dest)],check=True)
    subprocess.run([sys.executable,str(ROOT/"scripts/apply-pcm04-lifecycle.py"),str(dest)],check=True)
    j=dest/"src/org/recompile/freej2me/Libretro.java"
    raw=j.read_bytes();nl="\r\n" if b"\r\n" in raw else "\n"
    j.write_bytes(java(raw.decode().replace("\r\n","\n")).replace("\n",nl).encode())
    p=j.parent/"video";p.mkdir()
    shutil.copyfile(V/"Rgb565.java",p/"Rgb565.java")
    c=dest/"src/libretro"
    core=c/"freej2me_libretro.c"
    core.write_text(native(core.read_text()))
    for name in ("wire.h","wire.c","rgb565.h","rgb565.c"):
        text=(V/name).read_text().replace('"wire.h"','"pcm10_wire.h"').replace('"rgb565.h"','"pcm10_rgb565.h"')
        (c/("pcm10_"+name)).write_text(text)
    with (c/"Makefile.common").open("a") as f:f.write("\nSOURCES_C += pcm10_wire.c pcm10_rgb565.c\n")
    print("PCM10_INTEGRATION_OVERLAY=PASS")

if __name__=="__main__":
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
