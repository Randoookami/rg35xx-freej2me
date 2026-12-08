import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from test_pcm07_deploy import FakeAdb
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("pcm_add",ROOT/"scripts/pcm-universal-add.py")
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class AddTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=Path.home())
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        snap=root/"snapshot"
        (snap/"artifacts").mkdir(parents=True)
        (snap/"JAVA").mkdir()
        for name in m.s.PINS:
            (snap/"artifacts"/name).write_bytes(name.encode())
        p=patch.object(m.s,"PINS",{n:m.s.digest(snap/"artifacts"/n) for n in m.s.PINS})
        p.start()
        self.addCleanup(p.stop)
        for name in ("Bounce.jar","Diamond Rush.jar"):
            (snap/"JAVA"/name).write_bytes(name.encode())
        self.old=root/"original"
        m.s.stage(snap,self.old)
        files,_,roms=m.d.validate_stage(self.old)
        payload={m.d.CARD+"/"+p:(self.old/p).read_bytes() for p in files}
        payload.update({p:Path(p).name.encode() for p in roms})
        self.adb=FakeAdb(payload)
        self.adb.dirs.update(m.d.CARD+"/"+p for p in m.DEST_DIRS)
        self.baseline=dict(payload)
        self.out=root/"addition"
        self.jars=[root/"New One.jar",root/"New Two.jar"]
        for j in self.jars:
            with zipfile.ZipFile(j,"w") as z:
                z.writestr("META-INF/MANIFEST.MF","Manifest-Version: 1.0\n")
                z.writestr("Test.class",b"fixture")

    def stage(self):
        m.stage(self.old,self.out,self.jars)

    def test_add(self):
        self.stage()
        m.deploy(self.old,self.out,self.adb)
        self.assertEqual(self.adb.writes,[])
        m.deploy(self.old,self.out,self.adb,install=True)
        pushes=[p for op,p in self.adb.writes if op=="push"]
        self.assertEqual(len(pushes),10)
        self.assertTrue(all("/Roms/PORTS/" in p for p in pushes[-2:]))
        self.assertTrue(all(self.adb.files[p]==v for p,v in self.baseline.items()))
        self.assertFalse(any(p.endswith((".so","freej2me_plus-lr.jar","dispatch.sh")) for p in pushes))

    def test_existing_rom_blocks_all(self):
        self.stage()
        self.adb.files[m.d.CARD+"/Roms/JAVA/New Two.jar"]=b"existing"
        with self.assertRaises(ValueError):m.deploy(self.old,self.out,self.adb,install=True)
        self.assertEqual(self.adb.writes,[])

    def test_existing_profile_blocks_all(self):
        self.stage()
        payload,_,_=m.validate(self.old,self.out)
        p=next(k for k in payload if k.endswith(".opt"))
        self.adb.files[m.d.CARD+"/"+p]=b"existing"
        with self.assertRaises(ValueError):m.deploy(self.old,self.out,self.adb,install=True)
        self.assertEqual(self.adb.writes,[])

    def test_shared_drift(self):
        self.stage()
        self.adb.files[m.d.CARD+"/"+m.s.PREFIX+"/dispatch.sh"]=b"changed"
        with self.assertRaises(ValueError):m.deploy(self.old,self.out,self.adb,install=True)
        self.assertEqual(self.adb.writes,[])

    def test_bad_rom(self):
        self.jars[0].write_bytes(b"not a zip")
        with self.assertRaises(zipfile.BadZipFile):self.stage()
        self.assertFalse(self.out.exists())

    def test_corrupt_readback(self):
        self.stage()
        self.adb.corrupt=m.d.CARD+"/Roms/JAVA/New One.jar"
        with self.assertRaises(ValueError):m.deploy(self.old,self.out,self.adb,install=True)
        self.assertFalse(any("/Roms/PORTS/" in p for op,p in self.adb.writes))

    def test_resume(self):
        self.stage()
        rel="Roms/JAVA/New One.jar"
        self.adb.files[m.d.CARD+"/"+rel]=self.jars[0].read_bytes()
        m.deploy(self.old,self.out,self.adb,install=True,resume=True)
        self.assertNotIn(("push",m.d.CARD+"/"+rel),self.adb.writes)

    def test_tampered_snapshot(self):
        self.stage()
        with zipfile.ZipFile(self.out/"JAVA/New One.jar","a") as z:z.writestr("extra",b"x")
        with self.assertRaises(ValueError):m.deploy(self.old,self.out,self.adb,install=True)
        self.assertEqual(self.adb.writes,[])

if __name__=="__main__":
    unittest.main()
