"""Integration check for the standalone generator and the animation handoff."""
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest


BLENDER = os.environ.get("BLENDER") or shutil.which("blender")
SCRIPT = Path(__file__).with_name("blender_garden.py")
CHECK = """
import bpy
import sys
from pathlib import Path
s = bpy.context.scene
assert s.camera.name == 'Street' and bpy.data.objects['Portrait'].type == 'CAMERA'
assert s['garden_seed'] == 42
assert not bpy.utils.blend_paths()
assert bpy.data.objects['Slot'].data.materials[0].name == 'Cast iron'
assert bpy.data.objects['Kerb'].modifiers[0].type == 'BEVEL'
assert bpy.data.objects['Outer'].data.attributes['pigment'].domain == 'POINT'
assert any(n.type == 'BSDF_TRANSLUCENT' for n in bpy.data.materials['Cornflower'].node_tree.nodes)
for i in range(88):
    chain = [bpy.data.objects[f'Stem.{i}.{j}'] for j in range(4)]
    assert all(c.type == 'EMPTY' and c.rotation_mode == 'XYZ' and not c.animation_data for c in chain)
    assert chain[0].parent is None and chain[0].location.z == 0
    assert all(child.parent == parent for child, parent in zip(chain[1:], chain))
    assert bpy.data.objects[f'Flower.{i}'].parent == chain[-1]
sys.path.insert(0, str(Path(bpy.data.filepath).parents[1]))
from blender_garden import kit, plant
previous = s.camera
plant(kit(5), 120, (0, 0, 0), .72)
assert s.camera == previous and bpy.data.objects['Flower.120']
"""


@unittest.skipUnless(BLENDER, "Set BLENDER for standalone asset checks")
class GardenTests(unittest.TestCase):
    def test_round_trip_and_existing_destination(self):
        with TemporaryDirectory() as temp:
            script = Path(shutil.copyfile(SCRIPT, Path(temp) / SCRIPT.name))
            out = Path(temp) / "study"
            cmd = [BLENDER, "-b", "--factory-startup", "--python-exit-code", "1",
                   "-P", str(script), "--", "--out", str(out), "--seed", "42"]
            subprocess.run(cmd, check=True)
            blend = out / "garden.blend"
            saved = blend.read_bytes()
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            self.assertEqual(blend.read_bytes(), saved)
            subprocess.run([BLENDER, "-b", str(blend), "--python-exit-code", "1",
                            "--python-expr", CHECK], check=True)


if __name__ == "__main__":
    unittest.main()
