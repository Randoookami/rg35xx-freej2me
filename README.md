# FreeJ2ME-Plus on the original RG35XX

An **experimental community port** of [FreeJ2ME-Plus](https://github.com/TASEmulators/freej2me-plus) for the **original Anbernic RG35XX** running **GarlicOS 1.4.9** (not RG35XX Plus/H/2024 or GarlicOS 2.x).

This project is **unofficial** and is not affiliated with the upstream emulator authors, Anbernic, or GarlicOS.

**Full ChatGPT-assisted development project.** Project architecture, source-code modifications, troubleshooting, build workflows and documentation have been developed with substantial assistance from OpenAI ChatGPT. **[Randoookami](https://github.com/Randoookami)** owns the project, executes builds, performs hands-on RG35XX hardware testing, supplies technical feedback, and validates results. See [Development credits](docs/DEVELOPMENT_CREDITS.md) for the detailed roles and attribution.


> **Status (2026-12-08): hardware-qualified PCM11 development package in draft [PR #14](https://github.com/Randoookami/rg35xx-freej2me/pull/14).** Eight original JAR entries have verified launch/normal exit logs; sound, physical volume control and per-game option persistence have been reported working. Eight further JARs were scanned (seven initially accepted; ampersand support added for the eighth); the tester subsequently reports good overall gameplay with input/keypad caveats and some demos. This is not exhaustive compatibility or a plug-and-play release. Main remains the earlier silent baseline until review/merge.

## Verified configuration

| Component | Configuration |
| --- | --- |
| Device | Original Anbernic RG35XX, ARMv7 Cortex-A9 |
| OS | GarlicOS 1.4.9; Linux 3.10.37 |
| Emulator | FreeJ2ME-Plus 1.53, upstream `52b25f75824d247c23e352625be45157bfe87620` |
| Native core | ARM32 EABI5 soft-float/uClibc; paired direct RGB565LE video |
| Java | Azul Zulu OpenJDK 8u512 ARMHF, private Debian 11 glibc 2.31 |
| Audio | Software Gervill MIDI, PCM WAV and tested IMA; S16LE stereo 44100 Hz through libretro |
| Storage | TF2-only runtime, per-game options, launcher, RMS; stock TF1 firmware retained |
| Current namespace | `J2ME/pcm11-universal-v1`; `Roms/JAVA`; `Roms/PORTS/J2ME_PCM11_*.sh` |

## Start here

- [PCM11 user/developer guide](docs/PCM11_UNIVERSAL.md) — accepted binary hashes, layout, migration, safe library expansion, controls and recovery boundaries.
- [Compatibility report](docs/COMPATIBILITY.md) — variant-specific evidence; demos are not full games.
- [Roadmap](docs/ROADMAP.md) — remaining release gates.
- [Build notes](docs/BUILD.md) and [architecture](docs/ARCHITECTURE.md) — ABI split, historical recipe and current build provenance.

For an already verified PCM11 installation, copy legal game JARs to TF2 `Roms/JAVA`, then run `scripts/pcm11-library.py` from WSL using Windows ADB and the accepted local stage. The default scan is read-only; explicit apply adds only missing profiles and shortcuts. No rebuild for each game. See the guide for commands. This is not a fresh-card installer.

## Known limitations

- Initial 240×320 profile is a fallback, not detected resolution. Adjust each variant in RetroArch; 60 FPS is a limit, not measured game FPS.
- Phone numeric keys, soft keys and text entry may need individual settings; frontend remap persistence is separate from verified core-option persistence.
- MIDI/WAV audio and normal exit work in tested cases; broader codec, prolonged gameplay and abnormal exit compatibility remain open.
- RMS works in historical reboot tests for Bounce and Diamond Rush; PCM11 migrated and preserves RMS files, but not all new games have verified progress persistence. Libretro savestates are not supported.
- One shared Java stderr capture contains a ZIP-name `MALFORMED` exception without an identified game/session. No reproducible functional failure established.
- TF2 FAT32 integrity, clean-card installation, full restoration, measured ARM resource use and distribution licensing remain release gates.
- The current library manager requires WSL/ADB; Unicode filenames, persistent catalog and autonomous console scan remain unimplemented.

## Historical development

- [MIDlet exit](docs/MIDLET_EXIT_EXPERIMENT.md), [game profiles/aspect](docs/GAME_PROFILES_EXPERIMENT.md), [Universal Launcher](docs/UNIVERSAL_LAUNCHER_EXPERIMENT.md) — earlier silent-baseline experiments.
- [PCM audio bridge](docs/PCM_AUDIO_BRIDGE.md), [PCM06 WAV](docs/PCM06_WAV.md), [PCM10 startup probe](docs/PCM10_STARTUP_PROBE.md) — development evidence.
- [Development credits](docs/DEVELOPMENT_CREDITS.md) and [third-party software](docs/THIRD_PARTY.md).

This repository tracks **RG35XX-specific patches and integration materials** rather than copying an entire upstream checkout. Get the unmodified emulator from the [upstream repository](https://github.com/TASEmulators/freej2me-plus) at the pinned commit.

**No commercial J2ME game JARs, proprietary assets, user saves, or third-party JDK/glibc binary bundles are included.** Provide legally obtained game files yourself.

## Credits and license

FreeJ2ME-Plus originated with David Richardson (Recompile) and collaborators, and is maintained by the [TAS Emulators / FreeJ2ME-Plus project](https://github.com/TASEmulators/freej2me-plus). This port builds on their work. Upstream FreeJ2ME code is **GPL-3.0-or-later**; see [LICENSE](LICENSE) for the upstream copyright, ObjectWeb ASM notice, and GPL terms. See [third-party notes](docs/THIRD_PARTY.md) before distributing binaries.

The RGB565 adaptation and launch integration are community port modifications; they are not changes already present upstream.

**Development attribution:** This RG35XX port is a **full ChatGPT-assisted project**, coordinated through user–AI collaboration. ChatGPT has been the primary development assistant; [Randoookami](https://github.com/Randoookami) is the project owner, practical builder, hardware tester and final validator. The original FreeJ2ME-Plus authors retain credit for their upstream work.
