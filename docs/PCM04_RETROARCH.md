# PCM04D1 — actual FreeJ2ME frontend output

PCM04C accepted at 3d8c181: both 60 s runs 48012842204 and 48012835263 delivered 3600/3600 fresh blocks, no silent/dropped/error blocks, all 3600 RGB and mixed frames, 60.00 fps, no late or over-budget calls. p95 0.219/0.176 ms, max 2.978/0.715 ms; Java CPU 2.95/2.33%, native CPU 0.83/0.72%, sampled peak Java RSS 96376/94624 KiB. All 13 CI runs green. Host workload only, no proof of target RAM or matched incremental budget.

New checkpoint builds same full repaired backend, adds unload-only diagnostic log (not a production patch), original automatic MMAPI fixture with recurring organ notes and anti-phase 1 kHz WAV. Real RetroArch under Xvfb and private PulseAudio sink; fresh system/options/save dirs per launch. Normal, -20 dB and mute startup settings, 480 frontend frames. Require fixture started marker in every case, valid transport counters, WAV side tone and MIDI mid energy, measured gain ratio, zero-ish muted peak. No physical audio, no live control or physical buttons yet. Capture and logs retained. No code changes to mixer/transport, no device deployment. CI pending.

## PCM04D1 acceptance

0e9668f: all 16 runs passed. Both actual RetroArch runs 48015581192 and 48015571863 delivered 478/480 each case, 2 silent, 1 dropped, 0 errors; measured WAV -20.12/-19.87 dB, both muted peak 0. One normal peak at 32767 warrants later clipping observation; no claim of systematic clipping. No reason for speculative transport tuning.

## PCM04D2 — live control

Fourth independent launch starts at 0 dB and keeps the same automatically starting MIDlet and Java process session. Use RetroArch's local stdin command interface (network command disabled), confirmed in upstream v1.22.2 command.h/command.c and retroarch.c (0.5 dB volume steps). Twenty separated VOLUME_DOWN commands target -10 dB; MUTE toggle, unmute at same attenuation, twenty VOLUME_UP commands restore 0 dB, then QUIT. Capture separate 2.5 s segments after 1 s transition guard, analyze anti-phase WAV tone and MIDI mid RMS. Require single start and unload log, >=1200 core ticks, unchanged delivery and zero error criteria, decrease/mute/unmute/restoration ratios. Existing three startup tests retained. No keyboard mapping, network exposure or device writes. CI pending; command input may depend on packaged frontend support. Physical volume buttons and target performance still unproven.

## PCM04D2 first results and targeted harness correction

3518118: 12/14 runs green. Both live jobs produced all five expected measured phases: normal/gain/mute/unmute/restore WAV tone RMS 5045.40/1592.49/0/1608.97/5027.47 and 5023.52/1618.39/0/1611.15/5043.37. Both failed after QUIT, waiting 10 s for process exit. No formal single-session unload/counter gate yet. RetroArch v1.22.2 config.def.h defines DEFAULT_QUIT_PRESS_TWICE true, configuration.c reads quit_press_twice, runloop.c checks it for RARCH_QUIT_KEY. Explicitly disable that confirmation only in isolated CI cfg; retain QUIT, 10 s wait, all waveform and unload assertions. This tests the likely cause; no emulator or mixer change. CI pending.

## PCM04D2 acceptance

4e3dc6f passed both runs 48017954983 and 48017946656, all 14 CI runs green. Live attenuation -10.07/-9.97 dB, mute peak 0, restore -0.09/+0.13 dB, 1437/1439 and 1422/1424 fresh blocks, 0 errors and clean exit. Host gate accepted; actual hardware buttons remain open. Proceed to PCM05A.
