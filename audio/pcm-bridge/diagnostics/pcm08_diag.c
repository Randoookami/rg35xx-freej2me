/* Diagnostic-only wrapper: never alter PCM samples, credit policy or callback cadence. */
#define _POSIX_C_SOURCE 200809L
#include "pcm08_diag.h"
#include <stdio.h>
#include <time.h>

static uint64_t now_us(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t) != 0) return 0;
    return (uint64_t)t.tv_sec * 1000000u + (uint64_t)t.tv_nsec / 1000u;
}
static void maximum(uint64_t *v, uint64_t n) { if (n > *v) *v = n; }

void pcm08_note(struct pcm08_diag *d, enum pcm08_phase phase, bool fresh,
    uint64_t start, uint64_t after_transport, uint64_t end,
    bool has_batch, size_t accepted) {
    ++d->calls;
    if (phase == PCM08_ACTIVE) {
        ++d->active;
        if (fresh) { ++d->active_fresh; d->streak = 0; }
        else { ++d->active_missed; maximum(&d->max_streak, ++d->streak); }
        if (d->last_active && d->last_us && start >= d->last_us) {
            uint64_t gap = start - d->last_us;
            ++d->gaps;
            maximum(&d->gap_max_us, gap);
            if (gap > 25000) ++d->gap_gt25;
            if (gap > 50000) ++d->gap_gt50;
            if (gap > 100000) ++d->gap_gt100;
        }
    } else {
        if (phase == PCM08_STARTUP) ++d->startup;
        else ++d->closed;
        d->streak = 0;
    }
    d->last_active = phase == PCM08_ACTIVE;
    d->last_us = start;
    if (!start || !after_transport || !end || after_transport < start || end < after_transport)
        ++d->clock_errors;
    else {
        maximum(&d->transport_max_us, after_transport - start);
        if (has_batch) maximum(&d->batch_max_us, end - after_transport);
    }
    if (has_batch) {
        ++d->batch_calls;
        d->offered += PCM02_FRAMES;
        if (accepted > PCM02_FRAMES) {
            ++d->invalid_batches;
            accepted = PCM02_FRAMES; /* clamp only the diagnostic counter */
        }
        d->accepted += accepted;
        if (accepted < PCM02_FRAMES) ++d->short_batches;
    } else ++d->batch_absent;
}

void pcm08_tick(struct pcm08_diag *d, struct pcm02_session *s,
    int16_t out[PCM02_SAMPLES], retro_audio_sample_batch_t batch) {
    enum pcm08_phase phase = PCM08_STARTUP;
    if (s->connected) d->ever_connected = true;
    if (s->connected && !s->stream.closed) phase = PCM08_ACTIVE;
    else if (d->ever_connected || s->listener < 0) phase = PCM08_CLOSED;
    uint64_t before = s->stream.delivered, start = now_us();
    pcm02_session_tick(s, out);
    uint64_t after = now_us();
    size_t accepted = batch ? batch(out, PCM02_FRAMES) : 0;
    uint64_t end = now_us();
    if (s->connected) d->ever_connected = true;
    pcm08_note(d, phase, s->stream.delivered != before, start, after, end, batch != NULL, accepted);
}

void pcm08_report(struct pcm08_diag *d, const struct pcm02_session *s) {
    if (d->reported || !d->calls) return;
    d->reported = true;
#define V(x) ((unsigned long long)(x))
    fprintf(stderr, "PCM08_SUMMARY schema=1 calls=%llu startup=%llu active=%llu closed=%llu "
        "active_fresh=%llu active_missed=%llu max_miss_streak=%llu "
        "ticks=%llu requested=%llu delivered=%llu silent=%llu dropped=%llu errors=%llu "
        "gaps=%llu gap_max_us=%llu gap_gt25ms=%llu gap_gt50ms=%llu gap_gt100ms=%llu "
        "transport_max_us=%llu batch_max_us=%llu batch_calls=%llu batch_absent=%llu "
        "offered_frames=%llu accepted_frames=%llu short_batches=%llu invalid_batches=%llu clock_errors=%llu\n",
        V(d->calls), V(d->startup), V(d->active), V(d->closed),
        V(d->active_fresh), V(d->active_missed), V(d->max_streak),
        V(s->stream.ticks), V(s->stream.requested), V(s->stream.delivered),
        V(s->stream.silent), V(s->stream.dropped), V(s->stream.errors),
        V(d->gaps), V(d->gap_max_us), V(d->gap_gt25), V(d->gap_gt50), V(d->gap_gt100),
        V(d->transport_max_us), V(d->batch_max_us), V(d->batch_calls), V(d->batch_absent),
        V(d->offered), V(d->accepted), V(d->short_batches), V(d->invalid_batches), V(d->clock_errors));
#undef V
    fflush(stderr);
}
