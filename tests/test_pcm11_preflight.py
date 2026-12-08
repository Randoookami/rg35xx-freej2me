import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("preflight", Path(__file__).resolve().parents[1] / "scripts/pcm11-preflight.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class FakeAdb:
    def __init__(self, root):
        self.root = root
        self.writes = []
    def local(self, remote):
        return self.root / remote.removeprefix(m.d.CARD + "/")
    def state(self, remote):
        p = self.local(remote)
        return "DIR" if p.is_dir() else "FILE" if p.is_file() else "MISSING"
    def pull(self, remote, local):
        p = self.local(remote)
        if p.is_dir():
            shutil.copytree(p, local / p.name)
        else:
            shutil.copyfile(p, local)
    def shell(self, command):
        if "PCM_LIST_BEGIN" not in command:
            raise AssertionError("expected framed inventory")
        names = sorted(p.name for p in (self.root / "Roms/PORTS").iterdir())
        return "\n\n".join(["PCM_LIST_BEGIN"] + ["PCM_ENTRY:./" + n for n in names] + ["PCM_LIST_OK"])


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
    def put(self, root, rel, data=b"x"):
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return p
    def test_snapshot_independent_and_changed(self):
        a, b = self.root / "a", self.root / "b"
        self.put(a, "RMS/game/store", b"old")
        shutil.copytree(a, b)
        self.assertEqual(m.compare_snapshots(a, b)["RMS/game/store"], m.s.digest(a / "RMS/game/store"))
        self.put(b, "RMS/game/store", b"new")
        with self.assertRaisesRegex(ValueError, "snapshot mismatch"):
            m.compare_snapshots(a, b)
    def test_extra_file_rejected(self):
        a, b = self.root / "a", self.root / "b"
        a.mkdir()
        self.put(b, "extra")
        with self.assertRaisesRegex(ValueError, "snapshot mismatch"):
            m.compare_snapshots(a, b)
    def test_symlink_rejected(self):
        a = self.root / "a"
        self.put(a, "real")
        (a / "link").symlink_to(a / "real")
        with self.assertRaisesRegex(ValueError, "symlink"):
            m.tree_manifest(a)
    def test_pair_must_match_both_namespaces(self):
        pins = {}
        for ns in m.NAMESPACES[2:]:
            base = self.root / "J2ME" / ns
            for name, rel in ((m.s.CORE, "core/" + m.s.CORE), (m.s.JAR, m.s.BIN + "/" + m.s.JAR)):
                pins[name] = m.s.digest(self.put(base, rel, name.encode()))
        m.verify_pair(self.root, pins)
        self.put(self.root / "J2ME" / m.NAMESPACES[3], "core/" + m.s.CORE, b"wrong")
        with self.assertRaisesRegex(ValueError, "physical pair mismatch"):
            m.verify_pair(self.root, pins)
    def test_source_and_manifest_fail_closed(self):
        art = self.root / "art"
        self.put(art, "PCM10_PROBE_SOURCE", b"wrong")
        with self.assertRaisesRegex(ValueError, "unexpected probe source"):
            m.artifact_pins(art)
        self.put(art, "PCM10_PROBE_SOURCE", m.SOURCE.encode())
        self.put(art, m.s.CORE, b"PCM10_PROBE_FIRST_FRAME")
        jar = self.put(art, m.s.JAR, b"fake")
        self.put(art, "SHA256SUMS", b"wrong")
        with patch.object(m, "JAVA_HASH", m.s.digest(jar)):
            with self.assertRaisesRegex(ValueError, "build manifest mismatch"):
                m.artifact_pins(art)
    def test_capture_read_only_and_rom_pin(self):
        device = self.root / "device"
        for ns in m.NAMESPACES:
            self.put(device, "J2ME/" + ns + "/home/rms/store")
        rom = self.put(device, "Roms/JAVA/Test Game.jar", b"rom")
        self.put(device, "Roms/PORTS/J2ME_test.sh")
        self.put(device, "Roms/PORTS/Other.sh")
        adb = FakeAdb(device)
        with patch.object(m, "GAMES", {"test": (rom.name, m.s.digest(rom))}):
            a, b = self.root / "a", self.root / "b"
            m.capture(adb, a)
            m.capture(adb, b)
            m.compare_snapshots(a, b)
            self.assertFalse((a / "PORTS/Other.sh").exists())
            self.assertEqual(adb.writes, [])
            rom.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "ROM mismatch"):
                m.capture(adb, self.root / "c")
    def test_ports_blank_lines_and_spaces(self):
        device = self.root / "device"
        self.put(device, "Roms/PORTS/J2ME Game.sh")
        self.put(device, "Roms/PORTS/Other.sh")
        (device / "Roms/PORTS/J2ME_directory").mkdir()
        self.assertEqual(m.ports(FakeAdb(device)), [m.d.CARD + "/Roms/PORTS/J2ME Game.sh"])
    def test_ports_reject_duplicate_or_malformed_record(self):
        adb = FakeAdb(self.root)
        for raw in (
            "PCM_LIST_BEGIN\n\nPCM_ENTRY:./J2ME.sh\nPCM_ENTRY:./J2ME.sh\nPCM_LIST_OK",
            "PCM_LIST_BEGIN\nunexpected\nPCM_LIST_OK",
            "PCM_LIST_BEGIN\nPCM_ENTRY:./J2ME.sh",
        ):
            with self.subTest(raw=raw), patch.object(adb, "shell", return_value=raw):
                with self.assertRaises(ValueError):
                    m.ports(adb)
    def test_ports_reject_fat_case_collision(self):
        device = self.root / "device"
        self.put(device, "Roms/PORTS/J2ME_Game.sh")
        self.put(device, "Roms/PORTS/J2ME_GAME.sh")
        with self.assertRaisesRegex(ValueError, "FAT PORTS name collision"):
            m.ports(FakeAdb(device))
    def test_profiles_keep_conflicting_values(self):
        with patch.object(m, "GAMES", {"test": ("Test.jar", "0"*64)}):
            base = self.root / "J2ME" / m.NAMESPACES[0]
            self.put(base, "options/test.opt", b'freej2me_resolution = "240x320"\n')
            self.put(base, "config/FreeJ2ME-Plus/Test.opt", b'freej2me_resolution = "360x360"\n')
            rows = m.profiles(self.root)["test"]
            self.assertEqual({v["options"]["freej2me_resolution"] for v in rows.values()}, {"240x320", "360x360"})


if __name__ == "__main__":
    unittest.main()
