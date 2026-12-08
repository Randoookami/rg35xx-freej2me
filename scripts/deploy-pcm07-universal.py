#!/usr/bin/env python3
"""Verify and optionally deploy the PCM07 stage via Windows ADB from WSL."""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("pcm07_stage", ROOT / "scripts/stage-pcm07-universal.py")
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)
CARD = "/mnt/SDCARD"
DEFAULT_ADB = "/mnt/c/Users/nikch/AppData/Local/Android/platform-tools/adb.exe"
DIRS = (s.PREFIX, s.PREFIX + "/core", s.PREFIX + "/system",
        s.PREFIX + "/system/freej2me_plus_runtime",
        s.PREFIX + "/system/freej2me_plus_runtime/linux-arm",
        s.PREFIX + "/" + s.BIN, s.PREFIX + "/config",
        s.PREFIX + "/config/FreeJ2ME-Plus", s.PREFIX + "/options",
        s.PREFIX + "/launcher-config", s.PREFIX + "/logs",
        s.PREFIX + "/home", s.PREFIX + "/saves", s.PREFIX + "/states")
HEX = re.compile(r"[0-9a-f]{64}")


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def checked(root, rel):
    p = root
    for part in rel.split("/"):
        require(part not in ("", ".", ".."), "invalid path")
        p = p / part
        require(not p.is_symlink(), "symlink in stage: " + rel)
    require(p.is_file(), "missing file: " + rel)
    return p


def validate_stage(root):
    s.safe_local(root)
    g = s.load("stage-universal-launcher")
    plan = json.loads(checked(root, ".host-only/plan.json").read_text("ascii"))
    require(plan.get("schema_version") == 1 and plan.get("prefix") == s.PREFIX,
            "invalid stage plan")
    games = plan["games"]
    require(isinstance(games, list) and 1 <= len(games) <= 200, "invalid game count")
    expected = [s.PREFIX + "/core/" + s.CORE, s.PREFIX + "/" + s.BIN + "/" + s.JAR,
                s.PREFIX + "/" + s.BIN + "/java", s.PREFIX + "/dispatch.sh"]
    ids, names = set(), set()
    roms = {}
    for game in games:
        ident, rom, h = game["id"], game["rom_file"], game["rom_sha256"]
        require(g.SAFE_ID.fullmatch(ident) and g.SAFE_JAR.fullmatch(rom)
                and HEX.fullmatch(h) and game["resolution"] in g.RESOLUTIONS,
                "invalid game record")
        require(ident not in ids and rom.casefold() not in names, "duplicate game")
        ids.add(ident)
        names.add(rom.casefold())
        roms[CARD + "/Roms/JAVA/" + rom] = h
        expected.extend([s.PREFIX + "/options/" + ident + ".opt",
                         s.PREFIX + "/config/FreeJ2ME-Plus/" + Path(rom).stem + ".opt",
                         s.PREFIX + "/launcher-config/" + ident + ".cfg",
                         "Roms/PORTS/J2ME_PCM_" + ident.replace("-", "_") + ".sh"])
    require(len(expected) == len({p.casefold() for p in expected}) == plan["files"],
            "file count or path collision")
    hashes = {}
    for row in checked(root, "SHA256SUMS").read_text("ascii").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", row)
        require(match is not None, "malformed manifest row")
        h, rel = match.groups()
        require(rel in expected and rel not in hashes, "unexpected/duplicate manifest path")
        hashes[rel] = h
    require(set(hashes) == set(expected), "incomplete manifest")
    actual = set()
    for p in root.rglob("*"):
        require(not p.is_symlink(), "symlink in stage: " + str(p))
        if p.is_file():
            actual.add(p.relative_to(root).as_posix())
    require(actual == set(expected) | {"SHA256SUMS", ".host-only/plan.json"},
            "unexpected stage files")
    for rel, h in hashes.items():
        require(s.digest(checked(root, rel)) == h, "stage hash mismatch: " + rel)
    for name, rel in ((s.CORE, expected[0]), (s.JAR, expected[1])):
        require(hashes[rel] == s.PINS[name], "accepted binary pin mismatch: " + name)
    return sorted(hashes, key=lambda p: (p.startswith("Roms/"), p)), hashes, roms


