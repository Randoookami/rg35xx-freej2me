# Reversible PORTS cleanup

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
