"""Local flex math and a Blender round trip with shared petal geometry."""
from math import dist, pi
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
from botanical_motion import flap, response

BLENDER = os.environ.get("BLENDER") or shutil.which("blender")


class BotanicalTests(unittest.TestCase):
    @unittest.skipUnless(BLENDER, "Set BLENDER for clustered planting and dappled shade")
    def test_cluster_wind(self):
        with TemporaryDirectory() as tmp:
            base = [BLENDER, "-b", "--factory-startup", "--python-exit-code", "1"]
            out = Path(tmp) / "bed"
            subprocess.run(base + ["-P", str(SCRIPTS / "blender_garden.py"), "--",
                                   "--clusters", "--out", str(out)], check=True)
            wind = out / "wind.blend"
            cmd = base + [str(out / "garden.blend"), "-P", str(SCRIPTS / "botanical_motion.py"),
                          "--", "--out", str(wind), "--dapple", "--glow", "0"]
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            self.assertFalse(wind.exists())
            subprocess.run(cmd + ["--from-static", "--frames", "16"], check=True)
            subprocess.run(base + [str(wind), "--python-expr", """
import bpy
s = bpy.context.scene
assert s["cluster_stems"] == 46 and "Flower.146" not in s.objects
for i in range(100, 146):
    assert s.objects[f"Stem.{i}.0"].animation_data.action
    assert s.objects[f"Flower.{i}"]["form"] in ("spray", "cornflower")
assert s.objects["Stem.99.0"].parent == s.objects["Flower pail"]
for i in range(9):
    p = s.objects[f"Shade.{i}"]
    samples = []
    heads = []
    for frame in range(1,18):
        s.frame_set(frame)
        samples.append(p.location.copy())
        heads.append(s.objects["Flower.145"].matrix_world.translation.copy())
    assert (samples[0]-samples[-1]).length < 1e-6
    assert max(v.x for v in samples)-min(v.x for v in samples) > .2
    assert (heads[0]-heads[-1]).length < 1e-6
    assert max((v-heads[0]).length for v in heads) > .001
"""], check=True)

    @unittest.skipUnless(BLENDER, "Set BLENDER for contact verification")
    def test_contact(self):
        with TemporaryDirectory() as tmp:
            base = [BLENDER, "-b", "--factory-startup", "--python-exit-code", "1"]
            src = Path(tmp) / "study.blend"
            dest = Path(tmp) / "contact.blend"
            prefix = f"import sys; sys.path.insert(0, {str(SCRIPTS)!r})\n"
            subprocess.run(base + ["--python-expr", prefix + FLOWER +
                                   f"\nbpy.ops.wm.save_as_mainfile(filepath={str(src)!r})"], check=True)
            cmd = base + [str(src), "-P", str(SCRIPTS / "botanical_motion.py"), "--",
                          "--out", str(dest), "--contact", "--glow", "0"]
            self.assertNotEqual(subprocess.run(cmd + ["--frames", "12"], capture_output=True).returncode, 0)
            self.assertFalse(dest.exists())
            subprocess.run(cmd, check=True)
            subprocess.run(base + [str(dest), "--python-expr", prefix + CONTACT_CHECK], check=True)

    def test_attachments_and_lobes(self):
        for petal, radius in [(True, .25), (False, .07)]:
            for phase in (0, .3, pi/2):
                for x in (0, radius):
                    self.assertEqual(flap((x, 0, .01), phase, petal=petal), (x, 0, .01))
        a = flap((1, 0, 0), 0, petal=True)
        b = flap((0, 1, 0), 0, petal=True)
        self.assertGreater(a[2], .01)
        self.assertAlmostEqual(a[2], -b[2])
        self.assertAlmostEqual(dist(a, (.25, 0, 0)), .75)

    def test_loop_and_travel(self):
        for petal in (True, False):
            for frame in (-1, 0, 26.25, 95):
                pair = response(frame, 96, 0, .5, petal=petal)
                self.assertEqual(pair, response(frame+96, 96, 0, .5, petal=petal))
                self.assertLess(dist(pair, response(frame+24, 96, 1, .5, petal=petal)), 1e-12)
            for travel in (0, float("nan")):
                with self.assertRaises(ValueError):
                    response(0, 96, 0, 0, petal=petal, travel=travel)
        self.assertNotEqual(response(7, 96, 0, 0, petal=True), response(7, 96, 0, 0, petal=False))

    @unittest.skipUnless(BLENDER, "Set BLENDER for Blender integration")
    def test_detail(self):
        with TemporaryDirectory() as tmp:
            base = [BLENDER, "-b", "--factory-startup", "--python-exit-code", "1"]
            source = str(Path(tmp) / "source.blend")
            dest = str(Path(tmp) / "detail.blend")
            subprocess.run(base + ["--python-expr", SETUP + f"\nbpy.ops.wm.save_as_mainfile(filepath={source!r})"],
                           check=True)
            create = base + [source, "-P", str(SCRIPTS / "botanical_motion.py"), "--", "--out", dest]
            subprocess.run(create, check=True)
            self.assertNotEqual(subprocess.run(create, capture_output=True).returncode, 0)
            subprocess.run(base + [dest, "--python-expr", CHECK], check=True)


