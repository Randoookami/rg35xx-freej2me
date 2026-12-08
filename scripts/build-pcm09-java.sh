#!/usr/bin/env bash
# Local WSL Java-only build. No ADB, TF2 or native rebuild.
set -euo pipefail
[[ $# == 4 ]] || { echo "Usage: bash $0 PINNED_UPSTREAM ACCEPTED_CORE ACCEPTED_JAR NEW_OUTPUT"; exit 2; }
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
UPSTREAM="$(realpath -e "$1")"
OLD_CORE="$(realpath -e "$2")"
OLD_JAR="$(realpath -e "$3")"
OUT="$(realpath -m "$4")"
PIN=52b25f75824d247c23e352625be45157bfe87620
REFERENCE=2b2f307336eb08ef3006e8dd06d782852439cc3d
CORE_HASH=26bf63483394bc89ddc380cf2f9101a52e856f69d43e267e162ad403f36a37b1
JAR_HASH=1c233f84551f3e141d80a04f71fd59e305d377144a971fe7325a58fbeb4ff9d9
[[ "$OUT" == "$(realpath "$HOME")/"* && ! -e "$OUT" && -d "$(dirname "$OUT")" ]]
[[ "$OUT" != /mnt/* && "$OUT" != /media/* && "$OUT" != /run/media/* ]]
[[ "$(git -C "$UPSTREAM" rev-parse HEAD)" == "$PIN" ]]
[[ -z "$(git -C "$ROOT" status --porcelain)" ]]
printf '%s  %s\n' "$CORE_HASH" "$OLD_CORE" "$JAR_HASH" "$OLD_JAR" | sha256sum -c -
JAVA_ID="$(docker image inspect --format '{{.Id}}' eclipse-temurin:8-jdk)"
mkdir "$OUT"
(
    echo "PORT_COMMIT=$(git -C "$ROOT" rev-parse HEAD)"
    echo "REFERENCE=$REFERENCE"
    echo "UPSTREAM_COMMIT=$PIN"
    echo "JAVA_IMAGE=$JAVA_ID"
    mkdir "$OUT/reference-overlay"
    git -C "$ROOT" archive "$REFERENCE" | tar -x -C "$OUT/reference-overlay"
    python3 "$OUT/reference-overlay/scripts/apply-pcm03-ima.py" "$UPSTREAM" "$OUT/reference-source"
    python3 "$OUT/reference-overlay/scripts/apply-pcm04-lifecycle.py" "$OUT/reference-source"
    SRC="$OUT/source"
    python3 "$ROOT/scripts/apply-pcm09-pause-probe.py" "$UPSTREAM" "$SRC"
    python3 "$ROOT/scripts/check-pcm09-source-delta.py" "$OUT/reference-source/src" "$SRC/src"
    cmp "$OUT/reference-source/build.xml" "$SRC/build.xml"
    mkdir "$OUT/test"
    docker run --rm --pull=never \
        -e HOST_UID="$(id -u)" -e HOST_GID="$(id -g)" \
        -v "$SRC:/work" -v "$OUT/test:/test" \
        -v "$ROOT/audio/pcm-bridge/pause-probe/PauseProbeTest.java:/fixture/PauseProbeTest.java:ro" \
        -v "$ROOT/audio/pcm-bridge/qualification/Pcm06Regression.java:/fixture/Pcm06Regression.java:ro" \
        -w /work --entrypoint /bin/sh "$JAVA_ID" -ec '
            trap "chown -R $HOST_UID:$HOST_GID /work /test" EXIT
            java -version
            java -version 2>&1 | grep -q "version \"1.8."
            command -v ant >/dev/null 2>&1 || { apt-get update -qq; apt-get install -y -qq ant; }
            ant -Dsource.version=1.8 -Dtarget.version=1.8 jar-libretro
            JAR=/work/build/freej2me_plus-lr.jar
            javac -source 8 -target 8 -cp "$JAR" -d /test /fixture/PauseProbeTest.java /fixture/Pcm06Regression.java
            cd /test
            for delay in 100 1000; do
                timeout 30s java -Djava.awt.headless=true -Dfreej2me.diag.pauseDelayMs="$delay" -Dfreej2me.diag.pauseTrace=true -cp "$JAR:/test" PauseProbeTest "$delay" >"policy-$delay.log" 2>&1
                cat "policy-$delay.log"
                grep -x "PCM09_PAUSE_POLICY_GATE=PASS threshold_ms=$delay" "policy-$delay.log"
                test "$(grep -c "PCM09_AUTOPAUSE action=pause" "policy-$delay.log")" = 1
            done
            if timeout 30s java -Dfreej2me.diag.pauseDelayMs=0 -cp "$JAR:/test" PauseProbeTest 0 >invalid.log 2>&1; then exit 1; fi
            grep -F "Unsupported diagnostic pause delay: 0" invalid.log
            FREEJ2ME_PCM03_MODE=mixed FREEJ2ME_PCM02_PORT=1 FREEJ2ME_PCM02_TOKEN=00000000000000000000000000000000 \
                timeout 45s java -Xms16m -Xmx96m -Djava.awt.headless=true -cp "$JAR:/test" Pcm06Regression candidate
        '
    mkdir "$OUT/artifacts"
    cp "$OLD_CORE" "$OUT/artifacts/freej2me_plus_libretro.so"
    cp "$SRC/build/freej2me_plus-lr.jar" "$OUT/artifacts/"
    python3 "$ROOT/scripts/verify-pcm09-java.py" "$OLD_JAR" "$OUT/artifacts"
    (
        cd "$OUT/artifacts"
        printf '%s\n' "$(git -C "$ROOT" rev-parse HEAD)" > PCM09_SOURCE
        sha256sum freej2me_plus_libretro.so freej2me_plus-lr.jar > SHA256SUMS
        sha256sum -c SHA256SUMS
        cat SHA256SUMS
    )
    echo "PCM09_JAVA_BUILD_GATE=PASS"
    echo "ARTIFACTS=$OUT/artifacts"
) 2>&1 | tee "$OUT/build.log"
for marker in PCM09_JAVA_DELTA_GATE=PASS PCM06_REGRESSION_GATE=PASS PCM09_STATIC_GATE=PASS PCM09_JAVA_BUILD_GATE=PASS; do
    grep -x "$marker" "$OUT/build.log"
done
