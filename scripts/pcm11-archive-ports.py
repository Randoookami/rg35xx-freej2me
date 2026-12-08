#!/usr/bin/env python3
"""PCM11.5: archive only the exact 14 superseded shortcuts, never game data."""
import argparse
import importlib.util
import json
from pathlib import Path
import shlex
import subprocess
import tempfile

spec = importlib.util.spec_from_file_location("pcm11", Path(__file__).with_name("pcm11-universal.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
p, d, s = m.p, m.d, m.s
require = m.require
archive_tool = p.load("pcm-archive-ports")
PORTS = d.CARD + "/Roms/PORTS"
ARCHIVE = d.CARD + "/J2ME/ports-archive-pcm11-v1"
LEGACY_PROBE = {"J2ME_PCM10_" + suffix + ".sh" for suffix in
                ("Bounce", "Bounce_Tales", "Sims", "Probe_Bounce", "Probe_Bounce_Tales", "Probe_Sims")}

def read_inventory(root):
    s.safe_local(root)
    inv = p.compare_snapshots(root / "snapshot", root / "verification")
    require(inv == json.loads(d.checked(root, "inventory.json").read_text("utf-8")),
            "backup inventory mismatch")
    return inv

def select(old, current):
    suffixes = {i.replace("-", "_") + ".sh" for i in p.GAMES}
    retire = {"J2ME_PCM_" + x for x in suffixes} | LEGACY_PROBE
    keep = {"J2ME_PCM11_" + x for x in suffixes}
    require(len(retire) == 14 and len(keep) == 8 and not retire & keep, "unexpected shortcut sets")
    old_names = {k.split("/", 1)[1] for k,v in old.items() if k.startswith("PORTS/") and v is not None}
    current_names = {k.split("/", 1)[1] for k,v in current.items() if k.startswith("PORTS/") and v is not None}
    require(old_names == retire and current_names == retire | keep, "unexpected J2ME shortcut inventory")
    require(all(current.get(k) == h for k,h in old.items()), "old backup entries changed")
    return {n: old["PORTS/" + n] for n in sorted(retire)}, keep

def plan(previous, backup, stage):
    old = read_inventory(previous)
    cur = read_inventory(backup)
    retire, keep = select(old, cur)
    for name, rel in m.PAIR.items():
        require(cur.get(m.PREFIX + "/" + rel) == m.PINS[name], "accepted binary mismatch: " + name)
    m.validate(previous, stage)
    manifest = json.loads(d.checked(stage, ".host-only/plan.json").read_text("ascii"))["payload"]
    for rel,h in manifest.items():
        if h is not None and (rel.startswith("Roms/PORTS/") or "/launcher-config/" in rel
                               or rel.endswith(("/dispatch.sh", "/bin/java"))):
            require(cur.get(rel.removeprefix("Roms/")) == h, "immutable package mismatch: " + rel)
    return cur, retire, keep

def capture(adb, dest):
    original = p.NAMESPACES
    try:
        p.NAMESPACES = tuple(original) + ("pcm11-universal-v1",)
        p.capture(adb, dest)
    finally:
        p.NAMESPACES = original
    return p.tree_manifest(dest)

def run(previous, backup, stage, adb, *, apply=False):
    cur, retire, keep = plan(previous, backup, stage)
    adb.preflight()
    with tempfile.TemporaryDirectory(prefix="pcm11-archive-", dir=Path.home()) as temp:
        scratch = Path(temp)
        require(capture(adb, scratch / "before") == cur,
                "device differs from post-play backup; refresh backup before cleanup")
        before = set(archive_tool.inventory(adb, PORTS))
        require(set(retire) | keep <= before, "shortcut missing")
        require(adb.state(ARCHIVE) == "MISSING", "archive exists; inspect, do not rerun")
        for n,h in retire.items():
            require(adb.state(PORTS + "/" + n) == "FILE" and
                    d.remote_hash(adb, PORTS + "/" + n, scratch) == h, "candidate mismatch: " + n)
            print("ARCHIVE", n)
        for n in sorted(keep):
            print("KEEP", n)
        print("PCM11_ARCHIVE_PLAN_GATE=PASS", len(retire), "retire", len(keep), "keep")
        if not apply:
            print("DRY_RUN_ONLY: no device writes")
            return
        adb.mkdir(ARCHIVE)
        for n,h in retire.items():
            src, dst = PORTS + "/" + n, ARCHIVE + "/" + n
            require(adb.state(dst) == "MISSING" and d.remote_hash(adb, src, scratch) == h,
                    "candidate changed: " + n)
            qs, qd = map(shlex.quote, (src,dst))
            adb.marker("test -f " + qs + " && test ! -e " + qd + " && mv " + qs + " " + qd
                       + " && test ! -e " + qs + " && test -f " + qd, "MOVE_OK")
            require(adb.state(src) == "MISSING" and d.remote_hash(adb, dst, scratch) == h,
                    "archive verification failed: " + n)
            print("ARCHIVED_OK", n)
        adb.sync()
        require(set(archive_tool.inventory(adb, PORTS)) == before - retire.keys(), "PORTS inventory changed unexpectedly")
        require(set(archive_tool.inventory(adb, ARCHIVE)) == retire.keys(), "archive inventory mismatch")
        for n,h in retire.items():
            require(d.remote_hash(adb, ARCHIVE + "/" + n, scratch) == h, "archive final hash mismatch")
        expected = {k:v for k,v in cur.items() if k not in {"PORTS/" + n for n in retire}}
        require(capture(adb, scratch / "after") == expected, "post-archive snapshot mismatch")
    print("PCM11_ARCHIVE_GATE=PASS", len(retire), "archived", len(keep), "active")
    print("DEVICE_ARCHIVE=" + ARCHIVE)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("previous", "backup", "stage"):
        ap.add_argument(name, type=Path)
    ap.add_argument("--adb", default=d.DEFAULT_ADB)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    try:
        run(args.previous.resolve(), args.backup.resolve(), args.stage.resolve(),
            d.Adb(args.adb), apply=args.apply)
    except (ValueError, OSError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as exc:
        ap.exit(1, "PCM11_ARCHIVE_GATE=FAIL: " + str(exc) + "\n")

if __name__ == "__main__":
    main()
