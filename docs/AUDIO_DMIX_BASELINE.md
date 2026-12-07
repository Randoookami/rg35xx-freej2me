# Experimental direct ALSA dmix backend (2026-12-07)

This is a preservation checkpoint for the original RG35XX / GarlicOS 1.4.9, not a release or a migration of installed profiles. See [issue #3](https://github.com/Randoookami/rg35xx-freej2me/issues/3). The existing sound-off Universal Launcher and its saves remain the regression baseline.

## Evidence and limits

- Probe 02: private ALSA restored Java Sound, PCM and Gervill MIDI.
- Probe 04: without mixing, only one Clip could open; PCM lines failed while the synth was held.
- Probe 05: three successful runs at 44100 Hz, eight concurrent Clips with and without Gervill, zero reported failures. A tester recording independently confirmed eight simultaneous test tones. No recording or personal logs are distributed.
- Game Tests 06/07: Bounce, Diamond Rush, Bounce Tales, Tower Bloxx (City Bloxx) and The Sims Bowling produced audio. Diamond Rush's eight previous WAV preparation errors disappeared; three AMR-NB stub errors remained. Bounce Tales and City Bloxx had music but distinct gameplay effects were not confirmed. Sims Bowling had minor menu-transition artifacts; Bounce Tales had initial crackling. Performance reports are subjective. Game Test 08 at two synths gave no perceptible improvement.
- Test 09: Java audio bypasses RetroArch Gain/Mute; physical volume buttons had no audible effect/OSD. The stock volume.cfg changed live during manual tests, but the logs do not identify the input responsible for each change.
- Test 10 R2: softvol control creation and writes/readback worked, audible attenuation did not. Probe 11: nine identical failures before tone playback, explicit default SourceDataLine unsupported. Softvol is parked, not proven impossible.

## Preserved settings

`audio/dmix/alsa-dmix-44100.conf` is byte-identical to the successful Probe 05 and Test 06/07 configurations. SHA-256:
`40d9efe99e4f7a1b4927cc0e70cb54478c5eea9a1d187a426ac5f593baa81506`.

Use 44100 Hz, S16_LE stereo, period 1024 frames, buffer 4096 frames, one MIDI synthesizer, custom soundfont off, frontend audio disabled, and game sound enabled. These are provisional compatibility settings, not measured optimal latency or quality. Do not vary sample rate, buffers, or synth count without a measured reason.

`audio/dmix/java` is the tested Test 06/07 wrapper with only the experiment directory renamed to `audio-dmix-v1`. It assumes the launcher's isolated logs directory already exists and the runtime layout below is present. The wrapper is not a standalone launcher; no installation is provided by this checkpoint. No environment variables are exported to the native RetroArch process.

Existing TF2 dependencies (user-provided, not distributed here):

- `J2ME/runtime/java8/jre`: Zulu ARMHF Java 8u512 with patched private loader.
- `J2ME/runtime/glibc/lib/arm-linux-gnueabihf`: Debian 11 glibc 2.31.
- `J2ME/audio-diag-02/alsa/lib/libasound.so.2` and `share/alsa`: Debian Bullseye ALSA 1.2.4-1.1 ARMHF library and matching data.
- Tested core SHA-256 `d133db3464bcd93417958bf087957cd2377866343a1fb4f13bdd260db4d74a69`.
- Paired JAR SHA-256 `79c049038530daf21b8e969e1c612d627d657d798510233409034f0483f7a867`.

The diagnostic package builder used signed APT metadata and verified package SHA-256 (libasound2 ARMHF: `2b18bdd309f0f127c2ab4829028c7ad89ac27bb3bf42cfc118a5701225131528`; libasound2-data all: `76211f5f201ad1069b95d047863e0c1b51d8400c874b59e00f24f31f972b4036`). These are package hashes, not hashes of extracted individual files. The base version was used after security-revision download failures; distribution/security/provenance review and independent clean-room bootstrap remain open. Do not globally install these libraries or mix ARMHF glibc libraries into the uClibc RetroArch process.

## Host tests and deployment gates

Run `python3 -m unittest discover -s tests -p 'test_audio_dmix.py' -v` on a Linux/WSL host. Tests verify the config hash, shell syntax, private environment, argument ordering and exit propagation with a fake Java executable, and missing-library rejection. They do not test actual ALSA playback or ARM behavior.

Before deployment, provide a reviewed host-only stage/installer using a dedicated TF2 system, options, saves and logs directory. Verify core/JAR identity, existing dependency provenance, no-overwrite preflight, postwrite hashes and rollback/recovery. Retain the original silent profiles and known-good Test 06/07. Do not reuse a shared writable RMS store across experiments without explicit migration. No TF1 configuration changes. No per-game emulator patches.

## Next architecture experiment

Keep PCM-to-libretro work separate from this compatibility backend. Pinned upstream C only stores audio callbacks and does not declare an audio sample rate in AV info; Java renders audio directly. First validate a synthetic S16 stereo PCM callback on a host, then a bounded IPC transport and software mixer/Gervill capture on the host. Use a declared sample rate and avoid blocking the video protocol. Account for partial frames, underruns/overflow, pause and clean shutdown. Measure CPU/RAM before target integration. One hardware acceptance pass should cover Gain/Mute, physical buttons separately, playback, performance, and normal exit. If host or target gates fail, retain dmix and defer the bridge. No further Softvol permutations planned.
