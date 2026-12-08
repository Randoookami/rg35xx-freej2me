# PCM Audio Bridge — PCM-01 independent host gate

This branch starts from stable main, not the dmix draft. No deployment, TF1/TF2 writes, game modifications or Java changes. The verified dmix path stays available.

The pinned upstream FreeJ2ME core stores audio callbacks but does not set timing.sample_rate. PCM-01 isolates that ABI question in a standalone libretro shared core (not a modified FreeJ2ME core). It reports 44100 Hz / 60 fps and sends 735 signed 16-bit stereo frames per run; a 441 Hz triangle has different channel amplitudes. The host frontend harness links to the shared core and checks exact sample sequences, 600 video frames, short callback acceptance, absent callback, reset and shutdown. The core never retries a short batch; this is not a measured latency or nonblocking guarantee for a real frontend. No Java or IPC yet.

Run on Linux/WSL with the exact upstream revision already checked out (or a separate clean clone of that revision):

    sh scripts/test-pcm01.sh /path/to/pinned/freej2me-plus "$HOME/pcm01-build"

The output directory must be new. It pins HEAD and the actual libretro header blob. CI runs the same build/harness. Expected PCM01_ABI_GATE=PASS. The shared object is for the host CPU only, never copy it to RG35XX.

Next after ABI PASS: real desktop RetroArch test of this no-content core (no ROM needed), record/measure output or verify audible gain/mute; do not confuse the mock frontend with RetroArch. Then integrate a bounded independent PCM transport in the real pinned FreeJ2ME core, preserve RGB565/exit protocol, and test Java PCM and Gervill capture without a hardware device. Proposed transport budget <=100 ms (17640 bytes at 44100 S16 stereo), no audio wait in video thread, explicit drop/underrun counters, clean lifecycle. Proposed incremental bridge memory <=10 MiB, excluding pre-existing emulator runtime; Java mixer resource costs must also be measured before target deployment. Stop if a gate cannot be made reliable within two bounded implementation iterations; no per-game patches or further softvol trials. Physical volume key mapping is separate.

This probe is not a complete PCM bridge and does not establish audible output, gain/mute, real-time performance or RG35XX compatibility.

## Real RetroArch output gate

CI installs Ubuntu's RetroArch, starts a private PulseAudio daemon with one null sink and captures its monitor under Xvfb. Three isolated launches use 0 dB, -20 dB and mute via config. The probe logs executed frames on unload; the capture script checks actual frame count, stereo RMS, 441 Hz energy and gain ratio (0.075–0.135 around 0.1); mute must be effectively silent. The virtual output tests frontend processing, not analog speakers or physical buttons, and startup config rather than live key toggles. Capture and logs are retained as CI artifacts. No host device or existing config touched. A frontend initialization/capture failure is a failed gate, not a PCM result.

## Scope freeze

See [PCM04 qualification](PCM04_QUALIFICATION.md) for the approved priority shift from additional codecs to lifecycle, resource and ARM gates. The original stop rules and independent dmix fallback remain in force.
