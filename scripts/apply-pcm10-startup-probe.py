#!/usr/bin/env python3
"""Native-only PCM10 startup experiment. Preserve the exact paired Java JAR."""
from pathlib import Path
import sys

def replace(s,a,b):
    if s.count(a)!=1: raise ValueError("unexpected anchor: "+repr(a[:100]))
    return s.replace(a,b)

def patch_core(s):
    s=replace(s,"static void pcm10_video_failure(void)","static bool pcm10_first_frame = true;\n\nstatic void pcm10_video_failure(const char *stage)")
    s=replace(s,'log_fn(RETRO_LOG_ERROR, "PCM10_VIDEO_PROTOCOL_ERROR\\n");',
        '''fprintf(stderr,"PCM10_VIDEO_PROTOCOL_ERROR stage=%s first=%d\\n",stage,(int)pcm10_first_frame);
    fflush(stderr);''')
    s=replace(s,"int64_t deadline=pcm10_deadline(PCM10_FRAME_MS);",'''int64_t started=pcm10_deadline(0);
        /* Only the first frame of each Java process gets the startup budget. */
        int64_t deadline=pcm10_deadline(pcm10_first_frame ? PCM10_STARTUP_MS : PCM10_FRAME_MS);
        if(pcm10_first_frame) {
            fprintf(stderr,"PCM10_PROBE_FIRST_REQUEST budget_ms=%d\\n",PCM10_STARTUP_MS);
            fflush(stderr);
        }''')
    s=replace(s,"pcm10_video_failure(); return;\n            }\n            t=marker;",
                'pcm10_video_failure("marker"); return;\n            }\n            t=marker;')
    s=replace(s,"pcm10_video_failure(); return;\n        }\n        w=(frameHeader",
                'pcm10_video_failure("header"); return;\n        }\n        w=(frameHeader')
    s=replace(s,'''        if(!pcm10_shape(w,h,r,MAX_WIDTH*MAX_HEIGHT,&bytes) ||
           frameHeader[13]>1 || frameHeader[14]>=sizeof(supported_encodings)/sizeof(supported_encodings[0]) ||
           !pcm10_read_exact(pRead[0],frameBuffer,bytes,deadline) ||
           !pcm10_rgb565(frameBuffer,bytes,frame,MAX_WIDTH*MAX_HEIGHT,w,h,r,&ow,&oh)) {
            pcm10_video_failure(); return;
        }''',
        '''        if(!pcm10_shape(w,h,r,MAX_WIDTH*MAX_HEIGHT,&bytes) ||
           frameHeader[13]>1 || frameHeader[14]>=sizeof(supported_encodings)/sizeof(supported_encodings[0])) {
            fprintf(stderr,"PCM10_PROBE_BAD_HEADER w=%d h=%d r=%d reset=%u encoding=%u\\n",
                    w,h,r,(unsigned)frameHeader[13],(unsigned)frameHeader[14]);
            pcm10_video_failure("shape_or_flags"); return;
        }
        if(pcm10_first_frame) {
            fprintf(stderr,"PCM10_PROBE_FIRST_HEADER w=%d h=%d r=%d bytes=%lu elapsed_ms=%lld\\n",
                    w,h,r,(unsigned long)bytes,(long long)(pcm10_deadline(0)-started));
            fflush(stderr);
        }
        if(!pcm10_read_exact(pRead[0],frameBuffer,bytes,deadline)) {
            pcm10_video_failure("payload"); return;
        }
        if(!pcm10_rgb565(frameBuffer,bytes,frame,MAX_WIDTH*MAX_HEIGHT,w,h,r,&ow,&oh)) {
            pcm10_video_failure("decode"); return;
        }
        if(pcm10_first_frame) {
            int64_t elapsed=pcm10_deadline(0)-started;
            fprintf(stderr,"PCM10_PROBE_FIRST_FRAME elapsed_ms=%lld prior_budget_ms=%d exceeded=%d\\n",
                    (long long)elapsed,PCM10_FRAME_MS,(int)(elapsed>=PCM10_FRAME_MS));
            fflush(stderr);
            pcm10_first_frame=false;
        }''')
    s=replace(s,'log_fn(RETRO_LOG_INFO,"PCM10_WIRE_READY=RGB565LE:1\\n");',
        '''pcm10_first_frame=true;
    fprintf(stderr,"PCM10_PROBE_WIRE_READY=RGB565LE:1\\n");
    fflush(stderr);
    log_fn(RETRO_LOG_INFO,"PCM10_WIRE_READY=RGB565LE:1\\n");''')
    return s

def patch_wire(s):
    s=replace(s,"#include <unistd.h>","#include <unistd.h>\n#include <stdio.h>")
    s=replace(s,"int pcm10_read_exact(int fd, void *buffer, size_t size, int64_t deadline)",
        '''static int read_failure(const char *reason,size_t total,size_t remaining,int code)
{
    fprintf(stderr,"PCM10_PROBE_READ_FAILURE reason=%s expected=%lu received=%lu detail=%d\\n",
            reason,(unsigned long)total,(unsigned long)(total-remaining),code);
    fflush(stderr);
    return 0;
}

int pcm10_read_exact(int fd, void *buffer, size_t size, int64_t deadline)''')
    s=replace(s,"    if(fd<0 || (!buffer && size) || deadline<0) return 0;",
        '''    size_t total=size;
    if(fd<0 || (!buffer && size) || deadline<0) return read_failure("argument_or_clock",total,size,0);''')
    s=replace(s,"        if(now<0 || (remaining=deadline-now)<=0) return 0;",
        '''        if(now<0) return read_failure("clock",total,size,errno);
        if((remaining=deadline-now)<=0) return read_failure("deadline",total,size,0);''')
    s=replace(s,"        if(status<=0 || !(item.revents&(POLLIN|POLLHUP))) return 0;",
        '''        if(status==0) return read_failure("poll_timeout",total,size,0);
        if(status<0) return read_failure("poll_error",total,size,errno);
        if(!(item.revents&(POLLIN|POLLHUP))) return read_failure("poll_events",total,size,item.revents);''')
    s=replace(s,"        if(n<=0) return 0;",
        '''        if(n==0) return read_failure("eof",total,size,0);
        if(n<0) return read_failure("read_error",total,size,errno);''')
    return s

def main(root):
    native=root/"src/libretro"
    core=native/"freej2me_libretro.c";wire=native/"pcm10_wire.c"
    c=patch_core(core.read_text());w=patch_wire(wire.read_text())
    core.write_text(c);wire.write_text(w)
    print("PCM10_PROBE_OVERLAY=PASS")

if __name__=="__main__":
    main(Path(sys.argv[1]))
