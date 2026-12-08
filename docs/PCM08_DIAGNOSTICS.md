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
