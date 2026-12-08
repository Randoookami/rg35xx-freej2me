# PCM10.4 — runtime video and paced host comparison

Tests real Java/C pairs, no private ROMs. A synthetic Canvas redraws four
colored quadrants repeatedly. Candidate: live 128x128 -> 240x320, four
rotations at 240x320, live 360x360, clipped pointer at opposite corners,
explicit retro_reset and normal MIDlet exit. Verify RGB565 samples, dimensions,
geometry callback and pointer locality. Explicit reset is not an encoding-
restart test. Source delta gate still required before builds.

Timing: both historical accepted source components vs candidate on the same
host job, same synthetic MIDlet, 128x128 and 360x360, 90 warmup + 300 measured
calls each, fixed 60 Hz absolute schedule, ABBA order per resolution.
Report p50/p95/p99/max retro_run call time and >16.67 ms count. Assert correct
video and audio batch count, not a performance threshold. No actual RetroArch
rendering/audio playback, no active MIDI in this workload, no ARM conclusions.
Redraw frequency is not measured. Shared runners are noisy; data exploratory,
not proof of device benefit. Actual A/B on ARM remains necessary.
