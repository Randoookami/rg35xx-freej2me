/* Diagnostic only: one actual mixed MMAPI session, absolute 60 Hz pacing. */
#define main mixed_smoke_main
#include "../wav-integration/mixed_smoke.c"
#undef main
#include <unistd.h>
#include <sys/types.h>

extern void pcm04_metrics(uint64_t out[6]);
enum { TICKS=3600 };
static uint64_t durations[TICKS];
static uint64_t ns(void){
    struct timespec t;CHECK(clock_gettime(CLOCK_MONOTONIC,&t)==0);
    return (uint64_t)t.tv_sec*1000000000ull+t.tv_nsec;
}
static void until(uint64_t deadline){
    struct timespec t={(time_t)(deadline/1000000000ull),(long)(deadline%1000000000ull)};
    int rc;do{rc=clock_nanosleep(CLOCK_MONOTONIC,TIMER_ABSTIME,&t,NULL);}while(rc==EINTR);
    CHECK(rc==0);
}
static long rss(pid_t pid){
    char path[128],line[256];snprintf(path,sizeof(path),"/proc/%ld/status",(long)pid);
    FILE *f=fopen(path,"r");CHECK(f);long kb=-1;
    while(fgets(line,sizeof(line),f))if(sscanf(line,"VmRSS: %ld kB",&kb)==1)break;
    fclose(f);CHECK(kb>=0);return kb;
}
static pid_t child(void){
    char path[128];snprintf(path,sizeof(path),"/proc/self/task/%ld/children",(long)getpid());
    FILE *f=fopen(path,"r");CHECK(f);long p=0,extra=0;
    CHECK(fscanf(f,"%ld",&p)==1&&p>0);CHECK(fscanf(f,"%ld",&extra)==EOF);
    fclose(f);return (pid_t)p;
}
static unsigned long long cpu(pid_t pid){
    char path[128],line[4096];snprintf(path,sizeof(path),"/proc/%ld/stat",(long)pid);
    FILE *f=fopen(path,"r");CHECK(f);CHECK(fgets(line,sizeof(line),f));fclose(f);
    char *end=strrchr(line,')');CHECK(end);
    char *save=NULL,*tok=strtok_r(end+2," ",&save);
    unsigned long long total=0;
    for(int field=3;field<=15;field++){
        CHECK(tok);if(field==14||field==15)total+=strtoull(tok,NULL,10);
        tok=strtok_r(NULL," ",&save);
    }
    return total;
}
static int cmp(const void *a,const void *b){
    uint64_t x=*(const uint64_t*)a,y=*(const uint64_t*)b;return (x>y)-(x<y);
}
int main(int argc,char **argv){
    CHECK(argc==4);CHECK(atexit(cleanup)==0);
    system_dir=argv[1];save_dir=argv[2];
    retro_set_environment(environment);retro_set_video_refresh(video);
    retro_set_audio_sample(audio_single);retro_set_audio_sample_batch(audio);
    retro_set_input_poll(poll_input);retro_set_input_state(input);
    retro_init();initialized=true;
    struct retro_system_av_info av;retro_get_system_av_info(&av);
    CHECK(rgb565&&av.timing.fps==60&&av.timing.sample_rate==44100);
    struct retro_game_info game={0};game.path=argv[3];CHECK(retro_load_game(&game));
    for(int i=0;i<360&&stripe_frames<30;i++)run_one();
    CHECK(stripe_frames>=30&&strong==0);
    pid_t java=child();long idle_host=rss(getpid()),idle_java=rss(java);
    key();
    for(int i=0;i<180&&mixed<30;i++)run_one();
    CHECK(mixed>=30&&!shutdown_seen);
    unsigned ab=audio_batches,si=silent,wa=wav_only,mi=mixed,vi=stripe_frames;
    unsigned late=0,over=0;
    uint64_t before[6],after[6];pcm04_metrics(before);
    unsigned long long c0=cpu(getpid()),j0=cpu(java);
    long maxhost=rss(getpid()),maxjava=rss(java),startjava=maxjava,at10=-1;
    uint64_t start=ns();
    for(unsigned i=0;i<TICKS;i++){
        uint64_t target=start+(uint64_t)i*1000000000ull/60;
        until(target);uint64_t a=ns();
        if(a>target+16666667ull)late++;
        CHECK(!shutdown_seen);retro_run();
        uint64_t elapsed=ns()-a;durations[i]=elapsed;if(elapsed>16666667ull)over++;
        if((i+1)%60==0){
            long h=rss(getpid()),j=rss(java);
            if(h>maxhost)maxhost=h;
            if(j>maxjava)maxjava=j;
            if(i+1==600)at10=j;
            if((i+1)%600==0)fprintf(stderr,"PCM04_STRESS_SAMPLE seconds=%u host_rss_kib=%ld java_rss_kib=%ld mixed=%u silent=%u\n",(i+1)/60,h,j,mixed-mi,silent-si);
        }
    }
    until(start+60000000000ull);
    uint64_t elapsed=ns()-start;pcm04_metrics(after);
    unsigned long long hc=cpu(getpid())-c0,jc=cpu(java)-j0;
    long hz=sysconf(_SC_CLK_TCK);CHECK(hz>0);
    qsort(durations,TICKS,sizeof(*durations),cmp);
    double seconds=elapsed/1e9;
    fprintf(stderr,"PCM04_STRESS_TIME seconds=%.3f fps=%.2f run_p95_ms=%.3f run_max_ms=%.3f late=%u over_budget=%u\n",seconds,(stripe_frames-vi)/seconds,durations[TICKS*95/100]/1e6,durations[TICKS-1]/1e6,late,over);
    fprintf(stderr,"PCM04_STRESS_CPU host_pct=%.2f java_pct=%.2f\n",100.0*hc/hz/seconds,100.0*jc/hz/seconds);
    fprintf(stderr,"PCM04_STRESS_RSS idle_host=%ld idle_java=%ld start_java=%ld at10_java=%ld max_host=%ld max_java=%ld final_java=%ld\n",idle_host,idle_java,startjava,at10,maxhost,maxjava,rss(java));
    for(int i=0;i<6;i++)CHECK(after[i]>=before[i]);
    fprintf(stderr,"PCM04_STRESS_TRANSPORT ticks=%llu requested=%llu delivered=%llu silent=%llu dropped=%llu errors=%llu\n",
        (unsigned long long)(after[0]-before[0]),(unsigned long long)(after[1]-before[1]),(unsigned long long)(after[2]-before[2]),
        (unsigned long long)(after[3]-before[3]),(unsigned long long)(after[4]-before[4]),(unsigned long long)(after[5]-before[5]));
    fprintf(stderr,"PCM04_STRESS_SIGNAL batches=%u wav=%u mixed=%u silence=%u video=%u\n",audio_batches-ab,wav_only-wa,mixed-mi,silent-si,stripe_frames-vi);
    CHECK(seconds>=60&&seconds<65);
    CHECK(audio_batches-ab==TICKS&&after[0]-before[0]==TICKS);
    CHECK(after[2]-before[2]>=TICKS*98/100&&after[5]==before[5]);
    CHECK(wav_only-wa>=TICKS*95/100&&mixed-mi>=TICKS*80/100);
    CHECK(stripe_frames-vi>=TICKS*95/100);
    key();for(int i=0;i<120;i++)run_one();
    unsigned old=audible;for(int i=0;i<30;i++)run_one();CHECK(audible==old);
    key();for(int i=0;i<90&&!shutdown_seen;i++)run_one();CHECK(shutdown_seen);
    cleanup();puts("PCM04_STRESS_GATE=PASS");return 0;
}
