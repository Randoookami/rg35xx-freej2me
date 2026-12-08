# PCM11 — hardware-qualified development package

Status: 2026-12-08. Original Anbernic RG35XX, GarlicOS 1.4.9 only.
This is the accepted development configuration in draft [PR #14](https://github.com/Randoookami/rg35xx-freej2me/pull/14), not a clean-install release or a promise of universal J2ME compatibility. The main branch still describes the earlier baseline.

## Accepted components and evidence

Upstream FreeJ2ME-Plus 1.53: `52b25f75824d247c23e352625be45157bfe87620`.
Accepted native startup-probe build source: `97fbd18f6d9fc083ce1a0fa0edab598a6c6da45f`.
Local artifacts (keep this exact pair):

| File | SHA-256 |
| --- | --- |
| freej2me_plus_libretro.so | `0e00896d95cd0946bac0776722a4d203a4ee0c64bfa4168ebb9653c9f34df498` |
| freej2me_plus-lr.jar | `490d7d6a4c419688360535f4157f55b40a95c703230f07b80e7cdad49c703060` |

PCM06 supplies the accepted software audio path: Gervill MIDI, PCM WAV and tested IMA paths, S16LE stereo 44100 Hz, 735 frames per 60 Hz credit, bounded loopback transport, 64 loaded clips / 8 active inputs / 4 MiB decoded clip reservation (not a total process memory cap). PCM10 directly emits RGB565LE from Java, removing redundant native conversion and reducing video payload by one third compared with the previous three-byte wire format. First frame read budget is 30 seconds, subsequent frames 5 seconds. Do not mix a legacy Java JAR and RGB565LE core.

The initial PCM10 hardware build failed; the native-only startup probe retained the exact Java JAR. Successful cold first-frame reads exceeded 10 seconds, supporting the premature deadline explanation. The eight PCM11 qualification logs subsequently showed 642–2048 ms first-frame reads, RGB565LE, correct two-byte-per-pixel payloads, normal MIDlet shutdown and RetroArch exit code 0. Times are read latency, not total launcher startup or game FPS. User reported improved smoothness/audio and settings persistence after reboot. No controlled ARM FPS/CPU/RSS benchmark or exhaustive audio compatibility claim.

PCM11 installation: 85 verified payload files for eight JARs, including 40 migrated RMS files. Two post-play snapshots: 297 files each. Four earlier namespaces preserved. Cleanup moved exactly 14 superseded shortcuts to an archive outside PORTS, leaving eight active entries, with verified readback and full controlled snapshot equality except moved paths. See [qualification](https://github.com/Randoookami/rg35xx-freej2me/pull/14#issuecomment-7527426701) and [cleanup](https://github.com/Randoookami/rg35xx-freej2me/pull/14#issuecomment-7528195658). New library scan and subsequent qualitative hardware feedback: see [COMPATIBILITY.md](COMPATIBILITY.md).

## Layout on TF2

All paths below are relative to /mnt/SDCARD; TF1 firmware is not replaced.

    J2ME/runtime/java8/jre/
    J2ME/runtime/glibc/
    J2ME/pcm11-universal-v1/
      core/freej2me_plus_libretro.so
      system/freej2me_plus_runtime/linux-arm/bin/{java,freej2me_plus-lr.jar}
      system/freej2me_system/
      dispatch.sh
      options/<id>.opt
      config/FreeJ2ME-Plus/<JAR stem>.opt
      launcher-config/<id>.cfg
      saves/FreeJ2ME-Plus/freej2me/{config,rms}/
      states/
      home/
      logs/
    Roms/JAVA/<user JAR>.jar
    Roms/PORTS/J2ME_PCM11_<id>.sh
    J2ME/ports-archive-pcm11-v1/

The dispatcher uses the stock RetroArch executable and TF2 append config. Options and content-specific options are distinct from frontend configuration. RMS is keyed by internal MIDlet identity; variants with the same identity may share RMS data. The states directory does not imply libretro savestate support.

## Everyday use and adding games

Prerequisite: an already installed and verified PCM11 environment and the unchanged original local PCM11.2 stage. The current tool is WSL Python 3 + Windows ADB, not an on-console scanner. Copy legal JARs to Roms/JAVA, leave GarlicOS idle (no game or concurrent card operation), and use:

    python3 -m unittest discover -s tests -p 'test_pcm11_library.py' -v
    python3 scripts/pcm11-library.py "$STAGE" --adb "$ADB"
    # Inspect NEW / SKIP and the planned count before applying:
    python3 scripts/pcm11-library.py "$STAGE" --adb "$ADB" --apply
    python3 scripts/pcm11-library.py "$STAGE" --adb "$ADB"

STAGE is the accepted host stage (not the SD card); ADB is the Windows adb.exe path. Run from the development repository at a verified revision. The tool validates the pinned core, JAR, wrapper and dispatcher, original eight ROM hashes, existing registrations and templates. It skips duplicate contents, structurally invalid archives and unsupported filenames; it never extracts or executes a JAR during scanning. New games get the pinned 47-option default (240x320, sound on, 60 FPS limit, one synth). Exactly three config files and one shortcut per new game; shortcuts published last, readback verified, existing options preserved. A repeat scan should plan zero files unless new JARs were added. ASCII names including spaces and ampersand are supported; Unicode and other punctuation are not generally supported. Maximum 200 JARs per scan. A skipped JAR is not deleted. SHA-256 of later registrations is not yet stored in a persistent catalog. Interrupted writes may leave partial profiles; stop and inspect, do not delete or overwrite blindly.

### Per-game controls and resolution

Use RetroArch Quick Menu / Core Options while the specific game is loaded. Choose the virtual phone resolution, rotation and available phone keypad/control options; inspect actual game behavior. Save game-specific core options using the menu available in this GarlicOS build, exit normally, relaunch and confirm. Do not save global configuration to TF1. Frontend Controls/remaps are separate from FreeJ2ME phone options; current launcher disables auto remaps and auto overrides, so persistence of frontend remaps must be verified separately rather than assumed. Text entry (names, phone numeric keys, soft keys, * and #) may need per-game tuning; no universal text-entry solution has been qualified. A successful launcher or a demo is not proof of playable full content.

## Development and migration (not a clean install)

The following scripts are for the existing earlier experiment namespaces, not arbitrary fresh cards. Keep all private snapshots below Linux HOME. Do not rerun migration or cleanup over an already installed PCM11.

    python3 scripts/pcm11-preflight.py "$ARTIFACTS" "$RESULTS" --adb "$ADB"
    python3 scripts/pcm11-universal.py stage "$RESULTS" "$STAGE" --prefer-probe
    python3 scripts/pcm11-universal.py --adb "$ADB" deploy "$RESULTS" "$STAGE"
    # Only on an eligible pre-PCM11 card, after reviewing the plan:
    python3 scripts/pcm11-universal.py --adb "$ADB" deploy "$RESULTS" "$STAGE" --install

Preflight captures and compares two snapshots and validates accepted artifact provenance. Stage selects complete consistent profiles and copies whole RMS trees; --prefer-probe is an explicit migration choice for the three successful probe/extended games, not a general newest-save detector. Deploy requires matching old snapshots, absent destinations and verifies backend before publishing shortcuts. No automatic overwrite or rollback. The historical build recipe is [PCM10_STARTUP_PROBE.md](PCM10_STARTUP_PROBE.md) and [BUILD.md](BUILD.md); exact source marker and artifact pins matter. The local cross-toolchain is not a public reproducible bootstrap.

Cleanup script: `scripts/pcm11-archive-ports.py PREVIOUS BACKUP STAGE --adb ADB` (dry run), then explicit --apply. This is a one-time exact 14-shortcut migration, not a general cleanup utility. BACKUP must be a pair of independent fresh snapshots with inventory.json; logs changing after backup can block even harmless moves. The actual first dry run stopped on two changed logs; refreshing snapshots resolved it. Never rerun on the already cleaned card. To recover an archived shortcut, verify its original hash and absent destination before copying, and verify the associated backend still exists. Full physical restoration has not been tested. Preserve backups outside TF2.

## Remaining release gates

- Collect per-variant input, progression, sound, exit and RMS persistence evidence; distinguish demos and full games.
- Confirm new-library installation/readback and zero-addition repeat scan from a physical log; qualitative user feedback is available, but that log has not been provided.
- Verify text input and keypad mapping/persistence on representative games; do not make per-title emulator patches by default.
- Persistent catalog, interruption recovery, optional on-device scanner, filename coverage and isolated profile-update workflow.
- Clean-card install/restore documentation, distributable dependency provenance and licensing, sustained ARM performance and memory testing.
- Known shared Java stderr ZipCoder MALFORMED exception; source game/session unknown, no reproducible functional failure reported. New scanner rejects malformed UTF-8 ZIP names, but that is not a repair of every old JAR.

No private ROMs, saves, user logs or third-party runtime binaries belong in Git. The experimental branch remains draft; no merge/release implied.
