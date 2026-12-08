#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
UPSTREAM=$1
OUT=$2
PIN=52b25f75824d247c23e352625be45157bfe87620
test "$(git -C "$UPSTREAM" rev-parse HEAD)" = "$PIN"
# Pin the header itself even if the upstream worktree is dirty.
test "$(git hash-object "$UPSTREAM/src/libretro/libretro.h")" = 5c4ed3d1eae5b2c474b72ec636316fbd293429a2
mkdir "$OUT"
cc -std=c99 -Wall -Wextra -Werror -O2 -fPIC -shared \
  -I"$UPSTREAM/src/libretro" "$ROOT/audio/pcm-bridge/probe.c" \
  -o "$OUT/pcm01_libretro.so"
cc -std=c99 -Wall -Wextra -Werror -O2 \
  -I"$UPSTREAM/src/libretro" "$ROOT/audio/pcm-bridge/host_test.c" \
  "$OUT/pcm01_libretro.so" -Wl,-rpath,"$(realpath "$OUT")" \
  -o "$OUT/host_test"
"$OUT/host_test"
