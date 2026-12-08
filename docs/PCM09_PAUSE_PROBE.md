# PCM09 — shared frontend auto-pause hypothesis

PCM08 physical package passed 12/12 readback. Both games exited normally.
User reported unchanged sound interruptions and slightly worse subjective
performance (not isolated to one game). Diagnostic overhead is not measured;
different linker and isolated saves also prevent attributing regression solely
to counters. PCM08 is diagnostics, not a replacement for PCM07.

| metric | Bounce | Sims Bowling |
|---|---:|---:|
| active ticks | 3628 | 3137 |
| delivered | 3626 | 3075 |
| active missed | 2 | 62 |
| dropped | 2 | 56 |
| max consecutive miss | 1 | 4 |
| active gaps >25 ms | 17/3627 | 1477/3136 |
| >50 ms | 3 | 57 |
| >100 ms | 1 | 49 |
| max gap us | 132796 | 380215 |
| callback accepted/offered | 2667315/2667315 | 2306430/2306430 |
| transport errors | 0 | 0 |

No measured wall duration or timestamp correlation. 62 missing active blocks
represent 1.033 s of inserted zero PCM at nominal sample rate; actual speaker
silence may differ. Long frontend gaps may starve audio even when callbacks
accept every submitted frame. PCM transport expires pending block after a
>100 ms gap, but summary cannot associate individual events.

Pinned upstream C core uses blocking read for video marker/header/payload.
Java emits 3 bytes/pixel, 48 KiB vs 379.7 KiB per frame at tested resolutions.
Potential shared bottleneck, not measured. In upstream Libretro.java the
painter checks a 100 ms inactivity threshold only after a processed-frame
ack (canPause). MobilePlatform.pauseResumeApp stops active MMAPI players,
then starts them when next request resumes. This applies to both PCM and
dmix. A long retro_run interval is not equivalent to an automatic pause:
the delay may be before the ack or no painter call may occur.

## Narrow next experiment

Separate Java-only overlay. Default 100 ms unchanged; explicit JVM property
freej2me.diag.pauseDelayMs accepts only 100 or 1000. Optional
freej2me.diag.pauseTrace logs pause/resume after the existing calls, elapsed
wall time and observed paused state, at most 128 events plus cap marker to
stderr (never binary stdout). No transport, GC, frame pacing, codec or
native source change. No synchronization semantics change; logs may reflect
existing races and are not proof of every player operation.

CI verifies the only changed source file relative to the accepted PCM06
overlay is Libretro.java, both threshold boundaries, actual pause timer
with no active players, invalid config rejection, and existing mixed MMAPI
smoke at default threshold. Host tests do not prove the game-specific
trigger or audio benefit.

On device use the original accepted native PCM06 core (not PCM08) and one
new Java JAR, normal GC, identical settings and comparable save state;
compare 100 vs 1000 ms with trace on in both sessions. Verify reported
pauses and audio, deliberate RetroArch menu pause/resume and normal exit.
The longer threshold delays intentional pause recognition, so it is not a
production recommendation. If default trace has no spurious pause or the
longer threshold does not improve audio, close this branch of investigation
rather than tune many thresholds. Then separate blocking video timing from
frontend pacing and evaluate bounded video/PCM decoupling. Do not increase
buffers blindly. No deploy or promotion yet.

## Local Java build

Run scripts/build-pcm09-java.sh PINNED_UPSTREAM ACCEPTED_CORE ACCEPTED_JAR NEW_OUTPUT
from a clean checkout, with the existing local eclipse-temurin:8-jdk image.
The script regenerates the historical accepted source and verifies only
Libretro.java changed (and build.xml unchanged), then compiles Java 8, runs
the pause policy test at both thresholds and the PCM06 WAV lifecycle regression.
It copies the exact accepted native core, checks class inventory/Java 8
compatibility and probe markers, records the JAR byte-delta count and hashes.
A full Java rebuild may change other class bytes through compiler differences;
report this rather than claiming binary equivalence. The new JAR hash must
be reviewed before packaging. No ADB, native rebuild or deployment.
New user-supplied game variants may be evaluated later with the stable
universal launcher, independently of the pause A/B; no ROMs in GitHub.

## Local acceptance and paired hardware package

User build transcript at 193d042 confirms local Java gate, both pause policy
tests, PCM06 regression and static gate PASS. 1388 classes, 2 changed class
bytes, zero outside Libretro/inner classes. Exact original native core
26bf63483394bc89ddc380cf2f9101a52e856f69d43e267e162ad403f36a37b1.
Candidate JAR ec05c83d8caa73209226d84e816da885143937f359e1db6adc59768ed54cc291.
No native rebuild. No physical PCM09 evidence yet.

scripts/pcm09-device.py reuses the PCM08 manifest/readback implementation
with independent arm configurations and two backward-compatible helper hooks.
Two isolated namespaces, 100 and 1000 ms, each with the same candidate core/JAR
and identical live PCM07 options, separate empty home/save/state dirs.
Only the namespace and shortcut's JAVA_TOOL_OPTIONS differ. Stage compares
baseline snapshot hashes across arms. Deploy preflights both before any write,
then uses the existing verified installer for each. No overwrite or delete.
If interrupted after the first arm, stop and inspect; pair resume is not
automated. Lower-level PCM08 markers are expected in logs.
Run each once with comparable gameplay, avoid intentionally opening the RA
menu during the main listening comparison; collect each java-stderr.log and
launcher log. JVM picked-up options line verifies flags; trace limit 128,
no event means no recorded auto-pause, not a guarantee against other stalls.
If acoustic improvement occurs, separately qualify deliberate menu pause
and resume before promoting any change. Do not assume a 1000 ms threshold is
suitable for production. Two new local JARs have passed user ZIP checks;
their screen sizes are absent from manifests. Keep these out of PCM09 A/B.
