"""Host tests with fake TF2; no physical device or proprietary binaries."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("dmix_pack", ROOT / "scripts/package-audio-dmix.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class PackagingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.card = Path(self.tmp.name) / "tf2"
        self.card.mkdir()
        self.dest = Path(self.tmp.name) / "stage"
        for rel in (m.CORE, m.JAR, m.MARKER, m.JRE + "/bin/java",
                    m.GLIBC + "/lib/ld-linux-armhf.so.3",
                    m.GLIBC + "/lib/arm-linux-gnueabihf/libc.so.6",
                    "Roms/JAVA/Bounce.jar", "Roms/JAVA/The Sims Bowling.jar",
                    "Roms/JAVA/Unknown.jar", "J2ME/test-saves/original.rms"):
            m.write(self.card, rel, rel)
        pins = {p: m.sha(self.card / p) for p in m.PIN}
        self.addCleanup(patch.stopall)
        patch.object(m, "PIN", pins).start()
        patch.object(m.os, "sync", lambda: None).start()
        def fake_alsa(debs, dest):
            m.write(dest, "lib/libasound.so.2", b"fake")
            m.write(dest, "share/alsa/alsa.conf", b"fake")
        patch.object(m, "extract_alsa", fake_alsa).start()

    def snapshot(self):
        return {p.relative_to(self.card).as_posix(): m.sha(p)
                for p in self.card.rglob("*") if p.is_file()}

    def stage(self):
        m.stage(self.dest, self.card, [], [])

    def test_stage_and_dry_run_are_read_only(self):
        old = self.snapshot()
        self.stage()
        m.install(self.dest, self.card)
        self.assertEqual(old, self.snapshot())
        plan = json.loads((self.dest / m.PLAN).read_text())
        self.assertEqual(len(plan["games"]), 3)
        for game in plan["games"]:
            opt = (self.dest / m.PREFIX / "options" / (game["id"] + ".opt")).read_text()
            self.assertIn('freej2me_sound = "on"', opt)
            self.assertIn('freej2me_numsynths = "1"', opt)
            if game["rom_file"] == "The Sims Bowling.jar":
                self.assertIn('freej2me_resolution = "360x360"', opt)
        config = (self.dest / m.PREFIX / "alsa-dmix-44100.conf").read_text()
        self.assertNotIn("audio-diag-02", config)
        self.assertIn("rate 44100", config)

    def test_install_and_no_overwrite(self):
        old = self.snapshot()
        self.stage()
        m.install(self.dest, self.card, True)
        self.assertEqual(old, {p: self.snapshot()[p] for p in old})
        installed = self.snapshot()
        with self.assertRaises(ValueError):
            m.install(self.dest, self.card, True)
        self.assertEqual(installed, self.snapshot())

    def test_tampered_stage(self):
        self.stage()
        (self.dest / m.PREFIX / "dispatch.sh").write_text("bad")
        old = self.snapshot()
        with self.assertRaises(ValueError):
            m.install(self.dest, self.card, True)
        self.assertEqual(old, self.snapshot())

    def test_changed_runtime(self):
        self.stage()
        (self.card / m.JRE / "bin/java").write_text("changed")
        with self.assertRaises(ValueError):
            m.install(self.dest, self.card, True)

    def test_case_collision(self):
        self.stage()
        (self.card / "J2ME/AUDIO-DMIX-V1").mkdir()
        with self.assertRaises(ValueError):
            m.install(self.dest, self.card, True)

    def test_rollback_on_copy_error(self):
        self.stage()
        old = self.snapshot()
        with patch.object(m.shutil, "copyfileobj", side_effect=OSError("simulated write failure")):
            with self.assertRaises(OSError):
                m.install(self.dest, self.card, True)
        self.assertEqual(old, self.snapshot())
        self.assertFalse((self.card / m.PREFIX).exists())

    def test_manifest_escape(self):
        self.stage()
        path = self.dest / m.PLAN
        plan = json.loads(path.read_text())
        plan["files"]["J2ME/audio-dmix-v1/../../existing"] = "0" * 64
        path.write_text(json.dumps(plan))
        with self.assertRaises(ValueError):
            m.install(self.dest, self.card, True)

    def test_bad_pinned_binary(self):
        (self.card / m.CORE).write_text("wrong")
        with self.assertRaises(ValueError):
            self.stage()
        self.assertFalse(self.dest.exists())

    def test_missing_selected(self):
        with self.assertRaises(ValueError):
            m.stage(self.dest, self.card, [], ["Missing.jar"])
        self.assertFalse(self.dest.exists())


if __name__ == "__main__":
    unittest.main()
