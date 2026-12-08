import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("pcm07", ROOT / "scripts/stage-pcm07-universal.py")
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


class StageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=Path.home())
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.snapshot = self.root / "snapshot"
        (self.snapshot / "artifacts").mkdir(parents=True)
        (self.snapshot / "JAVA").mkdir()
        for name in p.PINS:
            (self.snapshot / "artifacts" / name).write_bytes(name.encode())
        self.pins = {name: p.digest(self.snapshot / "artifacts" / name) for name in p.PINS}
        for name in ("Bounce.jar", "Diamond Rush.jar", "The Sims Bowling.jar", "New Game.jar"):
            (self.snapshot / "JAVA" / name).write_bytes(b"test")
        self.out = self.root / "out"

    def put(self, source, stem, text):
        path = self.snapshot / source / "FreeJ2ME-Plus" / (stem + ".opt")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="ascii")

    def stage(self):
        with patch.object(p, "PINS", self.pins):
            p.stage(self.snapshot, self.out)

    def test_profile_precedence_and_manifest(self):
        self.put("universal", "Bounce", 'freej2me_resolution = "240x320"\n')
        self.put("dmix", "Bounce", 'freej2me_resolution = "176x208"\n')
        self.put("pcm06", "Bounce", 'freej2me_resolution = "128x128"\n'
                 'freej2me_phone = "Nokia"\nfreej2me_sound = "off"\n'
                 'freej2me_numsynths = "4"\n')
        self.stage()
        base = self.out / p.PREFIX
        values = p.parse_options((base / "options/bounce.opt").read_text())
        self.assertEqual(values["freej2me_resolution"], "128x128")
        self.assertEqual(values["freej2me_phone"], "Nokia")
        self.assertEqual(values["freej2me_sound"], "on")
        self.assertEqual(values["freej2me_numsynths"], "1")
        self.assertEqual((base / "options/bounce.opt").read_bytes(),
                         (base / "config/FreeJ2ME-Plus/Bounce.opt").read_bytes())
        plan = json.loads((self.out / ".host-only/plan.json").read_text())
        self.assertEqual(plan["files"], 20)
        self.assertEqual(len((self.out / "SHA256SUMS").read_text().splitlines()), 20)
        rows = {x["rom_file"]: x for x in plan["games"]}
        self.assertEqual(rows["The Sims Bowling.jar"]["resolution"], "360x360")
        self.assertEqual(rows["New Game.jar"]["resolution"], "240x320")
        self.assertEqual(rows["Bounce.jar"]["source"], "pcm06")
        dispatcher = (base / "dispatch.sh").read_text()
        self.assertIn("CARD=/mnt/SDCARD\n", dispatcher)
        self.assertIn('BASE="$CARD/' + p.PREFIX + '"\n', dispatcher)
        self.assertIn('savefile_directory = "' + p.TARGET + '/saves"', 
                      (base / "launcher-config/bounce.cfg").read_text())
        self.assertIn('BASE=' + p.TARGET + '\n', (base / p.BIN / "java").read_text())
        self.assertNotIn("pcm06-hardware-01", (base / p.BIN / "java").read_text())
        self.assertFalse(any((base / "saves").iterdir()))
        with self.assertRaises(ValueError):
            self.stage()

    def test_bad_binary_rejected_before_output(self):
        with self.assertRaises(ValueError):
            p.stage(self.snapshot, self.out)
        self.assertFalse(self.out.exists())

    def test_case_collision_rejected(self):
        (self.snapshot / "JAVA/bounce.JAR").write_bytes(b"other")
        with self.assertRaises(ValueError):
            self.stage()
        self.assertFalse(self.out.exists())

    def test_duplicate_option_rejected(self):
        self.put("dmix", "Bounce", 'freej2me_sound = "on"\nfreej2me_sound = "off"\n')
        with self.assertRaises(ValueError):
            self.stage()
        self.assertFalse(self.out.exists())

    def test_dmix_and_universal_fallback(self):
        self.put("dmix", "The Sims Bowling", 'freej2me_resolution = "360x360"\n'
                 'freej2me_rotate = "90"\n')
        self.put("universal", "New Game", 'freej2me_resolution = "176x220"\n')
        self.stage()
        plan = json.loads((self.out / ".host-only/plan.json").read_text())
        rows = {x["rom_file"]: x for x in plan["games"]}
        self.assertEqual(rows["The Sims Bowling.jar"]["source"], "dmix")
        self.assertEqual(rows["New Game.jar"]["source"], "universal")
        self.assertEqual(rows["New Game.jar"]["resolution"], "176x220")


if __name__ == "__main__":
    unittest.main()
