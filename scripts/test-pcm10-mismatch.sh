#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NATIVE_REF="$(realpath "$1")"
JAVA_REF="$(realpath "$2")"
CANDIDATE="$(realpath "$3")"
OUT="$4"
mkdir "$OUT"
OUT="$(realpath "$OUT")"
for MODE in new-core-old-jar old-core-new-jar; do
    if [[ "$MODE" == new-core-old-jar ]]; then
        SRC="$CANDIDATE"
        JAR="$JAVA_REF/build/freej2me_plus-lr.jar"
    else
        SRC="$NATIVE_REF"
        JAR="$CANDIDATE/build/freej2me_plus-lr.jar"
    fi
    DIR="$OUT/$MODE"
    BIN="$DIR/system/freej2me_plus_runtime/linux-x64/bin"
    mkdir -p "$BIN" "$DIR/saves"
    cp "$JAR" "$BIN/freej2me_plus-lr.jar"
    cat >"$BIN/java" <<'WRAPPER'
#!/bin/sh
test "$1" = "-jar" || exit 2
ENC="$2"
JAR="$3"
shift 3
export FREEJ2ME_PCM03_MODE=mixed
exec java -Xms16m -Xmx96m -Djava.awt.headless=true "$ENC" -jar "$JAR" "$@"
WRAPPER
    chmod 755 "$BIN/java"
    touch "$DIR/not-loaded.jar"
    NATIVE="$SRC/src/libretro"
    cc -std=c99 -O2 -Wall -Wextra -Werror -I"$NATIVE" \
        "$ROOT/video/pcm10/mismatch_smoke.c" "$NATIVE/freej2me_plus_libretro.so" \
        -Wl,-rpath,"$NATIVE" -lm -o "$DIR/mismatch"
    set +e
    (cd "$DIR" && timeout --kill-after=5s 40s ./mismatch "$DIR/system" "$DIR/saves" "$DIR/not-loaded.jar") >"$DIR/run.log" 2>&1
    rc=$?
    set -e
    cat "$DIR/run.log"
    test "$rc" = 0
    grep -x PCM10_MISMATCH_GATE=PASS "$DIR/run.log"
    if [[ "$MODE" == new-core-old-jar ]]; then
        grep -F 'PCM10 incompatible or missing Java readiness' "$DIR/run.log"
    else
        grep -F 'PCM10 incompatible native protocol' "$DIR/run.log"
    fi
    echo "PCM10_PAIR_REJECTION=PASS $MODE"
done
