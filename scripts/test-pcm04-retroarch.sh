#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$(realpath "$1")"
mkdir "$2"
OUT="$(realpath "$2")"
JAR="$SRC/build/freej2me_plus-lr.jar"
mkdir "$OUT/classes"
javac -source 8 -target 8 -cp "$JAR" -d "$OUT/classes" "$ROOT/audio/pcm-bridge/qualification/FrontendSmoke.java"
cat >"$OUT/manifest.mf" <<'MANIFEST'
Manifest-Version: 1.0
MIDlet-Name: FrontendSmoke
MIDlet-Vendor: RG35XX-Test
MIDlet-Version: 1.0.0
MIDlet-1: FrontendSmoke, , FrontendSmoke
MicroEdition-Configuration: CLDC-1.1
MicroEdition-Profile: MIDP-2.0

MANIFEST
jar cfm "$OUT/FrontendSmoke.jar" "$OUT/manifest.mf" -C "$OUT/classes" .
python3 "$ROOT/scripts/test-pcm04-retroarch.py" "$SRC/src/libretro/freej2me_plus_libretro.so" "$JAR" "$OUT/FrontendSmoke.jar" "$OUT/capture"
