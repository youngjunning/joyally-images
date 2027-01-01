"""Check both the historical command and an Image-only installation."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


class LegacyModelTests(unittest.TestCase):
    def test_image_alone_reports_missing_package(self):
        with TemporaryDirectory() as folder:
            for file in ('blender_tools.py', 'blender_garden.py', 'audit_character.py'):
                target = Path(folder) / 'joyally-image' / 'scripts' / file
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(Path(__file__).with_name(file), target)
                result = subprocess.run([sys.executable, str(target)], capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('Install joyally-3d', result.stderr)

    def test_compatibility_with_sibling(self):
        scripts = Path(__file__).resolve().parent
        if not (scripts.parents[1] / 'joyally-3d').is_dir():
            self.skipTest('Image installed without 3D')
        output = subprocess.check_output([sys.executable, str(scripts / 'blender_tools.py')])
        self.assertEqual(json.loads(output)['status'], 'pass')
        subprocess.run([sys.executable, '-c',
                        'from audit_character import audit; from blender_tools import check_bundle'],
                       cwd=scripts, check=True)
