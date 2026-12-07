#!/usr/bin/env bash
# Host only; new disposable directories, original synthetic MIDlet.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$(realpath "$1")"
OUT="$2"
SCENARIO="$3"
MODE="${4:-}"
[[ "$SCENARIO" == repeat || "$SCENARIO" == reset ]]
[[ -z "$MODE" || "$MODE" == baseline ]]
mkdir "$OUT"
OUT="$(realpath "$OUT")"
NATIVE="$SRC/src/libretro"
JAR="$SRC/build/freej2me_plus-lr.jar"
CORE="$NATIVE/freej2me_plus_libretro.so"
mkdir -p "$OUT/system/freej2me_plus_runtime/linux-x64/bin" "$OUT/saves" "$OUT/classes"
BIN="$OUT/system/freej2me_plus_runtime/linux-x64/bin"
cp "$JAR" "$BIN/freej2me_plus-lr.jar"
cat > "$BIN/java" <<'WRAPPER'
#!/bin/sh
test "$1" = "-jar" || exit 2
ENC="$2"
JAR="$3"
shift 3
exec java -Xms16m -Xmx96m -Djava.awt.headless=true "$ENC" -jar "$JAR" "$@"
WRAPPER
chmod 755 "$BIN/java"
javac -source 8 -target 8 -cp "$JAR" -d "$OUT/classes" \
    "$ROOT/audio/pcm-bridge/integration/PcmSmoke.java"
cat > "$OUT/manifest.mf" <<'MANIFEST'
Manifest-Version: 1.0
MIDlet-Name: PcmSmoke
MIDlet-Vendor: RG35XX-Test
MIDlet-Version: 1.0.0
MIDlet-1: PcmSmoke, , PcmSmoke
MicroEdition-Configuration: CLDC-1.1
MicroEdition-Profile: MIDP-2.0

MANIFEST
jar cfm "$OUT/PcmSmoke.jar" "$OUT/manifest.mf" -C "$OUT/classes" .
cc -std=c99 -O2 -Wall -Wextra -Werror -I"$NATIVE" \
    "$ROOT/audio/pcm-bridge/qualification/lifecycle.c" \
    "$CORE" -Wl,-rpath,"$NATIVE" -o "$OUT/core_smoke"
# timeout signals the test process group, including its Java child.
set +e
(cd "$OUT" && timeout --kill-after=5s 90s ./core_smoke "$OUT/system" "$OUT/saves" "$OUT/PcmSmoke.jar" "$SCENARIO" ${MODE:+"$MODE"})
rc=$?
set -e
LOG="$OUT/system/freej2me_system/FreeJ2ME.log"
if [[ -f "$LOG" ]]; then
    echo "=== FreeJ2ME log ($MODE) ==="
    tail -n 150 "$LOG"
fi
exit "$rc"
