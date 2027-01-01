"""Build an editable roadside arrangement with independently reusable prop groups."""

import argparse
from pathlib import Path
from math import sin, cos, pi, tau
from random import Random
import sys

import bpy
from mathutils import Vector, Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blender_garden import material, mesh, place, block, aim, build, kit, underplant, weather_kerbs
from botanical_motion import primary_wind, garden_detail, diffusion


def planting(s):
    parts = kit(27, True)
    underplant(
        parts,
        27,
        [
            (-0.65, 1.28, 0.68, 0.43, 10),
            (-0.72, 0.49, 0.84, 0.42, 9),
            (-0.82, -0.17, 0.61, 0.29, 7),
            (-0.17, 0.12, 0.85, 0.33, 10),
            (0.44, -0.12, 0.73, 0.33, 9),
            (1.37, 0.17, 0.87, 0.41, 11),
            (1.84, 0.31, 0.82, 0.32, 7),
        ],
    )
    for ob in s.objects:
        if ob.name.startswith("Flower.") and ob.get("form") == "cornflower":
            ob.rotation_euler.y -= 0.52
            ob.rotation_euler.x *= 0.62
            ob.scale *= 1.22
        if ob.name.startswith("Stem.") and not ob.parent:
            x, y, z = ob.location
            if x < -1.16:
                ob.location.x += 0.85
                ob.location.y += 0.22
            if (ob.location.x - 0.59) ** 2 + (ob.location.y - 0.74) ** 2 < 0.31:
                ob.location.y -= 0.67
    s.objects["Flower pail"].location.x = -0.69
    bpy.context.view_layer.update()


def tube(name, pts, material, rad, closed=False):
    c = bpy.data.curves.new(name, "CURVE")
    c.dimensions = "3D"
    c.bevel_depth = rad
    c.bevel_resolution = 1
    p = c.splines.new("POLY")
    p.points.add(len(pts) - 1)
    for a, loc in zip(p.points, pts):
        a.co = (*loc, 1)
    p.use_cyclic_u = closed
    c.materials.append(material)
    return place(name, c, (0, 0, 0))


def trunk(rng):
    # Mature street tree and rough buttresses
    bark = material("Plane bark", (0.008, 0.003, 0.002), (0.136, 0.066, 0.028), grain=8)
    cx, cy = 0.59, 0.74
    vertices = []
    faces = []
    N = 207
    for j in range(51):
        z = j * 0.069 - 0.043
        for i in range(N):
            a = i * tau / N
            folds = (
                0.065 * sin(7 * a + 0.4 * sin(z))
                + 0.049 * sin(14 * a - 0.7 * z)
                + 0.021 * sin(37 * a + 2 * z)
            )
            r = (
                0.34
                + 0.077 / (0.38 + z)
                + folds / (1.3 + z)
                + 0.012 * sin(69 * a + z * 1.9)
                + rng.uniform(-0.011, 0.011)
            )
            vertices.append((cx + r * cos(a) + 0.11 * z, cy + r * sin(a) - 0.09 * z, z))
            if j:
                n = j * N + i
                m = j * N + (i + 1) % N
                faces.append((n - N, m - N, m, n))
    tree = place("London plane", mesh("Bark", vertices, faces, bark), (0, 0, 0))
    # Keep the random stream stable. Trace actual mesh edges after the last displacement.
    ridges = []
    for _ in range(43):
        column = int(rng.random() * N)
        while column in {c for c, _ in ridges}:
            column = (column + 1) % N
        ridges.append((column, rng.uniform(0.004, 0.013) * 0.64))
    return tree, bark, N, ridges


