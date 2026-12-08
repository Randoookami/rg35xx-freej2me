#define _POSIX_C_SOURCE 200809L
#include "wire.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
static void send_bytes(int fd,const char *s,size_t n) {
    for(size_t i=0;i<n;i++) assert(write(fd,s+i,1)==1);
}
int main(void) {
    int p[2],status;
    char out[8]={0};
    assert(pipe(p)==0);
    pid_t child=fork();
    assert(child>=0);
    if(child==0){
        close(p[0]);
        send_bytes(p[1],PCM10_READY,sizeof(PCM10_READY)-1);
        send_bytes(p[1],"abcdefgh",8);
        close(p[1]);_exit(0);
    }
    close(p[1]);
    assert(pcm10_read_ready(p[0],pcm10_deadline(2000)));
    assert(pcm10_read_exact(p[0],out,3,pcm10_deadline(2000)));
    assert(pcm10_read_exact(p[0],out+3,5,pcm10_deadline(2000)));
    assert(!memcmp(out,"abcdefgh",8));
    assert(!pcm10_read_exact(p[0],out,1,pcm10_deadline(2000)));
    close(p[0]);assert(waitpid(child,&status,0)==child && WIFEXITED(status) && WEXITSTATUS(status)==0);
    assert(pipe(p)==0);
    send_bytes(p[1],"+READY\n",7);
    assert(!pcm10_read_ready(p[0],pcm10_deadline(100)));
    close(p[0]);close(p[1]);
    assert(pipe(p)==0);
    send_bytes(p[1],"abc",3);close(p[1]);
    assert(!pcm10_read_exact(p[0],out,4,pcm10_deadline(100)));
    close(p[0]);
    assert(pipe(p)==0);
    send_bytes(p[1],"a",1);
    assert(!pcm10_read_exact(p[0],out,2,pcm10_deadline(30)));
    close(p[0]);close(p[1]);
    size_t bytes=99;
    assert(pcm10_shape(854,480,3,480u*854u,&bytes) && bytes==819840);
    bytes=99;
    assert(!pcm10_shape(854,854,0,480u*854u,&bytes) && bytes==99);
    assert(!pcm10_shape(0,128,0,480u*854u,&bytes));
    assert(!pcm10_shape(128,128,4,480u*854u,&bytes));
    puts("PCM10_WIRE_GATE=PASS");
}
