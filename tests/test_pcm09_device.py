import importlib.util
from pathlib import Path
import tempfile
import unittest

from test_pcm07_deploy import FakeAdb
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("pcm09_device",ROOT/"scripts/pcm09-device.py")
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class PairTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=Path.home())
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.arms=m.pair()
        a=self.arms[100]
        snap=root/"snapshot"
        (snap/"artifacts").mkdir(parents=True)
        (snap/"JAVA").mkdir()
        self.art=root/"artifacts"
        self.art.mkdir()
        for name in a.s.PINS:
            (snap/"artifacts"/name).write_bytes(name.encode())
            (self.art/name).write_bytes((name+" pause probe").encode() if name==a.JAR else name.encode())
        (self.art/"PCM09_SOURCE").write_text(m.SOURCE+"\n")
        for rom in ("Bounce.jar","Diamond Rush.jar",m.ROM):
            (snap/"JAVA"/rom).write_bytes(rom.encode())
        for arm in self.arms.values():
            arm.s.PINS={n:arm.s.digest(snap/"artifacts"/n) for n in arm.s.PINS}
            arm.PINS={n:arm.s.digest(self.art/n) for n in arm.PINS}
            arm.GAMES={i:(rom,arm.s.digest(snap/"JAVA"/rom),res,name) for i,(rom,_,res,name) in arm.GAMES.items()}
        self.old=root/"original"
        a.s.stage(snap,self.old)
        payload={a.CARD+"/"+rel:(self.old/rel).read_bytes() for rel in a.old_paths()}
        payload.update({p:Path(p).name.encode() for p in a.roms()})
        self.adb=FakeAdb(payload)
        self.baseline=dict(payload)
        self.out=root/"pair"

    def stage(self):
        m.stage(self.old,self.art,self.out,self.adb,self.arms)
        self.assertEqual(self.adb.writes,[])

    def test_pair_and_install(self):
        self.stage()
        for k,a in self.arms.items():
            shortcut=self.out/str(k)/"Roms/PORTS"/("J2ME_PCM09_Sims_"+str(k)+".sh")
            self.assertIn("pauseDelayMs="+str(k),shortcut.read_text())
            self.assertIn("pauseTrace=true",shortcut.read_text())
            self.assertIn(a.PREFIX,shortcut.read_text())
            self.assertNotIn("DisableExplicitGC",shortcut.read_text())
        m.deploy(self.out,self.adb,self.arms)
        self.assertEqual(self.adb.writes,[])
        m.deploy(self.out,self.adb,self.arms,write=True)
        pushes=[p for op,p in self.adb.writes if op=="push"]
        self.assertEqual(len(pushes),16)
        self.assertTrue(all(self.adb.files[p]==v for p,v in self.baseline.items()))

    def test_second_arm_collision_blocks_both(self):
        self.stage()
        self.adb.files["/mnt/SDCARD/Roms/PORTS/J2ME_PCM09_Sims_1000.sh"]=b"existing"
        with self.assertRaises(ValueError):m.deploy(self.out,self.adb,self.arms,write=True)
        self.assertEqual(self.adb.writes,[])

    def test_changed_source_blocks_both(self):
        self.stage()
        p="/mnt/SDCARD/"+self.arms[100].OLD+"/options/"+m.IDENT+".opt"
        self.adb.files[p]+=b"changed"
        with self.assertRaises(ValueError):m.deploy(self.out,self.adb,self.arms,write=True)
        self.assertEqual(self.adb.writes,[])

    def test_shortcut_tamper(self):
        self.stage()
        p=self.out/"1000/Roms/PORTS/J2ME_PCM09_Sims_1000.sh"
        p.write_text(p.read_text().replace("pauseDelayMs=1000","pauseDelayMs=100"))
        with self.assertRaises(ValueError):m.deploy(self.out,self.adb,self.arms,write=True)
        self.assertEqual(self.adb.writes,[])

    def test_wrong_candidate(self):
        (self.art/self.arms[100].JAR).write_bytes(b"wrong")
        with self.assertRaises(ValueError):self.stage()
        self.assertFalse(self.out.exists())

    def test_corrupt_first_backend(self):
        self.stage()
        a=self.arms[100]
        self.adb.corrupt=a.CARD+"/"+a.PREFIX+"/core/"+a.CORE
        with self.assertRaises(ValueError):m.deploy(self.out,self.adb,self.arms,write=True)
        self.assertFalse(any("/Roms/PORTS/" in p for op,p in self.adb.writes))

if __name__=="__main__":
    unittest.main()