class Adb:
    def __init__(self, exe):
        self.exe = exe

    def run(self, *args):
        p = subprocess.run([self.exe, *args], stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, errors="replace", timeout=90)
        require(p.returncode == 0, "ADB failed: " + p.stdout)
        return p.stdout.strip()

    @staticmethod
    def windows(path):
        return subprocess.check_output(["wslpath", "-w", str(path)],
                                       stdin=subprocess.DEVNULL, text=True).strip()

    def shell(self, command):
        return self.run("shell", command).replace("\r", "")

    def marker(self, command, marker):
        require(self.shell(command + " && echo " + marker) == marker,
                "target preflight/command failed: " + command)

    def preflight(self):
        rows = [row.split() for row in self.run("devices").splitlines()
                if row.strip() and not row.startswith("List of devices attached")]
        require(len(rows) == 1 and len(rows[0]) == 2 and rows[0][1] == "device",
                "exactly one authorized ADB device required")
        self.marker('test -d /mnt/SDCARD/J2ME && test -d /mnt/SDCARD/Roms/PORTS'
                    ' && test -d /mnt/SDCARD/Roms/JAVA'
                    ' && test -f /mnt/SDCARD/J2ME/runtime/java8/jre/bin/java'
                    ' && test -f /mnt/SDCARD/J2ME/runtime/glibc/lib/ld-linux-armhf.so.3'
                    ' && test -f /mnt/mmc/CFW/retroarch/retroarch', "TF2_OK")

    def state(self, path):
        q = shlex.quote(path)
        state = self.shell("if test -d " + q + "; then echo DIR; elif test -f "
                           + q + "; then echo FILE; elif test -e " + q
                           + "; then echo OTHER; else echo MISSING; fi")
        require(state in ("DIR", "FILE", "OTHER", "MISSING"), "unexpected state: " + state)
        return state

    def pull(self, remote, local):
        self.run("pull", remote, self.windows(local))

    def push(self, local, remote):
        self.run("push", self.windows(local), remote)

    def mkdir(self, path):
        q = shlex.quote(path)
        self.marker("mkdir -p " + q + " && test -d " + q, "DIR_OK")

    def sync(self):
        self.marker("sync", "SYNC_OK")


def remote_hash(adb, remote, scratch):
    # New filename for every pull, never reuse a potentially stale readback.
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        p = Path(tmp) / "readback"
        adb.pull(remote, p)
        require(p.is_file(), "readback missing: " + remote)
        return s.digest(p)


def deploy(root, adb, *, install=False, resume=False):
    require(not resume or install, "--resume requires --install")
    root = root.resolve()
    files, hashes, roms = validate_stage(root)
    adb.preflight()
    with tempfile.TemporaryDirectory(prefix="pcm07-readback-", dir=Path.home()) as scratch:
        for remote, h in roms.items():
            require(adb.state(remote) == "FILE" and remote_hash(adb, remote, scratch) == h,
                    "ROM differs from staged snapshot: " + remote)
            print("ROM_OK", remote)
        for d in DIRS:
            state = adb.state(CARD + "/" + d)
            require(state == "MISSING" or (resume and state == "DIR"),
                    "directory conflict: " + d)
        # Preflight all destinations before the first write, including resume.
        for rel in files:
            remote = CARD + "/" + rel
            state = adb.state(remote)
            if state == "FILE" and resume:
                require(remote_hash(adb, remote, scratch) == hashes[rel],
                        "existing file differs: " + rel)
            else:
                require(state == "MISSING", "destination exists: " + rel)
        print("PCM07_PREFLIGHT_GATE=PASS", len(roms), "games", len(files), "files")
        if not install:
            print("DRY_RUN_ONLY: no device writes")
            return
        for d in DIRS:
            adb.mkdir(CARD + "/" + d)
        # No shortcuts published until the entire shared backend and profiles
        # have been copied and independently read back.
        for rel in files:
            remote = CARD + "/" + rel
            state = adb.state(remote)
            if state == "MISSING":
                adb.push(checked(root, rel), remote)
            else:
                require(resume and state == "FILE", "destination appeared: " + rel)
            require(remote_hash(adb, remote, scratch) == hashes[rel],
                    "postwrite readback mismatch: " + rel)
            print("INSTALLED_OK", rel)
        # Independent second full readback, including any resumed files.
        for i, rel in enumerate(files, 1):
            require(remote_hash(adb, CARD + "/" + rel, scratch) == hashes[rel],
                    "final readback mismatch: " + rel)
            print("VERIFIED", str(i) + "/" + str(len(files)), rel)
        for d in DIRS:
            require(adb.state(CARD + "/" + d) == "DIR", "missing directory: " + d)
        adb.sync()
        print("PCM07_DEPLOY_VERIFIED=" + str(len(files)) + "/" + str(len(files)))
        print("PCM07_DEPLOY_GATE=PASS")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("--adb", default=DEFAULT_ADB)
    parser.add_argument("--install", action="store_true", help="explicitly write new TF2 files")
    parser.add_argument("--resume", action="store_true", help="only accept byte-identical existing files")
    args = parser.parse_args()
    try:
        deploy(args.stage, Adb(args.adb), install=args.install, resume=args.resume)
    except (ValueError, OSError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as exc:
        parser.exit(1, "ABORT: " + str(exc) + "\n")
