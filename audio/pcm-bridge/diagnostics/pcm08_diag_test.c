#define _POSIX_C_SOURCE 200809L
#include "pcm08_diag.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

static unsigned callbacks;
static int16_t observed;
static size_t callback(const int16_t *p, size_t n) {
    assert(n == PCM02_FRAMES);
    ++callbacks; observed = p[0];
    return n - 1;
}
int main(void) {
    struct pcm08_diag d = {0};
    pcm08_note(&d, PCM08_STARTUP, false, 1000, 1100, 1300, true, 735);
    pcm08_note(&d, PCM08_ACTIVE, true, 2000, 2100, 2300, true, 735);
    pcm08_note(&d, PCM08_ACTIVE, false, 32000, 32200, 32500, true, 700);
    pcm08_note(&d, PCM08_ACTIVE, false, 93000, 93100, 93400, true, 0);
    pcm08_note(&d, PCM08_ACTIVE, true, 194000, 194100, 194200, true, 736);
    pcm08_note(&d, PCM08_CLOSED, false, 195000, 195100, 195100, false, 0);
    assert(d.calls == 6 && d.startup == 1 && d.active == 4 && d.closed == 1);
    assert(d.active_fresh == 2 && d.active_missed == 2 && d.max_streak == 2 && !d.streak);
    assert(d.gaps == 3 && d.gap_max_us == 101000 && d.gap_gt25 == 3 && d.gap_gt50 == 2 && d.gap_gt100 == 1);
    assert(d.transport_max_us == 200 && d.batch_max_us == 300 && !d.clock_errors);
    assert(d.batch_calls == 5 && d.batch_absent == 1 && d.offered == 3675 && d.accepted == 2905);
    assert(d.short_batches == 2 && d.invalid_batches == 1);
    pcm08_note(&d, PCM08_CLOSED, false, 0, 0, 0, false, 0);
    assert(d.clock_errors == 1);

    /* Real existing transport: partial response must still be dropped, not repaired. */
    int fd[2]; assert(socketpair(AF_UNIX, SOCK_STREAM, 0, fd) == 0);
    struct pcm02_session s = PCM02_SESSION_INIT;
    assert(pcm02_init(&s.stream, fd[0]));
    s.connected = true;
    memset(&d, 0, sizeof(d));
    int16_t out[PCM02_SAMPLES]; unsigned char credit, bytes[PCM02_BYTES] = {0x34,0x12};
    pcm08_tick(&d, &s, out, callback);
    assert(read(fd[1], &credit, 1) == 1 && credit == PCM02_CREDIT && observed == 0);
    assert(write(fd[1], bytes, sizeof(bytes)) == (ssize_t)sizeof(bytes));
    pcm08_tick(&d, &s, out, callback);
    assert(observed == 0x1234 && s.stream.delivered == 1);
    assert(read(fd[1], &credit, 1) == 1);
    assert(write(fd[1], bytes, 1) == 1);
    pcm08_tick(&d, &s, out, callback);
    assert(observed == 0 && s.stream.expired);
    assert(write(fd[1], bytes+1, sizeof(bytes)-1) == (ssize_t)sizeof(bytes)-1);
    pcm08_tick(&d, &s, out, callback);
    assert(observed == 0 && s.stream.dropped == 1 && d.active_missed == 3 && d.max_streak == 2);
    assert(callbacks == 4 && d.short_batches == 4 && d.accepted == 4*734);
    pcm08_report(&d, &s);
    pcm08_report(&d, &s);
    pcm02_session_close(&s); close(fd[1]);
    puts("PCM08_UNIT_GATE=PASS");
    return 0;
}
