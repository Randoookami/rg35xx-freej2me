# Reversible PORTS cleanup

> **Historical experiment.** Superseded for current operation by [PCM11](PCM11_UNIVERSAL.md). Preserve the original evidence below; do not run these older installers or cleanup recipes on an installed PCM11 library.

After accepted PCM07 library and incremental additions, archive only recognized
historical J2ME shortcuts. Prepare verifies stable backend, all ROM hashes,
stable shortcut bytes and existence of profiles; live options may differ from
initial values. Uses shell glob inventory instead of unsupported toolbox ls -1.
Recognized old shortcut names AND exact generated content must match. Unknown
or customized scripts remain untouched. Preparation writes local backup only.
Explicit --apply verifies every candidate again before writes, moves to a new
J2ME/ports-archive-* directory outside PORTS, verifies independent readback,
inventory and stable library. No ROM, profile, save, runtime or unrelated
PORTS moves. If interrupted, stop and inspect the local backup and device
archive; no automatic rollback. To restore a shortcut, verify archived bytes
and original destination absence before copying it back. Run while idle.

## Physical inventory correction

The first local run at cb75d0c passed 13 tests and the real stable eight-game
gate, but stopped at invalid inventory before creating backup or changing TF2.
Raw invalid output was not retained, so exact target-shell behavior is unknown.
Use cd, relative shell glob patterns with explicit dot-entry exclusion, framed
records, and diagnostic errors preserving the unexpected output. Fail closed
on malformed names or records. Host tests now execute the generated shell
command for hidden/normal names, spaces, directories and empty directory, and
reject malformed output and traversal. This does not substitute for the real
GarlicOS shell. Other archival safeguards remain unchanged.

The second physical attempt (5c7d3a7) passed the eight-game stable gate and
reported an empty inventory record. Ignore only empty LF records, including
between framed entries, while retaining all nonempty record/name validation.
The origin of the extra line endings is not established (ADB/terminal newline
translation is plausible). Added regression tests for the observed empty
record and whitespace-only invalid records. No change to move/backup logic.
