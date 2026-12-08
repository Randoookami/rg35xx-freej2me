#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NATIVE_REF="$(realpath "$1")"
JAVA_REF="$(realpath "$2")"
CANDIDATE="$(realpath "$3")"
OUT="$4"
mkdir "$OUT"
OUT="$(realpath "$OUT")"
mkdir "$OUT/classes"
javac -source 8 -target 8 -cp "$CANDIDATE/build/freej2me_plus-lr.jar" -d "$OUT/classes" "$ROOT/video/pcm10/VideoSmoke.java"
cat >"$OUT/manifest.mf" <<'MANIFEST'
Manifest-Version: 1.0
MIDlet-Name: VideoSmoke
MIDlet-Vendor: RG35XX-Test
MIDlet-Version: 1.0
MIDlet-1: VideoSmoke, , VideoSmoke
MicroEdition-Configuration: CLDC-1.1
MicroEdition-Profile: MIDP-2.0

MANIFEST
jar cfm "$OUT/VideoSmoke.jar" "$OUT/manifest.mf" -C "$OUT/classes" .
for KIND in old new; do
    if [[ "$KIND" == old ]]; then SRC="$NATIVE_REF"; else SRC="$CANDIDATE"; fi
    NATIVE="$SRC/src/libretro"
    cc -std=c99 -O2 -Wall -Wextra -Werror -I"$NATIVE" \
        "$ROOT/video/pcm10/video_smoke.c" "$NATIVE/freej2me_plus_libretro.so" \
        -Wl,-rpath,"$NATIVE" -lm -o "$OUT/smoke-$KIND"
done
run_test() {
    local kind="$1" name="$2" dir="$OUT/$2" jar
    shift 2
    if [[ "$kind" == old ]]; then jar="$JAVA_REF/build/freej2me_plus-lr.jar"; else jar="$CANDIDATE/build/freej2me_plus-lr.jar"; fi
    local bin="$dir/system/freej2me_plus_runtime/linux-x64/bin"
    mkdir -p "$bin" "$dir/saves"
    cp "$jar" "$bin/freej2me_plus-lr.jar"
    cat >"$bin/java" <<'WRAPPER'
#!/bin/sh
test "$1" = "-jar" || exit 2
ENC="$2"
JAR="$3"
shift 3
export FREEJ2ME_PCM03_MODE=mixed
exec java -Xms16m -Xmx96m -Djava.awt.headless=true "$ENC" -jar "$JAR" "$@"
WRAPPER
    chmod 755 "$bin/java"
    echo "PCM10_TEST $name"
    set +e
    (cd "$dir" && timeout --kill-after=5s 50s "$OUT/smoke-$kind" "$dir/system" "$dir/saves" "$OUT/VideoSmoke.jar" "$@") >"$dir/run.log" 2>&1
    local rc=$?
    set -e
    cat "$dir/run.log"
    test "$rc" = 0
    grep -x PCM10_VIDEO_SMOKE_EXIT=PASS "$dir/run.log"
}
run_test new geometry geometry
grep -x PCM10_RUNTIME_GEOMETRY_POINTER_RESET_GATE=PASS "$OUT/geometry/run.log"
for SIZE in 128x128 360x360; do
    for ENTRY in old-1 new-1 new-2 old-2; do
        run_test "${ENTRY%-*}" "$SIZE-$ENTRY" timing "$SIZE"
    done
done
for SIZE in 128x128 360x360; do
    for ENTRY in old-1 new-1 new-2 old-2; do
        echo "$ENTRY $(grep '^PCM10_TIMING ' "$OUT/$SIZE-$ENTRY/run.log")"
    done
done
echo PCM10_RUNTIME_TIMING_GATE=PASS
