"""Secondary wind for the editable garden study. Run on a copy with Blender 5.2."""
import argparse
from math import atan2, cos, hypot, isfinite, sin, tau
from pathlib import Path
from random import Random
import re
import sys


def flap(co, phase, *, petal):
    """Two local bend modes. The flower centre and leaf base stay pinned."""
    x, y, z = co
    radius = hypot(x, y)
    pin = .25 if petal else .07
    if radius <= pin:
        return tuple(co)
    # Rotate around the attachment ring. Adjacent lobes see different airflow.
    azimuth = atan2(y, x)
    reach = radius - pin
    angle = phase + (2.4 * reach if not petal else 2 * azimuth + reach)
    bend = (.16 if petal else .21) * min(1, reach / (1 - pin)) * sin(angle)
    distance = pin + reach*cos(bend) - z*sin(bend)
    return x*distance/radius, y*distance/radius, z*cos(bend) + reach*sin(bend)


def response(frame, period, x, offset, *, petal, travel=4.0):
    """A shared gust plus two oscillatory channels with a stable local phase."""
    if period <= 0 or travel <= 0 or not all(map(isfinite, (frame, period, x, offset, travel))):
        raise ValueError("Use finite inputs and positive period and travel")
    phase = tau*((frame % period)/period - x/travel - .035)
    gust = (.5 + .5*sin(phase))**3
    gain = .21 + .66*gust
    wave = (5 if petal else 3)*phase + offset + .26*sin(phase*2)
    return gain*cos(wave), gain*sin(wave)


def flex(obj, x, seed, period, *, petal, start=1, axial=False):
    """Add local keys to an unrigged, normalized petal disc or individual leaf."""
    if (obj.type != "MESH" or obj.library or obj.data.library or obj.data.shape_keys
            or obj.modifiers or not isinstance(period, int) or period < 2):
        raise ValueError("Use a local, unmodified mesh without existing shape keys")
    if obj.data.users > 1:
        obj.data = obj.data.copy()
    base = obj.shape_key_add(name="Basis", from_mix=False)
    offset = Random(seed).random()*tau
    for i in range(2):
        key = obj.shape_key_add(name=f"Flutter {i+1}", from_mix=False)
        key.slider_min = -1.0
        # Per-vertex RNA writes repeatedly invalidate every object using a key.
        coordinates = []
        for source in base.data:
            co = source.co
            moved = flap(co, i*tau/4, petal=petal)
            coordinates.extend((co.x, co.y, moved[2]) if axial else moved)
        key.data.foreach_set("co", coordinates)
        for frame in range(period+1):
            key.value = response(frame, period, x, offset, petal=petal)[i]
            if not key.keyframe_insert(data_path="value", frame=start+frame):
                raise RuntimeError(f"Could not key {obj.name}")


def contact_lifts(lower_xy, upper_xy, lower_z, upper_z, lower_faces, upper_faces, rays, lever):
    """Conservative projected quad pairs. Coordinates share the flower's local frame."""
    import numpy as np
    from collections import defaultdict

    def boxes(xy, faces):
        points = xy[faces]
        return points.min(axis=1), points.max(axis=1)

    def cells(lo, hi):
        for x in range(int(lo[0]), int(hi[0])+1):
            for y in range(int(lo[1]), int(hi[1])+1):
                yield x, y

    grid = defaultdict(list)
    low, high = boxes(lower_xy, lower_faces)
    for i, (a, b) in enumerate(zip(np.floor(low*20), np.floor(high*20))):
        for cell in cells(a, b):
            grid[cell].append(i)
    bottom, top = boxes(upper_xy, upper_faces)
    pairs = [(i, j) for j, (a, b) in enumerate(zip(np.floor(bottom*20), np.floor(top*20)))
             for i in {index for cell in cells(a, b) for index in grid[cell]}]
    lifts = np.zeros((len(lower_z), int(rays.max())+1))
    if not pairs:
        return lifts
    i, j = np.asarray(pairs).T
    valid = ((high[i] >= bottom[j]) & (low[i] <= top[j])).all(axis=1)
    i, j = i[valid], j[valid]
    # A lower face's highest point bounds the entire contact patch. Require
    # all four upper vertices to clear it, even between vertex samples.
    for frame, (lower, upper) in enumerate(zip(lower_z, upper_z)):
        ceiling = np.full(len(upper_faces), -np.inf)
        np.maximum.at(ceiling, j, lower[lower_faces].max(axis=1)[i])
        gap = ceiling[:, None] + .002 - upper[upper_faces]
        active = gap > 0
        vertices = upper_faces[active]
        if (lever[vertices] <= 0).any():
            raise ValueError("Contact reaches a pinned petal base")
        np.maximum.at(lifts[frame], rays[vertices], gap[active]/lever[vertices])
    return lifts


