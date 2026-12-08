# FreeJ2ME-Plus on the original RG35XX

Play classic Java ME (J2ME) games on the **original Anbernic RG35XX running GarlicOS 1.4.9**, using a community port of [FreeJ2ME-Plus](https://github.com/TASEmulators/freej2me-plus).

**Unofficial project.** Not affiliated with Anbernic, GarlicOS or the upstream emulator authors. RG35XX Plus, H, 2024 and GarlicOS 2.x are not qualified.

> **Development status — 2026-12-08:** PCM11 is a working, hardware-tested development build with sound, direct RGB565LE video and persistent per-game core options. **No ready-to-install public release has been qualified yet.** The default branch contains the earlier silent baseline; the latest implementation and documentation are in the public [PCM11 development branch](https://github.com/Randoookami/rg35xx-freej2me/tree/experiment/pcm-audio-bridge-01) and draft [PR #14](https://github.com/Randoookami/rg35xx-freej2me/pull/14).

## What works

- Java ME games running through the stock GarlicOS RetroArch on the original RG35XX.
- Software MIDI and tested PCM/IMA WAV sound through libretro, with physical volume control.
- Direct RGB565LE video, aspect preservation and configurable virtual phone resolution.
- Normal MIDlet exit back to GarlicOS in tested variants.
- Individual game settings preserved across relaunch and console reboot.
- Shared launcher and additive JAR library manager via WSL/ADB, without rebuilding the emulator for each game.
- TF2-only deployment, with separate game saves and reversible archival of obsolete shortcuts.

## Hardware and compatibility

| Component | Tested configuration |
| --- | --- |
| Handheld | Original RG35XX, ARMv7 Cortex-A9 |
| Firmware | GarlicOS 1.4.9, Linux 3.10.37 |
| Emulator | FreeJ2ME-Plus 1.53, upstream commit `52b25f75824d247c23e352625be45157bfe87620` |
| Native core | ARM32 EABI5 soft-float / uClibc |
| Java | Azul Zulu OpenJDK 8u512 ARMHF, private Debian 11 glibc 2.31 |
| Audio | S16LE stereo 44100 Hz, software Gervill MIDI and tested WAV paths |
| Video | Paired direct RGB565LE transport |
| Storage | TF2: runtime, games, profiles, RMS and logs; TF1 firmware retained |

Eight initial JAR entries have recorded successful launch and normal exit logs. A further eight JARs were scanned, and the hardware tester reports good overall operation of the expanded library. Some entries are demos; phone keypad mapping and name entry can need per-game adjustments. Full per-title qualification and final expanded-library installation logs remain outstanding. Different JAR editions may behave differently.

Examples include Bounce (128×128), Diamond Rush (176×208), Bounce Tales (240×320) and The Sims Bowling (360×360), with sizes referring to the tested variants. The 240×320 default for unknown JARs is a starting point, not automatic resolution detection. A 60 FPS limit is not measured gameplay FPS.

See the [current compatibility report](https://github.com/Randoookami/rg35xx-freej2me/blob/experiment/pcm-audio-bridge-01/docs/COMPATIBILITY.md) for evidence and caveats.

## Get the current development source

The source and documentation are public. Developers and experienced testers can inspect or clone the active branch:

```bash
git clone --branch experiment/pcm-audio-bridge-01 https://github.com/Randoookami/rg35xx-freej2me.git
cd rg35xx-freej2me
```

**Cloning is not installation.** There is no validated clean-card setup or downloadable end-user bundle. The current migration tools require the earlier development environment, verified local artifacts and snapshots. Do not run them blindly on a fresh card. The library manager is intended for an already installed PCM11 environment and requires its accepted host stage and WSL/ADB.

- [PCM11 guide — architecture, artifacts, installation prerequisites and library workflow](https://github.com/Randoookami/rg35xx-freej2me/blob/experiment/pcm-audio-bridge-01/docs/PCM11_UNIVERSAL.md)
- [Build notes and provenance](https://github.com/Randoookami/rg35xx-freej2me/blob/experiment/pcm-audio-bridge-01/docs/BUILD.md)
- [Architecture and ABI boundaries](https://github.com/Randoookami/rg35xx-freej2me/blob/experiment/pcm-audio-bridge-01/docs/ARCHITECTURE.md)
- [Roadmap and release gates](https://github.com/Randoookami/rg35xx-freej2me/blob/experiment/pcm-audio-bridge-01/docs/ROADMAP.md)
- [Active development PR #14](https://github.com/Randoookami/rg35xx-freej2me/pull/14)

## Limitations and next steps

- Text entry, phone numeric keys, soft keys and frontend remap persistence need wider verification.
- RMS in-game saves and libretro save states are different; libretro save states are not supported. Expanded-library RMS persistence is not fully qualified.
- Wider codec compatibility, sustained ARM performance, abnormal exit recovery and FAT32 integrity remain under investigation.
- Clean-card installation, restoration, dependency licensing and redistribution review are release gates.
- On-console library scanning, Unicode filenames and a persistent game hash catalog are not implemented yet.

## Contributing

Hardware test reports, general compatibility fixes and reproducible build improvements are welcome. Please include the device/firmware version, exact port revision, JAR edition, resolution, audio, keypad/text-entry, normal exit and save observations. Distinguish demos from full games and report measured performance separately from subjective impressions.

Use [GitHub Issues](https://github.com/Randoookami/rg35xx-freej2me/issues) for reproducible problems. Do not upload commercial game JARs, proprietary assets or private saves. See [third-party software notes](https://github.com/Randoookami/rg35xx-freej2me/blob/experiment/pcm-audio-bridge-01/docs/THIRD_PARTY.md) before distributing binaries.

## Credits and license

FreeJ2ME-Plus originated with David Richardson (Recompile) and collaborators and is maintained by the [TAS Emulators / FreeJ2ME-Plus project](https://github.com/TASEmulators/freej2me-plus). Upstream FreeJ2ME code is **GPL-3.0-or-later**; see [LICENSE](LICENSE) for copyright and license terms, including the ObjectWeb ASM notice.

**Full ChatGPT-assisted development project.** [Randoookami](https://github.com/Randoookami) is the project owner, practical builder, hardware tester and final validator. OpenAI ChatGPT has provided substantial assistance with architecture, code, troubleshooting, CI and documentation. The original FreeJ2ME-Plus authors retain credit for their upstream work. See [Development credits](docs/DEVELOPMENT_CREDITS.md).

This repository contains RG35XX-specific patches and integration materials, not a complete copy of the upstream emulator. **No commercial J2ME game JARs, private saves or third-party JDK/glibc binary bundles are included.** Supply legally obtained games and runtime dependencies yourself.
