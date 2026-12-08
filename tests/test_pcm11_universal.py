import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("pcm11", Path(__file__).resolve().parents[1] / "scripts/pcm11-universal.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class FakeAdb:
    def __init__(self, device):
        self.device = device
        self.writes = []
    def path(self, remote):
        return self.device / remote.removeprefix(m.d.CARD + "/")
    def preflight(self):
        pass
    def state(self, remote):
        p = self.path(remote)
        return "DIR" if p.is_dir() else "FILE" if p.is_file() else "MISSING"
    def mkdir(self, remote):
        self.writes.append(("mkdir", remote))
        self.path(remote).mkdir(parents=True, exist_ok=True)
    def push(self, local, remote):
        self.writes.append(("push", remote))
        shutil.copyfile(local, self.path(remote))
    def pull(self, remote, local):
        self.writes.append(("read", remote))
        shutil.copyfile(self.path(remote), local)
    def sync(self):
        self.writes.append(("sync", ""))
    def shell(self, command):
        return "PCM_LIST_BEGIN\nPCM_LIST_OK"


class UniversalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=Path.home())
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.results = self.root / "results"
        self.snap = self.results / "snapshot"
        self.out = self.root / "stage"
        self.snap.mkdir(parents=True)
        for ns in (m.OLD, m.PROBE, m.EXT):
            for rel in (m.DATA + "/config", m.DATA + "/rms"):
                (self.snap / ns / rel).mkdir(parents=True)
            for rel in m.SHARED:
                self.put(self.snap / ns / rel, ("#!/bin/sh\nBASE=/mnt/SDCARD/" + ns + "\n").encode())
            self.put(self.snap / ns / "system/freej2me_system/freej2me.conf", b"config")
        (self.snap / "J2ME/pcm10-video-v1").mkdir()
        self.pins = {}
        self.oldpins = {}
        for name, rel in m.PAIR.items():
            self.oldpins[name] = m.s.digest(self.put(self.snap / m.OLD / rel, ("old" + name).encode()))
            for ns in (m.PROBE, m.EXT):
                self.pins[name] = m.s.digest(self.put(self.snap / ns / rel, ("new" + name).encode()))
        self.games = {}
        for ident, rom in (("bounce", "Bounce.jar"), ("test", "Test.jar")):
            h = m.s.digest(self.put(self.snap / "JAVA" / rom, rom.encode()))
            self.games[ident] = (rom, h)
            opt = b'freej2me_resolution = "128x128"\n'
            self.put(self.snap / m.OLD / "options" / (ident + ".opt"), opt)
            self.put(self.snap / m.OLD / "config/FreeJ2ME-Plus" / (Path(rom).stem + ".opt"), opt + b'freej2me_sound = "on"\n')
            self.put(self.snap / m.OLD / "launcher-config" / (ident + ".cfg"), (m.OLD + "\n").encode())
        for ns in (m.OLD, m.PROBE):
            self.put(self.snap / ns / m.DATA / "config/Bounce/game.conf", b"same config")
            self.put(self.snap / ns / m.DATA / "rms/Bounce/store.rms", ns.encode())
            self.put(self.snap / ns / m.DATA / "rms/Bounce/store.1", ns.encode())
        self.put(self.snap / m.OLD / m.DATA / "rms/Other/store.rms", b"other")
        for obj, attr, value in ((m, "PINS", self.pins), (m.s, "PINS", self.oldpins), (m.p, "GAMES", self.games)):
            pa = patch.object(obj, attr, value)
            pa.start()
            self.addCleanup(pa.stop)
        self.seal()

    def put(self, path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def seal(self):
        other = self.results / "verification"
        if other.exists():
            shutil.rmtree(other)
        shutil.copytree(self.snap, other)
        inv = m.p.tree_manifest(self.snap)
        for name, obj in (("inventory.json", inv), ("profiles.json", m.p.profiles(self.snap)),
                          ("accepted-pair.json", {"schema": 1, "source": m.p.SOURCE, "sha256": self.pins,
                           "verified_device_namespaces": list(m.p.NAMESPACES[2:]),
                           "snapshot_files": sum(v is not None for v in inv.values())})):
            self.put(self.results / name, json.dumps(obj).encode())

    def test_stage_exact_pair_and_complete_profile(self):
        m.stage(self.results, self.out, True)
        files, dirs = m.validate(self.results, self.out)
        base = self.out / m.PREFIX
        self.assertEqual(m.s.digest(base / m.PAIR[m.s.CORE]), self.pins[m.s.CORE])
        self.assertEqual((base / "options/bounce.opt").read_bytes(), (base / "config/FreeJ2ME-Plus/Bounce.opt").read_bytes())
        self.assertIn(b'freej2me_sound = "on"', (base / "options/bounce.opt").read_bytes())
        self.assertIn(m.PREFIX, (base / "dispatch.sh").read_text())
        self.assertFalse(any(k.startswith("Roms/JAVA/") for k in files))
        self.assertIn(m.PREFIX + "/" + m.DATA + "/rms/Bounce", dirs)
        self.assertEqual((base / m.DATA / "rms/Bounce/store.1").read_bytes(), m.PROBE.encode())
        self.assertEqual((base / m.DATA / "rms/Other/store.rms").read_bytes(), b"other")
        self.assertEqual((self.snap / m.OLD / m.DATA / "rms/Bounce/store.1").read_bytes(), m.OLD.encode())

    def test_old_rms_choice(self):
        m.stage(self.results, self.out, False)
        self.assertEqual((self.out / m.PREFIX / m.DATA / "rms/Bounce/store.rms").read_bytes(), m.OLD.encode())

    def test_profile_conflict(self):
        self.put(self.snap / m.OLD / "options/bounce.opt", b'freej2me_resolution = "240x320"\n')
        self.seal()
        with self.assertRaisesRegex(ValueError, "conflicting profile"):
            m.stage(self.results, self.out, True)
        self.assertFalse(self.out.exists())

    def test_changed_snapshot(self):
        self.put(self.snap / m.OLD / m.DATA / "rms/Bounce/store.1", b"changed")
        with self.assertRaisesRegex(ValueError, "snapshot mismatch"):
            m.stage(self.results, self.out, True)

    def test_tampered_payload(self):
        m.stage(self.results, self.out, True)
        self.put(self.out / m.PREFIX / "dispatch.sh", b"changed")
        with self.assertRaisesRegex(ValueError, "stage differs"):
            m.validate(self.results, self.out)

    def test_dry_run_and_verified_install_order(self):
        m.stage(self.results, self.out, True)
        device = self.root / "device"
        (device / "Roms/PORTS").mkdir(parents=True)
        adb = FakeAdb(device)
        with patch.object(m.p, "capture", side_effect=lambda adb, dest: shutil.copytree(self.snap, dest)):
            m.deploy(self.results, self.out, adb)
            self.assertFalse(adb.writes)
            m.deploy(self.results, self.out, adb, install=True)
            files, _ = m.validate(self.results, self.out)
            for rel, h in files.items():
                self.assertEqual(m.s.digest(device / rel), h)
            first_port = next(i for i,(kind, path) in enumerate(adb.writes) if kind == "push" and "/Roms/PORTS/" in path)
            before = {path for kind, path in adb.writes[:first_port] if kind == "read"}
            self.assertTrue({m.d.CARD + "/" + rel for rel in files if not rel.startswith("Roms/")} <= before)
            with self.assertRaisesRegex(ValueError, "destination directory exists"):
                m.deploy(self.results, self.out, adb, install=True)

    def test_live_change_blocks_all_writes(self):
        m.stage(self.results, self.out, True)
        adb = FakeAdb(self.root / "device")
        def changed(adb, dest):
            shutil.copytree(self.snap, dest)
            self.put(dest / m.OLD / m.DATA / "rms/Bounce/extra", b"new")
        with patch.object(m.p, "capture", side_effect=changed):
            with self.assertRaisesRegex(ValueError, "live snapshot changed"):
                m.deploy(self.results, self.out, adb, install=True)
        self.assertFalse(adb.writes)


if __name__ == "__main__":
    unittest.main()
