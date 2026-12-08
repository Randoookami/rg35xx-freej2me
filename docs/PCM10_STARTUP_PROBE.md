# First physical PCM10 failure

> **Historical experiment.** Superseded for current operation by [PCM11](PCM11_UNIVERSAL.md). Preserve the original evidence below; do not run these older installers or cleanup recipes on an installed PCM11 library.

82334eb installed 16/16 verified. Bounce, Bounce Tales, Sims: black screen then
menu, generic protocol failure and frontend exit 0. Follow-up log has Java
preferences creation, internal MIDlet loading, no explicit Java exception,
no kernel OOM/segfault marker in supplied capture. No precise failure stage.
Upstream runJar synchronously prepares media before starting loader and
servicing subsequent frame requests. Initial five-second deadline is a
plausible regression, not proven.

One native-only probe with the exact local PCM10 Java hash, isolated Bounce.
Initial frame of each child gets 30 seconds (same budget as startup handshake);
later frames retain 5 seconds. Log readiness, first header, first complete
frame elapsed and whether previous five-second budget exceeded, and failure
stage plus exact-read reason/expected/received bytes. stderr, not frontend
INFO logs. No change to PCM, color format, Java or game settings. Native
source delta restricted to core and wire reader. If elapsed >=5000ms and
frame completes, supports premature deadline hypothesis; if still fails,
inspect the actual stage. Timing from read loop entry, not process launch.
30 seconds is a diagnostic design choice, not a final tuning recommendation.
Do not interpret a successful launch alone as proof of root cause.

Host regression covers exact read EOF/timeouts, matched audio/video smoke,
and existing installer tests. Local ARM build reuses previous GCC image
and exact PCM10 Java, no Java rebuild. Separate namespace and one new
shortcut; preserve PCM Universal and failed PCM10 pair. Installer reuses
verified PCM08 backend; dry run default, exact stage manifest, source and
local build hash checked, no automatic rollback. Never deploy if CI/build
fails. Physical results pending.
