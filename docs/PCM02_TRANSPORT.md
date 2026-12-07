# PCM-02 — bounded Java-to-C transport prototype

PCM-01 passed in real desktop RetroArch 1.22.2: both CI runs measured -20.00 dB and zero RMS in mute. This independent prototype now tests real Java/C process IPC; it is not yet wired into the production FreeJ2ME core or mixer.

Protocol: connected local stream, one-byte credit (0x01) from C, exactly 2940 bytes of S16LE stereo from Java (735 frames at 60 Hz, 44100 Hz). One outstanding credit only. C uses nonblocking socket operations, at most one recv and one send per tick. It outputs a full silence block for startup, missed deadlines or disconnect. Partial bytes are retained only to restore framing; late blocks are discarded, never replayed as current audio. No retries inside the tick; SIGPIPE suppressed on Linux. A new connection is required on restart. One pending block (16.67 ms), not an accumulating audio queue. Java I/O is blocking but runs in its separate worker/process. Kernel socket allocation and Java mixer memory are not yet measured. A paused frontend stops issuing credits; explicit pause/resume and reconnect policy in the real core still need design.

The host runner creates a loopback listener with ephemeral port and gives the accepted socket to the C child. This is a test harness only, with no authentication; production integration must authenticate or isolate the endpoint and prevent another process from connecting. No changes to FreeJ2ME stdout/video protocol or existing profiles. Java is compiled to class version 52 using JDK 9+ --release 8; host execution on modern JDK does not establish Zulu ARMHF behavior.

Run from the branch on Linux/WSL with cc, Python 3 and a JDK 9+:

    python3 scripts/test-pcm02.py "$HOME/pcm02-build"

The output directory must not exist. CI runs this automatically. Tests: odd-byte fragmentation, stale discard, withheld responses for 120 ticks, one-credit bound, signed conversion extremes, EOF and SIGPIPE, exact 441000 stereo frames from actual Java, paced 120-tick observation and clean EOF. Deterministic exact-data test waits for readiness outside the video tick; paced observation is not a hard latency or resource benchmark. No SD card, game or sound device required.

Next gate: integrate the transport in the actual pinned FreeJ2ME native core and preserve its existing RGB565 and exit handshake; verify lifecycle and unchanged video protocol. Then replace the synthetic Java producer with a device-independent mixer. Measure additional memory, CPU and underruns before any target deployment. Stop after two bounded unsuccessful implementation iterations on a gate rather than per-game workarounds. No Softvol retries.