def pavement(s, rng):
    # Trim understory and leave the lit tops and soil readable.
    for ob in list(s.objects):
        kind = ob.name.partition(".")[0]
        if kind == "Hedge":
            ob.hide_render = True
        if kind in {"Grass", "Grit", "Clover"} and ob.location.x < -1.31:
            ob.hide_render = True
        if kind == "Runner" and ob.location.x < -1.31:
            ob.hide_render = True
        if kind == "Kerb" and ob.location.x < -1:
            ob.hide_render = True
        if kind in {"Planter", "Foundation"}:
            ob.scale.x = 0.62
            ob.location.x = 1.9
        if kind == "Grass":
            ob.hide_render = ob.hide_render or rng.random() < 0.45 or ob.location.y > 0.91
            ob.scale *= 0.67
        if kind == "Shadow leaf":
            ob.scale.y *= 1.04
            ob.scale.x *= 0.96
        if kind == "Clover":
            ob.scale *= 1.24
        if kind == "Flower":
            ob.scale *= 1.10 if ob["form"] != "spray" else 0.97
        if kind == "Leaf":
            ob.scale *= 0.86
        if kind == "Litter":
            ob.hide_render = rng.random() < 0.34
        if kind == "Stem" and ob.name.endswith(".0") and not ob.parent:
            if ob.location.y > 0.4:
                ob.scale *= 0.83
            if ob.location.x > 0.98:
                ob.scale *= 0.61
            if 0.2 < ob.location.x <= 0.98:
                ob.scale *= 0.83
    block("Path", (-3.15, 1.68, -0.361), (3.9, 5.3, 0.29), bpy.data.materials["Asphalt"], 0)
    block("Side", (-1.27, 1.03, -0.082), (0.22, 3.68, 0.265), bpy.data.materials["Concrete"], 0.018)
    block("Walk", (0, 5, -0.11), (18, 3, 0.25), bpy.data.materials["Concrete"], 0)


def basket(s, rng):
    # Woven basket on the pavement with fallen garden cuttings
    willow = [
        material("Willow", (0.048, 0.014, 0.005), (0.47, 0.219, 0.081), grain=27),
        material("Flax", (0.084, 0.03, 0.01), (0.64, 0.365, 0.18), grain=21),
    ]
    base = Vector((-1.61, 1.64, 0.038))
    axis = Vector((-0.47, -0.88, 0.295)).normalized()
    perp = Vector((-axis.y, axis.x, 0)).normalized()
    up = axis.cross(perp)

    def ring(t, a, dr=0):
        r = 0.237 + 0.096 * t + 0.012 * sin(t * pi) + dr
        return base + axis * (0.56 * t) + r * (cos(a) * perp + sin(a) * up)

    for j in range(31):
        t = j / 30
        tube(
            "Wicker",
            [ring(t, k * tau / 192, 0.006 * cos(k * tau * 16 / 192 + j * pi)) for k in range(192)],
            willow[j % 2],
            0.0095,
            True,
        )
    for i in range(32):
        tube(
            "Rib",
            [ring(k / 62, tau * i / 32, 0.003 * cos(k * pi / 2 + pi * i)) for k in range(63)],
            willow[1],
            0.008,
        )
    for t in (0, 1):
        tube("Rolled wicker", [ring(t, k * tau / 108) for k in range(108)], willow[1], 0.019, True)
    tube(
        "Bent handle",
        [
            ring(0.88, 0) * (0.5 + 0.5 * cos(a))
            + ring(0.88, pi) * (0.5 - 0.5 * cos(a))
            + (0.37 * up - 0.17 * axis) * sin(a)
            for a in [k * pi / 84 for k in range(85)]
        ],
        willow[0],
        0.013,
    )
    place(
        "Basket base",
        mesh("End", [ring(0, k * tau / 64) for k in range(64)], [tuple(range(64))], willow[0]),
        (0, 0, 0),
    )
    for i in range(21):
        pt = (
            base
            + axis * rng.uniform(0.91, 1.09)
            + up * rng.uniform(-0.17, 0.1)
            + perp * rng.uniform(-0.179, 0.179)
        )
        tube("Cutting", [base, pt], bpy.data.materials["Stem"], 0.002)
        for obj in ["Outer", "Heart"] if i % 3 == 0 else ["Star"]:
            flower = place("Dropped", s.objects[obj].data, pt)
            flower.scale *= 0.080 if obj != "Star" else 0.045
            flower.rotation_euler = (0.9, 0.48, 0.13 * i)
    return base, axis, up, perp


