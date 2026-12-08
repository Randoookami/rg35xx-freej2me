#!/usr/bin/env python3
"""Stage universal PCM from a local read-only snapshot; no SD or ADB writes."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "J2ME/pcm-universal-v1"
TARGET = "/mnt/SDCARD/" + PREFIX
BIN = "system/freej2me_plus_runtime/linux-arm/bin"
CORE = "freej2me_plus_libretro.so"
JAR = "freej2me_plus-lr.jar"
PINS = {
    CORE: "26bf63483394bc89ddc380cf2f9101a52e856f69d43e267e162ad403f36a37b1",
    JAR: "1c233f84551f3e141d80a04f71fd59e305d377144a971fe7325a58fbeb4ff9d9",
}
SOURCES = ("pcm06", "dmix", "universal")
AUDIO = {"freej2me_sound": "on", "freej2me_numsynths": "1",
         "freej2me_midifont": "off"}
OPTION = re.compile(r'(freej2me_[a-z0-9_]+)\s*=\s*"([^"\\\r\n]*)"')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"),
                                                 ROOT / "scripts" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_options(text):
    result = {}
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = OPTION.fullmatch(line.strip())
        require(match is not None, "invalid core option: " + repr(line))
        key, value = match.groups()
        require(key not in result, "duplicate core option: " + key)
        require(value.isascii() and all(32 <= ord(c) < 127 for c in value),
                "invalid option characters")
        result[key] = value
    return result


def option_text(values, generator):
    return "".join(key + " = " + generator.quoted(values[key]) + "\n"
                   for key in sorted(values))


def safe_local(path):
    home = Path.home().resolve()
    require(path.is_relative_to(home) and path != home,
            "snapshot and stage must be below Linux HOME")
    require(not str(path).startswith(("/mnt/", "/media/", "/run/media/")),
            "mounted drive is not a host workspace")


def discover(snapshot, g):
    directory = snapshot / "JAVA"
    require(directory.is_dir(), "missing local JAVA snapshot")
    jars = sorted((p for p in directory.iterdir() if p.suffix.lower() == ".jar"),
                  key=lambda p: p.name.casefold())
    require(0 < len(jars) <= 200, "expected 1..200 JARs")
    names = {}
    for p in jars:
        require(p.is_file() and not p.is_symlink(), "not a regular JAR: " + p.name)
        require(g.SAFE_JAR.fullmatch(p.name), "unsupported JAR name: " + p.name)
        require(p.name.casefold() not in names, "FAT case collision: " + p.name)
        names[p.name.casefold()] = p.name
    known = g.read_profiles()
    known_names = {x["rom_file"].casefold() for x in known}
    known = [dict(x, rom_file=names[x["rom_file"].casefold()])
             for x in known if x["rom_file"].casefold() in names]
    games = g.discover(known, directory)
    additional = load("stage-additional-jars")
    overrides = additional.read_profile_overrides(g, known_names)
    for game in games:
        game.update(overrides.get(game["rom_file"].casefold(), {}))
        g.validate_game(game)
    return games


def profile(snapshot, game, g):
    stem = Path(game["rom_file"]).stem
    seed, _ = g.make_config(game)
    values = parse_options(seed)
    values["freej2me_fps"] = "60"
    selected = "defaults"
    for source in SOURCES:
        p = snapshot / source / "FreeJ2ME-Plus" / (stem + ".opt")
        if p.exists():
            require(p.is_file() and not p.is_symlink(), "unsafe profile: " + str(p))
            values.update(parse_options(p.read_text("ascii")))
            selected = source
            break
    values.update(AUDIO)
    # Retain other per-game settings; validate the fundamental fields.
    g.validate_game(dict(game, resolution=values["freej2me_resolution"],
                         sound=values["freej2me_sound"],
                         backlight=values["freej2me_backlightcolor"]))
    return values, selected


def write(root, rel, value):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("x", encoding="ascii", newline="\n") as f:
        f.write(value)
    if p.suffix == ".sh" or p.name == "java":
        subprocess.run(["sh", "-n", str(p)], check=True)
        p.chmod(0o755)


def stage(snapshot, out):
    snapshot, out = snapshot.resolve(), out.resolve()
    safe_local(snapshot)
    safe_local(out)
    require(not out.exists(), "stage already exists")
    require(not out.is_relative_to(snapshot) and not snapshot.is_relative_to(out),
            "snapshot/stage overlap")
    for name, expected in PINS.items():
        p = snapshot / "artifacts" / name
        require(p.is_file() and not p.is_symlink() and digest(p) == expected,
                "accepted binary hash mismatch: " + name)
        print("PIN_OK", name, expected)
    g = load("stage-universal-launcher")
    old = load("stage-pcm06-hardware")
    games = discover(snapshot, g)
    plans = []
    paths = set()
    for game in games:
        values, source = profile(snapshot, game, g)
        ident = game["id"]
        stem = Path(game["rom_file"]).stem
        rels = [
            PREFIX + "/options/" + ident + ".opt",
            PREFIX + "/config/FreeJ2ME-Plus/" + stem + ".opt",
            PREFIX + "/launcher-config/" + ident + ".cfg",
            "Roms/PORTS/J2ME_PCM_" + ident.replace("-", "_") + ".sh",
        ]
        for rel in rels:
            require(rel.casefold() not in paths, "destination collision: " + rel)
            paths.add(rel.casefold())
        plans.append((game, values, source, rels))
    out.mkdir()
    try:
        base = out / PREFIX
        for d in (BIN, "core", "logs", "home", "saves", "states",
                  "options", "launcher-config", "config/FreeJ2ME-Plus"):
            (base / d).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(snapshot / "artifacts" / CORE, base / "core" / CORE)
        shutil.copyfile(snapshot / "artifacts" / JAR, base / BIN / JAR)
        write(base, BIN + "/java", old.WRAPPER.replace(old.BASE, TARGET))
        dispatch = g.DISPATCHER.replace("/J2ME/universal-v1", "/" + PREFIX).replace(
            'CORE="$CARD/J2ME/core/freej2me_plus_exit_test_libretro.so"',
            'CORE="$BASE/core/freej2me_plus_libretro.so"').replace(
            'JAVA_BIN="$CARD/J2ME/test-system/freej2me_plus_runtime/linux-arm/bin"',
            'JAVA_BIN="$BASE/system/freej2me_plus_runtime/linux-arm/bin"').replace(
            'LOGDIR="$CARD/J2ME/logs"', 'LOGDIR="$BASE/logs"')
        write(base, "dispatch.sh", dispatch)
        metadata = []
        for game, values, source, rels in plans:
            _, cfg = g.make_config(game)
            cfg = cfg.replace("/J2ME/test-system", "/" + PREFIX + "/system").replace(
                "/J2ME/test-saves", "/" + PREFIX + "/saves").replace(
                'savestate_directory = "' + TARGET + '/saves"',
                'savestate_directory = "' + TARGET + '/states"').replace(
                "/J2ME/universal-v1", "/" + PREFIX)
            cfg += ('audio_enable = "true"\naudio_mute_enable = "false"\n'
                    'audio_volume = "-12.0"\naudio_sync = "true"\n'
                    'audio_out_rate = "44100"\nauto_overrides_enable = "false"\n'
                    'auto_remaps_enable = "false"\nsavestate_auto_save = "false"\n'
                    'savestate_auto_load = "false"\n')
            opt = option_text(values, g)
            shortcut = ("#!/bin/sh\nexec /bin/sh " + shlex.quote(TARGET + "/dispatch.sh")
                        + " " + shlex.quote(game["id"]) + " "
                        + shlex.quote(g.ROMS + "/" + game["rom_file"]) + "\n")
            for rel, content in zip(rels, (opt, opt, cfg, shortcut)):
                write(out, rel, content)
            metadata.append({"id": game["id"], "rom_file": game["rom_file"],
                             "rom_sha256": digest(snapshot / "JAVA" / game["rom_file"]),
                             "resolution": values["freej2me_resolution"], "source": source})
            print("PROFILE", game["id"], values["freej2me_resolution"], source)
        files = sorted(p for p in out.rglob("*") if p.is_file())
        require(len(files) == 4 + 4 * len(games), "unexpected generated file count")
        write(out, "SHA256SUMS", "".join(digest(p) + "  " +
              p.relative_to(out).as_posix() + "\n" for p in files))
        write(out, ".host-only/plan.json",
              json.dumps({"schema_version": 1, "prefix": PREFIX, "games": metadata,
                          "files": len(files)}, ensure_ascii=True, indent=2) + "\n")
        subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=out, check=True)
    except BaseException:
        # Only a new, owned host staging folder, never the input snapshot.
        shutil.rmtree(out)
        raise
    print("PCM07_STAGE_GATE=PASS", len(games), "games", len(files), "files")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        stage(args.snapshot, args.destination)
    except (ValueError, OSError, KeyError, TypeError, RuntimeError,
            subprocess.CalledProcessError) as exc:
        parser.exit(1, "ERROR: " + str(exc) + "\n")
