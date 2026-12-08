#!/usr/bin/env bash
# Java-only qualification on WSL; retain the exact accepted native core.
set -euo pipefail
[[ $# == 3 ]] || { echo "Usage: $0 PINNED_UPSTREAM PCM05_ARTIFACTS NEW_OUTPUT" >&2; exit 2; }
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
UPSTREAM="$(realpath "$1")"
OLD="$(realpath "$2")"
OUT="$(realpath -m "$3")"
PIN=52b25f75824d247c23e352625be45157bfe87620
ACCEPTED=2b2f307336eb08ef3006e8dd06d782852439cc3d
CORE_HASH=26bf63483394bc89ddc380cf2f9101a52e856f69d43e267e162ad403f36a37b1
[[ "$OUT" == "$(realpath "$HOME")/"* && ! -e "$OUT" && -d "$(dirname "$OUT")" ]]
[[ "$(git -C "$UPSTREAM" rev-parse HEAD)" == "$PIN" ]]
[[ -z "$(git -C "$ROOT" status --porcelain)" ]]
git -C "$ROOT" diff --quiet "$ACCEPTED" HEAD -- audio/pcm-bridge patches 'scripts/apply-*.py'
(cd "$OLD"; sha256sum -c SHA256SUMS)
printf '%s  %s\n' "$CORE_HASH" "$OLD/freej2me_plus_libretro.so" | sha256sum -c -
JAVA_ID="$(docker image inspect --format '{{.Id}}' eclipse-temurin:8-jdk)"
mkdir "$OUT"
(
echo "PCM06_ACCEPTED_SOURCE=$ACCEPTED"
echo "PORT_COMMIT=$(git -C "$ROOT" rev-parse HEAD)"
echo "UPSTREAM_COMMIT=$PIN"
echo "JAVA_IMAGE=$JAVA_ID"
SRC="$OUT/source"
python3 "$ROOT/scripts/apply-pcm03-ima.py" "$UPSTREAM" "$SRC"
python3 "$ROOT/scripts/apply-pcm04-lifecycle.py" "$SRC"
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
        javac -source 8 -target 8 -cp /work/build/freej2me_plus-lr.jar -d /test /fixture/Pcm06Regression.java
        cd /test
        FREEJ2ME_PCM03_MODE=mixed FREEJ2ME_PCM02_PORT=1 FREEJ2ME_PCM02_TOKEN=00000000000000000000000000000000 \
            timeout 45s java -Xms16m -Xmx96m -Djava.awt.headless=true -cp /work/build/freej2me_plus-lr.jar:/test Pcm06Regression candidate
    '
mkdir "$OUT/artifacts"
cp "$OLD/freej2me_plus_libretro.so" "$OLD/GervillProbe.jar" "$OUT/artifacts/"
cp "$SRC/build/freej2me_plus-lr.jar" "$OUT/artifacts/"
python3 "$ROOT/scripts/verify-pcm05-arm.py" "$OUT/artifacts"
(
 cd "$OUT/artifacts"
 sha256sum freej2me_plus_libretro.so freej2me_plus-lr.jar GervillProbe.jar > SHA256SUMS
 cat SHA256SUMS
)
echo "PCM06_JAVA_BUILD_GATE=PASS"
) 2>&1 | tee "$OUT/build.log"
grep -x PCM06_REGRESSION_GATE=PASS "$OUT/build.log"
grep -x PCM06_JAVA_BUILD_GATE=PASS "$OUT/build.log"
echo "$ACCEPTED" > "$OUT/artifacts/PCM06_SOURCE"
