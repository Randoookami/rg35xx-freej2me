/* Linux qualification: observe baseline vs bridge without modifying core lifecycle. */
#define main smoke_main
#include "../integration/core_smoke.c"
#undef main
#include <dirent.h>
#include <sys/resource.h>
#include <unistd.h>

static unsigned fd_count(void) {
    DIR *d=opendir("/proc/self/fd");
    CHECK(d!=NULL);
    unsigned n=0;
    struct dirent *e;
    while((e=readdir(d))) if(e->d_name[0]!='.')n++;
    closedir(d);
    return n-1; /* exclude directory descriptor */
}
static long rss(pid_t pid) {
    char path[128], line[256];
    snprintf(path,sizeof(path),"/proc/%ld/status",(long)pid);
    FILE *f=fopen(path,"r");
    if(!f)return -1;
    long kb=-1;
    while(fgets(line,sizeof(line),f))if(sscanf(line,"VmRSS: %ld kB",&kb)==1)break;
    fclose(f);return kb;
}
static unsigned children(pid_t *only) {
    char path[128];
    snprintf(path,sizeof(path),"/proc/self/task/%ld/children",(long)getpid());
    FILE *f=fopen(path,"r");CHECK(f!=NULL);
    unsigned count=0;long p;
    while(fscanf(f,"%ld",&p)==1){*only=(pid_t)p;count++;}
    fclose(f);return count;
}
static void wait_for_video(void){
    unsigned start=stripe_frames, a=audible;
    for(int i=0;i<240&&(stripe_frames-start<30||(!baseline&&audible-a<30));i++){
        CHECK(!shutdown_seen);run_one();
    }
    fprintf(stderr,"PCM04_READY stripes=%u audio=%u\n",stripe_frames-start,audible-a);
    CHECK(stripe_frames-start>=30);
    CHECK(baseline?audible==a:audible-a>=30);
}
static void measure(const char *phase,unsigned index){
    pid_t child=0;unsigned count=children(&child);
    fprintf(stderr,"PCM04_METRIC mode=%s phase=%s cycle=%u fd=%u children=%u host_rss_kib=%ld java_rss_kib=%ld\n",
        baseline?"baseline":"bridge",phase,index,fd_count(),count,rss(getpid()),count==1?rss(child):-1L);
    fflush(stderr);
}
int main(int argc,char **argv){
    CHECK(argc==5||argc==6);
    baseline=argc==6&&strcmp(argv[5],"baseline")==0;
    CHECK(argc==5||baseline);
    CHECK(atexit(cleanup)==0);
    system_dir=argv[1];save_dir=argv[2];
    bool reset_mode=!strcmp(argv[4],"reset");
    CHECK(reset_mode||!strcmp(argv[4],"repeat"));
    retro_set_environment(environment);retro_set_video_refresh(video);
    retro_set_audio_sample(audio_single);retro_set_audio_sample_batch(audio);
    retro_set_input_poll(poll_input);retro_set_input_state(input);
    struct retro_game_info game={0};game.path=argv[3];
    unsigned initial=fd_count();measure("initial",0);
    unsigned leaks=0;
    for(unsigned i=0;i<(reset_mode?3u:10u);i++){
        shutdown_seen=false;press=false;
        if(!initialized){
            retro_init();initialized=true;CHECK(retro_load_game(&game));
        }else retro_reset();
        wait_for_video();measure("active",i);
        pid_t child=0;CHECK(children(&child)==1);
        if(!reset_mode){
            cleanup();measure("closed",i);
            CHECK(children(&child)==0);
            if(fd_count()!=initial)leaks++;
        }
    }
    if(initialized){cleanup();measure("closed",0);}
    pid_t child=0;CHECK(children(&child)==0);
    fprintf(stderr,"PCM04_LIFECYCLE mode=%s scenario=%s initial_fd=%u final_fd=%u leak_cycles=%u\n",
        baseline?"baseline":"bridge",argv[4],initial,fd_count(),leaks);
    CHECK(fd_count()==initial&&leaks==0);
    puts("PCM04_LIFECYCLE_GATE=PASS");return 0;
}
