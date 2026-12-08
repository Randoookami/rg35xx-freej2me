#!/usr/bin/env python3
"""PCM11: stage the accepted pair, live profiles and whole RMS trees; additive deploy."""
import argparse
import importlib.util
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("preflight", ROOT / "scripts/pcm11-preflight.py")
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)
d, s = p.d, p.s
require = p.require
PREFIX = "J2ME/pcm11-universal-v1"
OLD = "J2ME/" + p.NAMESPACES[0]
PROBE = "J2ME/" + p.NAMESPACES[2]
EXT = "J2ME/" + p.NAMESPACES[3]
PINS = {s.CORE: "0e00896d95cd0946bac0776722a4d203a4ee0c64bfa4168ebb9653c9f34df498",
        s.JAR: p.JAVA_HASH}
SHARED = ("dispatch.sh", s.BIN + "/java")
PAIR = {s.CORE: "core/" + s.CORE, s.JAR: s.BIN + "/" + s.JAR}
DATA = "saves/FreeJ2ME-Plus/freej2me"
PREFER = {"Bounce": PROBE, "Bounce Tales": EXT, "The Sims Bowling": EXT}

def verify_results(results):
    s.safe_local(results)
    a, b = results / "snapshot", results / "verification"
    inv = p.compare_snapshots(a, b)
    require(inv == json.loads(d.checked(results, "inventory.json").read_text("utf-8")),
            "snapshot differs from accepted inventory")
    pair = json.loads(d.checked(results, "accepted-pair.json").read_text("utf-8"))
    require(pair == {"schema": 1, "source": p.SOURCE, "sha256": PINS,
                     "verified_device_namespaces": list(p.NAMESPACES[2:]),
                     "snapshot_files": sum(v is not None for v in inv.values())},
            "accepted pair manifest mismatch")
    p.verify_pair(a, PINS)
    require(p.profiles(a) == json.loads(d.checked(results, "profiles.json").read_text("utf-8")),
            "profile report mismatch")
    for name, rel in PAIR.items():
        require(inv[OLD + "/" + rel] == s.PINS[name], "rollback pair mismatch")
    for rom, h in p.GAMES.values():
        require(inv["JAVA/" + rom] == h, "ROM pin mismatch")
    return a, inv

def select_profile(paths):
    """Choose a complete existing profile only when all explicit keys agree."""
    rows = [(path, s.parse_options(path.read_text("ascii"))) for path in paths]
    require(bool(rows), "no profile sources")
    merged = {}
    for path, opts in rows:
        for k, v in opts.items():
            require(k not in merged or merged[k] == v, "conflicting profile key: " + k + " in " + str(path))
            merged[k] = v
    for path, opts in rows:
        if opts == merged:
            return path
    raise ValueError("no single complete profile; explicit resolution required")

def migrate_text(text, ns):
    require(ns in text, "missing expected namespace")
    return text.replace(ns, PREFIX)

