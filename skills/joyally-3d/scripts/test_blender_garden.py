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
assert [m.type for m in bpy.data.objects['Kerb'].modifiers] == ['BEVEL']
assert bpy.data.objects['Outer'].data.attributes['pigment'].domain == 'POINT'
assert any(n.type == 'BSDF_TRANSLUCENT' for n in bpy.data.materials['Cornflower'].node_tree.nodes)
assert s['garden_look'] == 'neutral'
assert not s['botanical_detail'] and 'blade_frame' not in s.objects['Outer'].data.attributes
forms = {bpy.data.objects[f'Flower.{i}']['form'] for i in range(100)}
assert forms == {'cornflower', 'bell', 'bud', 'spray', 'daisy'}
assert bpy.data.objects['Handle'].parent == bpy.data.objects['Flower pail']
for i in range(100):
    chain = [bpy.data.objects[f'Stem.{i}.{j}'] for j in range(4)]
    assert all(c.type == 'EMPTY' and c.rotation_mode == 'XYZ' and not c.animation_data for c in chain)
    if i < 88:
        assert chain[0].parent is None and chain[0].location.z == 0
    else:
        assert chain[0].parent == bpy.data.objects['Flower pail']
    assert all(child.parent == parent for child, parent in zip(chain[1:], chain))
    assert bpy.data.objects[f'Flower.{i}'].parent == chain[-1]
sys.path.insert(0, str(Path(bpy.data.filepath).parents[1]))
from blender_garden import kit, plant
previous = s.camera
plant(kit(5), 120, (0, 0, 0), .72)
assert s.camera == previous and bpy.data.objects['Flower.120']
assert bpy.data.objects['Flower.120']['form'] == 'cornflower'
plant(kit(5), 121, (0, 0, 0), .72, white=True)
assert bpy.data.objects['Flower.121']['form'] == 'daisy'
"""


PACKED = """
import bpy
s = bpy.context.scene
assert s['botanical_detail']
for obj in ('Outer', 'Inner', 'Leaf', 'Grass', 'Clover', 'Star'):
    data = s.objects[obj].data
    frame = data.attributes['blade_frame']
    assert frame.domain == 'POINT' and len(frame.data) == len(data.vertices)
    assert min(v.vector.x for v in frame.data) == 0 and max(v.vector.x for v in frame.data) == 1
    wear = data.attributes['weathering']
    assert wear.domain == 'POINT'
    assert 0 < max(point.value for point in wear.data) <= .861
    if obj == 'Leaf':
        assert len({v.vector.x for v in frame.data}) == 65
    tree = data.materials[0].node_tree
    nodes = {n.type:n for n in tree.nodes}
    assert nodes['MIX_RGB'].inputs[0].links[0].from_node.attribute_name == 'weathering'
    weight = nodes['MIX_SHADER'].inputs[0].links[0].from_node
    assert weight.operation == 'SUBTRACT' and weight.use_clamp
    for name in ('BSDF_PRINCIPLED', 'BSDF_TRANSLUCENT'):
        assert nodes[name].inputs['Normal'].links[0].from_node.type == 'BUMP'
for obj in ('Bud', 'Bell'):
    assert not s.objects[obj].data.materials[0].get('blade_detail')
outer = [o.data for o in s.objects if o.name.partition('.')[0] == 'Outer']
assert len(set(outer)) == len(outer) and len({len(m.vertices) for m in outer}) >= 3
assert s['garden_look'] == 'sunbreak' and s.view_settings.look == 'AgX - Medium High Contrast'
for name in ('Concrete', 'Earth', 'Asphalt'):
    nodes = bpy.data.materials[name].node_tree.nodes
    images = [n.image for n in nodes if n.type == 'TEX_IMAGE']
    assert len(images) == 3
    for image in images:
        assert image.packed_file and tuple(image.size) == (4, 4)
        assert image.filepath_raw == '//maps/' + image.name
        assert [entry.filepath for entry in image.packed_files] == [image.filepath_raw]
        assert image.colorspace_settings.name == ('sRGB' if '_diff_' in image.name else 'Non-Color')
    bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    assert all(bsdf.inputs[key].is_linked for key in ('Normal', 'Roughness', 'Base Color'))
"""


@unittest.skipUnless(BLENDER, "Set BLENDER for standalone asset checks")
class GardenTests(unittest.TestCase):
    def test_weathered_kerbs(self):
        with TemporaryDirectory() as temp:
            base = [BLENDER, "-b", "--factory-startup", "--python-exit-code", "1"]
            out = Path(temp) / "bed"
            subprocess.run(base + ["-P", str(SCRIPT), "--", "--out", str(out),
                                   "--weathered-kerbs"], check=True)
            subprocess.run(base + [str(out / "garden.blend"), "--python-expr", """
import bpy
s = bpy.context.scene
kerbs = [o for o in s.objects if o.name.partition('.')[0] == 'Kerb']
assert len(kerbs) == 13
assert {o for o in s.objects if any(m.type == 'DISPLACE' for m in o.modifiers)} == set(kerbs)
for o in kerbs:
    assert [m.type for m in o.modifiers] == ['BEVEL', 'SUBSURF', 'DISPLACE']
    bevel, sub, pits = o.modifiers
    assert sub.subdivision_type == 'SIMPLE' and sub.render_levels == 4
    assert pits.texture_coords == 'GLOBAL' and pits.texture == kerbs[0].modifiers[-1].texture
o = kerbs[0]
def vertices():
    return [v.co.copy() for v in o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices]
with_pits = vertices()
o.modifiers[-1].show_viewport = False
smooth = vertices()
assert len(with_pits) == len(smooth) > 8
assert .001 < max((a-b).length for a,b in zip(with_pits, smooth)) < .011
"""], check=True)

    def test_local_maps_and_missing_input(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            maps = folder / "maps"
            maps.mkdir()
            out = folder / "garden"
            base = [BLENDER, "-b", "--factory-startup", "--python-exit-code", "1"]
            cmd = base + ["-P", str(SCRIPT), "--", "--out", str(out), "--maps", str(maps),
                          "--look", "sunbreak", "--botanical-detail"]
            missing = subprocess.run(cmd, capture_output=True)
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn(b"cracked_concrete_diff_2k.jpg", missing.stdout + missing.stderr)
            self.assertFalse(out.exists())
            fixture = folder / "sample.jpg"
            subprocess.run(base + ["--python-expr",
                "import bpy; i=bpy.data.images.new('test',width=4,height=4); "
                f"i.file_format='JPEG'; i.filepath_raw={str(fixture)!r}; i.save()"], check=True)
            for slug in ("cracked_concrete", "asphalt_02", "forest_ground_04"):
                for kind in ("diff", "rough", "disp"):
                    shutil.copyfile(fixture, maps / f"{slug}_{kind}_2k.jpg")
            subprocess.run(cmd, check=True)
            maps.rename(folder / "offline")
            subprocess.run([BLENDER, "-b", str(out / "garden.blend"), "--python-exit-code", "1",
                            "--python-expr", PACKED], check=True)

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
