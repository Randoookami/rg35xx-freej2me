#!/usr/bin/env bash
set -euo pipefail
[[ $# == 3 ]] || { echo "usage: $0 PINNED_UPSTREAM PCM10_ARTIFACTS NEW_OUTPUT"; exit 2; }
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
UPSTREAM="$(realpath -e "$1")"
OLD="$(realpath -e "$2")"
OUT="$(realpath -m "$3")"
[[ "$OUT" == "$(realpath "$HOME")/"* && ! -e "$OUT" && -d "$(dirname "$OUT")" ]]
[[ "$(git -C "$UPSTREAM" rev-parse HEAD)" == 52b25f75824d247c23e352625be45157bfe87620 ]]
[[ "$(cat "$OLD/PCM10_SOURCE")" == 5bd1faaadb63a68a86c0c682b484c29d8f6b071a ]]
(cd "$OLD"; printf '%s  %s\n' 6813083a00777e6e94df5c16ed17b1c7e780c11ad6df255e5d078c704dab4265 freej2me_plus_libretro.so 490d7d6a4c419688360535f4157f55b40a95c703230f07b80e7cdad49c703060 freej2me_plus-lr.jar | sha256sum -c -)
mkdir "$OUT"
SRC="$OUT/source"
python3 "$ROOT/scripts/apply-pcm10-video.py" "$UPSTREAM" "$SRC"
python3 "$ROOT/scripts/apply-pcm10-startup-probe.py" "$SRC"
CROSS=/opt/miyoo/bin/arm-miyoo-linux-uclibcgnueabi-
IMAGE="$(docker image inspect --format '{{.Id}}' rg35xx-toolchain-cmake:latest)"
docker run --rm --pull=never --network none --user "$(id -u):$(id -g)" -e HOME=/tmp \
    -v "$SRC/src/libretro:/work" -w /work --entrypoint /bin/sh "$IMAGE" -ec "
        make -j2 platform=unix CC=${CROSS}gcc CXX=${CROSS}gcc AR=${CROSS}ar LDFLAGS='-Wl,--as-needed -static-libgcc -lm'
    "
mkdir "$OUT/artifacts"
cp "$SRC/src/libretro/freej2me_plus_libretro.so" "$OLD/freej2me_plus-lr.jar" "$OUT/artifacts/"
python3 - "$ROOT" "$OLD" "$OUT/artifacts" <<'PY'
import importlib.util,sys
from pathlib import Path
root,old,new=map(Path,sys.argv[1:])
spec=importlib.util.spec_from_file_location("verify",root/"scripts/verify-pcm10-arm.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
m.core_delta(old/"freej2me_plus_libretro.so",new/"freej2me_plus_libretro.so",True)
m.abi.require(m.old.digest(new/"freej2me_plus-lr.jar")==m.old.digest(old/"freej2me_plus-lr.jar"),"Java changed")
m.abi.require(b"PCM10_PROBE_FIRST_FRAME" in (new/"freej2me_plus_libretro.so").read_bytes(),"missing probe marker")
PY
(cd "$OUT/artifacts"; git -C "$ROOT" rev-parse HEAD > PCM10_PROBE_SOURCE; sha256sum freej2me_plus_libretro.so freej2me_plus-lr.jar > SHA256SUMS; sha256sum -c SHA256SUMS)
echo PCM10_PROBE_BUILD_GATE=PASS
