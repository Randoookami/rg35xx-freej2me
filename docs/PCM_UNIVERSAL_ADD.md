# PCM Universal: incremental game additions

> **Historical experiment.** Superseded for current operation by [PCM11](PCM11_UNIVERSAL.md). Preserve the original evidence below; do not run these older installers or cleanup recipes on an installed PCM11 library.

Use the existing PCM07 stable namespace. No new emulator, Java rebuild or
changes to existing game profiles/saves. Host-only stage uses explicit local
JAR inputs, checks ZIP CRC and manifest/class presence, and regenerates the
existing universal generator's payload in a temporary snapshot. Unknown games
default to 240x320 (not detected resolution), sound on and 60 FPS; profile
overrides retain their existing behavior. Per-game configuration can be
adjusted normally in RetroArch.

    python3 scripts/pcm-universal-add.py stage ORIGINAL_STAGE NEW_STAGE INPUT.jar
    python3 scripts/pcm-universal-add.py deploy ORIGINAL_STAGE NEW_STAGE
    python3 scripts/pcm-universal-add.py deploy ORIGINAL_STAGE NEW_STAGE --install

Only five new files per game are installed: ROM, two options, launcher cfg,
shortcut. Shared files included in the local generated stage are checked
against original accepted hashes and the installed backend, never pushed.
All destination paths must be absent, all existing destination directories
present. Explicit identical-only --resume is available for interrupted
install before gameplay. No automatic deletion or rollback. Shortcuts
published only after ROMs and profiles independently verified. Full final
readback and shared backend recheck. Keep the original stage unchanged.
Run while GarlicOS is idle; do not edit TF2 concurrently.

PCM09 closed: no recorded auto-pause events at either threshold, no perceived
sound or performance improvement. PCM Universal stays on accepted PCM06
binaries. Expansion and shortcut cleanup are independent of future
video/frame-pacing research. No game assets included in repository.
