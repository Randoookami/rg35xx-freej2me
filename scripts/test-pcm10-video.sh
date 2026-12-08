#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
V="$ROOT/video/pcm10"
javac -source 8 -target 8 -d "$T" "$V/Rgb565.java" "$V/FrameFixture.java"
for MODE in fast portable; do
    FLAGS=()
    if [ "$MODE" = portable ]; then FLAGS+=(-U__BYTE_ORDER__); fi
    cc -std=c99 -O2 -Wall -Wextra -Werror "${FLAGS[@]}" \
        "$V/rgb565.c" "$V/test_rgb565.c" -o "$T/test-$MODE"
done
for SIZE in '3 2' '128 128' '176 208' '240 320' '360 360' '480 854' '854 480'; do
    read -r W H <<< "$SIZE"
    java -cp "$T" FrameFixture "$W" "$H" "$T/old" "$T/new"
    "$T/test-fast" "$W" "$H" "$T/old" "$T/new"
    "$T/test-portable" "$W" "$H" "$T/old" "$T/new"
done
echo PCM10_HOST_PIXEL_GATE=PASS
