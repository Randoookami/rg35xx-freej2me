#define _POSIX_C_SOURCE 200809L
#include "pcm02_session.h"
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

static void drop_fd(int *fd) {
    if (*fd >= 0) close(*fd);
    *fd = -1;
}
static bool setup_fd(int fd) {
    int flags = fcntl(fd, F_GETFL);
    return flags >= 0 && fcntl(fd, F_SETFL, flags | O_NONBLOCK) == 0 &&
           fcntl(fd, F_SETFD, FD_CLOEXEC) == 0;
}
static bool token_make(char out[PCM02_TOKEN+1]) {
    static const char hex[] = "0123456789abcdef";
    unsigned char bytes[PCM02_TOKEN/2];
    size_t n = 0;
    int fd = open("/dev/urandom", O_RDONLY);
    if (fd < 0) return false;
    while (n < sizeof(bytes)) {
        ssize_t got = read(fd, bytes+n, sizeof(bytes)-n);
        if (got < 0 && errno == EINTR) continue;
        if (got <= 0) { close(fd); return false; }
        n += (size_t)got;
    }
    close(fd);
    for (n = 0; n < sizeof(bytes); ++n) {
        out[2*n] = hex[bytes[n] >> 4];
        out[2*n+1] = hex[bytes[n] & 15];
    }
    out[PCM02_TOKEN] = 0;
    return true;
}
void pcm02_session_close(struct pcm02_session *s) {
    drop_fd(&s->listener);
    drop_fd(&s->candidate);
    pcm02_close(&s->stream);
    s->connected = false;
    memset(s->token, 0, sizeof(s->token));
    memset(s->auth, 0, sizeof(s->auth));
}
bool pcm02_session_open(struct pcm02_session *s) {
    struct sockaddr_in a;
    socklen_t len = sizeof(a);
    pcm02_session_close(s);
    memset(s, 0, sizeof(*s));
    s->listener = s->candidate = s->stream.fd = -1;
    if (!token_make(s->token)) goto fail;
    s->listener = socket(AF_INET, SOCK_STREAM, 0);
    if (s->listener < 0 || !setup_fd(s->listener)) goto fail;
    memset(&a, 0, sizeof(a));
    a.sin_family = AF_INET;
    a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    a.sin_port = 0;
    if (bind(s->listener, (struct sockaddr *)&a, sizeof(a)) ||
        listen(s->listener, 1) ||
        getsockname(s->listener, (struct sockaddr *)&a, &len)) goto fail;
    s->port = ntohs(a.sin_port);
    return true;
fail:
    pcm02_session_close(s);
    return false;
}
bool pcm02_session_child_env(struct pcm02_session *s) {
    char port[16];
    drop_fd(&s->listener); /* child copy only; parent still owns listener */
    snprintf(port, sizeof(port), "%u", s->port);
    return setenv("FREEJ2ME_PCM02_PORT", port, 1) == 0 &&
           setenv("FREEJ2ME_PCM02_TOKEN", s->token, 1) == 0;
}
static bool transient(void) {
    return errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR;
}
static void reject(struct pcm02_session *s) {
    drop_fd(&s->candidate);
    s->auth_used = s->candidate_age = 0;
    memset(s->auth, 0, sizeof(s->auth));
}
static uint64_t monotonic_ms(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) return 0;
    return (uint64_t)t.tv_sec * 1000 + (uint64_t)t.tv_nsec / 1000000;
}
void pcm02_session_tick(struct pcm02_session *s, int16_t out[PCM02_SAMPLES]) {
    memset(out, 0, PCM02_BYTES);
    uint64_t now = monotonic_ms();
    if (s->connected) {
        if (s->last_ms && now && now - s->last_ms > 100 && s->stream.pending)
            s->stream.expired = true;
        s->last_ms = now;
        pcm02_tick(&s->stream, out);
        return;
    }
    if (s->listener < 0) return;
    if (++s->age > 120) { pcm02_session_close(s); return; }
    if (s->candidate < 0) {
        int fd = accept(s->listener, NULL, NULL);
        if (fd < 0) return;
        int yes = 1;
        if (!setup_fd(fd) || setsockopt(fd, IPPROTO_TCP, TCP_NODELAY, &yes, sizeof(yes))) {
            close(fd);
            return;
        }
        s->candidate = fd;
    }
    if (++s->candidate_age > 30) { reject(s); return; }
    ssize_t n = recv(s->candidate, s->auth+s->auth_used, PCM02_TOKEN-s->auth_used, 0);
    if (n <= 0) {
        if (n == 0 || !transient()) reject(s);
        return;
    }
    s->auth_used += (size_t)n;
    if (s->auth_used != PCM02_TOKEN) return;
    unsigned mismatch = 0;
    for (size_t i=0; i<PCM02_TOKEN; ++i) mismatch |= (unsigned char)s->auth[i] ^ (unsigned char)s->token[i];
    if (mismatch || !pcm02_init(&s->stream, s->candidate)) { reject(s); return; }
    s->candidate = -1; /* transferred ownership */
    drop_fd(&s->listener);
    memset(s->token, 0, sizeof(s->token));
    memset(s->auth, 0, sizeof(s->auth));
    s->connected = true;
    s->last_ms = now;
    pcm02_tick(&s->stream, out); /* prime credit; first tick stays silent */
}
