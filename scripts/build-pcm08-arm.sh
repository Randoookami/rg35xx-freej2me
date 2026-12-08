#!/usr/bin/env bash
# WSL only: native diagnostics, exact accepted Java, no ADB or TF2 writes.
set -euo pipefail
[[ $# == 4 ]] || { echo "Usage: bash $0 PINNED_UPSTREAM ACCEPTED_CORE ACCEPTED_JAR NEW_OUTPUT"; exit 2; }
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
UPSTREAM="$(realpath -e "$1")"
OLD_CORE="$(realpath -e "$2")"
OLD_JAR="$(realpath -e "$3")"
OUT="$(realpath -m "$4")"
HOME_REAL="$(realpath "$HOME")"
PIN=52b25f75824d247c23e352625be45157bfe87620
NATIVE_BASE=e4b760bc216d8beb5c7acd0c618233ece9094a0f
CORE_HASH=26bf63483394bc89ddc380cf2f9101a52e856f69d43e267e162ad403f36a37b1
JAR_HASH=1c233f84551f3e141d80a04f71fd59e305d377144a971fe7325a58fbeb4ff9d9
[[ "$OUT" == "$HOME_REAL/"* && ! -e "$OUT" && -d "$(dirname "$OUT")" ]] || { echo "New output below Linux HOME required"; exit 2; }
[[ "$OUT" != /mnt/* && "$OUT" != /media/* && "$OUT" != /run/media/* ]]
[[ "$(git -C "$UPSTREAM" rev-parse HEAD)" == "$PIN" ]] || { echo "Wrong upstream pin"; exit 2; }
[[ -z "$(git -C "$ROOT" status --porcelain)" ]] || { echo "Clean project checkout required"; exit 2; }
[[ -f "$OLD_CORE" && -f "$OLD_JAR" ]]
printf '%s  %s\n' "$CORE_HASH" "$OLD_CORE" "$JAR_HASH" "$OLD_JAR" | sha256sum -c -
git -C "$ROOT" cat-file -e "$NATIVE_BASE^{commit}"
IMAGE="${TOOLCHAIN_IMAGE:-rg35xx-toolchain-cmake:latest}"
CROSS=/opt/miyoo/bin/arm-miyoo-linux-uclibcgnueabi-
NATIVE_ID="$(docker image inspect --format '{{.Id}}' "$IMAGE")"
mkdir "$OUT"
(
    echo "PORT_COMMIT=$(git -C "$ROOT" rev-parse HEAD)"
    echo "UPSTREAM_COMMIT=$PIN"
    echo "NATIVE_BASE=$NATIVE_BASE"
    echo "NATIVE_IMAGE=$NATIVE_ID"
    # Reconstruct the accepted native sources from the exact historical overlay.
    mkdir "$OUT/reference-overlay"
    git -C "$ROOT" archive "$NATIVE_BASE" | tar -x -C "$OUT/reference-overlay"
    python3 "$OUT/reference-overlay/scripts/apply-pcm03-ima.py" "$UPSTREAM" "$OUT/reference-source"
    python3 "$OUT/reference-overlay/scripts/apply-pcm04-lifecycle.py" "$OUT/reference-source"
    SRC="$OUT/source"
    python3 "$ROOT/scripts/apply-pcm08-diagnostics.py" "$UPSTREAM" "$SRC"
    python3 "$ROOT/scripts/check-pcm08-native-delta.py" "$OUT/reference-source/src/libretro" "$SRC/src/libretro"
    docker run --rm --pull=never --network none \
        --user "$(id -u):$(id -g)" -e HOME=/tmp \
        -v "$SRC/src/libretro:/work" -w /work --entrypoint /bin/sh "$NATIVE_ID" -ec "
            test -x ${CROSS}gcc
            ${CROSS}gcc --version
            # All native sources are C. Upstream uses CXX for the final link.
            # Use the C driver and static compiler support to avoid new runtime dependencies.
            make -j2 platform=unix CC=${CROSS}gcc CXX=${CROSS}gcc AR=${CROSS}ar LDFLAGS='-Wl,--as-needed -static-libgcc -lm'
        "
    mkdir "$OUT/artifacts"
    cp "$SRC/src/libretro/freej2me_plus_libretro.so" "$OUT/artifacts/"
    cp "$OLD_JAR" "$OUT/artifacts/freej2me_plus-lr.jar"
    python3 "$ROOT/scripts/verify-pcm08-arm.py" "$OLD_CORE" "$OUT/artifacts/freej2me_plus_libretro.so" "$OUT/artifacts/freej2me_plus-lr.jar"
    (
        cd "$OUT/artifacts"
        sha256sum freej2me_plus_libretro.so freej2me_plus-lr.jar > SHA256SUMS
        sha256sum -c SHA256SUMS
        printf '%s  %s\n' "$JAR_HASH" freej2me_plus-lr.jar | sha256sum -c -
        printf '%s\n' "$(git -C "$ROOT" rev-parse HEAD)" > PCM08_SOURCE
        cat SHA256SUMS
    )
    echo "PCM08_ARM_BUILD_GATE=PASS"
    echo "ARTIFACTS=$OUT/artifacts"
    echo "No Java rebuild or device deployment performed."
) 2>&1 | tee "$OUT/build.log"
grep -x PCM08_NATIVE_DELTA_GATE=PASS "$OUT/build.log"
grep -x PCM08_STATIC_ABI_GATE=PASS "$OUT/build.log"
grep -x PCM08_ARM_BUILD_GATE=PASS "$OUT/build.log"
