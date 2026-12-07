#!/usr/bin/env bash
# Host only; new disposable directories, original MMAPI MIDI MIDlet.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$(realpath "$1")"
OUT="$2"
MODE=mixed
FIXTURE="${3:-ImaSmoke}"
case "$FIXTURE" in
  ImaSmoke) CFLAG=;;
  StereoImaSmoke) CFLAG=-DPCM03_STEREO_IMA;;
  *) exit 2;;
esac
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
    "$ROOT/audio/pcm-bridge/ima-integration/$FIXTURE.java"
cat > "$OUT/manifest.mf" <<MANIFEST
Manifest-Version: 1.0
MIDlet-Name: $FIXTURE
MIDlet-Vendor: RG35XX-Test
MIDlet-Version: 1.0.0
MIDlet-1: $FIXTURE, , $FIXTURE
MicroEdition-Configuration: CLDC-1.1
MicroEdition-Profile: MIDP-2.0

MANIFEST
jar cfm "$OUT/$FIXTURE.jar" "$OUT/manifest.mf" -C "$OUT/classes" .
cc $CFLAG -std=c99 -O2 -Wall -Wextra -Werror -I"$NATIVE" \
    "$ROOT/audio/pcm-bridge/ima-integration/ima_smoke.c" \
    "$CORE" -Wl,-rpath,"$NATIVE" -lm -o "$OUT/core_smoke"
# timeout signals the test process group, including its Java child.
set +e
(cd "$OUT" && timeout --kill-after=5s 45s ./core_smoke "$OUT/system" "$OUT/saves" "$OUT/$FIXTURE.jar") >"$OUT/run.log" 2>&1
rc=$?
cat "$OUT/run.log"
set -e
LOG="$OUT/system/freej2me_system/FreeJ2ME.log"
if [[ -f "$LOG" ]]; then
    echo "=== FreeJ2ME log ($MODE) ==="
    tail -n 150 "$LOG"
fi
if [[ "$rc" == 0 ]]; then
    grep -q PCM03_IMA_STARTED "$OUT/run.log"
    grep -q PCM03_IMA_LOOP_END_PASS "$OUT/run.log"
    test "$(grep -c PCM03_IMA_END_EVENT "$OUT/run.log")" = 2
    if grep -q PCM03_MIDLET_ERROR "$OUT/run.log"; then exit 1; fi
fi
exit "$rc"