def trailers(s, rng):
    # Blooming trailers hang over the kerb, following the arch of each shoot.
    stem = bpy.data.materials["Stem"]
    for i in range(28):
        x = rng.choice([-0.96, -0.67, 0.02, 0.56, 1.03]) + rng.uniform(-0.16, 0.16)
        root = Vector((x, -0.46, 0))
        end = Vector((x + rng.uniform(-0.24, 0.24), rng.uniform(-0.93, -0.61), rng.uniform(0.09, 0.26)))
        pts = [
            root.lerp(end, t / 20) + Vector((0.027 * sin(t / 5), 0, 0.157 * sin(pi * t / 20)))
            for t in range(21)
        ]
        tube("Trailer", pts, stem, 0.0015)
        for k in range(4, 21, 3):
            fl = place(
                "Sprig", s.objects["Star"].data, pts[k] + Vector((rng.uniform(-0.047, 0.047), 0, 0.012))
            )
            tube("Twig", [pts[k], fl.location], stem, 0.001)
            fl.scale *= rng.uniform(0.016, 0.034)
            fl.rotation_euler = (rng.uniform(-0.25, 1.1), rng.uniform(-0.7, 0.5), k * 1.29)
    for i, (x, direction2, end_t) in enumerate(
        [
            (-0.95, 0.018, 9),
            (-0.72, 0.19, 13),
            (-0.43, 0.26, 17),
            (-0.39, 0.14, 13),
            (-0.12, 0.11, 7),
            (0.53, -0.33, 14),
            (0.59, 0.09, 7),
        ]
    ):
        pts = []
        for t in range(end_t):
            loc = Vector(
                (
                    x + direction2 * t / 17 + 0.051 * sin(0.57 * t + i),
                    -0.58 - 0.047 * t,
                    0.081 + 0.025 * sin(t / 4),
                )
            )
            if t > 5:
                loc.z = max(-0.126 if loc.x > -0.08 else -0.185, 0.076 - (t - 6) * 0.061)
            pts.append(loc)
            if t % 2 == 1:
                item = place("Shamrock", s.objects["Clover"].data, loc)
                item.rotation_euler = (0.82 if 5 < t < 10 else 0.19, 0.09, rng.uniform(0, tau))
                item.scale *= rng.uniform(0.039, 0.078)
        tube("Vine", [(x, -0.54, 0), *pts], stem, 0.002)
    for i in range(4):
        loc = Vector((rng.uniform(-0.64, 0.12), rng.uniform(-1.72, -1.48), -0.204))
        item = place("Fallen shamrock", s.objects["Clover"].data, loc)
        item.scale *= rng.uniform(0.05, 0.087)
        item.rotation_euler.z = rng.uniform(0, tau)


def basket_sprigs(s, rng, base, axis, up, perp):
    stem = bpy.data.materials["Stem"]
    for i in range(11):
        pt = (
            base
            + axis * rng.uniform(0.94, 1.11)
            + up * rng.uniform(-0.11, 0.062)
            + perp * rng.uniform(-0.13, 0.12)
        )
        tube("Cutting", [base, pt], stem, 0.002)
        bloom = place("Starlet", s.objects["Star"].data, pt)
        bloom.scale *= rng.uniform(0.031, 0.057)
        bloom.rotation_euler = (0.9, 0.48, 0.13 * i)


