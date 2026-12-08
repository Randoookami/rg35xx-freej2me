#!/usr/bin/env python3
"""Capture actual repaired FreeJ2ME MMAPI audio via real RetroArch and isolated PulseAudio."""
import array
import math
import os
from pathlib import Path
import re
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def stop(proc):
    if proc is not None and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def measure(path):
    samples = array.array("h")
    raw = path.read_bytes()
    samples.frombytes(raw[:len(raw)//4*4])
    if sys.byteorder != "little":
        samples.byteswap()
    require(len(samples) >= 44100*2*2, "capture shorter than two seconds")
    # Anti-phase 1 kHz WAV is the side channel; MIDI has mid-channel energy.
    n=4410
    cos=[math.cos(2*math.pi*1000*i/44100) for i in range(n)]
    sin=[math.sin(2*math.pi*1000*i/44100) for i in range(n)]
    windows=[]
    peak=0
    for start in range(0,len(samples)-2*n+1,2*n):
        left=samples[start:start+2*n:2]
        right=samples[start+1:start+2*n:2]
        side=[(l-r)/2 for l,r in zip(left,right)]
        mid=[(l+r)/2 for l,r in zip(left,right)]
        rms=math.sqrt(sum(x*x for x in side)/n)
        midi=math.sqrt(sum(x*x for x in mid)/n)
        tone=math.hypot(sum(x*c for x,c in zip(side,cos)),sum(x*s for x,s in zip(side,sin)))*math.sqrt(2)/n
        peak=max(peak,max(abs(x) for x in left),max(abs(x) for x in right))
        windows.append((tone,rms,midi))
    best=sorted(windows,reverse=True)[:10]
    require(len(best)==10,"not enough windows")
    return tuple(statistics.median(x[i] for x in best) for i in range(3))+(peak,)


def live_capture(args, env, log, raw, out):
    # Local stdin command interface only; no network listener, no external input tools.
    proc = subprocess.Popen(args, env=env, stdin=subprocess.PIPE, stdout=log,
                            stderr=subprocess.STDOUT, start_new_session=True)
    results = {}
    def check_running():
        require(proc.poll() is None, "live RetroArch exited before command sequence completed")
    def command(cmd):
        check_running()
        proc.stdin.write((cmd+"\n").encode("ascii"))
        proc.stdin.flush()
    def phase(name):
        check_running()
        time.sleep(1.0)  # discard transition and sink buffering
        start=raw.stat().st_size//4*4
        time.sleep(2.5)
        end=raw.stat().st_size//4*4
        check_running()
        with raw.open("rb") as f:
            f.seek(start)
            data=f.read(end-start)
        segment=out/("live-"+name+".raw")
        segment.write_bytes(data)
        results[name]=measure(segment)
        print("PCM04_LIVE_PHASE %s tone1000=%.2f side=%.2f mid=%.2f peak=%d" %
              (name,*results[name]),flush=True)
    try:
        deadline=time.monotonic()+12
        while time.monotonic()<deadline:
            check_running()
            contents=Path(log.name).read_text(errors="replace")
            require("PCM04_FRONTEND_ERROR" not in contents,"MMAPI fixture failed")
            if "PCM04_FRONTEND_STARTED" in contents:
                break
            time.sleep(.1)
        else:
            raise RuntimeError("live fixture startup timed out")
        phase("normal")
        for _ in range(20):
            command("VOLUME_DOWN")
            time.sleep(.15)
        phase("gain")
        command("MUTE")
        phase("mute")
        command("MUTE")
        phase("unmute")
        for _ in range(20):
            command("VOLUME_UP")
            time.sleep(.15)
        phase("restore")
        command("QUIT")
        require(proc.wait(timeout=10)==0,"live RetroArch exit failed")
        normal,side,mid,peak=results["normal"]
        gain,gside,gmid,gpeak=results["gain"]
        _,_,_,mpeak=results["mute"]
        unmute,uside,umid,upeak=results["unmute"]
        restore,rside,rmid,rpeak=results["restore"]
        require(1000<normal<10000 and mid>50,"live normal mixed signal missing")
        require(.24<=gain/normal<=.42 and .15<=gmid/mid<=.60,"live -10 dB decrease not observed")
        require(mpeak<=5,"live mute not silent")
        require(.85<=unmute/gain<=1.18 and umid>50,"unmute did not restore attenuated signal")
        require(.85<=restore/normal<=1.18 and .65<=rmid/mid<=1.50,"live volume restoration failed")
        print("PCM04_LIVE_GAIN_DB=%.2f RESTORE_DB=%.2f" %
              (20*math.log10(gain/normal),20*math.log10(restore/normal)),flush=True)
    finally:
        if proc.poll() is None:
            # Only the process group created for this test, never system RetroArch/Java.
            os.killpg(proc.pid,signal.SIGTERM)
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid,signal.SIGKILL)
                proc.wait()
        proc.stdin.close()


def main(core, emulator, fixture, out):
    core = core.resolve(strict=True)
    emulator = emulator.resolve(strict=True)
    fixture = fixture.resolve(strict=True)
    out.mkdir()
    out = out.resolve()
    with tempfile.TemporaryDirectory(prefix="pcm04-") as tmp:
        root = Path(tmp)
        home = root / "home"
        runtime = root / "run"
        home.mkdir()
        runtime.mkdir(mode=0o700)
        sock = runtime / "pulse.sock"
        env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"),
                   XDG_DATA_HOME=str(home / ".local/share"), XDG_RUNTIME_DIR=str(runtime),
                   PULSE_SERVER="unix:" + str(sock), PULSE_SINK="pcm01",
                   PULSE_SOURCE="pcm01.monitor", LIBGL_ALWAYS_SOFTWARE="1")
        with (out / "pulse.log").open("wb") as pulse_log:
            pulse = subprocess.Popen([
                "pulseaudio", "-n", "--daemonize=no", "--exit-idle-time=-1",
                "--load=module-native-protocol-unix socket=" + str(sock) + " auth-anonymous=1",
                "--load=module-null-sink sink_name=pcm01 rate=44100 channels=2 format=s16le",
            ], env=env, stdout=pulse_log, stderr=subprocess.STDOUT)
            try:
                for _ in range(50):
                    if pulse.poll() is not None:
                        raise RuntimeError("private PulseAudio exited; see pulse.log")
                    if sock.exists() and subprocess.run(["pactl", "info"], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
                        break
                    time.sleep(.1)
                else:
                    raise RuntimeError("private PulseAudio not ready")
                subprocess.run(["pactl", "set-sink-volume", "pcm01", "100%"], env=env, check=True)
                subprocess.run(["pactl", "set-sink-mute", "pcm01", "0"], env=env, check=True)
                results = {}
                for name, gain, mute in [("normal", 0, False), ("gain", -20, False), ("mute", 0, True), ("live", 0, False)]:
                    case = out / name
                    case.mkdir()
                    system=case/"system"
                    saves=case/"saves"
                    saves.mkdir()
                    binary=system/"freej2me_plus_runtime/linux-x64/bin"
                    binary.mkdir(parents=True)
                    shutil.copyfile(emulator,binary/"freej2me_plus-lr.jar")
                    wrapper=binary/"java"
                    wrapper.write_text('#!/bin/sh\n'
                        'test "$1" = "-jar" || exit 2\n'
                        'ENC="$2"; JAR="$3"; shift 3\n'
                        'export FREEJ2ME_PCM03_MODE=mixed\n'
                        'exec java -Xms16m -Xmx96m -Djava.awt.headless=true "$ENC" -jar "$JAR" "$@"\n')
                    wrapper.chmod(0o755)
                    opts=case/"core.opts"
                    opts.write_text('freej2me_resolution = "128x128"\nfreej2me_sound = "on"\n'
                        'freej2me_numsynths = "1"\nfreej2me_fps = "60"\n'
                        'freej2me_backlightcolor = "Disabled"\n')
                    cfg = out / (name + ".cfg")
                    cfg.write_text("\n".join([
                        'config_save_on_exit = "false"',
                        'system_directory = "%s"' % system,
                        'savefile_directory = "%s"' % saves,
                        'savestate_directory = "%s"' % saves,
                        'core_options_path = "%s"' % opts,
                        'video_refresh_rate = "60.0"',
                        'stdin_cmd_enable = "%s"' % str(name=="live").lower(),
                        'network_cmd_enable = "false"',
                        # RetroArch v1.22.2 defaults to double-press quit.
                        'quit_press_twice = "false"',
                        'audio_driver = "pulse"',
                        'audio_device = "pcm01"',
                        'audio_enable = "true"',
                        'audio_sync = "true"',
                        'audio_out_rate = "44100"',
                        'audio_latency = "64"',
                        'audio_volume = "%s"' % gain,
                        'audio_mute_enable = "%s"' % str(mute).lower(),
                        'video_driver = "gl"',
                        'video_fullscreen = "false"',
                        'video_vsync = "false"',
                        'video_scale = "3"',
                        'menu_driver = "rgui"',
                        'pause_nonactive = "false"',
                        'history_list_enable = "false"',
                        'auto_overrides_enable = "false"',
                        'fastforward_ratio = "1.0"',
                    ]) + "\n")
                    raw = out / (name + ".raw")
                    with raw.open("wb") as capture, (out / (name + ".capture.log")).open("wb") as err:
                        recorder = subprocess.Popen(["parec", "--raw", "--device=pcm01.monitor",
                            "--format=s16le", "--rate=44100", "--channels=2"],
                            env=env, stdout=capture, stderr=err)
                        try:
                            time.sleep(.35)
                            require(recorder.poll() is None, "monitor failed to start")
                            with (out / (name + ".retroarch.log")).open("wb") as log:
                                args=["xvfb-run", "-a", "retroarch", "-v", "-c", str(cfg),
                                      "-L", str(core), "--max-frames="+("3600" if name=="live" else "480"), str(fixture)]
                                if name=="live":
                                    live_capture(args,env,log,raw,out)
                                else:
                                    run=subprocess.run(args,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=40)
                                    require(run.returncode==0,"RetroArch failed: "+name)
                            time.sleep(.35)
                            require(recorder.poll() is None, "monitor exited unexpectedly")
                        finally:
                            stop(recorder)
                    logtext = (out / (name + ".retroarch.log")).read_text(errors="replace")
                    require("PCM04_FRONTEND_STARTED" in logtext and "PCM04_FRONTEND_ERROR" not in logtext,
                            "actual MMAPI fixture failed: "+name)
                    counts=re.findall(r"PCM04_FRONTEND_TRANSPORT ticks=(\d+) delivered=(\d+) silent=(\d+) dropped=(\d+) errors=(\d+)",logtext)
                    require(counts,"missing unload transport evidence: "+name)
                    ticks,delivered,silent,dropped,errors=map(int,counts[-1])
                    require(ticks>=240 and delivered>=ticks*.95 and errors==0,
                            "transport gate failed: "+name)
                    if name=="live":
                        require(logtext.count("PCM04_FRONTEND_STARTED")==1 and len(counts)==1,
                                "live session restarted or unloaded more than once")
                        require(ticks>=1200,"live session unexpectedly short")
                        print("PCM04_LIVE_TRANSPORT ticks=%d delivered=%d silent=%d dropped=%d errors=%d" %
                              (ticks,delivered,silent,dropped,errors),flush=True)
                        print("PCM04_LIVE_GATE=PASS",flush=True)
                        continue
                    results[name]=measure(raw)
                    print("PCM04_FRONTEND_CAPTURE %s ticks=%d delivered=%d silent=%d dropped=%d tone1000=%.2f side=%.2f mid=%.2f peak=%d" %
                          (name,ticks,delivered,silent,dropped,*results[name]),flush=True)
                normal,side,mid,peak=results["normal"]
                gain,gside,gmid,gpeak=results["gain"]
                muted,mside,mmid,mpeak=results["mute"]
                require(1000<normal<10000 and normal/side>.8 and mid>50,"normal mixed signal absent")
                require(gain>0 and gain/gside>.8 and gmid>5,"attenuated mixed signal absent")
                require(.075<=gain/normal<=.135,"-20 dB WAV ratio")
                require(.05<=gmid/mid<=.20,"MIDI attenuation ratio")
                require(mpeak<=5,"muted capture not silent")
                print("PCM04_FRONTEND_GAIN_DB=%.2f"%(20*math.log10(gain/normal)),flush=True)
                print("PCM04_FRONTEND_GATE=PASS")
            finally:
                stop(pulse)


if __name__ == "__main__":
    main(*(Path(x) for x in sys.argv[1:]))
