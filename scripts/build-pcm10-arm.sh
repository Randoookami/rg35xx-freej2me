#!/usr/bin/env bash
# WSL paired build, Linux HOME only, never deploys.
set -euo pipefail
[[ $# == 4 ]] || { echo "Usage: bash $0 PINNED_UPSTREAM ACCEPTED_CORE ACCEPTED_JAR NEW_OUTPUT"; exit 2; }
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
UPSTREAM="$(realpath -e "$1")"
OLD_CORE="$(realpath -e "$2")"
OLD_JAR="$(realpath -e "$3")"
OUT="$(realpath -m "$4")"
PIN=52b25f75824d247c23e352625be45157bfe87620
NATIVE_BASE=e4b760bc216d8beb5c7acd0c618233ece9094a0f
JAVA_BASE=2b2f307336eb08ef3006e8dd06d782852439cc3d
CORE_HASH=26bf63483394bc89ddc380cf2f9101a52e856f69d43e267e162ad403f36a37b1
JAR_HASH=1c233f84551f3e141d80a04f71fd59e305d377144a971fe7325a58fbeb4ff9d9
[[ "$OUT" == "$(realpath "$HOME")/"* && ! -e "$OUT" && -d "$(dirname "$OUT")" ]]
[[ "$OUT" != /mnt/* && "$OUT" != /media/* && "$OUT" != /run/media/* ]]
[[ "$(git -C "$UPSTREAM" rev-parse HEAD)" == "$PIN" ]]
[[ -z "$(git -C "$ROOT" status --porcelain)" ]]
printf '%s  %s\n' "$CORE_HASH" "$OLD_CORE" "$JAR_HASH" "$OLD_JAR" | sha256sum -c -
CROSS=/opt/miyoo/bin/arm-miyoo-linux-uclibcgnueabi-
NATIVE_ID="$(docker image inspect --format '{{.Id}}' rg35xx-toolchain-cmake:latest)"
JAVA_ID="$(docker image inspect --format '{{.Id}}' eclipse-temurin:8-jdk)"
mkdir "$OUT"
(
    echo "PORT_COMMIT=$(git -C "$ROOT" rev-parse HEAD)"
    echo "UPSTREAM_COMMIT=$PIN"
    echo "NATIVE_BASE=$NATIVE_BASE"
    echo "JAVA_BASE=$JAVA_BASE"
    echo "NATIVE_IMAGE=$NATIVE_ID"
    echo "JAVA_IMAGE=$JAVA_ID"
    for KIND in native java; do
        if [[ "$KIND" == native ]]; then REF="$NATIVE_BASE"; else REF="$JAVA_BASE"; fi
        mkdir "$OUT/$KIND-overlay"
        git -C "$ROOT" archive "$REF" | tar -x -C "$OUT/$KIND-overlay"
        python3 "$OUT/$KIND-overlay/scripts/apply-pcm03-ima.py" "$UPSTREAM" "$OUT/$KIND-reference"
        python3 "$OUT/$KIND-overlay/scripts/apply-pcm04-lifecycle.py" "$OUT/$KIND-reference"
    done
    SRC="$OUT/source"
    python3 "$ROOT/scripts/apply-pcm10-video.py" "$UPSTREAM" "$SRC"
    python3 "$ROOT/scripts/check-pcm10-source-delta.py" "$OUT/native-reference" "$OUT/java-reference" "$SRC"
    docker run --rm --pull=never --network none \
        --user "$(id -u):$(id -g)" -e HOME=/tmp \
        -v "$SRC/src/libretro:/work" -w /work --entrypoint /bin/sh "$NATIVE_ID" -ec "
            test -x ${CROSS}gcc
            ${CROSS}gcc --version
            make -j2 platform=unix CC=${CROSS}gcc CXX=${CROSS}gcc AR=${CROSS}ar LDFLAGS='-Wl,--as-needed -static-libgcc -lm'
        "
    mkdir "$OUT/test"
    docker run --rm --pull=never \
        -e HOST_UID="$(id -u)" -e HOST_GID="$(id -g)" \
        -v "$SRC:/work" -v "$OUT/test:/test" \
        -v "$ROOT/audio/pcm-bridge/qualification/Pcm06Regression.java:/fixture/Pcm06Regression.java:ro" \
        -w /work --entrypoint /bin/sh "$JAVA_ID" -ec '
            trap "chown -R $HOST_UID:$HOST_GID /work /test" EXIT
            java -version
            java -version 2>&1 | grep -q "version \"1.8."
            command -v ant >/dev/null 2>&1 || { apt-get update -qq; apt-get install -y -qq ant; }
            ant -Dsource.version=1.8 -Dtarget.version=1.8 jar-libretro
            JAR=/work/build/freej2me_plus-lr.jar
            javac -source 8 -target 8 -cp "$JAR" -d /test /fixture/Pcm06Regression.java
            cd /test
            set +e
            timeout 10s java -jar "$JAR" 128 128 >legacy.log 2>&1
            rc=$?
            set -e
            test "$rc" = 2
            grep -F "PCM10 incompatible native protocol" legacy.log
            FREEJ2ME_PCM03_MODE=mixed FREEJ2ME_PCM02_PORT=1 FREEJ2ME_PCM02_TOKEN=00000000000000000000000000000000 \
                timeout 45s java -Xms16m -Xmx96m -Djava.awt.headless=true -cp "$JAR:/test" Pcm06Regression candidate
        '
    mkdir "$OUT/artifacts"
    cp "$SRC/src/libretro/freej2me_plus_libretro.so" "$SRC/build/freej2me_plus-lr.jar" "$OUT/artifacts/"
    python3 "$ROOT/scripts/verify-pcm10-arm.py" "$OLD_CORE" "$OLD_JAR" "$OUT/artifacts"
    (
        cd "$OUT/artifacts"
        printf '%s\n' "$(git -C "$ROOT" rev-parse HEAD)" > PCM10_SOURCE
        sha256sum freej2me_plus_libretro.so freej2me_plus-lr.jar > SHA256SUMS
        sha256sum -c SHA256SUMS
        cat SHA256SUMS
    )
    echo PCM10_ARM_BUILD_GATE=PASS
    echo "ARTIFACTS=$OUT/artifacts"
) 2>&1 | tee "$OUT/build.log"
for marker in PCM10_SOURCE_DELTA_GATE=PASS PCM06_REGRESSION_GATE=PASS PCM10_STATIC_ABI_GATE=PASS PCM10_ARM_BUILD_GATE=PASS; do
    grep -x "$marker" "$OUT/build.log"
done