FLOWER = """
import bpy
from blender_garden import kit, plant
from breeze import bake_breeze
s = bpy.context.scene
s["garden_seed"] = 27
s["botanical_detail"] = True
s.frame_start, s.frame_end = 5, 28
parts = kit(27, True)
controls = plant(parts, 0, (-.34,-.42,0), .92)
bake_breeze(controls, -.34, 0, 24, start=5)
daisy = plant(parts, 90, (.38,-.42,0), .51, white=True)
bake_breeze(daisy, .38, 90, 24, start=5)
"""

CONTACT_CHECK = """
import bpy
from audit_petal_contact import inspect
from botanical_motion import flap
from math import pi
s = bpy.context.scene
flower = s.objects["Flower.90"]
daisy = next(c for c in flower.children if c.name.startswith("Outer"))
base, one, two = daisy.data.shape_keys.key_blocks
for phase, key in [(0, one), (pi/2, two)]:
    for rest, moved in zip(base.data, key.data):
        expected = flap(rest.co, phase, petal=True)
        assert max(abs(a-b) for a,b in zip(moved.co, expected)) < 1e-6
before = s.frame_current
result = inspect(s)
assert result["checks_per_pass"] == 24
assert result["without_contact"]["intersecting_checks"] > 0
assert not result["as_saved"]["intersecting_checks"]
assert s.frame_current == before
inner = s.objects["Inner"]
keys = [k for k in inner.data.shape_keys.key_blocks if k.name.startswith("Contact ")]
assert keys and not any(k.mute for k in keys)
def read(f):
    s.frame_set(f)
    return [k.value for k in keys]
assert read(5) == read(29)
assert read(5) != read(17)
keys[0].mute = True
inspect(s)
assert keys[0].mute
"""

SETUP = """
import bpy
s = bpy.context.scene
s["garden_seed"] = 27
s.frame_start, s.frame_end = 5, 100
def add(name, mesh=None, parent=None):
    obj = bpy.data.objects.new(name, mesh)
    s.collection.objects.link(obj)
    obj.parent = parent
    return obj

def triangle(name):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(0,0,0), (1,0,0), (0,1,0)], [], [(0,1,2)])
    return mesh

ctrl = add("Stem.0.0")
ctrl.keyframe_insert(data_path="rotation_euler", index=1, frame=5)
flower = add("Flower.0", None, ctrl)
outer = add("Outer", triangle("Corolla"), flower)
add("Prop", outer.data)
add("Leaf", triangle("Leaf"), ctrl)
add("Grass", triangle("Tuft"))
reverse = add("Grass.001", triangle("Tuft.001"))
reverse.rotation_euler.z = 3.14159265
"""

CHECK = """
import bpy
s = bpy.context.scene
assert s.render.use_compositing and s.compositing_node_group
assert s.objects["Prop"].data.shape_keys is None
def sample(f):
    s.frame_set(f)
    graph = bpy.context.evaluated_depsgraph_get()
    result = []
    for name in ("Outer", "Leaf"):
        mesh = s.objects[name].evaluated_get(graph).data
        assert mesh.vertices[0].co.length < 1e-6
        result.append(mesh.vertices[1].co.z)
    for name in ("Grass", "Grass.001"):
        up = s.objects[name].matrix_world.to_3x3().col[2]
        if f == 29:
            assert up.x > .05 and abs(up.y) < 1e-5
        result.append(up.x)
    return result

first = sample(5)
sample(29)  # Positive X peak at start + one quarter period, for either yaw.
mid = sample(42)
for a,b in zip(first, mid):
    assert abs(a-b) > .00001
for f in (101, 5):
    for a,b in zip(first, sample(f)):
        assert abs(a-b) < 1e-6
"""


if __name__ == "__main__":
    unittest.main()