def light_and_finish(s, rng):
    # Broad shadow to the left on top of the moving leaf shadows
    sun = bpy.data.objects["Sun"]
    direction = sun.rotation_euler.to_matrix() @ Vector((0, 0, 1))
    shade = block(
        "Canopy",
        Vector((-0.4, 2.61, 0)) + direction * 3.3,
        (8, 3.34, 0.05),
        bpy.data.materials["Stem"],
        0,
    )
    shade.rotation_euler.z = -0.37
    shade.visible_camera = False
    s.world.node_tree.nodes.get("Background").inputs["Color"].default_value = (0.182, 0.215, 0.34, 1)
    sun.data.energy = 5.6
    sun.data.color = (1, 0.9, 0.8)
    sun.data.angle = 0.047
    s.view_settings.exposure = 0.12
    s.camera = aim("Shade", (-6.25, -2.95, 3.99), (-0.92, 0.49, 0.066), 49, 3.4)
    s.render.use_persistent_data = True
    s.cycles.samples = 14
    s.cycles.max_bounces = 6
    s.cycles.adaptive_min_samples = 5
    s.cycles.adaptive_threshold = 0.076
    s.render.filepath = "//frames/"
    for ob in list(s.objects):
        k = ob.name.partition(".")[0]
        if k in {"Frame", "Slot", "Rail"}:
            ob.location.x -= 1.065
        if k in {"Litter", "Petal"}:
            ob.location.x -= 1
        if k in {"Wicker", "Rib", "Rolled wicker"}:
            ob.data.bevel_depth *= rng.uniform(0.86, 1.11)
            for pt in ob.data.splines[0].points:
                pt.co.z += 0.008 * sin(13 * pt.co.x + 9 * pt.co.y) + rng.uniform(-0.0016, 0.0016)
        if k == "Flower" and ob.get("form") in {"spray", "daisy"}:
            ob.scale *= 1.17
        if k == "Kerb":
            ob.rotation_euler.y = rng.uniform(-0.016, 0.016)
    for mat in bpy.data.materials:
        if mat.name.startswith("Cornflower"):
            next(n for n in mat.node_tree.nodes if n.type == "VALTORGB").color_ramp.elements[
                1
            ].color = (0.29, 0.44, 1, 1)
        if mat.name in ("Willow", "Flax"):
            for e in next(n for n in mat.node_tree.nodes if n.type == "VALTORGB").color_ramp.elements:
                e.color = tuple(x * 0.39 for x in list(e.color)[:3]) + (1,)
        if mat.name == "Asphalt":
            next(n for n in mat.node_tree.nodes if n.type == "BUMP").inputs[
                "Strength"
            ].default_value = 0.35
        if mat.name == "Cast iron":
            next(n for n in mat.node_tree.nodes if n.type == "VALTORGB").color_ramp.elements[
                1
            ].color = (0.095, 0.076, 0.067, 1)
            next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs[
                "Metallic"
            ].default_value = 0.66
    return direction


def side_sprays(s, rng):
    stem = bpy.data.materials["Stem"]
    # Trailing white flower sprays cascade down the return of the kerb.
    for i in range(36):
        y = rng.uniform(-0.43, 0.41) if i < 28 else rng.uniform(0.51, 1.47)
        end = Vector(
            (rng.uniform(-1.62, -1.22), y + rng.uniform(-0.21, 0.21), rng.uniform(-0.13, 0.17))
        )
        root = Vector((rng.uniform(-1.13, -0.94), y, 0))
        pts = []
        for j in range(19):
            u = j / 18
            p = root.lerp(end, u)
            p.z += rng.uniform(0.004, 0.013) + (0.24 + 0.08 * sin(i)) * sin(pi * u)
            if p.x > -1.4:
                p.z = max(0.08, p.z)
            pts.append(p)
            if j >= 5 and j % 2:
                leaf = place("Spill", s.objects["Clover"].data, p)
                leaf.scale *= rng.uniform(0.027, 0.06)
                leaf.rotation_euler = (rng.uniform(-0.6, 0.6), -0.45, u * tau + i)
                q = p + Vector((-0.026, rng.uniform(-0.037, 0.037), rng.uniform(0.026, 0.064)))
                tube("Offshoot", [p, q], stem, 0.001)
                fl = place("Pearl", s.objects["Star"].data, q)
                fl.scale *= rng.uniform(0.017, 0.044)
                fl.rotation_euler = (rng.uniform(-0.15, 1), rng.uniform(-1.2, 0.2), i + u)
        tube("Creeper", [root, *pts], stem, 0.0018)


