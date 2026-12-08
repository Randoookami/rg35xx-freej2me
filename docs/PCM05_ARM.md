# PCM05A — original RG35XX target build

Host functional qualification accepted at 4e3dc6f, all 14 CI runs green. Both live RetroArch captures passed (-10.07/-9.97 dB, mute peak zero, restore -0.09/+0.13 dB, 1437/1439 and 1422/1424 blocks, 0 errors, clean exit). This is not target evidence.

Do not conflate the native core's proven ARM EABI5 soft-float uClibc ABI with separate Zulu ARMHF glibc Java process. Use the existing local rg35xx-toolchain-cmake:latest GCC 7.3.0 image (see BUILD.md), not generic Debian arm-linux-gnueabihf-gcc. It is not published; assistant/CI cannot access it. Local build script records exact Docker IDs and commit pins, uses no native image download and network-disabled native container. Java container uses Java 8 and installs Ant only if needed, inside disposable container. Both images must already exist locally; no automatic pull. If absent, report error rather than substitute a different native toolchain.

Build from clean experiment checkout and separate upstream pin. Output below WSL HOME only, new directory. Full accepted PCM03 IMA/mixed overlay plus PCM04 lifecycle repair; no host diagnostic exports or unload logs. Static gate requires original ELF32 little-endian ARM EABI5 soft-float, libc.so.0 only, required libretro exports, Java class majors <=52. A new dependency (e.g. librt) is a failed gate pending target verification, not auto-accepted. GervillProbe.jar included for later Zulu runtime gate; Java 8 build container runs it on host only. No TF1/TF2 writes, no existing JAR/core replacements or ADB commands. No packaging/deployment yet.

Example:
    bash scripts/build-pcm05-arm.sh /path/to/pinned/freej2me-plus "$HOME/pcm05-arm-01"

Return build.log and SHA256SUMS (if successful). Do not copy artifacts onto device yet. Next: verify actual Zulu runtime with read-only ADB inspection and explicitly approved isolated probe deployment. Actual native dynamic loading, ARM timing, RSS, physical volume, games and saves all remain open. Existing dmix stays fallback.
