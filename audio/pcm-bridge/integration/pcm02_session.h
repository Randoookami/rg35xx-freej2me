/* Linux-only authenticated PCM02 session. Experimental, synthetic producer. */
#ifndef PCM02_SESSION_H
#define PCM02_SESSION_H
#include "pcm02_transport.h"
#define PCM02_TOKEN 32
struct pcm02_session {
    int listener, candidate;
    unsigned port, age, candidate_age;
    size_t auth_used;
    char token[PCM02_TOKEN+1], auth[PCM02_TOKEN];
    struct pcm02 stream;
    bool connected;
    uint64_t last_ms;
};
#define PCM02_SESSION_INIT { .listener = -1, .candidate = -1, .stream = { .fd = -1 } }
bool pcm02_session_open(struct pcm02_session *s);
bool pcm02_session_child_env(struct pcm02_session *s);
void pcm02_session_tick(struct pcm02_session *s, int16_t out[PCM02_SAMPLES]);
void pcm02_session_close(struct pcm02_session *s);
#endif
