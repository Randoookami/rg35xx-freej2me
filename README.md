# FreeJ2ME-Plus on the original RG35XX

An **experimental community port** of [FreeJ2ME-Plus](https://github.com/TASEmulators/freej2me-plus) for the **original Anbernic RG35XX** running **GarlicOS 1.4.9** (not RG35XX Plus/H/2024 or GarlicOS 2.x).

This project is **unofficial** and is not affiliated with the upstream emulator authors, Anbernic, or GarlicOS.

**Full ChatGPT-assisted development project.** Project architecture, source-code modifications, troubleshooting, build workflows and documentation have been developed with substantial assistance from OpenAI ChatGPT. **[Randoookami](https://github.com/Randoookami)** owns the project, executes builds, performs hands-on RG35XX hardware testing, supplies technical feedback, and validates results. See [Development credits](docs/DEVELOPMENT_CREDITS.md) for the detailed roles and attribution.


> **Status (2026-11-22): working hardware-tested proof of concept, not yet a plug-and-play release.** Six supplied JAR entries launch through the Universal Launcher with verified virtual phone resolutions (one Avatar-named JAR is a **photo demo**, not a playable Avatar game). The first two games have stronger gameplay, exit and RMS-save verification. Sound remains disabled in the default profiles. Separate December 7 audio experiments demonstrated Java Sound and dmix in five games; native gain/mute, packaging, controls and long-session performance remain open.

## Verified on hardware

| Component | Verified configuration |
| --- | --- |
| Device | Original Anbernic RG35XX, ARMv7 Cortex-A9 |
| OS | Stock GarlicOS 1.4.9; Linux 3.10.37 |
| Emulator | FreeJ2ME-Plus 1.53, upstream commit `52b25f75824d247c23e352625be45157bfe87620` |
| Libretro core | ARM32 EABI5 soft-float/uClibc, output converted to RGB565 |
| Java process | Azul Zulu OpenJDK 8u512, ARM hard-float, with separate Debian 11 glibc 2.31 |
| Storage | TF1: untouched GarlicOS; TF2: FAT32, runtime, scripts, game files, logs and saves |
| Bounce | Playable; observed phone resolution **128×128** |
| Diamond Rush | Playable intro; observed phone resolution **176×208** |

The initial two games were tested with **Virtual Phone Sound: Off** and **LCD Backlight Color: Disabled**; generated additional profiles also default to these settings. These resolutions describe specific supplied JAR variants, not every release of each game. FPS has **not** been objectively benchmarked.

## How it works

```text
GarlicOS 1.4.9 / RetroArch (TF1; not modified)
    |
    +-- FreeJ2ME-Plus libretro core (ARM32/uClibc, RGB565; TF2)
           |
           +-- Java wrapper + FreeJ2ME-Plus libretro JAR (TF2)
                   |
                   +-- Zulu Java 8 ARMHF + private glibc loader (TF2)
                           |
                           +-- user-supplied J2ME game .jar
```

## Known limitations

- **Audio is opt-in experimental:** private ALSA + dmix at 44100 Hz restored MIDI and PCM in five tested games. Native RetroArch volume/mute are bypassed; minor artifacts and AMR-NB limitations remain. The default silent profiles are unchanged. See [Audio dmix baseline](docs/AUDIO_DMIX_BASELINE.md).
- **Game-menu exit:** the optional Java + native `0xFD` handshake was tested successfully in Bounce and Diamond Rush, returning directly to GarlicOS with `load_dummy_on_core_shutdown = "false"` in the TF2-only RetroArch configuration. The older launchers still use the original exit behavior; the modified JAR and core must be installed as a pair.
- **Per-game resolution and display aspect:** automatic profiles work for Bounce (128×128), Diamond Rush (176×208), Bounce Tales (240×320), Tower Bloxx (240×320), The Sims Bowling (360×360) and the Avatar-named photo demo (240×320). The specific Sims 360×360 setting persists after a full console reboot. The GarlicOS/Dingux frontend needs `video_dingux_ipu_keep_aspect = "true"` in each launcher config; `video_force_aspect` alone was insufficient. Broader JAR compatibility remains untested.
- **In-game save persistence** was verified for Bounce and Diamond Rush across launches and a console reboot. **Libretro save states are not supported**, so the GarlicOS `Recent` menu displays its built-in unsupported-save-state message. Its `X` history-removal behavior is also under investigation.
- **Universal J2ME Launcher:** one shared POSIX-shell dispatcher plus generated PORTS shortcuts works for all six tested JAR entries. The additive installer from merged [PR #10](https://github.com/Randoookami/rg35xx-freej2me/pull/10) installs new profiles only (8/8 WSL host tests reported PASS); it deliberately **cannot update existing files**. All four additional entries return to GarlicOS. Broader gameplay and new-game RMS persistence remain incompletely verified; separate audio experiments are documented independently. Updating existing profiles safely is tracked in [#11](https://github.com/Randoookami/rg35xx-freej2me/issues/11).
- **Gamepad mapping** and performance tuning need further validation.
- **TF2 FAT32 integrity** should be monitored: filesystem corruption was encountered during development; its cause has not been established.
- No supported installer or tested downloadable release bundle is available yet.

## Source, builds, and installation

- [Audio dmix baseline](docs/AUDIO_DMIX_BASELINE.md) — hardware evidence, reproducibility checkpoint and bridge feasibility gates.
- [Build notes](docs/BUILD.md) — source pin and native cross-build recipe.
- [Hardware architecture](docs/ARCHITECTURE.md) — how two ABIs and two C libraries coexist.
- [Compatibility report](docs/COMPATIBILITY.md) — observed game results.
- [Known issues and roadmap](docs/ROADMAP.md).
- [MIDlet exit integration and hardware test results](docs/MIDLET_EXIT_EXPERIMENT.md).
- [Per-game profiles and aspect test results](docs/GAME_PROFILES_EXPERIMENT.md).
- [Universal J2ME Launcher and hardware testing](docs/UNIVERSAL_LAUNCHER_EXPERIMENT.md).
- [Development credits and AI assistance](docs/DEVELOPMENT_CREDITS.md).
- [Third-party software and redistribution](docs/THIRD_PARTY.md).

This repository tracks **RG35XX-specific patches and integration materials** rather than copying an entire upstream checkout. Get the unmodified emulator from the [upstream repository](https://github.com/TASEmulators/freej2me-plus) at the pinned commit.

**No commercial J2ME game JARs, proprietary assets, user saves, or third-party JDK/glibc binary bundles are included.** Provide legally obtained game files yourself.

## Credits and license

FreeJ2ME-Plus originated with David Richardson (Recompile) and collaborators, and is maintained by the [TAS Emulators / FreeJ2ME-Plus project](https://github.com/TASEmulators/freej2me-plus). This port builds on their work. Upstream FreeJ2ME code is **GPL-3.0-or-later**; see [LICENSE](LICENSE) for the upstream copyright, ObjectWeb ASM notice, and GPL terms. See [third-party notes](docs/THIRD_PARTY.md) before distributing binaries.

The RGB565 adaptation and launch integration are community port modifications; they are not changes already present upstream.

**Development attribution:** This RG35XX port is a **full ChatGPT-assisted project**, coordinated through user–AI collaboration. ChatGPT has been the primary development assistant; [Randoookami](https://github.com/Randoookami) is the project owner, practical builder, hardware tester and final validator. The original FreeJ2ME-Plus authors retain credit for their upstream work.
