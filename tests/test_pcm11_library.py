import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

spec=importlib.util.spec_from_file_location("library11",Path(__file__).resolve().parents[1]/"scripts/pcm11-library.py")
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

def digest(data):
    return hashlib.sha256(data).hexdigest()

class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=Path.home())
        self.addCleanup(self.tmp.cleanup)
        self.stage=Path(self.tmp.name)/"stage"
        self.stage.mkdir()
        opt='freej2me_resolution = "240x320"\nfreej2me_sound = "on"\nfreej2me_fps = "60"\n'
        opt+="".join('freej2me_test%d = "x"\n'%i for i in range(44))
        cfg='core_options_path = "'+m.TARGET+"/options/"+m.TEMPLATE_ID+'.opt"\n'
        self.templates={m.TEMPLATE:opt,m.CFG_TEMPLATE:cfg}
        for rel,content in self.templates.items():
            m.s.write(self.stage,rel,content)
        self.enterContext(patch.object(m,"TEMPLATE_PINS",{k:digest(v.encode()) for k,v in self.templates.items()}))
        self.device={}
        self.pushes=[]
        self.syncs=0
        self.pins={m.BASE+"/dispatch.sh":digest(b"dispatcher")}
        self.device[m.d.CARD+"/"+m.BASE+"/dispatch.sh"]=b"dispatcher"
        self.enterContext(patch.object(m,"PINS",self.pins))
        self.old=self.jar("old.jar",b"old")
        self.new=self.jar("new.jar",b"new")
        self.enterContext(patch.object(m.p,"GAMES",{"old":("Old.jar",digest(self.old))}))
        self.device[m.d.CARD+"/"+m.ROM+"/Old.jar"]=self.old
        for rel,content in m.payload("old","Old.jar",self.templates).items():
            self.device[m.d.CARD+"/"+rel]=content.encode("ascii")
        self.enterContext(patch.object(m.a,"inventory",side_effect=self.inventory))

    def jar(self,name,data,manifest=True,classes=True):
        f=Path(self.tmp.name)/name
        with zipfile.ZipFile(f,"w") as z:
            if manifest:
                z.writestr("META-INF/MANIFEST.MF","Manifest-Version: 1.0\nMIDlet-1: Test,,Test\n")
            if classes:
                z.writestr("Test.class",data)
        return f.read_bytes()

    def inventory(self,adb,directory):
        return sorted(k.rsplit("/",1)[1] for k in self.device if k.rsplit("/",1)[0]==directory)

    def preflight(self):
        pass

    def state(self,remote):
        return "FILE" if remote in self.device else "MISSING"

    def pull(self,remote,local):
        local.write_bytes(self.device[remote])

    def push(self,local,remote):
        self.assertNotIn(remote,self.device)
        self.device[remote]=local.read_bytes()
        self.pushes.append(remote)

    def sync(self):
        self.syncs+=1

    def add(self,name,data):
        self.device[m.d.CARD+"/"+m.ROM+"/"+name]=data

    def test_shortcut_roundtrip(self):
        ident,name="auto-a-12345678","A Game.jar"
        filename=m.TAG+ident.replace("-","_")+".sh"
        self.assertEqual(m.decode_shortcut(filename,m.shortcut(ident,name)),(ident,name))
        with self.assertRaises(ValueError):
            m.decode_shortcut(filename,m.shortcut(ident,name)+"echo unexpected\n")

    def test_ampersand_install_and_repeat(self):
        name="Tom & Jerry.jar"
        self.add(name,self.new)
        before=dict(self.device)
        m.run(self.stage,self,apply=True)
        self.assertEqual(len(self.pushes),4)
        self.assertTrue(all(self.device[k]==v for k,v in before.items()))
        self.assertIn(m.d.CARD+"/"+m.CONFIG+"/Tom & Jerry.opt",self.pushes)
        script=self.device[self.pushes[-1]].decode("ascii")
        ident,actual=m.decode_shortcut(Path(self.pushes[-1]).name,script)
        self.assertEqual(actual,name)
        self.assertIn("'"+m.d.CARD+"/"+m.ROM+"/"+name+"'",script)
        m.run(self.stage,self,apply=True)
        self.assertEqual(len(self.pushes),4)

    def test_unsafe_shell_filename_skipped(self):
        for name in ("A; echo.jar","A$(echo x).jar","A"+chr(96)+"echo x"+chr(96)+".jar"):
            self.add(name,self.new)
        m.run(self.stage,self,apply=True)
        self.assertFalse(self.pushes)

    def test_noop(self):
        m.run(self.stage,self,apply=True)
        self.assertEqual(self.pushes,[])
        self.assertEqual(self.syncs,0)

    def test_dry_run(self):
        self.add("New Game.jar",self.new)
        m.run(self.stage,self)
        self.assertEqual(self.pushes,[])

    def test_install_repeat_preserves_existing(self):
        self.add("New Game.jar",self.new)
        before=dict(self.device)
        m.run(self.stage,self,apply=True)
        self.assertEqual(len(self.pushes),4)
        self.assertTrue(self.pushes[-1].startswith(m.d.CARD+"/"+m.PORTS+"/"))
        self.assertEqual(self.syncs,1)
        self.assertTrue(all(self.device[k]==v for k,v in before.items()))
        m.run(self.stage,self,apply=True)
        self.assertEqual(len(self.pushes),4)
        self.assertEqual(self.syncs,1)

    def test_duplicate_and_invalid(self):
        self.add("Duplicate.jar",self.old)
        self.add("Broken.jar",b"not zip")
        self.add("No Manifest.jar",self.jar("invalid.jar",b"x",manifest=False))
        self.add("A New.jar",self.new)
        self.add("Z New.jar",self.new)
        m.run(self.stage,self,apply=True)
        self.assertEqual(len(self.pushes),4)
        self.assertIn("A New.opt",self.pushes[0] if self.pushes[0].endswith("A New.opt") else " ".join(self.pushes))
        self.assertNotIn("Z New.opt"," ".join(self.pushes))

    def test_case_collision(self):
        self.add("old.jar",self.new)
        with self.assertRaisesRegex(ValueError,"FAT case collision"):
            m.run(self.stage,self,apply=True)
        self.assertFalse(self.pushes)

    def test_existing_unregistered_profile_blocks_all_writes(self):
        self.add("New Game.jar",self.new)
        self.device[m.d.CARD+"/"+m.CONFIG+"/new game.opt"]=b"user data"
        with self.assertRaisesRegex(ValueError,"existing destination"):
            m.run(self.stage,self,apply=True)
        self.assertFalse(self.pushes)

    def test_changed_accepted_rom(self):
        self.add("Old.jar",self.new)
        with self.assertRaisesRegex(ValueError,"accepted ROM changed"):
            m.run(self.stage,self,apply=True)
        self.assertFalse(self.pushes)

    def test_changed_core_or_wrapper(self):
        self.device[m.d.CARD+"/"+m.BASE+"/dispatch.sh"]=b"wrong"
        with self.assertRaisesRegex(ValueError,"immutable file mismatch"):
            m.run(self.stage,self,apply=True)
        self.assertFalse(self.pushes)

    def test_modified_template(self):
        (self.stage/m.TEMPLATE).write_text("modified")
        with self.assertRaisesRegex(ValueError,"template mismatch"):
            m.run(self.stage,self,apply=True)
        self.assertFalse(self.pushes)

if __name__=="__main__":
    unittest.main()