def finish_street(s, rng, direction):
    stem = bpy.data.materials["Stem"]
    # Scuffed concrete and small aggregate breaking through the corner.
    weather_kerbs(
        ob for ob in s.objects if not ob.hide_render and ob.name.partition(".")[0] in ("Side", "Kerb")
    )
    for i in range(143):
        y = rng.uniform(-0.92, 1.69)
        x = rng.gauss(-1.433, 0.047)
        r = rng.uniform(0.003, 0.018)
        p = block(
            "Scree",
            (x, y, -0.215),
            (1.5 * r, 1.08 * r, r),
            bpy.data.materials[rng.choice(["Concrete", "Earth"])],
            0.001,
        )
        p.rotation_euler = (0.29, 0.42, rng.random() * tau)
    # Three-lobed foliage projects irregular penumbrae across the foreground.
    for i in range(92):
        x, y = rng.uniform(-4.5, -1.32), rng.uniform(-0.72, 3.22)
        if x > -3.07 and y < 0.55:
            continue
        center = Vector((x, y, 0)) + direction * 2.97
        pivot = s.objects["Shade.%d" % max(0, min(8, round(x / 0.68) + 4))]
        leaf = place("Overhang", s.objects["Clover"].data, center - pivot.location, pivot)
        leaf.rotation_euler = (0.15, 0.3, rng.uniform(0, tau))
        leaf.scale *= rng.uniform(0.116, 0.45)
        leaf.visible_camera = False
    # Second band of shadow over the far pavement, open up the basket.
    roof = block("Far crown", Vector((-0.2, 4, 0)) + direction * 3.61, (16, 4.35, 0.04), stem, 0)
    roof.visible_camera = False
    for ob in list(s.objects):
        k = ob.name.partition(".")[0]
        if k == "Flower":
            if ob["form"] == "cornflower":
                ob.scale *= 1.13
            if 88 <= int(ob.name.split(".")[1]) < 100:
                ob.parent.parent.parent.parent.scale *= 0.9
                ob.scale *= 1.15
        if k == "Overhang":
            ob.scale *= 0.91
        if k == "Shadow leaf":
            ob.scale *= 0.98
        if k == "Grass" and not ob.hide_render:
            ob.scale *= 1.4
        if k == "Shamrock":
            ob.scale *= 1.26
    s.objects["Flower pail"].location.x = -0.98


def tendrils(s, rng):
    stem = bpy.data.materials["Stem"]
    for j in range(5):
        points = []
        for i in range([15, 10, 18, 12, 16][j]):
            p = Vector(
                (
                    -1.13 - 0.048 * i + 0.03 * sin(0.7 * i + j),
                    -0.39 + 0.146 * j + 0.05 * sin(i * 0.63 + j) + 0.005 * (j - 2) * i,
                    0.083 + 0.018 * sin(0.44 * i),
                )
            )
            if i > 6:
                p.z = max(-0.205, 0.08 - 0.054 * (i - 6))
            points.append(p)
            if (i + j) % 2 == 0:
                k = place("Sorrel", s.objects["Clover"].data, p)
                k.scale *= rng.uniform(0.048, 0.089)
                k.rotation_euler = (0.21, -1.28 if 6 < i < 12 else -0.15, rng.uniform(0, tau))
        tube("Tendril", [(-1.08, points[0].y, 0), *points], stem, 0.002)


