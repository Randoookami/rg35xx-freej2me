/* PCM-02 prototype: single-threaded, nonblocking consumer of a connected stream. */
#ifndef PCM02_TRANSPORT_H
#define PCM02_TRANSPORT_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

enum { PCM02_RATE = 44100, PCM02_FRAMES = 735, PCM02_SAMPLES = 1470,
       PCM02_BYTES = 2940, PCM02_CREDIT = 1 };

struct pcm02 {
    int fd;
    bool pending, expired, closed;
    size_t used;
    uint8_t data[PCM02_BYTES];
    uint64_t ticks, requested, delivered, silent, dropped, errors;
};
/* Takes ownership only on success; caller closes fd on failure. */
bool pcm02_init(struct pcm02 *p, int fd);
/* Exactly one 60 Hz tick, always fills output; true iff fresh PCM delivered.
 * No blocking I/O, allocations, polling or retry loops in this function. */
bool pcm02_tick(struct pcm02 *p, int16_t out[PCM02_SAMPLES]);
/* Discard buffered state; a new stream is required for a new session. */
void pcm02_close(struct pcm02 *p);
#endif
