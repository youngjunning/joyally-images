"""Build a self-contained, editable roadside garden in a fresh Blender process."""
import argparse
from math import cos, pi, sin, sqrt, tau
from pathlib import Path
from random import Random
import sys

import bpy
from mathutils import Vector


def place(name, data, location, parent=None):
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    obj.location = location
    if data is None:
        obj.empty_display_size = .015
    return obj


def mesh(name, vertices, faces, mat, weights=None):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.materials.append(mat)
    if weights is not None:
        pigment = data.attributes.new("pigment", "FLOAT", "POINT")
        pigment.data.foreach_set("value", weights)
        for face in data.polygons:
            face.use_smooth = True
    data.update()
    return data


def material(name, dark, light, *, transmission=0, grain=0, metal=False):
    """Thin sheets scatter backlight. Opaque surfaces get scale-aware relief."""
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*light, 1)
    if not mat.node_tree:
        mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()

    def node(kind, x, y):
        n = nodes.new("ShaderNode" + kind)
        n.location = x, y
        return n

    output = node("OutputMaterial", 720, 0)
    bsdf = node("BsdfPrincipled", 160, 0)
    bsdf.inputs["Roughness"].default_value = .45 if metal else .71
    bsdf.inputs["Metallic"].default_value = float(metal)
    ramp = node("ValToRGB", -180, 80)
    for element, p, rgb in zip(ramp.color_ramp.elements, (.22, .78), (dark, light)):
        element.position, element.color = p, (*rgb, 1)
    if grain:
        coord = node("TexCoord", -970, 0)
        for i, scale in enumerate((grain, grain * 23)):
            noise = node("TexNoise", -660, -400*i)
            links.new(coord.outputs["Object"], noise.inputs["Vector"])
            noise.inputs["Scale"].default_value = scale
            noise.inputs["Detail"].default_value = 5
            if not i:
                links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
            else:
                bump = node("Bump", -180, -360)
                bump.inputs["Strength"].default_value = .58
                bump.inputs["Distance"].default_value = .004 if metal else .012
                links.new(noise.outputs["Fac"], bump.inputs["Height"])
                links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    else:
        attrib = node("Attribute", -500, 0)
        attrib.attribute_name = "pigment"
        links.new(attrib.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs[0], bsdf.inputs["Base Color"])
    result = bsdf.outputs[0]
    if transmission:
        back = node("BsdfTranslucent", 170, 260)
        links.new(ramp.outputs[0], back.inputs["Color"])
        mix = node("MixShader", 490, 30)
        mix.inputs[0].default_value = transmission
        links.new(result, mix.inputs[1])
        links.new(back.outputs[0], mix.inputs[2])
        result = mix.outputs[0]
    links.new(result, output.inputs["Surface"])
    return mat


