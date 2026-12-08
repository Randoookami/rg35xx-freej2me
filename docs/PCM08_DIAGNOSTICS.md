# PCM08 — native timing and transport observations

PCM07F suppressed explicit GC successfully (82 to 0, observed stop time about
92% lower in two similar-length sessions), but the user heard no improvement.
Do not promote DisableExplicitGC or tune heap/collector for audio.

The current PCM02 bridge requests one 735-frame block at a time. An incomplete
or late reply expires; the next complete reply may be discarded. A missing
block is replaced with silence. The core currently ignores the return value
of AudioBatch. Both PCM and dmix show interruptions, so this mechanism alone
cannot yet explain the shared symptom.

## Scope

New opt-in overlay only. No changes to accepted transport, mixer, Java JAR,
resolution, audio rate, clock, profile or buffering. It wraps the existing
session tick and calls the same callback once with the same samples. Three
monotonic reads per tick, fixed-size counters, one summary on unload/deinit,
no per-frame disk writes. The report is emitted to stderr before closing the
session; an abrupt frontend kill may prevent the report. No new exported API.

* startup/active/closed classify the state **before** the tick. The handshake
  and first credit are not counted as steady-state losses.
* active_missed counts active ticks without a new delivered block, including
  an error/close occurring during that tick; max_miss_streak is consecutive
  active missed ticks. Transport silent means no fresh block, **not** silence
  in the music itself. Startup and closed ticks are separate.
* gap buckets are cumulative, measured between consecutive active PCM calls
  (start of retro_run audio path); they do not prove scheduling vs video vs
  intentional menu/pause delays. Durations in microseconds.
* callback accepted counts the return value of AudioBatch, not ALSA playback.
  Out-of-range return values are counted and clamped only for accounting.
* The summary does not measure Java-side event timing, render duration,
  actual speaker output, or dmix underruns. A clean summary would shift
  attention to shared MMAPI/Java Sound behavior; a loss-heavy summary would
  support further PCM transport analysis but not prove the dmix cause.

## Host gate

The separate PCM08 workflow compiles a unit test against the actual transport
and session. It checks counter math, deliberate partial packet drop, partial
callback return and one-shot summary. It builds the pinned upstream overlay,
runs the existing mixed MMAPI regression and validates summary identities.
Host timing is not ARM timing. CI is not hardware acceptance.

## Device gate (not yet staged)

Build the native overlay in the existing private WSL ARM toolchain, verify ABI,
reuse the exact accepted PCM06 Java JAR by SHA256, and deploy into a new
diagnostic namespace with independent readback. Preserve the original PCM07
and dmix installations, ROMs and saves. Use a comparable game session and a
known-clean control, collect the single summary and user observations. Only
then choose whether to investigate transport buffering or shared Java timing.

## Native ARM build preparation

`scripts/build-pcm08-arm.sh PINNED_UPSTREAM ACCEPTED_CORE ACCEPTED_JAR NEW_OUTPUT`
requires Linux HOME, a clean port checkout, the exact pinned upstream HEAD, the
two accepted PCM06 binary hashes, and the already installed private Docker image.
The upstream repository may be a previously generated source checkout: the
overlay clones its committed pin into a fresh directory rather than using its
dirty working tree. A historical reference is regenerated from
e4b760bc216d8beb5c7acd0c618233ece9094a0f. The native source-tree delta must be
exactly two new diagnostic files and changes to freej2me_libretro.c and
Makefile.common. This checks file-level scope, not machine-code equivalence.
The ARM build runs offline and never rebuilds Java. Static qualification
compares ABI, dependency and export sets against the pinned accepted core,
checks the diagnostic marker and the exact Java hash. Output is host-only:
build.log, artifacts/SHA256SUMS, PCM08_SOURCE and the two binaries. No ADB
or deployment; ARM execution and installed-path checks remain separate gates.
The source preflight CI does not use the private ARM toolchain.

### ARM link correction

The first physical WSL compilation at e693121 succeeded, including source
delta, but static ABI rejected new DT_NEEDED entries libstdc++.so.6 and
libgcc_s.so.1. The upstream Makefile links with CXX even though SOURCES_CXX
is empty and every compiled object is C. For PCM08 only, use the existing
GCC C driver for the final link (CXX=...gcc), --as-needed and -static-libgcc.
The latter allows compiler helper routines without a new shared runtime
dependency. This is a targeted candidate correction, not proof of the exact
cause of the original link delta. Keep the strict libc.so.0-only, export,
ELF/ABI, diagnostic-marker and accepted-Java hash checks unchanged. The
host source preflight now exercises this C-driver link as well; it cannot
validate private ARM-toolchain output. Build again in a new local directory,
preserving the rejected artifact and all deployed packages. No Java rebuild.

## Accepted ARM artifact and isolated hardware package

User WSL transcript at 18cae3a confirms native delta, static ABI, ARM build,
and linkfix gates PASS. ELF has libc.so.0 only, 26 matching exports.
Native SHA256 7932ca01c36113118d41c856476e9696fbc2388d030101ccbe5662b3925b8148;
Java SHA256 1c233f84551f3e141d80a04f71fd59e305d377144a971fe7325a58fbeb4ff9d9
(1388 Java 8-compatible classes, unchanged). No hardware launch yet.

scripts/pcm08-device.py stage ORIGINAL_PCM07_STAGE PCM08_ARTIFACTS NEW_STAGE
uses the accepted host stage plus read-only ADB. It checks installed original
core/JAR/dispatcher/wrapper/config against that stage, pins both ROM hashes,
pulls both live option copies for Bounce and Sims independently, and verifies
the expected audio and resolution settings. It refuses deviations instead of
silently resetting user settings. Only namespace substitutions are allowed in
the copied configuration and dispatcher. Diagnostic saves/home/states are
separate and initially empty; no RMS migration. Two new shortcuts and 10
shared/profile files. Deploy defaults to dry-run; --install explicitly writes
only the new namespace and shortcuts after rechecking baseline hashes, ROMs,
and destination absence. Identical-only --resume is supported for interrupted
installation before gameplay. Backend verified before publishing shortcuts,
then all 12 independently read back. No delete or overwrite. Fake ADB tests
exercise stage, drift, collision, corruption, resume and manifest rejection.
Real device stage/install pending.

Run Bounce as control then Sims for roughly 60–90 seconds each; normal game
exit; one run per shortcut before collecting its universal-ID.log. Reports
overwrite per-game logs on later launches (not one-shot). Retain both raw
logs; validate accounting and compare active_missed/active, max miss streak,
drops and timing. A callback acceptance count is not proof of audible output.
No further GC tuning or buffer changes before evidence.