def build_payload(results, out, prefer_probe):
    a, inv = verify_results(results)
    base = out / PREFIX
    for rel in d.DIRS:
        (out / rel.replace(s.PREFIX, PREFIX)).mkdir(parents=True, exist_ok=True)
    for name, rel in PAIR.items():
        shutil.copyfile(d.checked(a, PROBE + "/" + rel), base / rel)
    for rel in SHARED:
        value = migrate_text(d.checked(a, OLD + "/" + rel).read_text("ascii"), OLD)
        for ns in (PROBE, EXT):
            require(migrate_text(d.checked(a, ns + "/" + rel).read_text("ascii"), ns) == value,
                    "launcher differs beyond namespace: " + rel)
        s.write(base, rel, value)
    g = p.load("stage-universal-launcher")
    for ident, (rom, _) in p.GAMES.items():
        rels = ("options/" + ident + ".opt", "config/FreeJ2ME-Plus/" + Path(rom).stem + ".opt")
        sources = [a / "J2ME" / ns / rel for ns in p.NAMESPACES for rel in rels
                   if (a / "J2ME" / ns / rel).is_file()]
        chosen = select_profile(sources)
        opts = s.parse_options(chosen.read_text("ascii"))
        require(opts.get("freej2me_resolution") in g.RESOLUTIONS, "unsupported resolution: " + ident)
        for rel in rels:
            shutil.copyfile(chosen, base / rel)
        rel = "launcher-config/" + ident + ".cfg"
        cfg = migrate_text(d.checked(a, OLD + "/" + rel).read_text("ascii"), OLD)
        for ns in (PROBE, EXT):
            if (a / ns / rel).is_file():
                require(migrate_text(d.checked(a, ns + "/" + rel).read_text("ascii"), ns) == cfg,
                        "launcher config differs: " + ident)
        s.write(base, rel, cfg)
        shortcut = "#!/bin/sh\nexec /bin/sh " + shlex.quote(d.CARD + "/" + PREFIX + "/dispatch.sh") + " " + shlex.quote(ident) + " " + shlex.quote(d.CARD + "/Roms/JAVA/" + rom) + "\n"
        s.write(out, "Roms/PORTS/J2ME_PCM11_" + ident.replace("-", "_") + ".sh", shortcut)
        print("PROFILE", ident, opts["freej2me_resolution"], len(opts), chosen.relative_to(a))
    # Preserve internal game configuration. Known tested namespaces must agree.
    old_cfg = a / OLD / DATA / "config"
    for ns in (PROBE, EXT):
        for source in (a / ns / DATA / "config").rglob("*"):
            if source.is_file():
                require(s.digest(source) == s.digest(d.checked(old_cfg, source.relative_to(a / ns / DATA / "config").as_posix())),
                        "internal game config conflict")
    shutil.copytree(old_cfg, base / DATA / "config")
    # Copy whole directories; never merge individual RMS records.
    rms = a / OLD / DATA / "rms"
    choices = {}
    for game in sorted(rms.iterdir()):
        require(game.is_dir(), "unexpected RMS root file")
        ns = PREFER.get(game.name, OLD) if prefer_probe else OLD
        selected = a / ns / DATA / "rms" / game.name
        require(selected.is_dir(), "missing selected RMS directory")
        shutil.copytree(selected, base / DATA / "rms" / game.name)
        choices[game.name] = ns
        print("RMS_SOURCE", game.name, ns)
    for ns in (PROBE, EXT):
        for game in (a / ns / DATA / "rms").iterdir():
            require(game.name in choices and PREFER.get(game.name) == ns,
                    "unreviewed RMS directory: " + str(game))
    rel = "system/freej2me_system/freej2me.conf"
    source = d.checked(a, OLD + "/" + rel)
    for ns in (PROBE, EXT):
        require(s.digest(d.checked(a, ns + "/" + rel)) == s.digest(source), "system config conflict")
    (base / rel).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, base / rel)
    return choices

def payload_manifest(out):
    return p.tree_manifest(out)

def stage(results, out, prefer_probe):
    results, out = results.resolve(), out.resolve()
    s.safe_local(out)
    require(not out.exists(), "stage exists")
    require(not out.is_relative_to(results) and not results.is_relative_to(out), "workspace overlap")
    out.mkdir()
    try:
        choices = build_payload(results, out, prefer_probe)
        manifest = payload_manifest(out)
        files = {k: v for k, v in manifest.items() if v is not None}
        s.write(out, "SHA256SUMS", "".join(h + "  " + k + "\n" for k,h in sorted(files.items())))
        s.write(out, ".host-only/plan.json", json.dumps({"schema": 1, "source": p.SOURCE,
            "prefer_probe": prefer_probe, "rms_sources": choices, "payload": manifest}, indent=2) + "\n")
        subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=out, check=True)
    except BaseException:
        shutil.rmtree(out)
        raise
    print("PCM11_STAGE_GATE=PASS", len(p.GAMES), "games", len(files), "files")
    print("STAGE=" + str(out))

