#!/usr/bin/env python3
"""Static ARM gate for a diagnostic core with the exact accepted Java artifact."""
import argparse
import hashlib
import importlib.util
from pathlib import Path
import re

CORE_HASH = "26bf63483394bc89ddc380cf2f9101a52e856f69d43e267e162ad403f36a37b1"
JAR_HASH = "1c233f84551f3e141d80a04f71fd59e305d377144a971fe7325a58fbeb4ff9d9"
spec = importlib.util.spec_from_file_location("pcm05_abi", Path(__file__).with_name("verify-pcm05-arm.py"))
abi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(abi)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def exports(symbols):
    result = set()
    for line in symbols.splitlines():
        p = line.split()
        if len(p) >= 8 and p[0].endswith(":") and p[3] in {"FUNC", "OBJECT", "NOTYPE"} and p[4] in {"GLOBAL", "WEAK"} and p[5] in {"DEFAULT", "PROTECTED"} and p[6] not in {"UND", "ABS"}:
            result.add(p[7].split("@")[0])
    return result

def inspect(path):
    header = abi.readelf(path, "-h")
    dynamic = abi.readelf(path, "-d")
    attrs = abi.readelf(path, "-A")
    symbols = abi.readelf(path, "--dyn-syms", "--wide")
    for pattern in (r"Class:\s+ELF32", r"Data:.*little endian", r"Machine:\s+ARM\s*$", r"Type:\s+DYN"):
        abi.require(re.search(pattern, header, re.M), "wrong ELF: " + pattern)
    abi.require("Version5 EABI" in header and "soft-float ABI" in header, "wrong EABI/float ABI")
    abi.require("VFP registers" not in attrs, "hard-float calling convention")
    needed = set(re.findall(r"\(NEEDED\).*?\[(.*?)\]", dynamic))
    abi.require(needed == {"libc.so.0"}, "unexpected dependencies: " + repr(needed))
    abi.require("(TEXTREL)" not in dynamic, "text relocations")
    found = exports(symbols)
    abi.require({"retro_init", "retro_deinit", "retro_run", "retro_load_game", "retro_unload_game", "retro_get_system_av_info"} <= found, "missing libretro exports")
    abi.require(not any(n.startswith(("pcm04_", "pcm08_")) for n in found), "diagnostic exports leaked")
    return found

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("accepted_core", type=Path)
    ap.add_argument("candidate_core", type=Path)
    ap.add_argument("accepted_jar", type=Path)
    args = ap.parse_args()
    abi.require(digest(args.accepted_core) == CORE_HASH, "accepted core hash mismatch")
    abi.require(digest(args.accepted_jar) == JAR_HASH, "accepted Java hash mismatch")
    abi.require(digest(args.candidate_core) != CORE_HASH, "candidate equals original core")
    abi.require(b"PCM08_SUMMARY schema=1" in args.candidate_core.read_bytes(), "diagnostic marker missing")
    old = inspect(args.accepted_core)
    new = inspect(args.candidate_core)
    abi.require(old == new, "export delta: " + repr((old-new, new-old)))
    abi.jar_check(args.accepted_jar, ["org/recompile/freej2me/Libretro.class",
                                    "org/recompile/freej2me/LibretroPcm02.class",
                                    "org/recompile/freej2me/pcm/PcmMixer.class",
                                    "org/recompile/freej2me/pcm/PcmWavInput.class"])
    print("PCM08_LIBRETRO_EXPORTS", len(new))
    print("PCM08_STATIC_ABI_GATE=PASS")

if __name__ == "__main__":
    main()
