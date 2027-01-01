"""Blender integration: build from scratch, reopen, then append assets in isolation."""
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

BLENDER = os.environ.get("BLENDER") or shutil.which("blender")
SCRIPT = Path(__file__).with_name("garden_shade.py")


@unittest.skipUnless(BLENDER, "Set BLENDER for shade preset checks")
class ShadeTest(unittest.TestCase):
    def test_standalone_collections(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "study"
            base = [BLENDER, "-b", "--factory-startup", "--python-exit-code", "1"]
            cmd = base + ["-P", str(SCRIPT), "--", "--out", str(out), "--frames", "4"]
            subprocess.run(cmd, check=True)
            scene = out / "shade.blend"
            self.assertTrue(scene.exists())
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            subprocess.run(base + [str(scene), "--python-expr", """
import bpy
s = bpy.context.scene
assert s.frame_end == 4 and s.camera.name == 'Shade' and s['cluster_stems'] == 63
assert s.objects['Inner'].data.shape_keys and not bpy.utils.blend_paths(packed=False)
assert s.objects['Shade.0'].animation_data.action
for kind, count in [('Creeper',36), ('Vine',7), ('Tendril',5), ('Trailer',28)]:
    stems = [o for o in s.objects if o.name.partition('.')[0] == kind]
    assert len(stems) == count
    for stem in stems:
        pos = stem.matrix_world @ stem.data.splines[0].points[0].co.xyz
        assert abs(pos.z) < 1e-6 and pos.y >= -.61 and pos.x >= -1.2
tree = s.objects['London plane']
edges = {frozenset(tuple(tree.data.vertices[i].co) for i in e.vertices) for e in tree.data.edges}
ridges = [o for o in s.objects if o.name.partition('.')[0] == "Bark ridge"]
assert len(ridges)==43
for ridge in ridges:
    assert ridge.matrix_world == tree.matrix_world
    pts = [tuple(p.co.xyz) for p in ridge.data.splines[0].points]
    assert len(pts)>2 and all(frozenset(pair) in edges for pair in zip(pts,pts[1:]))
"""], check=True)
            subprocess.run(base + ["--python-expr", """
import bpy, sys
from mathutils import Vector
for group, part in [('Woven basket', 'Wicker'), ('Plane trunk', 'London plane'),
                    ('Hanging plants', 'Tendril')]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(sys.argv[-1], link=False) as (_, dst):
        dst.collections = [group]
    s = bpy.context.scene
    s.collection.children.link(dst.collections[0])
    bpy.context.view_layer.update()
    root, child = s.objects[group], s.objects[part]
    assert all(o.parent == root for o in s.objects if o != root)
    before = child.matrix_world.translation.copy()
    root.location.x += 1
    bpy.context.view_layer.update()
    assert (child.matrix_world.translation-before-Vector((1,0,0))).length < 1e-5
    assert 'Shade' not in s.objects and 'Planter' not in s.objects
""", "--", str(scene)], check=True)