def validate(results, out):
    s.safe_local(out)
    plan = json.loads(d.checked(out, ".host-only/plan.json").read_text("ascii"))
    require(type(plan.get("prefer_probe")) is bool, "invalid RMS source choice")
    # Reconstruct in a fresh directory from independent verified snapshots.
    with tempfile.TemporaryDirectory(prefix="pcm11-check-", dir=Path.home()) as tmp:
        expected = Path(tmp) / "expected"
        stage(results, expected, plan["prefer_probe"])
        require(p.tree_manifest(expected) == p.tree_manifest(out), "stage differs from verified reconstruction")
    manifest = plan["payload"]
    files = {k: v for k,v in manifest.items() if v is not None}
    dirs = sorted((k.rstrip("/") for k,v in manifest.items() if v is None and k.startswith(PREFIX+"/")),
                  key=lambda k: (k.count("/"), k))
    return files, [PREFIX] + dirs

def deploy(results, out, adb, *, install=False):
    results, out = results.resolve(), out.resolve()
    files, dirs = validate(results, out)
    a, inv = verify_results(results)
    adb.preflight()
    # A fresh independent snapshot detects changed or new RMS/options before any write.
    with tempfile.TemporaryDirectory(prefix="pcm11-live-", dir=Path.home()) as tmp:
        scratch = Path(tmp)
        live = scratch / "live"
        p.capture(adb, live)
        require(p.tree_manifest(live) == inv, "live snapshot changed; repeat read-only preflight")
        for rel in dirs:
            require(adb.state(d.CARD + "/" + rel) == "MISSING", "destination directory exists: " + rel)
        for rel in files:
            require(adb.state(d.CARD + "/" + rel) == "MISSING", "destination file exists: " + rel)
        # Case-insensitive PORTS protection, using the tested framed inventory.
        names = {n.casefold() for n in p.load("pcm-archive-ports").inventory(adb, d.CARD + "/Roms/PORTS")}
        require(not any(Path(rel).name.casefold() in names for rel in files if rel.startswith("Roms/PORTS/")),
                "PORTS name collision")
        print("PCM11_PREFLIGHT_GATE=PASS", len(files), "files")
        if not install:
            print("DRY_RUN_ONLY: no device writes")
            return
        for rel in dirs:
            adb.mkdir(d.CARD + "/" + rel)
        # Backend and migrated saves are fully read back before any shortcut appears.
        for group in (sorted(k for k in files if not k.startswith("Roms/")),
                      sorted(k for k in files if k.startswith("Roms/"))):
            for rel in group:
                local = d.checked(out, rel)
                remote = d.CARD + "/" + rel
                require(s.digest(local) == files[rel] and adb.state(remote) == "MISSING",
                        "local or remote changed: " + rel)
                adb.push(local, remote)
            for rel in group:
                require(d.remote_hash(adb, d.CARD + "/" + rel, scratch) == files[rel],
                        "readback mismatch: " + rel)
                print("VERIFIED", rel)
        for rel, h in sorted(files.items()):
            require(d.remote_hash(adb, d.CARD + "/" + rel, scratch) == h, "final readback mismatch: " + rel)
        for rel in dirs:
            require(adb.state(d.CARD + "/" + rel) == "DIR", "directory missing: " + rel)
        adb.sync()
    print("PCM11_DEPLOY_GATE=PASS", len(files), "files")

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--adb", default=d.DEFAULT_ADB)
    sub = ap.add_subparsers(dest="command", required=True)
    a = sub.add_parser("stage")
    a.add_argument("results", type=Path)
    a.add_argument("output", type=Path)
    a.add_argument("--prefer-probe", action="store_true", help="explicit choice of entire accepted PCM10 RMS trees for three games")
    b = sub.add_parser("deploy")
    b.add_argument("results", type=Path)
    b.add_argument("stage", type=Path)
    b.add_argument("--install", action="store_true")
    args = ap.parse_args()
    try:
        if args.command == "stage":
            stage(args.results, args.output, args.prefer_probe)
        else:
            deploy(args.results, args.stage, d.Adb(args.adb), install=args.install)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as exc:
        ap.exit(1, "PCM11_GATE=FAIL: " + str(exc) + "\n")

if __name__ == "__main__":
    main()
