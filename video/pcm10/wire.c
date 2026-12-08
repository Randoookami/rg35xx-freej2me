#define _POSIX_C_SOURCE 200809L
#include "wire.h"
#include <errno.h>
#include <limits.h>
#include <poll.h>
#include <time.h>
#include <unistd.h>

static int64_t now_ms(void)
{
    struct timespec t;
    if(clock_gettime(CLOCK_MONOTONIC,&t)!=0) return -1;
    return (int64_t)t.tv_sec*1000+t.tv_nsec/1000000;
}

int64_t pcm10_deadline(unsigned timeout_ms)
{
    int64_t now=now_ms();
    return now<0?-1:now+timeout_ms;
}

int pcm10_read_exact(int fd, void *buffer, size_t size, int64_t deadline)
{
    unsigned char *p=buffer;
    if(fd<0 || (!buffer && size) || deadline<0) return 0;
    while(size) {
        int64_t now=now_ms(), remaining;
        if(now<0 || (remaining=deadline-now)<=0) return 0;
        struct pollfd item={fd,POLLIN,0};
        int status=poll(&item,1,remaining>INT_MAX?INT_MAX:(int)remaining);
        if(status<0 && errno==EINTR) continue;
        if(status<=0 || !(item.revents&(POLLIN|POLLHUP))) return 0;
        /* One consumer owns this pipe. Never read past the current record. */
        size_t chunk=size>32768?32768:size;
        ssize_t n=read(fd,p,chunk);
        if(n<0 && (errno==EINTR || errno==EAGAIN)) continue;
        if(n<=0) return 0;
        p+=n; size-=(size_t)n;
    }
    return 1;
}

int pcm10_read_ready(int fd, int64_t deadline)
{
    static const unsigned char expected[]=PCM10_READY;
    for(size_t i=0;i<sizeof(expected)-1;i++) {
        unsigned char b=0;
        if(!pcm10_read_exact(fd,&b,1,deadline) || b!=expected[i]) return 0;
    }
    return 1;
}

int pcm10_shape(unsigned w,unsigned h,unsigned rotation,size_t capacity,size_t *bytes)
{
    /* Both orientations of the existing maximum pixel budget. */
    if(!bytes || !w || !h || w>854 || h>854 || rotation>3 ||
       (size_t)w>capacity/(size_t)h) return 0;
    size_t count=(size_t)w*h;
    if(count>SIZE_MAX/2) return 0;
    *bytes=count*2;
    return 1;
}