def blades(name, mat, rng, count, *, petals=False, opening=.2, clover=False):
    """Sweep lobed, ribbed strips in a local radial frame. +Z points out of the flower."""
    verts, faces, weights = [], [], []
    rows, cols = (14, 12) if petals else (16, 6)
    for i in range(count):
        angle = tau*i/count + rng.uniform(-.07, .07)
        length = rng.uniform(.76, 1.03)
        width = rng.uniform(.138, .205) if petals else rng.uniform(.033, .09)
        bend = opening + rng.uniform(-.16, .2)
        twist = rng.uniform(-.5, .5)
        tone = rng.uniform(.68, 1)
        for j in range(rows+1):
            t = j / rows
            for k in range(cols+1):
                v = 2*k/cols - 1
                if clover:
                    w = .37 * (.01 + sin(pi*t**1.4)**.51)
                    r = t*(1-.11*t**4*cos(4*v))
                    z = .23*t + w*(.35*abs(v) + twist*t*v)
                    weight = .43 + .13*t + .2*abs(sin(6*t-1.6*abs(v)))
                elif petals:
                    # Rounded serrations, central fluting and a scalloped outer rim.
                    w = width * (.04 + sin(pi*.92*t**1.48)**.55)
                    r = .04 + length*t*(1 - .046*t**5*(1+cos(v*3*pi)))
                    z = (.022 + bend*t*t + .082*sin(pi*t) + w*(.29*v*v + twist*t*v)
                         + .014*sin(4*pi*v)*t)
                    weight = .11 + tone*(.75*t**.7 + .09*cos(4*pi*v))
                else:
                    w = width * (.024 + sin(pi*t)**.82) * (1 + .09*cos(32*t))
                    r = length*t
                    z = bend*t - .8*t*t + w*(.44*abs(v) + twist*t*v)
                    weight = tone*(.4 + .21*t + .18*(k == cols//2) + .07*cos(42*t-4*abs(v)))
                verts.append((r*cos(angle)-w*v*sin(angle), r*sin(angle)+w*v*cos(angle), z))
                weights.append(weight)
                n = len(verts)-1
                if j and k:
                    faces.append((n-cols-2, n-1, n, n-cols-1))
    return mesh(name, verts, faces, mat, weights)


def centre(mat):
    # A domed spiral of short florets, batched in a single instanced mesh.
    vertices, faces, weights = [], [], []
    for i in range(127):
        a, r = i*2.39996323, .245*sqrt(i/127)
        x, y = r*cos(a), r*sin(a)
        z = .135 - 1.2*r*r + .012*sin(14*a)
        start = len(vertices)
        for dz, radius in ((-.08, .013), (0, .021), (.018, .011)):
            for k in range(5):
                vertices.append((x+radius*cos(k*tau/5), y+radius*sin(k*tau/5), z+dz))
                weights.append(.18 + 1.6*r + 3*dz + .18*sin(a))
        for ring in (start, start+5):
            for k in range(5):
                m, n = ring+k, ring+(k+1)%5
                faces.append((m, n, n+5, m+5))
        faces.append(tuple(range(start+10, start+15)))
    return mesh("Florets", vertices, faces, mat, weights)


def kit(seed):
    rng = Random(seed)
    foliage = material("Sage", (.004, .029, .012), (.16, .35, .044), transmission=.24)
    blue = material("Cornflower", (.009, .009, .092), (.17, .42, .98), transmission=.36)
    ivory = material("Ivory", (.36, .16, .025), (.98, .96, .82), transmission=.32)
    pollen = material("Amber", (.081, .018, .003), (1, .56, .025))
    stalk = material("Stem", (.02, .055, .008), (.17, .28, .04), grain=15)
    ring = [(cos(k*tau/8), sin(k*tau/8)) for k in range(8)]
    stem = mesh("Stalk", [(x, y, z) for z in (-.01, 1.01) for x, y in ring],
                [(k, (k+1)%8, (k+1)%8+8, k+8) for k in range(8)], stalk)
    return {
        "stem": stem, "centre": centre(pollen),
        "calyx": mesh("Calyx", [(0, 0, -.09)] + [(.22*x, .22*y, .106) for x, y in ring],
                      [(0, (k+1)%8+1, k+1) for k in range(8)], stalk),
        "leaf": [blades("Leaf", foliage, rng, 1, opening=b) for b in (.85, 1.3, 1.9)],
        "tuft": [blades("Tuft", foliage, rng, 13, opening=b) for b in (.9, 1.25, 1.75)],
        "clover": blades("Clover", foliage, Random(seed), 3, clover=True),
        "blue": [blades("Corolla", blue, rng, n, petals=True, opening=b)
                 for n, b in ((18, -.12), (16, .16), (13, .52), (19, .03))],
        "white": [blades("Daisy", ivory, rng, n, petals=True) for n in (9, 13)]
    }


def plant(parts, index, origin, height, white=False):
    rng = Random(index)
    controls = []
    unit = height / 4
    for j in range(4):
        root = place(f"Stem.{index}.{j}", None, (0, 0, unit) if j else origin,
                     controls[-1] if j else None)
        controls.append(root)
        root.rotation_euler = (rng.uniform(-.10, .10), rng.uniform(-.13, .13), 0)
        radius = (.0055-.0006*j) * height
        place("Stalk", parts["stem"], (0, 0, 0), root).scale = radius, radius, unit
        for k in range(3-j):
            leaf = place("Leaf", rng.choice(parts["leaf"]), (0, 0, unit*(k+.25)/3), root)
            leaf.rotation_euler.z = index + 2.4*(k + 3*j)
            leaf.scale *= height*rng.uniform(.15, .36)*(1-.18*j)
    head = place(f"Flower.{index}", None, (0, 0, unit), controls[-1])
    head.rotation_euler = (rng.uniform(.15, 1.04), rng.uniform(-.57, .57), 0)
    if index == 0:
        head.rotation_euler = (.83, .15, 0)
    head.scale *= height * (rng.uniform(.053, .087) if white else rng.uniform(.094, .139))
    rays = parts["white" if white else "blue"]
    place("Outer", rng.choice(rays), (0, 0, 0), head)
    if not white:
        inner = place("Inner", rays[1], (0, 0, .016), head)
        inner.rotation_euler.z = .17
        inner.scale *= .73
    place("Calyx", parts["calyx"], (0, 0, -.055), head)
    place("Heart", parts["centre"], (0, 0, .032), head)
    return controls


def block(name, xyz, dimensions, mat, bevel):
    x, y, z = (d/2 for d in dimensions)
    verts = [(a, b, c) for c in (-z, z) for a, b in ((-x,-y), (x,-y), (x,y), (-x,y))]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7)] + [(i, (i+1)%4, (i+1)%4+4, i+4) for i in range(4)]
    obj = place(name, mesh(name, verts, faces, mat), xyz)
    if bevel:
        edge = obj.modifiers.new("Worn edges", "BEVEL")
        edge.width, edge.segments = bevel, 3
    return obj


