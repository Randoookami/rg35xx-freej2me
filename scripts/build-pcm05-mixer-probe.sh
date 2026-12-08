#!/usr/bin/env bash
# Compile only diagnostic sources; no emulator rebuild or device access.
set -euo pipefail
[[ $# == 1 ]] || { echo "Usage: bash $0 NEW_OUTPUT_DIRECTORY" >&2; exit 2; }
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$(realpath -m "$1")"
[[ "$OUT" == "$(realpath "$HOME")/"* && ! -e "$OUT" && -d "$(dirname "$OUT")" ]] ||
    { echo "New WSL home output directory required" >&2; exit 2; }
IMAGE="$(docker image inspect --format '{{.Id}}' eclipse-temurin:8-jdk)"
mkdir "$OUT"
docker run --rm --pull=never --network none \
    --user "$(id -u):$(id -g)" -e HOME=/tmp \
    -v "$ROOT/audio/pcm-bridge:/src:ro" -v "$OUT:/out" \
    --entrypoint /bin/sh "$IMAGE" -ec '
        java -version
        mkdir /out/classes
        javac -XDignore.symbol.file -source 8 -target 8 -d /out/classes \
            /src/mixer/PcmMixer.java /src/mixer/PcmStreamSource.java \
            /src/qualification/ArmMixerProbe.java
        jar cfe /out/ArmMixerProbe.jar ArmMixerProbe -C /out/classes .
        java -Xms16m -Xmx96m -Djava.awt.headless=true -Duser.home=/tmp -jar /out/ArmMixerProbe.jar
    ' 2>&1 | tee "$OUT/host.log"
(cd "$OUT"; sha256sum ArmMixerProbe.jar > SHA256SUMS; cat SHA256SUMS)
echo "PROBE=$OUT/ArmMixerProbe.jar"
