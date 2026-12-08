#include "rgb565.h"
#include <string.h>

int pcm10_rgb565(const uint8_t *src, size_t bytes, uint16_t *dst, size_t capacity,
                 unsigned w, unsigned h, unsigned rotation,
                 unsigned *out_w, unsigned *out_h)
{
    size_t n;
    unsigned ow,oh,x,y;
    if (!src || !dst || !out_w || !out_h || !w || !h || rotation>3 ||
        (size_t)w>SIZE_MAX/(size_t)h)
        return 0;
    n=(size_t)w*h;
    if (n>SIZE_MAX/2 || n>capacity || bytes!=n*2)
        return 0;
    ow=(rotation&1)?h:w;
    oh=(rotation&1)?w:h;
    /* No per-pixel conversion on the common unrotated LE target. */
#if defined(__BYTE_ORDER__) && __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
    if (rotation==0) {
        memcpy(dst,src,bytes);
        *out_w=ow; *out_h=oh;
        return 1;
    }
#endif
    for (y=0;y<h;y++) {
        for (x=0;x<w;x++) {
            size_t from=(size_t)y*w+x, to;
            switch(rotation) {
                case 1: to=(size_t)x*ow+(h-1-y); break;
                case 2: to=(size_t)(h-1-y)*ow+(w-1-x); break;
                case 3: to=(size_t)(w-1-x)*ow+y; break;
                default: to=from; break;
            }
            dst[to]=(uint16_t)((uint16_t)src[2*from] | ((uint16_t)src[2*from+1]<<8));
        }
    }
    *out_w=ow; *out_h=oh;
    return 1;
}
