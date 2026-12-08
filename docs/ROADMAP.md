# Roadmap / known issues

## Current development baseline (2026-12-08)

PCM11 on the original RG35XX / GarlicOS 1.4.9 is accepted for ongoing development in draft PR #14; main remains the historical baseline. See [PCM11 guide](PCM11_UNIVERSAL.md) and [compatibility](COMPATIBILITY.md) for exact evidence and limitations.

| Gate | Status |
| --- | --- |
| PCM11.1 accepted artifacts and independent snapshot | PASS |
| PCM11.2 universal stage | PASS, eight games / 85 files |
| PCM11.3 verified deployment | PASS |
| PCM11.4 initial hardware qualification | PASS, eight launch/exit logs, user-confirmed settings persistence |
| PCM11.5 backup and shortcut archival | PASS, 14 archived / eight retained |
| PCM11.6 incremental library | Host CI and physical dry run PASS; subsequent positive group feedback, install/readback and repeat scan log outstanding |
| PCM11.7 documentation/release | Documentation update underway; no release yet |

Audio issue [#3](https://github.com/Randoookami/rg35xx-freej2me/issues/3) has an accepted development solution (PCM06 software audio preserved through PCM11), not exhaustive codec compatibility or merged resolution. PCM08/09 diagnostics did not justify further tuning; PCM10 direct RGB565LE and startup budget are accepted. Freeze the pair unless a reproducible cross-game defect warrants a separate experiment.

## Priorities

1. **Library qualification:** collect per-title launch, full/demo identity, gameplay, audio, exit and RMS persistence; verify expanded-library installation/readback and repeat scan with no additions. Prefer profiles to per-game source patches.
2. **Controls and text entry:** verify D-pad, numeric keypad, *, #, soft keys and name input. Separate core options from frontend remaps; current launcher disables auto remaps/overrides, so do not assume remap persistence. Establish a TF2-only approach if required.
3. **Library usability:** persistent SHA-256 catalog, interruption-safe recovery, broader safe filenames, optional on-console scanner. Current WSL/ADB tool already adds profiles without replacing existing settings.
4. **Release and recovery:** clean-card install and restore, provenance/licensing for runtime dependencies, pinned build and documented upgrade path. No bundled commercial games/private saves. Keep main unchanged until review.
5. **Performance and reliability:** measure sustained ARM frame rates, audio underruns, latency, CPU/RSS and repeated lifecycle; subjective improvements and host benchmarks do not replace hardware metrics. Monitor FAT32 integrity.
6. **Other open issues:** [#11](https://github.com/Randoookami/rg35xx-freej2me/issues/11) safe profile updates beyond ordinary RetroArch options; [#5](https://github.com/Randoookami/rg35xx-freej2me/issues/5) GarlicOS Recent/history and unsupported savestates. Investigate unattributed ZIP-name MALFORMED only with reproducible impact.

## Safety

Preserve accepted binary pair, user settings, RMS, TF1 and rollback copies. Use additive dry runs and hash verification; do not reapply one-time migration/archive tools to a completed install. No per-game emulator changes merely to fit a specific JAR.

---

## Historical roadmap (2026-11-22; superseded priorities)

## Hardware-verified baseline (2026-11-22)

- Target: **original RG35XX**, GarlicOS 1.4.9, TF1 left unchanged; J2ME runtime, launcher scripts and user-provided ROMs on FAT32 TF2.
- Emulator: pinned FreeJ2ME-Plus 1.53, ARM32 uClibc libretro core with RGB565 video conversion; separate ARMHF Zulu Java 8 and private glibc.
- Paired Java + native `0xFD` MIDlet shutdown protocol returns to GarlicOS from tested in-game Exit menus; `load_dummy_on_core_shutdown = "false"` is TF2-only.
- Automatic per-JAR core options and correct image proportions work using `video_dingux_ipu_keep_aspect = "true"` in per-game launcher configs, without globally disabling overrides.
- RMS/in-game progress persisted through a full reboot for **Bounce and Diamond Rush**. This is **not** libretro savestate support.
- One shared Universal Launcher `dispatch.sh` works with generated GarlicOS PORTS shortcuts. An additive-only installer adds new JARs without rewriting tested files ([PR #10](https://github.com/Randoookami/rg35xx-freej2me/pull/10), merged).
- Six user-supplied JAR entries launched with tested virtual phone sizes: Bounce 128×128; Diamond Rush 176×208; Bounce Tales 240×320; Tower Bloxx 240×320; The Sims Bowling **360×360**; James Camerons Avatar 240×320 (**photo demo only**). Sims 360×360 persists after relaunch and full console reboot.
- The additive generator's latest **8/8** Python unit tests passed on the developer's WSL host. No project-wide CI workflow is present. No downloadable end-user release is validated.
- **Sound Off / Backlight Disabled** remains the tested default; reported performance is subjective, not benchmarked.

## Next priorities

1. **Audio / MIDI — open [#3](https://github.com/Randoookami/rg35xx-freej2me/issues/3).** Reproduce the recorded `Manager.retrieveAvailableSynthIndex` / `MIDIPlayer` / Nokia Sound error, inspect soundfont/synthesizer and Java/native output paths, and test isolated opt-in audio configurations. Preserve the silent baseline and avoid game-specific emulator patches.
2. **Gamepad / phone keypad mapping.** Validate D-pad, 0–9, *, #, left/right soft keys and hotkeys; keep per-game remaps separate from core options.
3. **Performance and reliability.** Measure actual new game frames, audio overhead, input latency, CPU/memory use, extended runs and FAT32 integrity; do not mistake frontend refresh rate for game FPS.
4. **Safe update of installed game profiles — [#11](https://github.com/Randoookami/rg35xx-freej2me/issues/11).** Existing no-overwrite additive installer only adds new entries. Determine the active `.opt` file precedence, then design backup-first targeted updates and rollback without touching current working TF2 settings.
5. **GarlicOS Recent behavior — open [#5](https://github.com/Randoookami/rg35xx-freej2me/issues/5).** `X` does not remove J2ME items from Recent; unsupported libretro savestates are separate from working RMS saves.
6. **Reproducible packaging and CI.** Keep source revision pinned; automate offline Python host tests; review third-party licenses and provenance before distributing any JDK/glibc/core/JAR binaries. Keep games, private saves and vendor assets out of Git.
7. **Wider compatibility tests.** A successful launch is not proof of full gameplay or save compatibility. Do not infer a game's resolution merely from its filename; prefer validated declarative profile overrides.

## Development safety

- Do not patch FreeJ2ME C/Java for each individual game when a profile suffices.
- Preserve the tested core/JAR pair, shared dispatcher, RMS saves and TF1. Test changes using isolated TF2-only paths and host-only staging directories.
- **Never reapply the 16-file PR #10 additive install onto existing destinations.** It intentionally refuses overwriting installed entries. The existing Sims profile works at 360×360 and persists after reboot.
- Archived experiment documents preserve early FAIL and untested stages as development history; treat later dated hardware outcomes and this roadmap as the current status.
