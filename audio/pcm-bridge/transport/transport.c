#include "transport.h"
#include <errno.h>
#include <fcntl.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

bool pcm02_init(struct pcm02 *p, int fd) {
    int flags = fcntl(fd, F_GETFL);
    if (flags < 0 || fcntl(fd, F_SETFL, flags | O_NONBLOCK) < 0)
        return false;
    memset(p, 0, sizeof(*p));
    p->fd = fd;
    return true;
}

void pcm02_close(struct pcm02 *p) {
    if (p->fd >= 0) close(p->fd);
    p->fd = -1;
    p->closed = true;
    p->pending = false;
    p->expired = false;
    p->used = 0;
}

static void fail(struct pcm02 *p) {
    ++p->errors;
    pcm02_close(p);
}

static bool transient(void) {
    return errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR;
}

bool pcm02_tick(struct pcm02 *p, int16_t out[PCM02_SAMPLES]) {
    bool fresh = false;
    size_t i;
    ++p->ticks;
    memset(out, 0, PCM02_BYTES);
    if (!p->closed && p->pending) {
        /* At most one nonblocking read per video tick. Preserve partial bytes,
         * including odd-byte splits; never interpret an incomplete block. */
        ssize_t n = recv(p->fd, p->data + p->used, PCM02_BYTES - p->used, 0);
        if (n > 0) {
            p->used += (size_t)n;
            if (p->used == PCM02_BYTES) {
                if (p->expired) {
                    ++p->dropped;
                } else {
                    for (i = 0; i < PCM02_SAMPLES; ++i) {
                        uint16_t u = (uint16_t)p->data[2*i] |
                                     ((uint16_t)p->data[2*i+1] << 8);
                        int32_t v = u <= 32767 ? (int32_t)u : (int32_t)u - 65536;
                        out[i] = (int16_t)v;
                    }
                    ++p->delivered;
                    fresh = true;
                }
                p->used = 0;
                p->pending = false;
                p->expired = false;
            } else {
                p->expired = true;
            }
        } else if (n == 0 || !transient()) {
            fail(p);
        } else {
            p->expired = true;
        }
    }
    if (!p->closed && !p->pending) {
        uint8_t credit = PCM02_CREDIT;
        /* MSG_NOSIGNAL: an exited Java process cannot kill the native core. */
        ssize_t n = send(p->fd, &credit, 1, MSG_NOSIGNAL);
        if (n == 1) {
            p->pending = true;
            ++p->requested;
        } else if (n == 0 || !transient()) {
            fail(p);
        }
    }
    if (!fresh) ++p->silent;
    return fresh;
}
