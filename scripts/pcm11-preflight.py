#!/usr/bin/env python3
"""PCM11.1: read-only acceptance and independently verified local snapshots."""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / (name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

d = load("deploy-pcm07-universal")
s = d.s
require = d.require
SOURCE = "97fbd18f6d9fc083ce1a0fa0edab598a6c6da45f"
JAVA_HASH = "490d7d6a4c419688360535f4157f55b40a95c703230f07b80e7cdad49c703060"
REJECTED_CORE = "6813083a00777e6e94df5c16ed17b1c7e780c11ad6df255e5d078c704dab4265"
NAMESPACES = ("pcm-universal-v1", "pcm10-video-v1",
              "pcm10-startup-probe-v1", "pcm10-startup-extended-v1")
GAMES = {
    "bounce": ("Bounce.jar", "77a24bf1de10ad8a1c440fc96aa1ed2e4b29f2102771f268eaa93ff910b55ee8"),
    "auto-bounce-tales-a4ef5a26": ("Bounce Tales.jar", "e4b7581500a3b14d5dccbc9b79bfd1b57adee49d6bd635b08eda32d57208dcf4"),
    "diamond-rush": ("Diamond Rush.jar", "07282165d961ea2070c910b884fe67103673b8b6a489b189ef2ca1f01dd76bf1"),
    "auto-james-camerons-avatar-ef42d87a": ("James Camerons Avatar.jar", "51a7f8848ede6aa99a84f329fdd1415a643a1addb32cb804b601bd5f75cebd93"),
    "auto-the-sims-bowling-c00b0e66": ("The Sims Bowling.jar", "dde9a0629c5d1cee11584b0fe9655bb26e6e3b2095700d017ba0dabefadc135b"),
    "auto-tower-bloxx-c54cd7d6": ("Tower Bloxx.jar", "147668fc9d39ad2be2aa51fd7c39de47c380c99b3a182b40e76be90562f6c7ed"),
    "auto-doodle-jump-966893a9": ("Doodle Jump.jar", "f403d6d783a7bfd8e71366004d981156589a40bce1885faeead531916a092980"),
    "auto-gravity-defied-9c17e795": ("Gravity Defied.jar", "d20469f16389a07a5e7532689368288491107f573e1355f364d4b02cb6ced7cb"),
}

def artifact_pins(art):
    require(d.checked(art, "PCM10_PROBE_SOURCE").read_text("ascii").strip() == SOURCE,
            "unexpected probe source")
    core, jar = (d.checked(art, name) for name in (s.CORE, s.JAR))
    pins = {s.CORE: s.digest(core), s.JAR: s.digest(jar)}
    require(pins[s.CORE] != REJECTED_CORE and pins[s.JAR] == JAVA_HASH, "wrong pair")
    expected = "".join(h + "  " + n + "\n" for n, h in pins.items())
    require(d.checked(art, "SHA256SUMS").read_text("ascii") == expected, "build manifest mismatch")
    require(b"PCM10_PROBE_FIRST_FRAME" in core.read_bytes(), "missing probe marker")
    v = load("verify-pcm10-arm")
    v.old.inspect(core)
    v.abi.jar_check(jar, [v.CLASS, v.ENCODER])
    return pins

def tree_manifest(root):
    require(root.is_dir() and not root.is_symlink(), "missing snapshot root")
    result = {}
    for p in sorted(root.rglob("*")):
        require(not p.is_symlink(), "unsafe symlink: " + str(p))
        rel = p.relative_to(root).as_posix()
        if p.is_file():
            result[rel] = s.digest(p)
        else:
            require(p.is_dir(), "unexpected file type: " + str(p))
            result[rel + "/"] = None
    return result

def compare_snapshots(a, b):
    first, second = tree_manifest(a), tree_manifest(b)
    require(first == second, "independent snapshot mismatch: " +
            repr(sorted(k for k in first.keys() | second.keys()
                        if k not in first or k not in second or first[k] != second[k])[:30]))
    return first

def verify_pair(root, pins):
    for ns in NAMESPACES[2:]:
        base = root / "J2ME" / ns
        for name, rel in ((s.CORE, "core/" + s.CORE), (s.JAR, s.BIN + "/" + s.JAR)):
            require(s.digest(d.checked(base, rel)) == pins[name], "physical pair mismatch: " + ns + "/" + name)

def profiles(root):
    result = {}
    for ident, (rom, _) in GAMES.items():
        rows = {}
        for ns in NAMESPACES:
            base = root / "J2ME" / ns
            for rel in ("options/" + ident + ".opt",
                        "config/FreeJ2ME-Plus/" + Path(rom).stem + ".opt"):
                p = base / rel
                if p.is_file():
                    rows[ns + "/" + rel] = {"sha256": s.digest(p),
                                             "options": s.parse_options(p.read_text("ascii"))}
        require(any(k.startswith(NAMESPACES[0] + "/options/") for k in rows)
                and any(k.startswith(NAMESPACES[0] + "/config/") for k in rows),
                "missing old universal profile: " + ident)
        result[ident] = rows
    return result

def ports(adb):
    # Reuse the target-qualified framed listing, including its tolerance of
    # empty LF records introduced by Windows ADB / the target terminal.
    archive = load("pcm-archive-ports")
    directory = d.CARD + "/Roms/PORTS"
    rows = []
    for name in archive.inventory(adb, directory):
        if not name.startswith("J2ME"):
            continue
        require(re.fullmatch(r"[A-Za-z0-9_. -]+", name), "unsafe PORTS entry: " + repr(name))
        path = directory + "/" + name
        if adb.state(path) == "FILE":
            rows.append(path)
    require(len(rows) == len({p.casefold() for p in rows}), "FAT PORTS name collision")
    return rows

def capture(adb, root):
    root.mkdir()
    (root / "J2ME").mkdir()
    for ns in NAMESPACES:
        remote = d.CARD + "/J2ME/" + ns
        require(adb.state(remote) == "DIR", "missing namespace: " + ns)
        adb.pull(remote, root / "J2ME")
        require((root / "J2ME" / ns).is_dir(), "directory pull missing: " + ns)
    (root / "JAVA").mkdir()
    for rom, h in GAMES.values():
        p = root / "JAVA" / rom
        adb.pull(d.CARD + "/Roms/JAVA/" + rom, p)
        require(p.is_file() and s.digest(p) == h, "ROM mismatch: " + rom)
    (root / "PORTS").mkdir()
    for remote in ports(adb):
        adb.pull(remote, root / "PORTS" / Path(remote).name)

def run(art, out, adb):
    art, out = art.resolve(), out.resolve()
    for p in (art, out):
        s.safe_local(p)
    require(not out.exists(), "output already exists")
    require(not out.is_relative_to(art) and not art.is_relative_to(out), "overlapping paths")
    pins = artifact_pins(art)
    adb.preflight()
    out.mkdir()
    # Keep incomplete evidence on error; no device writes, no cleanup of source data.
    a, b = out / "snapshot", out / "verification"
    capture(adb, a)
    capture(adb, b)
    manifest = compare_snapshots(a, b)
    verify_pair(a, pins)
    old = a / "J2ME" / NAMESPACES[0]
    for name, rel in ((s.CORE, "core/" + s.CORE), (s.JAR, s.BIN + "/" + s.JAR)):
        require(s.digest(d.checked(old, rel)) == s.PINS[name], "rollback pair mismatch")
    report = profiles(a)
    # Entire namespaces are preserved; RMS layout and progress are not inferred from filenames.
    (out / "inventory.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (out / "profiles.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (out / "accepted-pair.json").write_text(json.dumps({
        "schema": 1, "source": SOURCE, "sha256": pins,
        "verified_device_namespaces": list(NAMESPACES[2:]),
        "snapshot_files": sum(h is not None for h in manifest.values())
    }, indent=2) + "\n", encoding="utf-8")
    print("PCM11_ACCEPTED_CORE_SHA256=" + pins[s.CORE])
    print("PCM11_ACCEPTED_JAR_SHA256=" + pins[s.JAR])
    print("PCM11_SNAPSHOT_FILES=" + str(sum(h is not None for h in manifest.values())))
    print("PCM11_READONLY_GATE=PASS")
    print("OUTPUT=" + str(out))

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("artifacts", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--adb", default=d.DEFAULT_ADB)
    a = ap.parse_args()
    try:
        run(a.artifacts, a.output, d.Adb(a.adb))
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.SubprocessError) as exc:
        ap.exit(1, "PCM11_READONLY_GATE=FAIL: " + str(exc) + "\n")

if __name__ == "__main__":
    main()