def finish_details(s, rng, tree, bark, columns, ridges):
    block("Distant paving", (5.9, 0.9, -0.31), (2.4, 9, 0.46), bpy.data.materials["Concrete"], 0)
    for i in range(65):
        x, y = rng.uniform(-1.12, 1.87), rng.uniform(-0.55, 0.62)
        p = place("Bedding", s.objects["Grass"].data, (x, y, 0.008))
        p.rotation_euler.z = rng.uniform(-pi, pi)
        p.scale *= rng.uniform(0.064, 0.175)
    # Localized soft bounce at the basket lip.
    fill = bpy.data.lights.new("Basket bounce", "AREA")
    fill.energy = 5.6
    fill.color = (0.78, 0.85, 1)
    fill.shape = "DISK"
    fill.size = 0.78
    bounce = place("Basket bounce", fill, (-2.43, 0.34, 0.69))
    bounce.rotation_euler = (
        (Vector((-1.88, 1.06, 0.11)) - bounce.location).to_track_quat("-Z", "Y").to_euler()
    )
    for ob in list(s.objects):
        if ob.name.partition(".")[0] in {"Slot", "Frame", "Rail"}:
            ob.location.z -= 0.027
    # Break up the vertical grooves with smaller interlocking scales.
    for v in tree.data.vertices:
        a = 17 * v.co.x + 9 * v.co.y
        v.co.x += (
            0.018 * sin(a + 3.7 * v.co.z)
            + 0.006 * sin(13 * a + 48 * v.co.z)
            + rng.uniform(-0.007, 0.007)
        )
    for column, radius in ridges:
        verts = tree.data.vertices
        path = [verts[i].co for i in range(column, len(verts), columns)]
        tube("Bark ridge", path, bark, radius)
    br = next(n for n in bark.node_tree.nodes if n.type == "VALTORGB")
    br.color_ramp.elements[1].color = (0.106, 0.058, 0.034, 1)
    br.color_ramp.elements.new(0.60).color = (0.074, 0.055, 0.035, 1)


def group(s, name, origin, kinds):
    """Keep each prop's world-space geometry and put the handle at its physical pivot."""
    root = place(name, None, origin)
    root.empty_display_size = 0.1
    collection = bpy.data.collections.new(name)
    s.collection.children.link(collection)
    for obj in list(s.objects):
        if obj == root or obj.name.partition(".")[0] in kinds:
            collection.objects.link(obj)
            s.collection.objects.unlink(obj)
        if obj != root and obj.name.partition(".")[0] in kinds:
            obj.parent = root
            obj.matrix_parent_inverse = Matrix.Translation(-Vector(origin))
    return root


def arrange(s):
    """Apply once to the freshly baked shade planting. Random order is part of the preset."""
    s.frame_set(1)
    rng = Random(710)
    trunk_parts = trunk(rng)
    pavement(s, rng)
    basis = basket(s, rng)
    trailers(s, rng)
    basket_sprigs(s, rng, *basis)
    direction = light_and_finish(s, rng)
    side_sprays(s, rng)
    finish_street(s, rng, direction)
    tendrils(s, rng)
    finish_details(s, rng, *trunk_parts)
    group(s, "Plane trunk", (0.59, 0.74, 0), {"London plane", "Bark ridge"})
    group(
        s,
        "Woven basket",
        basis[0],
        {
            "Wicker",
            "Rib",
            "Rolled wicker",
            "Bent handle",
            "Basket base",
            "Cutting",
            "Dropped",
            "Starlet",
            "Basket bounce",
        },
    )
    group(
        s,
        "Hanging plants",
        (-1.13, -0.46, 0),
        {
            "Trailer",
            "Sprig",
            "Twig",
            "Shamrock",
            "Vine",
            "Fallen shamrock",
            "Spill",
            "Offshoot",
            "Pearl",
            "Creeper",
            "Sorrel",
            "Tendril",
        },
    )
    s.frame_set(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--frames", type=int, default=24)
    parser.add_argument("--maps", type=Path, help="Same nine local maps as blender_garden.py")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    if args.frames < 2 or args.out.is_symlink():
        parser.error("Use at least two frames and a new directory")
    out = args.out.resolve()
    build(out, 27, args.maps.resolve() if args.maps else None, "sunbreak", True)
    s = bpy.context.scene
    planting(s)
    diffusion(s, 0.68)
    primary_wind(s, args.frames, dapple=True)
    garden_detail(s, contact=True)
    arrange(s)
    if "FINISHED" not in bpy.ops.wm.save_as_mainfile(
        filepath=str(out / "shade.blend"), relative_remap=False
    ):
        raise RuntimeError("Could not save the shade scene")


if __name__ == "__main__":
    main()
