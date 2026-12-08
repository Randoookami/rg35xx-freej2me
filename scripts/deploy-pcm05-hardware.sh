#!/usr/bin/env bash
# Explicit user-run isolated TF2 install/resume. No existing files overwritten.
set -euo pipefail
if [[ $# != 1 && $# != 2 ]] || [[ $# == 2 && "$2" != --resume ]]; then
    echo "Usage: $0 STAGE [--resume]" >&2; exit 2
fi
STAGE="$(realpath "$1")"
RESUME=0
[[ $# == 1 ]] || RESUME=1
ADB="${ADB_OVERRIDE:-/mnt/c/Users/nikch/AppData/Local/Android/platform-tools/adb.exe}"
BASE=/mnt/SDCARD/J2ME/pcm05-hardware-01
PORTS=/mnt/SDCARD/Roms/PORTS
PREFIX=J2ME/pcm05-hardware-01
cd "$STAGE"
# Never let Windows adb inherit a loop's manifest/directory input stream.
adb() { "$ADB" "$@" </dev/null; }
remote() { adb shell "$1" | tr -d '\r'; }
expect() { remote "$1" | grep -Fx "$2"; }
fail() { echo "ABORT: $*" >&2; exit 1; }
dirs=(
    config config/FreeJ2ME-Plus core home launcher-config logs options saves states
    system system/freej2me_plus_runtime system/freej2me_plus_runtime/linux-arm
    system/freej2me_plus_runtime/linux-arm/bin
)
files=(
    "$PREFIX/config/FreeJ2ME-Plus/Bounce.opt"
    "$PREFIX/config/FreeJ2ME-Plus/Diamond Rush.opt"
    "$PREFIX/core/freej2me_plus_libretro.so"
    "$PREFIX/dispatch.sh"
    "$PREFIX/launcher-config/bounce.cfg"
    "$PREFIX/launcher-config/diamond-rush.cfg"
    "$PREFIX/options/bounce.opt"
    "$PREFIX/options/diamond-rush.opt"
    "$PREFIX/system/freej2me_plus_runtime/linux-arm/bin/freej2me_plus-lr.jar"
    "$PREFIX/system/freej2me_plus_runtime/linux-arm/bin/java"
    Roms/PORTS/J2ME_PCM05_bounce.sh
    Roms/PORTS/J2ME_PCM05_diamond_rush.sh
)
# Exact manifest coverage, rather than assuming an exhausted loop means success.
python3 - "$STAGE" "${files[@]}" <<'PY'
import pathlib,re,sys
root=pathlib.Path(sys.argv[1])
expected=set(sys.argv[2:])
rows=(root/"SHA256SUMS").read_text("ascii").splitlines()
assert len(rows)==len(expected)==12,"wrong manifest count"
paths=[]
for row in rows:
    m=re.fullmatch(r"[0-9a-f]{64}  (.+)",row)
    assert m,"invalid manifest"
    paths.append(m[1])
assert set(paths)==expected and len(set(paths))==12,"wrong manifest paths"
for p in expected:
    f=root/p
    assert f.is_file() and f.resolve().is_relative_to(root),"missing or unsafe "+p
PY
sha256sum -c SHA256SUMS
expect '
set -e
test -f /mnt/SDCARD/Roms/JAVA/Bounce.jar
test -f "/mnt/SDCARD/Roms/JAVA/Diamond Rush.jar"
test -f /mnt/SDCARD/J2ME/runtime/java8/jre/bin/java
test -f /mnt/SDCARD/J2ME/runtime/glibc/lib/ld-linux-armhf.so.3
test -f /mnt/mmc/CFW/retroarch/retroarch
test -d /mnt/SDCARD/Roms/PORTS
echo PCM05_DEVICE_PREFLIGHT_OK
' PCM05_DEVICE_PREFLIGHT_OK
if [[ "$RESUME" == 0 ]]; then
    expect "test ! -e '$BASE' && test ! -e '$PORTS/J2ME_PCM05_bounce.sh' && test ! -e '$PORTS/J2ME_PCM05_diamond_rush.sh' && echo NEW_INSTALL" NEW_INSTALL
fi
CHECK="$(mktemp -d "$HOME/pcm05-pullcheck-XXXXXX")"
trap 'echo "Readback workspace: $CHECK"' EXIT
state() {
    remote "if test -f '$1'; then echo PRESENT; elif test -e '$1'; then echo CONFLICT; else echo MISSING; fi"
}
readback() {
    local rel="$1" dest="$2" check
    check="$(mktemp -d "$CHECK/read-XXXXXX")/file"
    adb pull "$dest" "$(wslpath -w "$check")"
    cmp "$rel" "$check" || fail "remote content differs: $dest"
}
# Validate existing files before ANY write (including resume).
for rel in "${files[@]}"; do
    dst="/mnt/SDCARD/$rel"
    case "$(state "$dst")" in
        PRESENT) readback "$rel" "$dst"; echo "EXISTING_OK $rel";;
        MISSING) :;;
        *) fail "unexpected path state: $dst";;
    esac
done
expect "mkdir -p '$BASE' && test -d '$BASE' && echo DIR_OK" DIR_OK
for dir in "${dirs[@]}"; do
    expect "mkdir -p '$BASE/$dir' && test -d '$BASE/$dir' && echo DIR_OK" DIR_OK
done
# Array order publishes shortcuts last; resume leaves byte-identical files untouched.
for rel in "${files[@]}"; do
    dst="/mnt/SDCARD/$rel"
    case "$(state "$dst")" in
        PRESENT) :;;
        MISSING) adb push "$(wslpath -w "$STAGE/$rel")" "$dst";;
        *) fail "unexpected path state: $dst";;
    esac
    readback "$rel" "$dst"
    echo "INSTALLED_OK $rel"
done
verified=0
# Independent full manifest verification after all transfers.
for rel in "${files[@]}"; do
    readback "$rel" "/mnt/SDCARD/$rel"
    verified=$((verified+1))
    echo "VERIFIED $verified/12 $rel"
done
[[ "$verified" == 12 ]] || fail "incomplete final verification"
for dir in "${dirs[@]}"; do
    expect "test -d '$BASE/$dir' && echo DIR_OK" DIR_OK
done
expect 'sync && echo SYNC_OK' SYNC_OK
echo PCM05_DEPLOY_VERIFIED=12/12
echo PCM05_DEPLOY_GATE=PASS
echo "All 12 files read back. No existing files replaced."
