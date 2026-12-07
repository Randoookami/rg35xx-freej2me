"""Offline checks; no hardware, Java runtime, or SD card required."""
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'audio/dmix'


class DmixBaselineTests(unittest.TestCase):
    def test_config_matches_hardware_probe(self):
        self.assertEqual(hashlib.sha256((ASSETS / 'alsa-dmix-44100.conf').read_bytes()).hexdigest(),
                         '40d9efe99e4f7a1b4927cc0e70cb54478c5eea9a1d187a426ac5f593baa81506')

    def test_shell_syntax(self):
        subprocess.run(['sh', '-n', str(ASSETS / 'java')], check=True)

    def test_wrapper(self):
        with tempfile.TemporaryDirectory() as tmp:
            card = Path(tmp) / 'card'
            base = card / 'J2ME/audio-dmix-v1'
            alsa = card / 'J2ME/audio-diag-02/alsa'
            jre = card / 'J2ME/runtime/java8/jre'
            for d in (base / 'logs', alsa / 'lib', jre / 'bin'):
                d.mkdir(parents=True)
            (base / 'alsa-dmix-44100.conf').write_bytes((ASSETS / 'alsa-dmix-44100.conf').read_bytes())
            (alsa / 'lib/libasound.so.2').touch()
            fake = jre / 'bin/java'
            fake.write_text('#!/bin/sh\nprintf "%s\\n" "$ALSA_CONFIG_PATH" "$ALSA_CONFIG_DIR" "$LD_LIBRARY_PATH" "$@"\nexit 7\n')
            fake.chmod(0o755)
            wrapper = Path(tmp) / 'java'
            wrapper.write_text((ASSETS / 'java').read_text().replace('/mnt/SDCARD', str(card)))
            env = dict(os.environ, LD_LIBRARY_PATH='/not-the-java-runtime')
            result = subprocess.run(['sh', str(wrapper), '-jar', '-Dfile.encoding=UTF-8', 'game.jar', 'argument with spaces'],
                                    capture_output=True, text=True, env=env)
            self.assertEqual(result.returncode, 7)
            lines = result.stdout.splitlines()
            self.assertEqual(lines[0], str(base / 'alsa-dmix-44100.conf'))
            self.assertEqual(lines[1], str(alsa / 'share/alsa'))
            self.assertIn(str(alsa / 'lib'), lines[2].split(':'))
            self.assertNotIn('/not-the-java-runtime', lines[2])
            self.assertEqual(lines[3:], ['-Xms16m', '-Xmx96m', '-Djava.awt.headless=true',
                             '-Dsun.java2d.fontpath=' + str(jre / 'lib/fonts'),
                             '-Dfile.encoding=UTF-8', '-jar', 'game.jar', 'argument with spaces'])
            (alsa / 'lib/libasound.so.2').unlink()
            failed = subprocess.run(['sh', str(wrapper)], capture_output=True, text=True, env=env)
            self.assertEqual(failed.returncode, 3)
            self.assertIn('MISSING:', (base / 'logs/java-stderr.log').read_text())


if __name__ == '__main__':
    unittest.main()
