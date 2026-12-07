/* Host frontend smoke test of actual patched FreeJ2ME core and JAR. */
#define _POSIX_C_SOURCE 200809L
#include "libretro.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <errno.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #x); exit(1); } } while (0)
static const char *system_dir, *save_dir;
static bool shutdown_seen, press, rgb565;
static unsigned video_frames, stripe_frames, audio_batches, audible, silent, inputs;
static bool rumble_stub(unsigned port, enum retro_rumble_effect effect, uint16_t strength) {
    (void)port; (void)effect; (void)strength; return true;
}
static bool environment(unsigned cmd, void *data) {
    switch (cmd) {
    case RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY:
        *(const char **)data = system_dir; return true;
    case RETRO_ENVIRONMENT_GET_SAVE_DIRECTORY:
        *(const char **)data = save_dir; return true;
    case RETRO_ENVIRONMENT_GET_CORE_OPTIONS_VERSION:
        *(unsigned *)data = 0; return true;
    case RETRO_ENVIRONMENT_GET_VARIABLE: {
        struct retro_variable *v = data;
        if (!strcmp(v->key, "freej2me_resolution")) v->value = "128x128";
        else if (!strcmp(v->key, "freej2me_sound")) v->value = "off";
        else if (!strcmp(v->key, "freej2me_numsynths")) v->value = "1";
        else if (!strcmp(v->key, "freej2me_backlightcolor")) v->value = "Disabled";
        else if (!strcmp(v->key, "freej2me_fps")) v->value = "60";
        else v->value = NULL;
        return v->value != NULL;
    }
    case RETRO_ENVIRONMENT_GET_RUMBLE_INTERFACE:
        ((struct retro_rumble_interface *)data)->set_rumble_state = rumble_stub;
        return true;
    case RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE:
    case RETRO_ENVIRONMENT_GET_FASTFORWARDING:
        *(bool *)data = false; return true;
    case RETRO_ENVIRONMENT_GET_THROTTLE_STATE: {
        struct retro_throttle_state *s = data;
        s->mode = RETRO_THROTTLE_NONE; s->rate = 60.0f; return true;
    }
    case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT:
        rgb565 = *(enum retro_pixel_format *)data == RETRO_PIXEL_FORMAT_RGB565;
        return rgb565;
    case RETRO_ENVIRONMENT_SHUTDOWN:
        shutdown_seen = true; return true;
    case RETRO_ENVIRONMENT_SET_VARIABLES:
    case RETRO_ENVIRONMENT_SET_CONTROLLER_INFO:
    case RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS:
    case RETRO_ENVIRONMENT_SET_KEYBOARD_CALLBACK:
    case RETRO_ENVIRONMENT_SET_GEOMETRY:
        return true;
    default: return false;
    }
}
static void video(const void *data, unsigned w, unsigned h, size_t pitch) {
    CHECK(data && w && h && pitch == w * 2);
    ++video_frames;
    if (w != 128 || h != 128) return;
    const uint16_t *row = (const uint16_t *)((const unsigned char *)data + (h/2)*pitch);
    if (row[w/6] == 0xf800 && row[w/2] == 0x07e0 && row[5*w/6] == 0x001f)
        ++stripe_frames;
}
static size_t audio(const int16_t *pcm, size_t n) {
    CHECK(n == 735);
    ++audio_batches;
    bool nonzero = false;
    for (size_t i=0; i<n; ++i) {
        CHECK(pcm[2*i] >= -6000 && pcm[2*i] <= 6000);
        CHECK(pcm[2*i+1] == pcm[2*i]/2);
        if (pcm[2*i]) nonzero = true;
    }
    if (nonzero) ++audible; else ++silent;
    return n;
}
static void audio_single(int16_t l, int16_t r) { (void)l; (void)r; CHECK(0); }
static void poll_input(void) { ++inputs; }
static int16_t input(unsigned port, unsigned device, unsigned index, unsigned id) {
    (void)index;
    return press && port == 0 && device == RETRO_DEVICE_JOYPAD && id == RETRO_DEVICE_ID_JOYPAD_Y;
}
static void sleep_ms(long ms) {
    struct timespec t = {ms / 1000, (ms % 1000) * 1000000};
    while (nanosleep(&t, &t) && errno == EINTR) {}
}
static void run_one(void) { retro_run(); sleep_ms(17); }
int main(int argc, char **argv) {
    CHECK(argc == 4);
    system_dir = argv[1]; save_dir = argv[2];
    retro_set_environment(environment);
    retro_set_video_refresh(video);
    retro_set_audio_sample(audio_single);
    retro_set_audio_sample_batch(audio);
    retro_set_input_poll(poll_input);
    retro_set_input_state(input);
    retro_init();
    struct retro_system_av_info av;
    retro_get_system_av_info(&av);
    CHECK(rgb565 && av.timing.sample_rate == 44100 && av.timing.fps == 60);
    struct retro_game_info game = {0};
    game.path = argv[3];
    CHECK(retro_load_game(&game));
    for (int i=0; i<240 && (stripe_frames < 30 || audible < 30); ++i) {
        CHECK(!shutdown_seen);
        run_one();
    }
    CHECK(stripe_frames >= 30 && audible >= 30 && inputs > 0);
    printf("PCM02_CORE_VIDEO=%u PCM02_CORE_RGB_STRIPES=%u PCM02_CORE_AUDIO=%u/%u\n",
           video_frames, stripe_frames, audible, audio_batches);
    unsigned previous_silent = silent, previous_audible = audible;
    sleep_ms(200);
    retro_run();
    CHECK(silent == previous_silent + 1);
    sleep_ms(17);
    for (int i=0; i<60 && audible == previous_audible; ++i) run_one();
    CHECK(audible > previous_audible);
    puts("PCM02_CORE_PAUSE_GAP=PASS");
    press = true;
    for (int i=0; i<90 && !shutdown_seen; ++i) {
        run_one();
        if (i == 2) press = false;
    }
    CHECK(shutdown_seen);
    retro_unload_game();
    retro_deinit();
    puts("PCM02_CORE_EXIT_0xFD=PASS");
    puts("PCM02_ACTUAL_CORE_GATE=PASS");
    return 0;
}
