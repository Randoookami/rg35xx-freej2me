#ifndef PCM08_DIAG_H
#define PCM08_DIAG_H
#include "pcm02_session.h"
#include "libretro.h"

enum pcm08_phase { PCM08_STARTUP, PCM08_ACTIVE, PCM08_CLOSED };
struct pcm08_diag {
    uint64_t calls, startup, active, closed, active_fresh, active_missed;
    uint64_t streak, max_streak, last_us, gaps, gap_max_us, gap_gt25, gap_gt50, gap_gt100;
    uint64_t transport_max_us, batch_max_us, batch_calls, batch_absent;
    uint64_t offered, accepted, short_batches, invalid_batches, clock_errors;
    bool last_active, reported, ever_connected;
};
void pcm08_note(struct pcm08_diag *d, enum pcm08_phase phase, bool fresh,
    uint64_t start, uint64_t after_transport, uint64_t end,
    bool has_batch, size_t accepted);
void pcm08_tick(struct pcm08_diag *d, struct pcm02_session *s,
    int16_t out[PCM02_SAMPLES], retro_audio_sample_batch_t batch);
void pcm08_report(struct pcm08_diag *d, const struct pcm02_session *s);
#endif
