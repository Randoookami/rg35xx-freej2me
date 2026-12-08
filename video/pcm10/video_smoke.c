/* Real emulator geometry/pointer/reset qualification and paced timing. */
#define main mixed_smoke_original_main
#include "../../audio/pcm-bridge/wav-integration/mixed_smoke.c"
#undef main
static const char *resolution="128x128",*rotation="0";
static bool update;
static unsigned geom_w,geom_h, white_pixels;
static int mouse_dx,mouse_dy;
static uint16_t quadrants[4];
static unsigned long unexpected_pixels;
static unsigned expected_w,expected_h,expected_r;
static bool check_pointer;

static bool video_env(unsigned cmd,void *data) {
    if(cmd==RETRO_ENVIRONMENT_GET_VARIABLE) {
        struct retro_variable *v=data;
        if(!strcmp(v->key,"freej2me_resolution")) {v->value=resolution;return true;}
        if(!strcmp(v->key,"freej2me_rotate")) {v->value=rotation;return true;}
        if(!strcmp(v->key,"freej2me_pointertype")) {v->value="Mouse";return true;}
        if(!strcmp(v->key,"freej2me_pointeroutercolor")||!strcmp(v->key,"freej2me_pointerinnercolor")) {v->value="White";return true;}
    }
    if(cmd==RETRO_ENVIRONMENT_GET_VARIABLE_UPDATE) {*(bool*)data=update;update=false;return true;}
    if(cmd==RETRO_ENVIRONMENT_SET_GEOMETRY) {
        struct retro_game_geometry *g=data;geom_w=g->base_width;geom_h=g->base_height;
        CHECK(g->base_width<=g->max_width && g->base_height<=g->max_height);
    }
    return environment(cmd,data);
}
static const uint16_t colors[4][4]={
    {0xf800,0x07e0,0x001f,0xffe0},
    {0x001f,0xf800,0xffe0,0x07e0},
    {0xffe0,0x001f,0x07e0,0xf800},
    {0x07e0,0xffe0,0xf800,0x001f}
};
static void video_test(const void *data,unsigned w,unsigned h,size_t pitch) {
    CHECK(data && w && h && pitch==w*2 && w<=854 && h<=854 && (size_t)w*h<=480u*854u);
    last_w=w;last_h=h;video_frames++;
    const uint16_t *p=data;
    for(unsigned i=0;i<4;i++) quadrants[i]=p[(size_t)(i/2?h*3/4:h/4)*w+(i%2?w*3/4:w/4)];
    if(check_pointer && w==expected_w && h==expected_h) {
        white_pixels=0;unexpected_pixels=0;
        for(unsigned y=0;y<h;y++)for(unsigned x=0;x<w;x++){
            uint16_t c=p[(size_t)y*w+x],want=colors[expected_r][(y>=h/2)*2+(x>=w/2)];
            if(c==0xffff) {
                white_pixels++;
                if(!((x<24 && y<28)||(x+24>=w && y+28>=h)))unexpected_pixels++;
            } else if(c!=want)unexpected_pixels++;
        }
    }
}
static int16_t video_input(unsigned port,unsigned dev,unsigned index,unsigned id) {
    if(port==0 && dev==RETRO_DEVICE_MOUSE) {
        if(id==RETRO_DEVICE_ID_MOUSE_X)return (int16_t)mouse_dx;
        if(id==RETRO_DEVICE_ID_MOUSE_Y)return (int16_t)mouse_dy;
    }
    return input(port,dev,index,id);
}
static size_t silent_audio(const int16_t *pcm,size_t n) {
    CHECK(n==735 && pcm);audio_batches++;return n;
}
static int matches(unsigned w,unsigned h,unsigned r) {
    return last_w==w && last_h==h && !memcmp(quadrants,colors[r],sizeof(quadrants));
}
static void settle(unsigned w,unsigned h,unsigned r) {
    unsigned good=0;
    for(unsigned i=0;i<360 && good<8;i++) {
        run_one();CHECK(!shutdown_seen);
        if(matches(w,h,r))good++;else good=0;
    }
    CHECK(good==8 && geom_w==w && geom_h==h);
    fprintf(stderr,"PCM10_GEOMETRY_PASS %ux%u rotation=%u\n",w,h,r*90);
}
static void change(const char *res,const char *rot,unsigned w,unsigned h,unsigned r) {
    resolution=res;rotation=rot;update=true;settle(w,h,r);
}
static int64_t ns(void) {
    struct timespec t;CHECK(clock_gettime(CLOCK_MONOTONIC,&t)==0);
    return (int64_t)t.tv_sec*1000000000+t.tv_nsec;
}
static void until(int64_t target) {
    struct timespec t={target/1000000000,target%1000000000};
    int rc;
    do {rc=clock_nanosleep(CLOCK_MONOTONIC,TIMER_ABSTIME,&t,NULL);}while(rc==EINTR);
    CHECK(rc==0);
}
static int cmp(const void *a,const void *b) {
    int64_t x=*(const int64_t*)a,y=*(const int64_t*)b;
    return (x>y)-(x<y);
}
static void benchmark(void) {
    enum {N=300,WARM=90};
    int64_t samples[N],start=ns(),wall,over=0;
    unsigned frames=video_frames,batches=audio_batches;
    for(int i=0;i<N+WARM;i++) {
        until(start+(int64_t)i*1000000000/60);
        int64_t a=ns();retro_run();int64_t b=ns();
        CHECK(!shutdown_seen && matches(expected_w,expected_h,0));
        if(i==WARM-1){frames=video_frames;batches=audio_batches;}
        if(i>=WARM){samples[i-WARM]=b-a;if(b-a>16666667)over++;}
    }
    wall=ns()-(start+(int64_t)WARM*1000000000/60);
    CHECK(video_frames-frames==N && audio_batches-batches==N);
    qsort(samples,N,sizeof(samples[0]),cmp);
    printf("PCM10_TIMING size=%s frames=%d p50_us=%lld p95_us=%lld p99_us=%lld max_us=%lld over_budget=%lld wall_ms=%lld\n",
      resolution,N,(long long)(samples[N/2]/1000),(long long)(samples[N*95/100-1]/1000),
      (long long)(samples[N*99/100-1]/1000),(long long)(samples[N-1]/1000),
      (long long)over,(long long)(wall/1000000));
}
int main(int argc,char **argv) {
    CHECK(argc==5 || argc==6);
    CHECK(atexit(cleanup)==0);
    system_dir=argv[1];save_dir=argv[2];
    bool timing=!strcmp(argv[4],"timing");
    if(timing) {
        CHECK(argc==6);
        resolution=argv[5];CHECK(sscanf(resolution,"%ux%u",&expected_w,&expected_h)==2);
    }
    retro_set_environment(video_env);retro_set_video_refresh(video_test);
    retro_set_audio_sample(audio_single);retro_set_audio_sample_batch(silent_audio);
    retro_set_input_poll(poll_input);retro_set_input_state(video_input);
    retro_init();initialized=true;
    struct retro_system_av_info av;retro_get_system_av_info(&av);
    CHECK(rgb565 && av.timing.fps==60 && av.timing.sample_rate==44100);
    struct retro_game_info game={0};game.path=argv[3];CHECK(retro_load_game(&game));
    if(timing) {settle(expected_w,expected_h,0);benchmark();}
    else {
        settle(128,128,0);
        change("240x320","0",240,320,0);
        change("240x320","90",320,240,1);
        change("240x320","180",240,320,2);
        change("240x320","270",320,240,3);
        change("360x360","0",360,360,0);
        expected_w=360;expected_h=360;expected_r=0;check_pointer=true;
        mouse_dx=1;mouse_dy=1;run_one();mouse_dx=mouse_dy=0;
        CHECK(white_pixels>0 && unexpected_pixels==0);
        mouse_dx=358;mouse_dy=358;run_one();mouse_dx=mouse_dy=0;
        CHECK(white_pixels>0 && unexpected_pixels==0);
        check_pointer=false;
        for(int i=0;i<40;i++)run_one();
        settle(360,360,0);
        retro_reset();CHECK(!shutdown_seen);settle(360,360,0);
        puts("PCM10_RUNTIME_GEOMETRY_POINTER_RESET_GATE=PASS");
    }
    key();
    for(int i=0;i<90&&!shutdown_seen;i++)run_one();
    CHECK(shutdown_seen);cleanup();
    puts("PCM10_VIDEO_SMOKE_EXIT=PASS");return 0;
}
