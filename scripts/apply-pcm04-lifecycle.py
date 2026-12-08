#!/usr/bin/env python3
"""Linux-only lifecycle candidate; apply to a disposable RGB565/exit or PCM checkout."""
from pathlib import Path
import sys
import subprocess

PIN = "52b25f75824d247c23e352625be45157bfe87620"

def replace(s,a,b):
    if s.count(a)!=1: raise RuntimeError("anchor mismatch: "+repr(a[:120]))
    return s.replace(a,b)

def main(root):
    if subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()!=PIN:
        raise RuntimeError("wrong upstream revision")
    core=root/"src/libretro/freej2me_libretro.c"
    s=core.read_text()
    pcm='#include "pcm02_session.h"' in s
    close_pcm="\tpcm02_session_close(&pcm_session);\n" if pcm else ""
    s=replace(s,"int javaProcess;\nint pRead[2];\nint pWrite[2];", """int javaProcess = -1;
int pRead[2] = {-1, -1};
int pWrite[2] = {-1, -1};

static void close_owned_pipe(int *fd)
{
    if (*fd >= 0) close(*fd);
    *fd = -1;
}

static void close_java_pipes(void)
{
    close_owned_pipe(&pRead[0]); close_owned_pipe(&pRead[1]);
    close_owned_pipe(&pWrite[0]); close_owned_pipe(&pWrite[1]);
}

/* Only the PID owned by this core may be waited for or terminated. */
static void stop_java_child(void)
{
    if (javaProcess > 0)
    {
        int status;
        pid_t child = javaProcess, result;
        do { result = waitpid(child, &status, WNOHANG); } while (result < 0 && errno == EINTR);
        if (result == 0)
        {
            (void)kill(child, SIGKILL);
            do { result = waitpid(child, &status, 0); } while (result < 0 && errno == EINTR);
        }
        javaProcess = -1;
    }
    close_java_pipes();
}""")
    s=replace(s,"void retro_init(void)\n{","""void retro_init(void)
{
    /* New launch must not send configuration to stale descriptors. */
    booted = false;
    stoppedRunning = false;
    frameRequested = false;
    resetRequested = false;
    fast_forwarding = false;
    framesDropped = 0;
    memset(joypad, 0, sizeof(joypad));
    memset(joypre, 0, sizeof(joypre));""")
    s=replace(s,"\tif(isRunning())\n\t{\n#if defined(__linux__) || defined(__APPLE__)\n\t\tkill(javaProcess, SIGKILL);\n\t\twait(NULL);\n#elif _WIN32","""    booted = false;
    frameRequested = false;
#if defined(__linux__) || defined(__APPLE__)
    stop_java_child();
    stoppedRunning = true;
#elif _WIN32
    if(isRunning())
    {""")
    s=replace(s,"\t\tCloseHandle(hProcessSnap);\n#endif\n\t}\n}","\t\tCloseHandle(hProcessSnap);\n\t}\n#endif\n}")
    s=replace(s,"\tpipe(pRead); /* 0: pRead, 1: pWrite */\n\tpipe(pWrite);", """    if (pipe(pRead) != 0 || pipe(pWrite) != 0)
    {
        close_java_pipes();
"""+close_pcm+"""        return false;
    }""")
    s=replace(s,"\t\tdup2(pWrite[0], fd_stdin);  /* read from parent pWrite */\n\t\tdup2(pRead[1], fd_stdout);  /* write to parent pRead */\n\n\t\tclose(pWrite[1]);\n\t\tclose(pRead[0]);","""        if (dup2(pWrite[0], fd_stdin) < 0 || dup2(pRead[1], fd_stdout) < 0) _exit(127);
        /* Standard input/output are occupied in the frontend. Close original pipe ends. */
        close_java_pipes();""")
    s=replace(s,"\t\tchdir(systemPath);\n\n\t\texecvp(cmd, params);","\t\tif (chdir(systemPath) != 0) _exit(127);\n\n\t\texecvp(cmd, params);")
    if not pcm:
        s=replace(s,"\t\t/* execvp failure! */\n\t\tretro_deinit();","\t\t_exit(127);")
    s=replace(s,"\t\tclose(pRead[1]);\n\t\tclose(pWrite[0]);","\t\tclose_owned_pipe(&pRead[1]);\n\t\tclose_owned_pipe(&pWrite[0]);")
    if pcm:
        s=replace(s,"\t\tclose(pRead[0]); close(pRead[1]); close(pWrite[0]); close(pWrite[1]);","\t\tclose_java_pipes();")
    else:
        s=replace(s,"\tif(pid<0) /* error */\n\t{\n\t\tEnviron(RETRO_ENVIRONMENT_SET_MESSAGE_EXT, (void*)&messages[IMPROPER_CHILDPROC_MSG]);\n\t}","\tif(pid<0)\n\t{\n\t\tclose_java_pipes();\n\t\tEnviron(RETRO_ENVIRONMENT_SET_MESSAGE_EXT, (void*)&messages[IMPROPER_CHILDPROC_MSG]);\n\t\treturn false;\n\t}")
    s=replace(s,"\tint status;\n\tif(waitpid(javaProcess, &status, WNOHANG) == 0) { return true; }\n\n\tlog_fn(RETRO_LOG_INFO, \"Java app is not running! Last known PID=%d \\n\", javaProcess);","""    if (javaProcess <= 0) return false;
    int status;
    pid_t result;
    do { result = waitpid(javaProcess, &status, WNOHANG); } while (result < 0 && errno == EINTR);
    if (result == 0) return true;
    log_fn(RETRO_LOG_INFO, "Java app is not running! Last known PID=%d \\n", javaProcess);
    javaProcess = -1;
    close_java_pipes();""")
    # Guard load after unsuccessful init; do not write a dead pipe.
    s=replace(s,"bool retro_load_game(const struct retro_game_info *info)\n{\n\tint len = 0;","bool retro_load_game(const struct retro_game_info *info)\n{\n\tif (!booted || !info || !info->path || !isRunning()) return false;\n\tint len = 0;")
    # Missing runtime allocation on early return.
    s=replace(s,"\t\t\tfree(freej2mePath);\n\t\t\tEnviron(RETRO_ENVIRONMENT_SET_MESSAGE_EXT", "\t\t\tfree(freej2mePath);\n\t\t\tfree(params); params = NULL;\n\t\t\tEnviron(RETRO_ENVIRONMENT_SET_MESSAGE_EXT")
    s=replace(s,"\t\tfree(params);\n\t}", "\t\tfree(params); params = NULL;\n\t}")
    core.write_text(s)
    print("PCM04_LIFECYCLE_PATCH=PASS "+("bridge" if pcm else "baseline"))

if __name__=="__main__":
    main(Path(sys.argv[1]).resolve())
