import importlib.util
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import test_pcm_universal_add as fixture
from test_pcm_universal_add import AddTest
from test_pcm07_deploy import FakeAdb
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("archive",ROOT/"scripts/pcm-archive-ports.py")
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class ArchiveTest(unittest.TestCase):
    def setUp(self):
        # Reuse the tested incremental package fixture, including exact stage manifests.
        f=AddTest()
        f.setUp()
        self.addCleanup(f.doCleanups)
        p=patch.object(m.s,"PINS",fixture.m.s.PINS)
        p.start()
        self.addCleanup(p.stop)
        f.stage()
        fixture.m.deploy(f.old,f.out,f.adb,install=True)
        self.original,self.addition,self.adb=f.old,f.out,f.adb
        self.backup=f.out.parent/"backup"
        self.adb.writes.clear()
        self.allow=m.expected(self.original)
        self.oldname="J2ME_PCM06_bounce.sh"
        self.oldbytes=next(iter(self.allow[self.oldname]))
        self.adb.files[m.PORTS+"/"+self.oldname]=self.oldbytes
        self.adb.files[m.PORTS+"/J2ME_PCM05_bounce.sh"]=b"custom content"
        self.adb.files[m.PORTS+"/Other.sh"]=b"unrelated"
        self.initial=dict(self.adb.files)
        def inv(adb,dir):
            return sorted(p[len(dir)+1:] for p in set(adb.files)|adb.dirs if p.startswith(dir+"/") and "/" not in p[len(dir)+1:])
        q=patch.object(m,"inventory",inv);q.start();self.addCleanup(q.stop)
        def marker(command,marker):
            self.assertEqual(marker,"MOVE_OK")
            tokens=shlex.split(command)
            i=tokens.index("mv")
            src,dst=tokens[i+1:i+3]
            assert dst not in self.adb.files
            self.adb.files[dst]=self.adb.files.pop(src)
            self.adb.writes.append(("move",src))
        self.adb.marker=marker

    def plan(self):
        m.prepare(self.original,self.addition,self.backup,self.adb)
        self.assertEqual(self.adb.writes,[])

    def test_archive_known_only(self):
        self.plan()
        m.apply(self.original,self.addition,self.backup,self.adb)
        self.assertNotIn(m.PORTS+"/"+self.oldname,self.adb.files)
        self.assertEqual([p for op,p in self.adb.writes if op=="move"],[m.PORTS+"/"+self.oldname])
        self.assertTrue(all(self.adb.files[p]==v for p,v in self.initial.items() if p!=m.PORTS+"/"+self.oldname))
        self.assertEqual((self.backup/"shortcuts"/self.oldname).read_bytes(),self.oldbytes)

    def test_changed_source(self):
        self.plan()
        self.adb.files[m.PORTS+"/"+self.oldname]=b"changed"
        with self.assertRaises(ValueError):m.apply(self.original,self.addition,self.backup,self.adb)
        self.assertEqual(self.adb.writes,[])

    def test_missing_stable(self):
        del self.adb.files[m.PORTS+"/J2ME_PCM_bounce.sh"]
        with self.assertRaises(ValueError):self.plan()
        self.assertFalse(self.backup.exists())

    def test_tampered_backup(self):
        self.plan()
        (self.backup/"shortcuts"/self.oldname).write_bytes(b"changed")
        with self.assertRaises(ValueError):m.apply(self.original,self.addition,self.backup,self.adb)
        self.assertEqual(self.adb.writes,[])

    def test_inventory_shell(self):
        # Execute the actual generated command using a POSIX shell, not a
        # mock of the expected output. Include hidden files and directories.
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            names=["Name with space.sh",".hidden","..hidden","Normal.sh"]
            for name in names:(root/name).write_text("fixture")
            (root/"Directory").mkdir()
            class Shell:
                def shell(self,cmd):
                    return subprocess.check_output(["sh","-c",cmd],text=True).strip()
            self.assertEqual(ORIGINAL_INVENTORY(Shell(),tmp),sorted(names+["Directory"]))

    def test_inventory_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            class Shell:
                def shell(self,cmd):
                    return subprocess.check_output(["sh","-c",cmd],text=True).strip()
            self.assertEqual(ORIGINAL_INVENTORY(Shell(),tmp),[])

    def test_inventory_adb_empty_lines(self):
        class Shell:
            def shell(self,cmd):
                return "PCM_LIST_BEGIN\n\nPCM_ENTRY:./Name with space.sh\n\nPCM_ENTRY:./.hidden\n\nPCM_LIST_OK"
        self.assertEqual(ORIGINAL_INVENTORY(Shell(),m.PORTS),[".hidden","Name with space.sh"])

    def test_inventory_whitespace_not_ignored(self):
        class Shell:
            def shell(self,cmd):
                return "PCM_LIST_BEGIN\n\n  \nPCM_LIST_OK"
        with self.assertRaisesRegex(ValueError,"invalid inventory record"):
            ORIGINAL_INVENTORY(Shell(),m.PORTS)

    def test_inventory_bad_output(self):
        class Shell:
            def shell(self,cmd):
                return "PCM_LIST_BEGIN\nUnexpected output\nPCM_LIST_OK"
        with self.assertRaisesRegex(ValueError,"Unexpected output"):
            ORIGINAL_INVENTORY(Shell(),m.PORTS)

    def test_inventory_traversal(self):
        class Shell:
            def shell(self,cmd):
                return "PCM_LIST_BEGIN\nPCM_ENTRY:./../bad\nPCM_LIST_OK"
        with self.assertRaisesRegex(ValueError,"invalid inventory name"):
            ORIGINAL_INVENTORY(Shell(),m.PORTS)

ORIGINAL_INVENTORY=m.inventory
if __name__=="__main__":
    unittest.main()
