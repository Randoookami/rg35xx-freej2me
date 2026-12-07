/* Standalone PCM-01 libretro ABI probe. Not the FreeJ2ME core. */
#include "libretro.h"
#include <stdint.h>
#include <string.h>
#include <stdio.h>

enum { RATE = 44100, FPS = 60, FRAMES = RATE / FPS, SIDE = 64 };
static retro_environment_t env;
static retro_video_refresh_t video;
static retro_audio_sample_batch_t batch;
static retro_input_poll_t poll_input;
static unsigned phase, run_count;
static bool loaded;
static uint16_t pixels[SIDE * SIDE];

void retro_set_environment(retro_environment_t fn) {
    bool yes = true;
    env = fn;
    if (env) env(RETRO_ENVIRONMENT_SET_SUPPORT_NO_GAME, &yes);
}
void retro_set_video_refresh(retro_video_refresh_t fn) { video = fn; }
void retro_set_audio_sample(retro_audio_sample_t fn) { (void)fn; }
void retro_set_audio_sample_batch(retro_audio_sample_batch_t fn) { batch = fn; }
void retro_set_input_poll(retro_input_poll_t fn) { poll_input = fn; }
void retro_set_input_state(retro_input_state_t fn) { (void)fn; }
unsigned retro_api_version(void) { return RETRO_API_VERSION; }
void retro_init(void) { phase = 0; loaded = false; }
void retro_deinit(void) { loaded = false; phase = 0; }
void retro_get_system_info(struct retro_system_info *info) {
    memset(info, 0, sizeof(*info));
    info->library_name = "RG35XX PCM-01 host probe";
    info->library_version = "0.1";
    info->valid_extensions = "";
}
void retro_get_system_av_info(struct retro_system_av_info *info) {
    memset(info, 0, sizeof(*info));
    info->geometry.base_width = info->geometry.max_width = SIDE;
    info->geometry.base_height = info->geometry.max_height = SIDE;
    info->geometry.aspect_ratio = 1.0f;
    info->timing.fps = FPS;
    info->timing.sample_rate = RATE;
}
bool retro_load_game(const struct retro_game_info *info) {
    enum retro_pixel_format format = RETRO_PIXEL_FORMAT_RGB565;
    (void)info;
    loaded = env && env(RETRO_ENVIRONMENT_SET_PIXEL_FORMAT, &format);
    phase = 0;
    run_count = 0;
    return loaded;
}
void retro_unload_game(void) {
    if (loaded) fprintf(stderr, "PCM01_RUN_COUNT=%u\n", run_count);
    loaded = false;
}
void retro_reset(void) { phase = 0; }
void retro_run(void) {
    int16_t pcm[FRAMES * 2];
    unsigned i;
    if (!loaded) return;
    ++run_count;
    if (poll_input) poll_input();
    /* Exact 441 Hz integer triangle; -6000..6000, distinct L/R. */
    for (i = 0; i < FRAMES; ++i) {
        int v = phase < 50 ? -6000 + (int)phase * 240
                           : 18000 - (int)phase * 240;
        pcm[2*i] = (int16_t)v;
        pcm[2*i+1] = (int16_t)(v / 2);
        phase = (phase + 1) % 100;
    }
    /* A short batch is dropped, never retried or queued on the video thread. */
    if (batch) (void)batch(pcm, FRAMES);
    if (video) video(pixels, SIDE, SIDE, SIDE * sizeof(pixels[0]));
}
unsigned retro_get_region(void) { return RETRO_REGION_NTSC; }
void retro_set_controller_port_device(unsigned port, unsigned device) { (void)port; (void)device; }
size_t retro_serialize_size(void) { return 0; }
bool retro_serialize(void *data, size_t size) { (void)data; (void)size; return false; }
bool retro_unserialize(const void *data, size_t size) { (void)data; (void)size; return false; }
void retro_cheat_reset(void) {}
void retro_cheat_set(unsigned index, bool enabled, const char *code) { (void)index; (void)enabled; (void)code; }
bool retro_load_game_special(unsigned type, const struct retro_game_info *info, size_t n) {
    (void)type; (void)info; (void)n; return false;
}
void *retro_get_memory_data(unsigned id) { (void)id; return NULL; }
size_t retro_get_memory_size(unsigned id) { (void)id; return 0; }
