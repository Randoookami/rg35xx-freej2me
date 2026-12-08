#!/usr/bin/env bash
# Host only; new disposable directories, original MMAPI MIDI MIDlet.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$(realpath "$1")"
OUT="$2"
MODE=mixed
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
export FREEJ2ME_PCM03_MODE=mixed
exec java -Xms16m -Xmx96m -Djava.awt.headless=true "$ENC" -jar "$JAR" "$@"
WRAPPER
chmod 755 "$BIN/java"
javac -source 8 -target 8 -cp "$JAR" -d "$OUT/classes" \
    "$ROOT/audio/pcm-bridge/wav-integration/MixedSmoke.java"
cat > "$OUT/manifest.mf" <<'MANIFEST'
Manifest-Version: 1.0
MIDlet-Name: MixedSmoke
MIDlet-Vendor: RG35XX-Test
MIDlet-Version: 1.0.0
MIDlet-1: MixedSmoke, , MixedSmoke
MicroEdition-Configuration: CLDC-1.1
MicroEdition-Profile: MIDP-2.0

MANIFEST
jar cfm "$OUT/MixedSmoke.jar" "$OUT/manifest.mf" -C "$OUT/classes" .
cc -std=c99 -O2 -Wall -Wextra -Werror -I"$NATIVE" \
    "$ROOT/audio/pcm-bridge/wav-integration/mixed_smoke.c" \
    "$CORE" -Wl,-rpath,"$NATIVE" -lm -o "$OUT/core_smoke"
# timeout signals the test process group, including its Java child.
set +e
(cd "$OUT" && timeout --kill-after=5s 45s ./core_smoke "$OUT/system" "$OUT/saves" "$OUT/MixedSmoke.jar") >"$OUT/run.log" 2>&1
rc=$?
cat "$OUT/run.log"
set -e
LOG="$OUT/system/freej2me_system/FreeJ2ME.log"
if [[ -f "$LOG" ]]; then
    echo "=== FreeJ2ME log ($MODE) ==="
    tail -n 150 "$LOG"
fi
if [[ "$rc" == 0 ]]; then
    grep -q PCM03_MIDLET_STARTED "$OUT/run.log"
    grep -q PCM03_MIDLET_STOPPED_CLOSED "$OUT/run.log"
    grep -q PCM03_WAV_STARTED "$OUT/run.log"
    grep -q PCM03_WAV_LOOP_END_PASS "$OUT/run.log"
    test "$(grep -c PCM03_WAV_END_EVENT "$OUT/run.log")" = 2
    if grep -q PCM03_MIDLET_ERROR "$OUT/run.log"; then exit 1; fi
fi
exit "$rc"
