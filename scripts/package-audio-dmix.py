#!/usr/bin/env python3
"""Host-only dmix staging and additive TF2 installation. Dry-run by default."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "J2ME/audio-dmix-v1"
TARGET = "/mnt/SDCARD/" + PREFIX
CORE = "J2ME/core/freej2me_plus_exit_test_libretro.so"
BIN = "freej2me_plus_runtime/linux-arm/bin/"
JAR = "J2ME/test-system/" + BIN + "freej2me_plus-lr.jar"
JRE = "J2ME/runtime/java8/jre"
GLIBC = "J2ME/runtime/glibc"
MARKER = "J2ME/universal-v1/dispatch.sh"
PIN = {
    CORE: "d133db3464bcd93417958bf087957cd2377866343a1fb4f13bdd260db4d74a69",
    JAR: "79c049038530daf21b8e969e1c612d627d657d798510233409034f0483f7a867",
}
DEBS = (
    "2b18bdd309f0f127c2ab4829028c7ad89ac27bb3bf42cfc118a5701225131528",
    "76211f5f201ad1069b95d047863e0c1b51d8400c874b59e00f24f31f972b4036",
)
CONFIG_SHA = "40d9efe99e4f7a1b4927cc0e70cb54478c5eea9a1d187a426ac5f593baa81506"
PLAN = ".host-only/install-plan.json"


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def checked(root, rel):
    """Reject traversal, symlinks and FAT aliases, including existing parents."""
    parts = rel.split("/")
    for p in parts:
        check(p not in ("", ".", "..") and not p.endswith((" ", "."))
              and not re.search(r'[\\:\x00-\x1f<>|?*"]', p)
              and not re.fullmatch(r"(?i:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", p),
              "unsafe path: " + rel)
    path = root
    for p in parts:
        if path.is_dir():
            matches = [q.name for q in path.iterdir() if q.name.casefold() == p.casefold()]
            check(not matches or matches == [p], "case collision: " + rel)
        path = path / p
        check(not path.is_symlink(), "symlink: " + rel)
    return path


def regular(root, rel):
    p = checked(root, rel)
    check(p.is_file(), "missing file: " + rel)
    return p


def inventory(card, games):
    required = dict(PIN)
    for rel, expected in PIN.items():
        check(sha(regular(card, rel)) == expected, "pinned binary mismatch: " + rel)
    for rel in (MARKER, JRE + "/bin/java", GLIBC + "/lib/ld-linux-armhf.so.3",
                GLIBC + "/lib/arm-linux-gnueabihf/libc.so.6"):
        regular(card, rel)
    for folder in (JRE, GLIBC):
        root = checked(card, folder)
        for p in sorted(root.rglob("*")):
            rel = p.relative_to(card).as_posix()
            check(not p.is_symlink(), "runtime symlink: " + rel)
            if p.is_file():
                required[rel] = sha(regular(card, rel))
    required[MARKER] = sha(regular(card, MARKER))
    for g in games:
        rel = "Roms/JAVA/" + g["rom_file"]
        required[rel] = sha(regular(card, rel))
    return required


def load_generator():
    spec = importlib.util.spec_from_file_location("universal", ROOT / "scripts/stage-universal-launcher.py")
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    return g


def profiles(card, selected):
    g = load_generator()
    roms = checked(card, "Roms/JAVA")
    check(roms.is_dir(), "missing ROM directory")
    actual = {}
    for p in roms.iterdir():
        if p.suffix.lower() == ".jar" and p.is_file() and not p.is_symlink():
            key = p.name.casefold()
            check(key not in actual, "case-colliding ROMs")
            actual[key] = p.name
    known = g.read_profiles()
    known = [dict(x, rom_file=actual[x["rom_file"].casefold()]) for x in known
             if x["rom_file"].casefold() in actual]
    games = g.discover(known, roms)
    overrides = json.loads((ROOT / "profiles/additional-overrides.json").read_text())
    for game in games:
        for override in overrides["profiles"]:
            if game["rom_file"].casefold() == override["rom_file"].casefold():
                game.update({k: v for k, v in override.items() if k != "rom_file"})
        game["sound"] = "on"
        g.validate_game(game)
    if selected:
        wanted = {x.casefold() for x in selected}
        games = [x for x in games if x["rom_file"].casefold() in wanted]
        check({x["rom_file"].casefold() for x in games} == wanted, "selected ROM missing or unsafe")
    check(bool(games), "no supported JAR filenames")
    return g, games


def extract_alsa(debs, dest):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for deb, expected in zip(debs, DEBS):
            check(sha(deb) == expected, "Debian archive hash mismatch: " + str(deb))
            subprocess.run(["dpkg-deb", "-x", str(deb), str(root)], check=True)
        lib = root / "usr/lib/arm-linux-gnueabihf/libasound.so.2"
        data = root / "usr/share/alsa"
        check(lib.resolve().is_relative_to(root) and lib.is_file() and data.is_dir(),
              "unexpected ALSA package layout")
        (dest / "lib").mkdir(parents=True)
        shutil.copyfile(lib, dest / "lib/libasound.so.2")
        for p in sorted(data.rglob("*")):
            check(not p.is_symlink(), "unexpected ALSA data symlink: " + str(p))
            if p.is_file():
                out = dest / "share/alsa" / p.relative_to(data)
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, out)
        check((dest / "share/alsa/alsa.conf").is_file(), "missing ALSA config")


def write(root, rel, value):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("xb") as f:
        f.write(value.encode("ascii") if isinstance(value, str) else value)


def stage(dest, card, debs, selected):
    check(not dest.exists() and not dest.is_symlink(), "stage already exists")
    check(not dest.is_relative_to(card) and
          not re.match(r"^/(?:mnt/(?:[a-zA-Z]|SDCARD|mmc)|media|run/media)(?:/|$)", str(dest)),
          "stage must be on host storage")
    g, games = profiles(card, selected)
    required = inventory(card, games)
    config = ROOT / "audio/dmix/alsa-dmix-44100.conf"
    check(sha(config) == CONFIG_SHA, "baseline config hash mismatch")
    dest.mkdir(parents=True)
    try:
        extract_alsa(debs, dest / PREFIX / "alsa")
        cfg = config.read_text("ascii").replace("/J2ME/audio-diag-02/alsa", "/" + PREFIX + "/alsa")
        wrapper = (ROOT / "audio/dmix/java").read_text("ascii").replace(
            "/J2ME/audio-diag-02/alsa", "/" + PREFIX + "/alsa")
        write(dest, PREFIX + "/alsa-dmix-44100.conf", cfg)
        write(dest, PREFIX + "/system/" + BIN + "java", wrapper)
        write(dest, PREFIX + "/system/" + BIN + "freej2me_plus-lr.jar", regular(card, JAR).read_bytes())
        dispatcher = g.DISPATCHER.replace("/J2ME/universal-v1", "/" + PREFIX).replace(
            "/J2ME/test-system/", "/" + PREFIX + "/system/").replace(
            'LOGDIR="$CARD/J2ME/logs"', 'LOGDIR="$BASE/logs"').replace(
            'mkdir -p "$LOGDIR"', 'mkdir -p "$LOGDIR" "$BASE/saves" "$BASE/states"').replace(
            '"$JAVA_BIN/freej2me_plus-lr.jar" "$CFG"', '"$JAVA_BIN/freej2me_plus-lr.jar" "$BASE/alsa/lib/libasound.so.2" "$BASE/alsa-dmix-44100.conf" "$CFG"')
        write(dest, PREFIX + "/dispatch.sh", dispatcher)
        for game in games:
            ident = game["id"]
            opt, cfg = g.make_config(game)
            opt += 'freej2me_numsynths = "1"\nfreej2me_midifont = "off"\n'
            cfg = cfg.replace("/J2ME/test-system", "/" + PREFIX + "/system").replace(
                "/J2ME/test-saves", "/" + PREFIX + "/saves").replace(
                "savestate_directory = " + g.quoted(TARGET + "/saves"),
                "savestate_directory = " + g.quoted(TARGET + "/states")).replace(
                "/J2ME/universal-v1", "/" + PREFIX)
            cfg += 'audio_enable = "false"\n'
            write(dest, PREFIX + "/options/" + ident + ".opt", opt)
            write(dest, PREFIX + "/config/FreeJ2ME-Plus/" + Path(game["rom_file"]).stem + ".opt", opt)
            write(dest, PREFIX + "/launcher-config/" + ident + ".cfg", cfg)
            write(dest, "Roms/PORTS/J2ME_AUDIO_" + ident.replace("-", "_") + ".sh",
                  "#!/bin/sh\nexec /bin/sh " + shlex.quote(TARGET + "/dispatch.sh") + " " +
                  shlex.quote(ident) + " " + shlex.quote(g.ROMS + "/" + game["rom_file"]) + "\n")
        files = {}
        for p in sorted(dest.rglob("*")):
            if p.is_file():
                rel = p.relative_to(dest).as_posix()
                checked(dest, rel)
                if p.suffix == ".sh" or p.name == "java":
                    subprocess.run(["sh", "-n", str(p)], check=True)
                    p.chmod(0o755)
                files[rel] = sha(p)
        write(dest, PLAN, json.dumps({"schema": 1, "required": required, "files": files,
                                      "games": games, "debs": list(DEBS)}, indent=2) + "\n")
    except BaseException:
        # Only this newly created HOST stage is removed; never the card.
        shutil.rmtree(dest)
        raise
    print("DMIX_STAGE_OK", dest, len(files), "files")


def preflight(dest, card):
    check(not dest.is_relative_to(card) and not card.is_relative_to(dest), "stage/card overlap")
    plan = json.loads(regular(dest, PLAN).read_text("ascii"))
    check(plan["schema"] == 1 and plan["debs"] == list(DEBS), "unknown stage schema")
    check(plan["required"] == inventory(card, plan["games"]), "target dependency/ROM inventory changed")
    files = plan["files"]
    check(bool(files) and len({p.casefold() for p in files}) == len(files), "empty/colliding manifest")
    check(not checked(card, PREFIX).exists(), "audio namespace already exists (no overwrite)")
    actual = {p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()}
    check(actual == set(files) | {PLAN}, "unexpected stage file")
    for rel, digest in files.items():
        check(rel.startswith(PREFIX + "/") or
              re.fullmatch(r"Roms/PORTS/J2ME_AUDIO_[a-z0-9_]+\.sh", rel), "out-of-scope destination")
        check(sha(regular(dest, rel)) == digest, "stage hash mismatch: " + rel)
        check(not checked(card, rel).exists(), "destination exists: " + rel)
    check(shutil.disk_usage(card).free >= sum((dest / p).stat().st_size for p in files) + 16*1024*1024,
          "insufficient free space")
    return files


def install(dest, card, apply=False):
    files = preflight(dest, card)
    print("DMIX_PREFLIGHT_OK", len(files), "new files; target:", card)
    if not apply:
        return
    made, folders = [], []
    try:
        # Publish shortcuts last. Exclusive create protects existing files.
        for rel in sorted(files, key=lambda p: (p.startswith("Roms/"), p)):
            target = checked(card, rel)
            missing = []
            parent = target.parent
            while not parent.exists():
                missing.append(parent)
                parent = parent.parent
            for folder in reversed(missing):
                folder.mkdir()
                folders.append(folder)
            with target.open("xb") as f:
                made.append(target)
                with regular(dest, rel).open("rb") as source:
                    shutil.copyfileobj(source, f)
                f.flush()
                os.fsync(f.fileno())
            check(sha(target) == files[rel], "postwrite hash mismatch: " + rel)
        for rel, digest in files.items():
            check(sha(regular(card, rel)) == digest, "final hash mismatch: " + rel)
        os.sync()
    except BaseException:
        # Roll back only files/directories created in this invocation.
        for p in reversed(made):
            p.unlink()
        for p in reversed(folders):
            p.rmdir()
        os.sync()
        raise
    print("DMIX_INSTALL_OK", len(files), "new files")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("stage")
    s.add_argument("destination", type=Path)
    s.add_argument("--tf2", required=True, type=Path)
    s.add_argument("--libasound", required=True, type=Path)
    s.add_argument("--alsa-data", required=True, type=Path)
    s.add_argument("--only", action="append", default=[])
    i = sub.add_parser("install")
    i.add_argument("destination", type=Path)
    i.add_argument("--tf2", required=True, type=Path)
    i.add_argument("--apply", action="store_true")
    a = parser.parse_args()
    try:
        dest, card = a.destination.resolve(), a.tf2.resolve()
        check(card.is_dir() and str(card) not in ("/", "/mnt/mmc"), "invalid TF2 path")
        if a.command == "stage":
            stage(dest, card, [a.libasound.resolve(), a.alsa_data.resolve()], a.only)
        else:
            install(dest, card, a.apply)
    except (ValueError, OSError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        parser.exit(1, "STOP: " + str(exc) + "\n")


if __name__ == "__main__":
    main()
