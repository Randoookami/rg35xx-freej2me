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
static bool shutdown_seen, press, rgb565, initialized;
static unsigned last_w, last_h;
static uint16_t last_pixels[3];
static void cleanup(void) {
    if (initialized) { initialized = false; retro_unload_game(); retro_deinit(); }
}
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
        else if (!strcmp(v->key, "freej2me_logginglevel")) v->value = "2";
        else if (!strcmp(v->key, "freej2me_sound")) v->value = "on";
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
    last_w = w; last_h = h;
    if (w != 128 || h != 128) return;
    const uint16_t *row = (const uint16_t *)((const unsigned char *)data + (h/2)*pitch);
    last_pixels[0] = row[w/6]; last_pixels[1] = row[w/2]; last_pixels[2] = row[5*w/6];
    if (row[w/6] == 0xf800 && row[w/2] == 0x07e0 && row[5*w/6] == 0x001f)
        ++stripe_frames;
}
static unsigned strong,positive,negative;
static size_t audio(const int16_t *pcm, size_t n) {
    CHECK(n == 735);
    ++audio_batches;
    uint64_t energy = 0;
    bool nonzero=false;
    for(size_t i=0;i<n*2;i++){
        int32_t v=pcm[i];
        CHECK(v>=-4736 && v<=4736);
        if(i%2==0){
#ifdef PCM03_STEREO_IMA
            CHECK(v==-pcm[i+1]);
#else
            CHECK(v==pcm[i+1]);
#endif
            if(v>4000) { positive++; }
            if(v< -4000) { negative++; }
        }
        energy+=(uint64_t)(v*v);
        if(v)nonzero=true;
    }
    if(energy > (uint64_t)n*2*100*100)++strong;
    if(nonzero)++audible;else ++silent;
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
static void key(void) {
    press=true; for(int i=0;i<3&&!shutdown_seen;i++)run_one();
    press=false; for(int i=0;i<3&&!shutdown_seen;i++)run_one();
}
int main(int argc, char **argv) {
    CHECK(argc==4);
    CHECK(atexit(cleanup)==0);
    system_dir=argv[1];save_dir=argv[2];
    retro_set_environment(environment);
    retro_set_video_refresh(video);
    retro_set_audio_sample(audio_single);
    retro_set_audio_sample_batch(audio);
    retro_set_input_poll(poll_input);
    retro_set_input_state(input);
    retro_init();initialized=true;
    struct retro_system_av_info av;
    retro_get_system_av_info(&av);
    CHECK(rgb565 && av.timing.fps==60 && av.timing.sample_rate==44100);
    struct retro_game_info game={0};game.path=argv[3];
    CHECK(retro_load_game(&game));
    for(int i=0;i<360 && stripe_frames<30;i++)run_one();
    fprintf(stderr,"PCM03_IDLE video=%u stripes=%u audio=%u nonzero=%u strong=%u\n",video_frames,stripe_frames,audio_batches,audible,strong);
    CHECK(stripe_frames>=30 && audio_batches>=30 && strong==0);
    key();
    for(int i=0;i<140;i++)run_one();
    fprintf(stderr,"PCM03_ACTIVE strong=%u audio=%u stripes=%u inputs=%u\n",strong,audio_batches,stripe_frames,inputs);
    fprintf(stderr,"PCM03_IMA active=%u positive=%u negative=%u\n",strong,positive,negative);
    CHECK(strong>=50 && strong<=64 && positive>15000 && negative>15000 && !shutdown_seen);
    unsigned before=audible, batches=audio_batches, strong_before=strong;
    for(int i=0;i<30;i++)run_one();
    fprintf(stderr,"PCM03_STOPPED nonzero=%u strong=%u batches=%u\n",audible-before,strong-strong_before,audio_batches-batches);
    CHECK(audible==before && audio_batches==batches+30 && !shutdown_seen);
    key();
    for(int i=0;i<90&&!shutdown_seen;i++)run_one();
    CHECK(shutdown_seen);
    cleanup();
    puts("PCM03_MMAPI_IMA_GATE=PASS");
    return 0;
}
