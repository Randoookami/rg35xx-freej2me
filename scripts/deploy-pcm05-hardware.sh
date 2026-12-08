#!/usr/bin/env bash
# Explicit user-run isolated TF2 install. Uses existing Windows ADB from WSL.
set -euo pipefail
[[ $# == 1 ]] || exit 2
STAGE="$(realpath "$1")"
ADB="/mnt/c/Users/nikch/AppData/Local/Android/platform-tools/adb.exe"
BASE=/mnt/SDCARD/J2ME/pcm05-hardware-01
PORTS=/mnt/SDCARD/Roms/PORTS
cd "$STAGE"
sha256sum -c SHA256SUMS
"$ADB" shell '
set -e
test -f /mnt/SDCARD/Roms/JAVA/Bounce.jar
test -f "/mnt/SDCARD/Roms/JAVA/Diamond Rush.jar"
test -f /mnt/SDCARD/J2ME/runtime/java8/jre/bin/java
test -f /mnt/SDCARD/J2ME/runtime/glibc/lib/ld-linux-armhf.so.3
test -f /mnt/mmc/CFW/retroarch/retroarch
test -d /mnt/SDCARD/Roms/PORTS
test ! -e /mnt/SDCARD/J2ME/pcm05-hardware-01
test ! -e /mnt/SDCARD/Roms/PORTS/J2ME_PCM05_bounce.sh
test ! -e /mnt/SDCARD/Roms/PORTS/J2ME_PCM05_diamond_rush.sh
echo PCM05_DEVICE_PREFLIGHT_OK
' | tr -d '\r' | grep -x PCM05_DEVICE_PREFLIGHT_OK
"$ADB" shell "mkdir '$BASE'"
# Directories including empty runtime folders, no writes to other namespaces.
while IFS= read -r -d '' dir; do
    "$ADB" shell "mkdir '$BASE/$dir'"
done < <(cd J2ME/pcm05-hardware-01 && find . -mindepth 1 -type d -printf '%P\0' | sort -z)
CHECK="$(mktemp -d "$HOME/pcm05-pullcheck-XXXXXX")"
# Verify each new file by roundtrip pull; publish PORTS shortcuts last.
while IFS= read -r -d '' file; do
    rel="J2ME/pcm05-hardware-01/$file"
    dst="$BASE/$file"
    "$ADB" push "$(wslpath -w "$STAGE/$rel")" "$dst"
    "$ADB" pull "$dst" "$(wslpath -w "$CHECK/checkfile")"
    cmp "$rel" "$CHECK/checkfile"
done < <(cd J2ME/pcm05-hardware-01 && find . -type f -printf '%P\0' | sort -z)
for f in J2ME_PCM05_bounce.sh J2ME_PCM05_diamond_rush.sh; do
    "$ADB" shell "test ! -e '$PORTS/$f' && echo NEW_PORT" | tr -d '\r' | grep -x NEW_PORT
    "$ADB" push "$(wslpath -w "$STAGE/Roms/PORTS/$f")" "$PORTS/$f"
    "$ADB" pull "$PORTS/$f" "$(wslpath -w "$CHECK/checkfile")"
    cmp "Roms/PORTS/$f" "$CHECK/checkfile"
done
"$ADB" shell sync
echo PCM05_DEPLOY_GATE=PASS
echo "Readback comparison passed. No existing files replaced."
