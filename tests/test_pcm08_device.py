import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_pcm07_deploy import FakeAdb
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("pcm08_device",ROOT/"scripts/pcm08-device.py")
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class DeviceTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=Path.home())
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        snap=root/"snapshot"
        (snap/"artifacts").mkdir(parents=True)
        (snap/"JAVA").mkdir()
        art=root/"artifacts"
        art.mkdir()
        for name in m.s.PINS:
            (snap/"artifacts"/name).write_bytes(name.encode())
            (art/name).write_bytes((name+" diagnostic").encode() if name==m.CORE else name.encode())
        (art/"PCM08_SOURCE").write_text(m.SOURCE+"\n")
        def mock(obj,k,v):
            p=patch.object(obj,k,v);p.start();self.addCleanup(p.stop)
        mock(m.s,"PINS",{n:m.s.digest(snap/"artifacts"/n) for n in m.s.PINS})
        mock(m,"PINS",{n:m.s.digest(art/n) for n in m.PINS})
        for rom,_,_,_ in m.GAMES.values():
            (snap/"JAVA"/rom).write_bytes(rom.encode())
        mock(m,"GAMES",{i:(rom,m.s.digest(snap/"JAVA"/rom),res,name) for i,(rom,_,res,name) in m.GAMES.items()})
        self.old=root/"original"
        m.s.stage(snap,self.old)
        self.art=art
        self.out=root/"new"
        payload={m.CARD+"/"+rel:(self.old/rel).read_bytes() for rel in m.old_paths()}
        payload.update({p:Path(p).name.encode() for p in m.roms()})
        self.adb=FakeAdb(payload)
        # Change an actual live option to prove it is preserved (not regenerated).
        rel=m.OLD+"/options/bounce.opt"
        self.adb.files[m.CARD+"/"+rel]+=b'freej2me_test_option = "kept"\n'
        self.baseline=dict(self.adb.files)

    def stage(self):
        m.stage(self.old,self.art,self.out,self.adb)
        self.assertEqual(self.adb.writes,[])
        self.assertEqual((self.out/m.PREFIX/"options/bounce.opt").read_bytes(),
                         self.baseline[m.CARD+"/"+m.OLD+"/options/bounce.opt"])

    def test_stage_and_install(self):
        self.stage()
        m.install(self.out,self.adb)
        self.assertEqual(self.adb.writes,[])
        m.install(self.out,self.adb,write=True)
        pushes=[p for op,p in self.adb.writes if op=="push"]
        self.assertEqual(len(pushes),12)
        self.assertTrue(all("/Roms/PORTS/" in p for p in pushes[-2:]))
        self.assertTrue(all(self.adb.files[p]==v for p,v in self.baseline.items()))

    def test_changed_baseline_aborts(self):
        self.stage()
        self.adb.files[m.CARD+"/"+m.OLD+"/options/bounce.opt"]+=b"changed"
        with self.assertRaises(ValueError):m.install(self.out,self.adb,write=True)
        self.assertEqual(self.adb.writes,[])

    def test_rejected_candidate(self):
        (self.art/m.CORE).write_bytes(b"wrong")
        with self.assertRaises(ValueError):self.stage()
        self.assertFalse(self.out.exists())

    def test_collision(self):
        self.stage()
        self.adb.files[m.CARD+"/Roms/PORTS/J2ME_PCM08_Sims.sh"]=b"existing"
        with self.assertRaises(ValueError):m.install(self.out,self.adb,write=True)
        self.assertEqual(self.adb.writes,[])

    def test_corrupt_backend_no_shortcuts(self):
        self.stage()
        self.adb.corrupt=m.CARD+"/"+m.PREFIX+"/core/"+m.CORE
        with self.assertRaises(ValueError):m.install(self.out,self.adb,write=True)
        self.assertFalse(any("/Roms/PORTS/" in p for op,p in self.adb.writes))

    def test_resume_identical(self):
        self.stage()
        rel=m.PREFIX+"/core/"+m.CORE
        self.adb.files[m.CARD+"/"+rel]=(self.out/rel).read_bytes()
        self.adb.dirs.add(m.CARD+"/"+m.PREFIX)
        m.install(self.out,self.adb,write=True,resume=True)
        self.assertNotIn(("push",m.CARD+"/"+rel),self.adb.writes)

    def test_manifest_escape(self):
        self.stage()
        with (self.out/"SHA256SUMS").open("a") as f:f.write("0"*64+"  ../outside\n")
        with self.assertRaises(ValueError):m.install(self.out,self.adb,write=True)
        self.assertEqual(self.adb.writes,[])

if __name__=="__main__":
    unittest.main()
