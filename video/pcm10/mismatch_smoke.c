/* Real core/JAR mismatch test. Reuse the existing frontend callbacks. */
#define main mixed_smoke_original_main
#include "../../audio/pcm-bridge/wav-integration/mixed_smoke.c"
#undef main

int main(int argc,char **argv)
{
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
    struct retro_game_info game={0};game.path=argv[3];
    CHECK(!retro_load_game(&game));
    CHECK(video_frames==0 && audio_batches==0);
    cleanup();
    puts("PCM10_MISMATCH_GATE=PASS");
    return 0;
}
