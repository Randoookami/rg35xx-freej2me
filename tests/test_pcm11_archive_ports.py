import importlib.util
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("archive11", Path(__file__).resolve().parents[1] / "scripts/pcm11-archive-ports.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.retire = {"J2ME_PCM_" + i.replace("-", "_") + ".sh" for i in m.p.GAMES} | m.LEGACY_PROBE
        self.keep = {"J2ME_PCM11_" + i.replace("-", "_") + ".sh" for i in m.p.GAMES}
        self.old = {"PORTS/" + n: "old-" + n for n in self.retire}
        self.old.update({"J2ME/old/saves/game.rms": "old-rms", "PORTS/": None})
        self.cur = {**self.old, **{"PORTS/" + n: "new-" + n for n in self.keep},
                    "J2ME/pcm11/saves/game.rms": "new-rms"}
        self.selected, _ = m.select(self.old, self.cur)
        self.device = {m.PORTS + "/" + n: self.cur["PORTS/" + n] for n in self.retire | self.keep}
        self.device[m.PORTS + "/Other game.sh"] = "other"
        self.dirs = {m.PORTS}
        self.moves = []
        self.syncs = 0

    def preflight(self):
        pass

    def state(self, path):
        return "FILE" if path in self.device else "DIR" if path in self.dirs else "MISSING"

    def mkdir(self, path):
        self.dirs.add(path)

    def marker(self, command, marker):
        self.assertEqual(marker, "MOVE_OK")
        src, dst = re.search(r" && mv (\S+) (\S+) && ", command).groups()
        self.assertIn(src, self.device)
        self.assertNotIn(dst, self.device)
        self.device[dst] = self.device.pop(src)
        self.moves.append((src, dst))

    def sync(self):
        self.syncs += 1

    def inventory(self, adb, directory):
        return sorted(k.rsplit("/", 1)[1] for k in self.device if k.rsplit("/", 1)[0] == directory)

    def capture(self, adb, dest):
        return {k:v for k,v in self.cur.items() if k not in {"PORTS/" + n for n in self.retire
               if m.PORTS + "/" + n not in self.device}}

    def run_archive(self, apply=False):
        with patch.object(m, "plan", return_value=(self.cur, self.selected, self.keep)), \
             patch.object(m, "capture", side_effect=self.capture), \
             patch.object(m.archive_tool, "inventory", side_effect=self.inventory), \
             patch.object(m.d, "remote_hash", side_effect=lambda adb,path,scratch:self.device[path]):
            m.run(Path("previous"), Path("backup"), Path("stage"), self, apply=apply)

    def test_exact_sets(self):
        self.assertEqual(len(self.selected), 14)
        self.assertEqual(len(self.keep), 8)
        self.assertFalse(self.selected.keys() & self.keep)

    def test_unknown_shortcut_rejected(self):
        with self.assertRaisesRegex(ValueError, "unexpected J2ME"):
            m.select(self.old, {**self.cur, "PORTS/J2ME_unknown.sh":"unknown"})

    def test_old_data_change_rejected(self):
        with self.assertRaisesRegex(ValueError, "old backup entries changed"):
            m.select(self.old, {**self.cur, "J2ME/old/saves/game.rms":"changed"})

    def test_dry_run_no_writes(self):
        self.run_archive()
        self.assertEqual(self.moves, [])
        self.assertNotIn(m.ARCHIVE, self.dirs)
        self.assertEqual(self.syncs, 0)

    def test_archive_only_known_shortcuts(self):
        self.run_archive(apply=True)
        self.assertEqual(len(self.moves), 14)
        self.assertEqual(set(self.inventory(self, m.ARCHIVE)), self.retire)
        self.assertEqual(set(self.inventory(self, m.PORTS)), self.keep | {"Other game.sh"})
        self.assertEqual(self.syncs, 1)

    def test_changed_candidate_blocks_all_moves(self):
        self.device[m.PORTS + "/" + next(iter(self.retire))] = "changed"
        with self.assertRaisesRegex(ValueError, "candidate mismatch"):
            self.run_archive(apply=True)
        self.assertEqual(self.moves, [])
        self.assertNotIn(m.ARCHIVE, self.dirs)

    def test_existing_archive_blocks_all_moves(self):
        self.dirs.add(m.ARCHIVE)
        with self.assertRaisesRegex(ValueError, "archive exists"):
            self.run_archive(apply=True)
        self.assertEqual(self.moves, [])


if __name__ == "__main__":
    unittest.main()
