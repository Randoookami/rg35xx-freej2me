#define _POSIX_C_SOURCE 200809L
#include "pcm02_session.h"
#include <arpa/inet.h>
#include <netinet/in.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #x); exit(1); } } while (0)
static void sleep_ms(long ms) {
    struct timespec t = { ms / 1000, (ms % 1000) * 1000000 };
    nanosleep(&t, NULL);
}
static void zero(const int16_t *pcm) {
    for (size_t i=0; i<PCM02_SAMPLES; ++i) CHECK(pcm[i] == 0);
}
static int connect_to(unsigned port) {
    int fd = socket(AF_INET, SOCK_STREAM, 0);
    struct sockaddr_in addr;
    memset(&addr, 0, sizeof(addr));
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    addr.sin_port = htons(port);
    CHECK(fd >= 0 && connect(fd, (struct sockaddr *)&addr, sizeof(addr)) == 0);
    return fd;
}
static void await_bytes(int fd, size_t needed) {
    for (int i=0; i<5000; ++i) {
        int n = 0;
        CHECK(ioctl(fd, FIONREAD, &n) == 0);
        if (n >= 0 && (size_t)n >= needed) return;
        sleep_ms(1);
    }
    CHECK(0 && "response timeout");
}
static void verify(const int16_t *pcm, unsigned block) {
    unsigned phase = (block * PCM02_FRAMES) % 100;
    for (size_t i=0; i<PCM02_FRAMES; ++i) {
        int v = phase < 50 ? -6000 + (int)phase*240 : 18000 - (int)phase*240;
        CHECK(pcm[2*i] == v && pcm[2*i+1] == v/2);
        phase = (phase+1)%100;
    }
}
static void worker(const char *cp, struct pcm02_session *s) {
    int16_t pcm[PCM02_SAMPLES];
    pid_t pid = fork();
    CHECK(pid >= 0);
    if (pid == 0) {
        if (!pcm02_session_child_env(s)) _exit(126);
        execlp("java", "java", "-cp", cp, "org.recompile.freej2me.Pcm02SessionWorkerTest", (char *)NULL);
        _exit(127);
    }
    /* Wait outside tick only to keep deterministic auth test independent of CI scheduling. */
    for (int i=0; i<100 && !s->connected; ++i) {
        sleep_ms(10);
        pcm02_session_tick(s, pcm);
        zero(pcm);
    }
    CHECK(s->connected && s->listener == -1 && s->stream.requested == 1);
    await_bytes(s->stream.fd, PCM02_BYTES);
    pcm02_session_tick(s, pcm);
    verify(pcm, 0);
    CHECK(s->stream.delivered == 1);
    await_bytes(s->stream.fd, PCM02_BYTES);
    sleep_ms(125);
    pcm02_session_tick(s, pcm);
    zero(pcm);
    CHECK(s->stream.dropped == 1);
    await_bytes(s->stream.fd, PCM02_BYTES);
    pcm02_session_tick(s, pcm);
    verify(pcm, 2);
    CHECK(s->stream.delivered == 2);
    await_bytes(s->stream.fd, PCM02_BYTES);
    pcm02_session_close(s);
    CHECK(s->listener == -1 && s->candidate == -1 && s->stream.fd == -1 && !s->connected);
    int status = 0;
    CHECK(waitpid(pid, &status, 0) == pid && WIFEXITED(status) && WEXITSTATUS(status) == 0);
    puts("PASS authenticated Java worker, pause gap discard, resume and clean shutdown");
}
int main(int argc, char **argv) {
    CHECK(argc == 2);
    struct pcm02_session s = PCM02_SESSION_INIT;
    int16_t pcm[PCM02_SAMPLES];
    CHECK(pcm02_session_open(&s));
    char old[PCM02_TOKEN+1];
    memcpy(old, s.token, sizeof(old));
    int bad = connect_to(s.port);
    char token[PCM02_TOKEN];
    memset(token, 'x', sizeof(token));
    CHECK(send(bad, token, sizeof(token), 0) == sizeof(token));
    pcm02_session_tick(&s, pcm);
    zero(pcm);
    CHECK(!s.connected && s.candidate == -1 && s.listener >= 0);
    close(bad);
    int slow = connect_to(s.port);
    CHECK(send(slow, old, 1, 0) == 1);
    pcm02_session_tick(&s, pcm);
    CHECK(s.auth_used == 1 && !s.connected);
    for (int i=0; i<31; ++i) { pcm02_session_tick(&s, pcm); zero(pcm); }
    CHECK(s.candidate == -1 && !s.connected);
    close(slow);
    /* Reset to a new session before Java worker launch. */
    CHECK(pcm02_session_open(&s));
    CHECK(strcmp(old, s.token) != 0);
    bad = connect_to(s.port);
    CHECK(send(bad, old, PCM02_TOKEN, 0) == PCM02_TOKEN);
    pcm02_session_tick(&s, pcm);
    zero(pcm);
    CHECK(!s.connected && s.candidate == -1);
    close(bad);
    worker(argv[1], &s);
    CHECK(pcm02_session_open(&s));
    worker(argv[1], &s);
    CHECK(pcm02_session_open(&s));
    for (int i=0; i<121; ++i) { pcm02_session_tick(&s, pcm); zero(pcm); }
    CHECK(s.listener == -1 && !s.connected);
    pcm02_session_close(&s);
    puts("PCM02_SESSION_GATE=PASS");
    return 0;
}