def streetscape(rng):
    stone = material("Concrete", (.05, .049, .04), (.45, .395, .31), grain=6)
    soil = material("Earth", (.009, .003, .001), (.18, .081, .029), grain=18)
    road = material("Asphalt", (.009, .012, .015), (.11, .12, .127), grain=30)
    iron = material("Cast iron", (.009, .012, .02), (.075, .067, .056), grain=9, metal=True)
    block("Planter", (0, .99, -.2), (10, 3.2, .4), soil, 0)
    for i in range(-6, 7):
        block("Kerb", (.77*i, -.728, -.082 + rng.uniform(-.006, .006)),
              (.76, .236, .265), stone, .018)
        block("Paving", (.77*i+.26, 3.14, -.086), (.763, 1.1, .25), stone, .012)
    block("Road", (0, -3.45, -.36), (10, 5.8, .29), road, 0)
    block("Foundation", (0, -.72, -.223), (10, .20, .072), soil, 0)
    # Recessed metal slats sit above a dark bed. Leave space for real shadow gaps.
    for x in (.42, 1.42):
        for offset in (-.466, .466):
            block("Frame", (x+offset, -1.12, -.185), (.06, .53, .06), iron, .008)
        for y in (-1.355, -1.12, -.885):
            block("Rail", (x, y, -.185), (.88, .06, .06), iron, .008)
        for i in range(-6, 7):
            block("Slot", (x+i*.067, -1.12, -.185), (.035, .47, .056), iron, .006)
    for _ in range(115):
        r = rng.uniform(.005, .028)
        chip = block("Grit", (rng.uniform(-2, 2), rng.uniform(-.59, .1), .002),
                     (r, r*.72, r*.6), stone, r*.24)
        chip.rotation_euler.z = rng.random()*tau


