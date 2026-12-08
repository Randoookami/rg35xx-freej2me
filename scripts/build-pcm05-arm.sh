#!/usr/bin/env bash
# Local WSL build only. No device, mount, deployment or stable-tree modifications.
set -euo pipefail
[[ $# == 2 ]] || { echo "Usage: bash $0 PINNED_UPSTREAM NEW_OUTPUT_DIRECTORY" >&2; exit 2; }
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
UPSTREAM="$(realpath "$1")"
OUT="$(realpath -m "$2")"
HOME_REAL="$(realpath "$HOME")"
[[ "$OUT" == "$HOME_REAL/"* && ! -e "$OUT" && -d "$(dirname "$OUT")" ]] ||
    { echo "Output must be a new directory below WSL HOME with an existing parent" >&2; exit 2; }
PIN=52b25f75824d247c23e352625be45157bfe87620
[[ "$(git -C "$UPSTREAM" rev-parse HEAD)" == "$PIN" ]] || { echo "Wrong upstream pin" >&2; exit 2; }
[[ -z "$(git -C "$ROOT" status --porcelain)" ]] || { echo "Build from clean project checkout" >&2; exit 2; }
IMAGE="${TOOLCHAIN_IMAGE:-rg35xx-toolchain-cmake:latest}"
JAVA_IMAGE="${JAVA_BUILD_IMAGE:-eclipse-temurin:8-jdk}"
CROSS=/opt/miyoo/bin/arm-miyoo-linux-uclibcgnueabi-
# Do not fetch or replace the private native toolchain.
NATIVE_ID="$(docker image inspect --format '{{.Id}}' "$IMAGE")"
JAVA_ID="$(docker image inspect --format '{{.Id}}' "$JAVA_IMAGE")"
mkdir "$OUT"
exec > >(tee "$OUT/build.log") 2>&1
echo "PORT_COMMIT=$(git -C "$ROOT" rev-parse HEAD)"
echo "UPSTREAM_COMMIT=$PIN"
echo "NATIVE_IMAGE=$NATIVE_ID"
echo "JAVA_IMAGE=$JAVA_ID"
SRC="$OUT/source"
python3 "$ROOT/scripts/apply-pcm03-ima.py" "$UPSTREAM" "$SRC"
python3 "$ROOT/scripts/apply-pcm04-lifecycle.py" "$SRC"
docker run --rm --pull=never --network none \
    --user "$(id -u):$(id -g)" -e HOME=/tmp \
    -v "$SRC/src/libretro:/work" -w /work --entrypoint /bin/sh "$NATIVE_ID" -ec "
        test -x ${CROSS}gcc
        ${CROSS}gcc --version
        make -j2 platform=unix CC=${CROSS}gcc CXX=${CROSS}gcc AR=${CROSS}ar
    "
# Historical Java 8 container build; Ant installation, if needed, is confined
# to the disposable container. No package installation in WSL or on RG35XX.
mkdir "$OUT/probe"
docker run --rm --pull=never \
    -e HOST_UID="$(id -u)" -e HOST_GID="$(id -g)" \
    -v "$SRC:/work" -v "$ROOT/audio/pcm-bridge/mixer/GervillProbe.java:/probe/GervillProbe.java:ro" \
    -v "$OUT/probe:/probe/out" -w /work --entrypoint /bin/sh "$JAVA_ID" -ec '
        set -e
        trap "chown -R $HOST_UID:$HOST_GID /work /probe/out" EXIT
        java -version
        java -version 2>&1 | grep -q "version \"1.8."
        command -v ant >/dev/null 2>&1 || { apt-get update -qq; apt-get install -y -qq ant; }
        ant -Dsource.version=1.8 -Dtarget.version=1.8 jar-libretro
        javac -XDignore.symbol.file -source 8 -target 8 -d /probe/out /probe/GervillProbe.java
        jar cfe /probe/out/GervillProbe.jar GervillProbe -C /probe/out GervillProbe.class
        java -Xms16m -Xmx96m -Djava.awt.headless=true -jar /probe/out/GervillProbe.jar
    '
mkdir "$OUT/artifacts"
cp "$SRC/src/libretro/freej2me_plus_libretro.so" "$OUT/artifacts/"
cp "$SRC/build/freej2me_plus-lr.jar" "$OUT/artifacts/"
cp "$OUT/probe/GervillProbe.jar" "$OUT/artifacts/"
python3 "$ROOT/scripts/verify-pcm05-arm.py" "$OUT/artifacts"
(
    cd "$OUT/artifacts"
    sha256sum freej2me_plus_libretro.so freej2me_plus-lr.jar GervillProbe.jar > SHA256SUMS
    cat SHA256SUMS
)
echo "PCM05_ARM_BUILD_GATE=PASS"
echo "ARTIFACTS=$OUT/artifacts"
echo "No device deployment performed."