def bake_contact(outer, inner, x, start, period):
    """One-way contact along flower Z. The outer whorl supports each inner ray."""
    import numpy as np

    def layer(obj):
        coords = np.array([tuple(v.co) for v in obj.data.vertices])
        keys = obj.data.shape_keys.key_blocks
        modes = np.array([[p.co.z for p in k.data] for k in list(keys)[1:3]]) - coords[:, 2]
        transform = np.array(obj.matrix_local)
        if (np.abs(transform[2, :2]).max() > 1e-6 or np.abs(transform[:2, 2]).max() > 1e-6
                or transform[2, 2] <= 0):
            raise ValueError("Expected parallel local petal layers")
        xy = coords[:, :2] @ transform[:2, :2].T + transform[:2, 3]
        phase = Random(obj.name).random()*tau
        weights = np.array([response(f, period, x, phase, petal=True) for f in range(period)])
        z = (coords[:, 2] + weights @ modes)*transform[2, 2] + transform[2, 3]
        return xy, z, np.array([tuple(p.vertices) for p in obj.data.polygons])

    a, za, fa = layer(outer)
    b, zb, fb = layer(inner)
    frame = inner.data.attributes["blade_frame"]
    _, rays = np.unique([p.vector.z for p in frame.data], return_inverse=True)
    lever = np.maximum(0, np.linalg.norm(b, axis=1) - .25*inner.scale.z)
    lifts = contact_lifts(a, b, za, zb, fa, fb, rays, lever)
    if not np.isfinite(lifts).all() or lifts.max() > 2:
        raise ValueError("Excessive contact correction, inspect the source flower")
    for ray in np.flatnonzero(lifts.max(axis=0) > 0):
        key = inner.shape_key_add(name=f"Contact {ray+1}", from_mix=False)
        key.slider_max = 2
        coords = np.empty(len(key.data)*3, dtype=np.float32)
        key.data.foreach_get("co", coords)
        mask = rays == ray
        coords[2::3][mask] += lever[mask]/inner.scale.z
        key.data.foreach_set("co", coords)
        for f in range(period+1):
            key.value = lifts[f % period, ray]
            if not key.keyframe_insert(data_path="value", frame=start+f):
                raise RuntimeError("Could not bake petal contact")
    inner["contact_peak"] = float(lifts.max())
    inner["contact_frames"] = int(np.count_nonzero(lifts.max(axis=1) > 0))


