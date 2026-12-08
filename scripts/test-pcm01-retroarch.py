#!/usr/bin/env python3
"""Measure real RetroArch output on a private PulseAudio null sink (Linux CI).
No host audio routing changes, ROMs, or physical audio device required.
"""
import array
import math
import os
from pathlib import Path
import re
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
    samples.frombytes(raw[:len(raw) // 4 * 4])
    if sys.byteorder != "little":
        samples.byteswap()
    require(len(samples) >= 44100 * 2, "monitor capture shorter than one second")
    # 100 ms windows; select strongest contiguous window to avoid startup/exit silence.
    windows = []
    for start in range(0, len(samples) - 8820 + 1, 8820):
        left = samples[start:start+8820:2]
        right = samples[start+1:start+8820:2]
        rms = math.sqrt(sum(x*x for x in left) / len(left))
        windows.append((rms, left, right))
    rms, left, right = max(windows, key=lambda x: x[0])
    rrms = math.sqrt(sum(x*x for x in right) / len(right))
    omega = 2 * math.pi * 441 / 44100
    # 100 ms is not an integer number of 441 Hz cycles; use loose spectral gate.
    real = sum(x * math.cos(i*omega) for i,x in enumerate(left))
    imag = sum(x * math.sin(i*omega) for i,x in enumerate(left))
    tone_rms = math.hypot(real, imag) * math.sqrt(2) / len(left)
    return rms, rrms, tone_rms


def main(core, out):
    core = core.resolve(strict=True)
    out.mkdir()
    out = out.resolve()
    with tempfile.TemporaryDirectory(prefix="pcm01-") as tmp:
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
                for name, gain, mute in [("normal", 0, False), ("gain", -20, False), ("mute", 0, True)]:
                    cfg = out / (name + ".cfg")
                    cfg.write_text("\n".join([
                        'config_save_on_exit = "false"',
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
                                run = subprocess.run(["xvfb-run", "-a", "retroarch", "-v", "-c", str(cfg),
                                    "-L", str(core), "--max-frames=360"], env=env,
                                    stdout=log, stderr=subprocess.STDOUT, timeout=30)
                            require(run.returncode == 0, "RetroArch failed: " + name)
                            time.sleep(.35)
                            require(recorder.poll() is None, "monitor exited unexpectedly")
                        finally:
                            stop(recorder)
                    logtext = (out / (name + ".retroarch.log")).read_text(errors="replace")
                    counts = re.findall(r"PCM01_RUN_COUNT=(\d+)", logtext)
                    require(counts and 350 <= int(counts[-1]) <= 370,
                            "core frame count missing or unexpected: " + name)
                    results[name] = measure(raw)
                    print("%s: frames=%s L_RMS=%.2f R_RMS=%.2f tone441_RMS=%.2f" %
                          (name, counts[-1], *results[name]), flush=True)
                baseline, right, tone = results["normal"]
                gain, gain_right, gain_tone = results["gain"]
                muted, muted_right, _ = results["mute"]
                require(1000 < baseline < 6000 and .4 < right/baseline < .6,
                        "normal stereo output missing or distorted")
                require(tone/baseline > .75 and gain > 0 and gain_tone/gain > .75,
                        "expected 441 Hz component missing")
                require(.075 <= gain/baseline <= .135 and .075 <= gain_right/right <= .135,
                        "-20 dB gain ratio outside tolerance")
                require(max(muted, muted_right) <= max(5, baseline*.005),
                        "muted output not silent")
                print("GAIN_DB=%.2f" % (20*math.log10(gain/baseline)))
                print("PCM01_RETROARCH_GATE=PASS")
            finally:
                stop(pulse)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
