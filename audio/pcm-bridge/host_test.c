/* Host frontend harness using the same pinned public libretro ABI. */
#include "libretro.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #x); exit(1); } } while (0)
static unsigned video_count, batch_count, input_count, phase;
static size_t frames, accepted;
static bool short_batch, no_game, pixel_ok = true;
static bool environment(unsigned cmd, void *data) {
    if (cmd == RETRO_ENVIRONMENT_SET_SUPPORT_NO_GAME) {
        no_game = *(bool *)data;
        return true;
    }
    if (cmd == RETRO_ENVIRONMENT_SET_PIXEL_FORMAT)
        return pixel_ok && *(enum retro_pixel_format *)data == RETRO_PIXEL_FORMAT_RGB565;
    return false;
}
static void video(const void *data, unsigned w, unsigned h, size_t pitch) {
    CHECK(data && w == 64 && h == 64 && pitch == 128);
    ++video_count;
}
static void input(void) { ++input_count; }
static size_t audio(const int16_t *data, size_t n) {
    size_t i;
    CHECK(n == 735);
    for (i = 0; i < n; ++i) {
        int expected = phase < 50 ? -6000 + (int)phase * 240
                                  : 18000 - (int)phase * 240;
        CHECK(data[2*i] == expected && data[2*i+1] == expected / 2);
        phase = (phase + 1) % 100;
    }
    ++batch_count;
    frames += n;
    accepted += short_batch ? n / 2 : n;
    return short_batch ? n / 2 : n;
}
int main(void) {
    struct retro_system_av_info av;
    unsigned i;
    retro_set_environment(environment);
    retro_set_video_refresh(video);
    retro_set_input_poll(input);
    retro_set_audio_sample_batch(audio);
    retro_init();
    CHECK(retro_api_version() == RETRO_API_VERSION && no_game);
    retro_get_system_av_info(&av);
    CHECK(av.timing.sample_rate == 44100 && av.timing.fps == 60);
    CHECK(retro_load_game(NULL));
    for (i = 0; i < 600; ++i) retro_run();
    CHECK(batch_count == 600 && frames == 441000 && accepted == frames);
    CHECK(video_count == 600 && input_count == 600);
    puts("PASS 10 seconds of exact stereo sample sequence and video cadence");
    short_batch = true;
    retro_run();
    CHECK(batch_count == 601 && video_count == 601 && accepted == 441367);
    short_batch = false;
    retro_run();
    CHECK(batch_count == 602 && video_count == 602);
    puts("PASS short batch without retry or stalled video");
    retro_set_audio_sample_batch(NULL);
    retro_run();
    CHECK(batch_count == 602 && video_count == 603);
    phase = (phase + 735) % 100;
    retro_set_audio_sample_batch(audio);
    retro_run();
    CHECK(batch_count == 603 && video_count == 604);
    puts("PASS missing callback and continuous phase");
    retro_reset(); phase = 0;
    retro_run();
    CHECK(batch_count == 604);
    retro_unload_game();
    retro_run();
    CHECK(batch_count == 604 && video_count == 605);
    pixel_ok = false;
    CHECK(!retro_load_game(NULL));
    retro_run();
    CHECK(batch_count == 604);
    pixel_ok = true;
    CHECK(retro_load_game(NULL)); phase = 0;
    retro_run();
    CHECK(batch_count == 605);
    retro_deinit();
    retro_run();
    CHECK(batch_count == 605 && video_count == 606);
    puts("PASS reset, load rejection, unload, reload, deinit");
    puts("PCM01_ABI_GATE=PASS");
    return 0;
}