def garden(seed):
    parts = kit(seed)
    rng = Random(seed)
    streetscape(rng)
    occupied = []
    for i in range(88):
        if i == 0:
            x, y, h = -.34, -.42, .92
        elif i <= 24:
            # Reserve a clear area in the image plane of the oblique street camera.
            for _ in range(60):
                x, y = rng.uniform(-1.85, 1.85), rng.uniform(-.34, .82)
                h = rng.uniform(.58, .94) + .22*y
                u, v = .874*x-.486*y, .27*x+.48*y+.83*h
                if all((u-a)**2+(v-b)**2 > .095 for a, b in occupied):
                    break
        else:
            x, y = rng.uniform(-2, 2), rng.uniform(-.57, .25)
            h = rng.uniform(.26, .6)
        if i <= 24:
            occupied.append((.874*x-.486*y, .27*x+.48*y+.83*h))
        plant(parts, i, (x, y, 0), h, white=i > 24)
    for _ in range(390):
        tuft = place("Grass", rng.choice(parts["tuft"]),
                     (rng.uniform(-2.65, 2.65), rng.uniform(-.58, 2), 0))
        tuft.rotation_euler.z = rng.random()*tau
        tuft.scale *= rng.uniform(.08, .33)
    for _ in range(225):
        clump = place("Hedge", parts["tuft"][-1],
                      (rng.uniform(-3.5, 3.5), rng.uniform(1.55, 2.5), 0))
        clump.rotation_euler = (rng.uniform(-.45, .45), rng.uniform(-.45, .45), rng.random()*tau)
        clump.scale = (.74, .74, rng.uniform(.44, 2.45))
    for x in (-1.67, -.71, .38, 1.64):
        for _ in range(17):
            start = Vector((x+rng.uniform(-.17, .17), -.57, 0))
            knee = Vector((start.x, -.59, .064))
            tip = Vector((start.x+rng.uniform(-.06, .06), rng.uniform(-.77, -.57), rng.uniform(.066, .102)))
            for a, b in ((start, knee), (knee, tip)):
                stalk = place("Runner", parts["stem"], a)
                stalk.rotation_euler = (b-a).to_track_quat("Z", "Y").to_euler()
                stalk.scale = (.0018, .0018, (b-a).length)
            leaf = place("Clover", parts["clover"], tip)
            leaf.rotation_euler.z = rng.random()*tau
            leaf.scale *= rng.uniform(.037, .083)
    return parts


def aim(name, position, target, lens, stop):
    camera = place(name, bpy.data.cameras.new(name), position)
    camera.rotation_euler = (Vector(target)-camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = lens
    camera.data.dof.use_dof = True
    camera.data.dof.focus_object = bpy.data.objects["Flower.0"]
    camera.data.dof.aperture_fstop = stop
    return camera


def lighting(parts, seed):
    rng = Random(seed)
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy, sun.angle, sun.color = 9, .054, (1, .86, .67)
    source = place("Sun", sun, (0, 0, 4))
    source.rotation_euler = (-.27, -.71, 0)
    direction = source.rotation_euler.to_matrix() @ Vector((0, 0, 1))
    # Distant foliage is out of camera rays but still casts physically traced shadows.
    bpy.context.view_layer.update()
    hero = bpy.data.objects["Flower.0"].matrix_world.translation
    gap = hero + direction*((.5-hero.z)/direction.z)
    for i in range(9):
        centre_x = (i-4)*.68
        pivot = place(f"Shade.{i}", None, Vector((centre_x, 0, .5))+direction*3.6)
        for _ in range(29):
            dx, dy = rng.uniform(-.8, .8), rng.uniform(-2, 2)
            if (centre_x+dx-gap.x)**2 + (dy-gap.y)**2 < .58:
                continue
            leaf = place("Shadow leaf", rng.choice(parts["leaf"]),
                         (dx, dy, rng.uniform(-.25, .25)), pivot)
            leaf.scale = (.52, 2.2, .2)
            leaf.rotation_euler.z = rng.random()*tau
            leaf.visible_camera = False


def build(out, seed):
    if not bpy.app.background or bpy.data.filepath:
        raise RuntimeError("Use a new background process with --factory-startup and no input")
    out.mkdir(parents=True, exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.render.resolution_percentage = 100
    scene.render.filepath = "//frames/"
    scene.render.image_settings.file_format = "PNG"
    scene.world = bpy.data.worlds.new("Sky")
    sky = next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND")
    sky.inputs[0].default_value = (.33, .45, .69, 1)
    scene["garden_seed"] = seed
    parts = garden(seed)
    lighting(parts, seed)
    aim("Portrait", (0, -3.55, 1.38), (0, 0, .81), 62, 1.5)
    scene.camera = aim("Street", (-2.36, -4.24, 3.63), (0, -.24, .43), 48, 5)
    bpy.context.view_layer.update()
    if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=str(out/"garden.blend")):
        raise RuntimeError("Could not save the scene")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=27)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    build(args.out.resolve(), args.seed)
