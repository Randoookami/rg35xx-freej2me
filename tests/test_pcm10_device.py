import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from test_pcm07_deploy import FakeAdb
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("pcm10_device",ROOT/"scripts/pcm10-device.py")
p=importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)

class DeviceTest(unittest.TestCase):
    def setUp(self):
        self.m=m=p.backend()
        tmp=tempfile.TemporaryDirectory(dir=Path.home())
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        snap=root/"snapshot"
        (snap/"artifacts").mkdir(parents=True)
        (snap/"JAVA").mkdir()
        self.art=root/"artifacts"
        self.art.mkdir()
        for name in m.s.PINS:
            (snap/"artifacts"/name).write_bytes(name.encode())
            (self.art/name).write_bytes((name+" candidate").encode())
        (self.art/m.SOURCE_MARKER).write_text(m.SOURCE+"\n")
        def mock(obj,k,v):
            x=patch.object(obj,k,v);x.start();self.addCleanup(x.stop)
        mock(m.s,"PINS",{n:m.s.digest(snap/"artifacts"/n) for n in m.s.PINS})
        mock(m,"PINS",{n:m.s.digest(self.art/n) for n in m.PINS})
        for rom,_,_,_ in m.GAMES.values():
            (snap/"JAVA"/rom).write_bytes(rom.encode())
        mock(m,"GAMES",{i:(rom,m.s.digest(snap/"JAVA"/rom),res,name) for i,(rom,_,res,name) in m.GAMES.items()})
        (snap/"universal/FreeJ2ME-Plus").mkdir(parents=True)
        (snap/"universal/FreeJ2ME-Plus/The Sims Bowling.opt").write_text('freej2me_resolution = "360x360"\n')
        self.old=root/"original"
        m.s.stage(snap,self.old)
        self.out=root/"new"
        payload={m.CARD+"/"+rel:(self.old/rel).read_bytes() for rel in m.old_paths()}
        payload.update({remote:Path(remote).name.encode() for remote in m.roms()})
        self.adb=FakeAdb(payload)
        self.adb.files[m.CARD+"/"+m.OLD+"/options/bounce.opt"]+=b'freej2me_test_option = "kept"\n'
        self.baseline=dict(self.adb.files)

    def stage(self):
        p.stage(self.old,self.art,self.out,self.adb,self.m)
        self.assertEqual(self.adb.writes,[])

    def test_stage_install(self):
        m=self.m
        self.stage()
        p.deploy(self.out,self.adb,m)
        self.assertEqual(self.adb.writes,[])
        p.deploy(self.out,self.adb,m,write=True)
        pushes=[path for op,path in self.adb.writes if op=="push"]
        self.assertEqual(len(pushes),16)
        self.assertTrue(all("/Roms/PORTS/" in x for x in pushes[-3:]))
        self.assertTrue(all(self.adb.files[x]==v for x,v in self.baseline.items()))
        self.assertEqual((self.out/m.PREFIX/"options/bounce.opt").read_bytes(),self.baseline[m.CARD+"/"+m.OLD+"/options/bounce.opt"])

    def test_wrong_jar(self):
        (self.art/self.m.JAR).write_bytes(b"wrong")
        with self.assertRaises(ValueError):self.stage()

    def test_wrong_core(self):
        (self.art/self.m.CORE).write_bytes(b"wrong")
        with self.assertRaises(ValueError):self.stage()

    def test_collision(self):
        self.stage()
        self.adb.files[self.m.CARD+"/Roms/PORTS/J2ME_PCM10_Bounce_Tales.sh"]=b"existing"
        with self.assertRaises(ValueError):p.deploy(self.out,self.adb,self.m,write=True)
        self.assertEqual(self.adb.writes,[])

    def test_corrupt_jar_no_shortcuts(self):
        self.stage()
        m=self.m
        self.adb.corrupt=m.CARD+"/"+m.PREFIX+"/"+m.SHARED[1]
        with self.assertRaises(ValueError):p.deploy(self.out,self.adb,m,write=True)
        self.assertFalse(any("/Roms/PORTS/" in x for op,x in self.adb.writes))

    def test_live_option_drift(self):
        self.stage()
        m=self.m
        self.adb.files[m.CARD+"/"+m.OLD+"/options/bounce.opt"]+=b"changed"
        with self.assertRaises(ValueError):p.deploy(self.out,self.adb,m,write=True)
        self.assertEqual(self.adb.writes,[])

if __name__=="__main__":
    unittest.main()