def primary_wind(scene, period=96, dapple=False):
    """Rig the garden, optional underplanting and nine shadow casters."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from breeze import bake_breeze
    if "garden_seed" not in scene or "Flower.0" not in scene.objects:
        raise ValueError("Expected garden.blend from blender_garden.py")
    scene.frame_start, scene.frame_end = 1, period
    scene.render.fps, scene.render.fps_base = 24, 1
    scene.frame_set(1)
    for i in range(100 + scene.get("cluster_stems", 0)):
        controls = [scene.objects[f"Stem.{i}.{j}"] for j in range(4)]
        strength = controls[1].location.z * (2.2 if 88 <= i < 100 else 4.4)
        bake_breeze(controls, controls[0].matrix_world.translation.x, i, period, strength=strength)
    for i in range(9):
        pivot = scene.objects[f"Shade.{i}"]
        x = (i-4)*.68
        bake_breeze([pivot], x, i, period, strength=1.45)
        if dapple:
            # Branch translation carries the whole leaf group, including leaves
            # close to its pivot. Follow the same travelling gust as the stems.
            rest = pivot.location.copy()
            for frame in range(period+1):
                phase = tau*((frame % period)/period - x/4 - .035)
                gust = (.5 + .5*sin(phase))**3
                pivot.location.x = rest.x + .32*(gust-.3125) + .041*sin(2*phase+i)
                pivot.location.y = rest.y + .074*sin(phase+i) + .023*sin(3*phase)
                if not pivot.keyframe_insert(data_path="location", frame=1+frame):
                    raise RuntimeError(f"Could not key {pivot.name}")


def garden_detail(scene, contact=False):
    """Target only the wind-ready blender_garden.py study."""
    from mathutils import Matrix
    if "garden_seed" not in scene or scene.objects.get("Flower.0") is None:
        raise ValueError("Expected the generated garden study")
    start, end = scene.frame_start, scene.frame_end
    period = end - start + 1
    if period < 2:
        raise ValueError("Need a multi-frame cycle")
    scene.frame_set(start)
    controls = [ob for ob in scene.objects if ob.type == "EMPTY"
                and re.fullmatch(r"Stem\.\d+\.\d+", ob.name)]
    if not controls or any(not c.animation_data or not c.animation_data.action for c in controls):
        raise ValueError("Bake the primary stem wind first")
    count = 0
    for control in sorted(controls, key=lambda ob: ob.name):
        parent = control
        while parent.parent and parent.parent.name.startswith("Stem."):
            parent = parent.parent
        x = parent.matrix_world.translation.x
        for child in control.children:
            if re.fullmatch(r"Flower\.\d+", child.name):
                layers = {}
                resolve = contact and child.get("form") == "cornflower"
                for petal in child.children:
                    if (petal.name.partition(".")[0] in {"Outer", "Inner"}
                            and petal.type == "MESH"
                            and petal.data.name.partition(".")[0] in {"Corolla", "Daisy"}):
                        flex(petal, x, petal.name, period, petal=True, start=start, axial=resolve)
                        layers[petal.name.partition(".")[0]] = petal
                        count += 1
                if resolve:
                    bake_contact(layers["Outer"], layers["Inner"], x, start, period)
            elif (child.name.partition(".")[0] == "Leaf" and child.type == "MESH"
                  and child.data.name.partition(".")[0] == "Leaf"):
                flex(child, x, child.name, period, petal=False, start=start)
                count += 1
    if not count:
        raise ValueError("No compatible leaves or petal discs found")
    # Root-pivoted ground cover shares geometry. Do not duplicate every blade.
    grass = 0
    for obj in scene.objects:
        kind = obj.name.partition(".")[0]
        if (kind not in {"Grass", "Hedge"} or obj.type != "MESH"
                or obj.animation_data or obj.constraints or obj.rotation_mode != "XYZ"
                or obj.parent or obj.library or not obj.data.name.startswith("Tuft")):
            continue
        offset = Random(obj.name).random()*tau
        # The tufts have random yaw and some lean. Tilt in world space so
        # opposite-facing clumps still follow the same +X gust.
        previous = obj.rotation_euler.copy()
        rest = previous.to_matrix()
        for frame in range(period+1):
            phase = tau*((frame % period)/period - obj.location.x/4)
            ripple = sin(phase*3 + offset)
            angle = (.5 + .5*sin(phase))**3 * (.8 + .2*ripple) + .13*ripple
            tilt = Matrix.Rotation((.034 if kind == "Hedge" else .115)*angle, 3, "Y")
            previous = (tilt @ rest).to_euler("XYZ", previous)
            obj.rotation_euler = previous
            if not obj.keyframe_insert(data_path="rotation_euler", frame=start+frame):
                raise RuntimeError(f"Could not key {obj.name}")
        grass += 1
    scene.frame_set(start)
    return count, grass


def diffusion(scene, strength):
    """Soft optical diffusion on scene-linear highlights before the display transform."""
    import bpy
    if scene.compositing_node_group is not None:
        raise ValueError("Preserve the existing compositor and integrate the effect manually")
    tree = bpy.data.node_groups.new("Garden diffusion", "CompositorNodeTree")
    tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    source = tree.nodes.new("CompositorNodeRLayers")
    source.scene = scene
    glow = tree.nodes.new("CompositorNodeGlare")
    glow.location = (320, 0)
    glow.inputs["Type"].default_value = "Fog Glow"
    glow.inputs["Quality"].default_value = "High"
    glow.inputs["Threshold"].default_value = .21
    glow.inputs["Smoothness"].default_value = .17
    glow.inputs["Strength"].default_value = strength
    glow.inputs["Size"].default_value = .72
    glow.inputs["Tint"].default_value = (1, .90, .78, 1)
    balance = tree.nodes.new("CompositorNodeColorBalance")
    balance.location = (640, 0)
    lift = next(socket for socket in balance.inputs if socket.identifier == "Color Lift")
    lift.default_value = (1.030, 1.045, 1.058, 1)
    balance.inputs["Factor"].default_value = strength*.32
    output = tree.nodes.new("NodeGroupOutput")
    output.location = (970, 0)
    tree.links.new(source.outputs["Image"], glow.inputs["Image"])
    tree.links.new(glow.outputs["Image"], balance.inputs["Image"])
    tree.links.new(balance.outputs["Image"], output.inputs["Image"])
    scene.compositing_node_group = tree
    scene.render.use_compositing = True


def main():
    import bpy
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--glow", type=float, default=.68)
    parser.add_argument("--contact", action="store_true", help="Resolve detailed cornflower layers")
    parser.add_argument("--dapple", action="store_true", help="Add lateral canopy sway with --from-static")
    parser.add_argument("--frames", type=int, help="Length of the new wind cycle with --from-static")
    parser.add_argument("--from-static", action="store_true",
                        help="Bake primary wind first on an untouched garden.blend")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    if not bpy.app.background or not bpy.data.filepath:
        parser.error("Open the garden .blend in a background process")
    dest = args.out.resolve()
    if args.out.is_symlink() or dest.exists() or dest.suffix != ".blend" or not dest.parent.is_dir():
        parser.error("Supply a new .blend path in an existing directory")
    if not 0 <= args.glow <= 1:
        parser.error("Use glow in the range 0 to 1")
    scene = bpy.context.scene
    if args.frames is not None and (not args.from_static or args.frames < 2):
        parser.error("Use --frames >= 2 with --from-static")
    if args.contact and not scene.get("botanical_detail"):
        parser.error("Use --contact with a fresh --botanical-detail garden")
    if args.dapple and not args.from_static:
        parser.error("Use --dapple with --from-static")
    if args.glow:
        diffusion(scene, args.glow)
    if args.from_static:
        primary_wind(scene, args.frames or 96, dapple=args.dapple)
    print("Local meshes and tufts:", garden_detail(scene, args.contact))
    scene.render.filepath = "//detail-frames/"
    remap = bool(bpy.utils.blend_paths(packed=False))
    if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=str(dest), relative_remap=remap):
        raise RuntimeError("Could not save the study")


if __name__ == "__main__":
    main()
