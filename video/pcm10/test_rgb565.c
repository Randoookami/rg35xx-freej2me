#include "rgb565.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void load(const char *name, uint8_t *p, size_t n) {
    FILE *f=fopen(name,"rb");
    assert(f && fread(p,1,n,f)==n && fgetc(f)==EOF);
    assert(fclose(f)==0);
}

static uint16_t old_pack(const uint8_t *p) {
    unsigned int c=((unsigned)p[0]<<16)|((unsigned)p[1]<<8)|p[2];
    /* Exact accepted RGB565 frontend patch formula. */
    return (uint16_t)(((c>>8)&0xf800u)|((c>>5)&0x07e0u)|((c>>3)&0x001fu));
}

int main(int argc,char **argv){
    assert(argc==5);
    unsigned w=(unsigned)atoi(argv[1]),h=(unsigned)atoi(argv[2]);
    size_t n=(size_t)w*h;
    uint8_t *old=malloc(n*3),*wire=malloc(n*2);
    uint16_t *got=malloc((n+2)*sizeof(*got)),*want=malloc(n*sizeof(*want));
    assert(old && wire && got && want && n>0);
    load(argv[3],old,n*3);load(argv[4],wire,n*2);
    for(unsigned r=0;r<4;r++){
        unsigned ow=0,oh=0,fw=(r&1)?h:w,fh=(r&1)?w:h;
        size_t t=0;
        /* Match accepted upstream traversal orders, independently of new implementation. */
        if(r==0){for(size_t i=0;i<n;i++,t++)want[i]=old_pack(old+3*t);}
        if(r==1){for(unsigned j=0;j<fw;j++)for(unsigned i=0;i<fh;i++,t++)want[(size_t)i*fw+fw-1-j]=old_pack(old+3*t);}
        if(r==2){for(unsigned i=0;i<fh;i++)for(unsigned j=0;j<fw;j++,t++)want[(size_t)(fh-1-i)*fw+fw-1-j]=old_pack(old+3*t);}
        if(r==3){for(unsigned j=0;j<fw;j++)for(unsigned i=fh;i>0;i--,t++)want[(size_t)(i-1)*fw+j]=old_pack(old+3*t);}
        assert(t==n);
        got[0]=0x1234;got[n+1]=0xabcd;
        assert(pcm10_rgb565(wire,n*2,got+1,n,w,h,r,&ow,&oh));
        assert(ow==fw && oh==fh && memcmp(got+1,want,n*2)==0);
        assert(got[0]==0x1234 && got[n+1]==0xabcd);
    }
    unsigned ow=11,oh=12;
    memset(got,0x5a,(n+2)*2);
    assert(!pcm10_rgb565(wire,n*2-1,got+1,n,w,h,0,&ow,&oh));
    assert(!pcm10_rgb565(wire,n*2+1,got+1,n,w,h,0,&ow,&oh));
    assert(!pcm10_rgb565(wire,n*2,got+1,n-1,w,h,0,&ow,&oh));
    assert(!pcm10_rgb565(wire,n*2,got+1,n,0,h,0,&ow,&oh));
    assert(!pcm10_rgb565(wire,n*2,got+1,n,w,h,4,&ow,&oh));
    assert(ow==11 && oh==12);
    for(size_t i=0;i<n+2;i++)assert(got[i]==0x5a5a);
    printf("PCM10_PIXEL_GATE=PASS %ux%u four rotations; RGB24=%zu RGB565=%zu\n",w,h,n*3,n*2);
    free(old);free(wire);free(got);free(want);
    return 0;
}
