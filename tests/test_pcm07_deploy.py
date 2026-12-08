import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("pcm07_deploy", ROOT / "scripts/deploy-pcm07-universal.py")
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)


class FakeAdb:
    def __init__(self, roms):
        self.files = dict(roms)
        self.dirs = set()
        self.writes = []
        self.corrupt = None

    def preflight(self):
        pass

    def state(self, path):
        return "FILE" if path in self.files else "DIR" if path in self.dirs else "MISSING"

    def pull(self, remote, local):
        local.write_bytes(self.files[remote])

    def push(self, local, remote):
        if remote in self.files:
            raise AssertionError("overwrite")
        self.writes.append(("push", remote))
        self.files[remote] = b"corrupt" if remote == self.corrupt else local.read_bytes()

    def mkdir(self, path):
        self.writes.append(("mkdir", path))
        self.dirs.add(path)

    def sync(self):
        self.writes.append(("sync", ""))


class DeployTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=Path.home())
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        snapshot = root / "snapshot"
        (snapshot / "artifacts").mkdir(parents=True)
        (snapshot / "JAVA").mkdir()
        for name in d.s.PINS:
            (snapshot / "artifacts" / name).write_bytes(name.encode())
        pins = {name: d.s.digest(snapshot / "artifacts" / name) for name in d.s.PINS}
        patcher = patch.object(d.s, "PINS", pins)
        patcher.start()
        self.addCleanup(patcher.stop)
        roms = {}
        for name in ("Bounce.jar", "Diamond Rush.jar", "New Game.jar"):
            payload = name.encode()
            (snapshot / "JAVA" / name).write_bytes(payload)
            roms[d.CARD + "/Roms/JAVA/" + name] = payload
        self.root = root / "stage"
        d.s.stage(snapshot, self.root)
        self.adb = FakeAdb(roms)
        self.files, self.hashes, self.roms = d.validate_stage(self.root)

    def test_dry_run_no_writes(self):
        d.deploy(self.root, self.adb)
        self.assertEqual(self.adb.writes, [])

    def test_install_all_shortcuts_last(self):
        d.deploy(self.root, self.adb, install=True)
        pushes = [p for op, p in self.adb.writes if op == "push"]
        self.assertEqual(pushes, [d.CARD + "/" + rel for rel in self.files])
        self.assertEqual(len(pushes), 16)
        self.assertEqual(self.adb.writes[-1], ("sync", ""))

    def test_rom_change_aborts_before_writes(self):
        self.adb.files[next(iter(self.roms))] = b"changed"
        with self.assertRaises(ValueError):
            d.deploy(self.root, self.adb, install=True)
        self.assertEqual(self.adb.writes, [])

    def test_destination_conflict_aborts(self):
        self.adb.files[d.CARD + "/" + self.files[-1]] = b"existing"
        with self.assertRaises(ValueError):
            d.deploy(self.root, self.adb, install=True)
        self.assertEqual(self.adb.writes, [])

    def test_resume_identical_only(self):
        rel = self.files[0]
        remote = d.CARD + "/" + rel
        self.adb.files[remote] = (self.root / rel).read_bytes()
        self.adb.dirs.add(d.CARD + "/" + d.s.PREFIX)
        d.deploy(self.root, self.adb, install=True, resume=True)
        self.assertNotIn(("push", remote), self.adb.writes)
        self.adb.files[remote] = b"different"
        self.adb.writes.clear()
        with self.assertRaises(ValueError):
            d.deploy(self.root, self.adb, install=True, resume=True)
        self.assertEqual(self.adb.writes, [])

    def test_bad_readback_does_not_publish_shortcuts(self):
        self.adb.corrupt = d.CARD + "/" + self.files[0]
        with self.assertRaises(ValueError):
            d.deploy(self.root, self.adb, install=True)
        self.assertFalse(any("/Roms/PORTS/" in p for op, p in self.adb.writes))

    def test_extra_or_tampered_file_aborts_before_writes(self):
        extra = self.root / "extra"
        extra.write_bytes(b"extra")
        with self.assertRaises(ValueError):
            d.deploy(self.root, self.adb, install=True)
        extra.unlink()
        (self.root / self.files[0]).write_bytes(b"modified")
        with self.assertRaises(ValueError):
            d.deploy(self.root, self.adb, install=True)
        self.assertEqual(self.adb.writes, [])

    def test_manifest_traversal_rejected(self):
        with (self.root / "SHA256SUMS").open("a") as f:
            f.write("0" * 64 + "  ../../outside\n")
        with self.assertRaises(ValueError):
            d.deploy(self.root, self.adb, install=True)
        self.assertEqual(self.adb.writes, [])


if __name__ == "__main__":
    unittest.main()
