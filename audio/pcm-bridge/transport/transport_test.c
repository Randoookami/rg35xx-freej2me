#define _POSIX_C_SOURCE 200809L
#include "transport.h"
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #x); exit(1); } } while (0)

static void zero(const int16_t *out) {
    for (size_t i = 0; i < PCM02_SAMPLES; ++i) CHECK(out[i] == 0);
}
static void send_all(int fd, const uint8_t *data, size_t n) {
    while (n) {
        ssize_t k = send(fd, data, n, MSG_NOSIGNAL);
        CHECK(k > 0);
        data += k;
        n -= (size_t)k;
    }
}
static void credit(int fd) {
    uint8_t token = 0;
    CHECK(recv(fd, &token, 1, MSG_DONTWAIT) == 1 && token == PCM02_CREDIT);
}
static void no_credit(int fd) {
    uint8_t token;
    CHECK(recv(fd, &token, 1, MSG_DONTWAIT) == -1);
    CHECK(errno == EAGAIN || errno == EWOULDBLOCK);
}
static void pair_test(void) {
    int f[2];
    int16_t out[PCM02_SAMPLES];
    uint8_t data[PCM02_BYTES];
    struct pcm02 p;
    CHECK(socketpair(AF_UNIX, SOCK_STREAM, 0, f) == 0);
    CHECK(pcm02_init(&p, f[0]));
    for (size_t i = 0; i < PCM02_SAMPLES; ++i) {
        uint16_t v = (i % 2) ? 0x8000 : 0x7fff;
        data[2*i] = (uint8_t)v;
        data[2*i+1] = (uint8_t)(v >> 8);
    }
    CHECK(!pcm02_tick(&p, out)); zero(out); credit(f[1]);
    /* Fragment at odd byte; deadline miss must not output partial/stale audio. */
    send_all(f[1], data, 1);
    CHECK(!pcm02_tick(&p, out)); zero(out); no_credit(f[1]);
    CHECK(p.used == 1 && p.expired);
    for (int i = 0; i < 120; ++i) {
        CHECK(!pcm02_tick(&p, out)); zero(out); no_credit(f[1]);
    }
    CHECK(p.requested == 1 && p.used == 1);
    send_all(f[1], data+1, sizeof(data)-1);
    CHECK(!pcm02_tick(&p, out)); zero(out); credit(f[1]);
    CHECK(p.dropped == 1 && p.requested == 2);
    send_all(f[1], data, sizeof(data));
    CHECK(pcm02_tick(&p, out)); credit(f[1]);
    for (size_t i = 0; i < PCM02_SAMPLES; ++i)
        CHECK(out[i] == ((i % 2) ? -32768 : 32767));
    CHECK(p.delivered == 1 && p.requested == 3);
    CHECK(p.ticks == p.silent + p.delivered);
    close(f[1]);
    CHECK(!pcm02_tick(&p, out)); zero(out);
    CHECK(p.closed && p.errors == 1);
    CHECK(!pcm02_tick(&p, out)); zero(out);
    pcm02_close(&p);
    CHECK(p.fd == -1);
    /* Send-side peer exit before any outstanding credit (SIGPIPE protection). */
    CHECK(socketpair(AF_UNIX, SOCK_STREAM, 0, f) == 0);
    CHECK(pcm02_init(&p, f[0]));
    close(f[1]);
    CHECK(!pcm02_tick(&p, out) && p.closed);
    pcm02_close(&p);
    puts("PCM02_SOCKETPAIR_GATE=PASS");
}

/* Test-only synchronization OUTSIDE the tick: wait until a full block is
 * readable so exact transport correctness is independent of CI scheduling. */
static void await_bytes(int fd, size_t needed) {
    const struct timespec delay = {0, 1000000};
    for (int i = 0; i < 5000; ++i) {
        int available = 0;
        CHECK(ioctl(fd, FIONREAD, &available) == 0);
        if (available >= 0 && (size_t)available >= needed) return;
        nanosleep(&delay, NULL);
    }
    CHECK(0 && "Java block timeout");
}
static void verify_block(const int16_t *out, uint64_t sequence) {
    for (int i = 0; i < PCM02_FRAMES; ++i) {
        int v = (int)(sequence % 100) * 100 + i - 367;
        CHECK(out[2*i] == v && out[2*i+1] == -v);
    }
}
static void java_test(int fd) {
    struct pcm02 p;
    int16_t out[PCM02_SAMPLES];
    CHECK(pcm02_init(&p, fd));
    CHECK(!pcm02_tick(&p, out)); zero(out);
    for (int i = 0; i < 600; ++i) {
        await_bytes(fd, PCM02_BYTES);
        CHECK(pcm02_tick(&p, out));
        verify_block(out, (uint64_t)i);
    }
    CHECK(p.delivered == 600 && p.silent == 1 && p.dropped == 0);
    printf("PCM02_EXACT_STEREO_FRAMES=%llu\n",
           (unsigned long long)(p.delivered * PCM02_FRAMES));
    /* 120 real-time-ish ticks, no external readiness waits. Observational
     * scheduler data, not a target latency benchmark or hard CI timing gate. */
    const struct timespec period = {0, 16666667};
    uint64_t before = p.silent;
    for (int i = 0; i < 120; ++i) {
        nanosleep(&period, NULL);
        if (pcm02_tick(&p, out))
            verify_block(out, p.delivered + p.dropped - 1);
        else
            zero(out);
        CHECK(!p.closed && p.requested <= p.delivered + p.dropped + 1);
    }
    printf("PCM02_PACED_SILENT_TICKS=%llu/120\n",
           (unsigned long long)(p.silent - before));
    /* Finish the last in-flight response before closing to avoid RST. */
    if (p.pending) {
        await_bytes(fd, PCM02_BYTES - p.used);
        uint8_t last[PCM02_BYTES];
        size_t used = p.used;
        while (used < PCM02_BYTES) {
            ssize_t n = recv(fd, last, PCM02_BYTES - used, 0);
            CHECK(n > 0);
            used += (size_t)n;
        }
    }
    pcm02_close(&p);
    puts("PCM02_JAVA_C_GATE=PASS");
}
int main(int argc, char **argv) {
    pair_test();
    if (argc == 2) java_test(atoi(argv[1]));
    return 0;
}
