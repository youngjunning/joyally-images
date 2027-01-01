"""Build a self-contained, editable roadside garden in a fresh Blender process."""
import argparse
from math import cos, exp, pi, sin, sqrt, tan, tau
from pathlib import Path
from random import Random
import sys

import bpy
from mathutils import Vector


# Poly Haven's 2K sets, in metres per tile. Download is deliberately separate.
SURFACES = {
    "Concrete": ("cracked_concrete", 2.0, .014),
    "Asphalt": ("asphalt_02", 3.0, .009),
    "Earth": ("forest_ground_04", 3.15, .036),
}


def load_surfaces(directory):
    maps = {}
    for name, (slug, _, _) in SURFACES.items():
        maps[name] = {}
        for kind in ("diff", "rough", "disp"):
            path = directory / f"{slug}_{kind}_2k.jpg"
            if not path.is_file():
                raise FileNotFoundError(path)
            image = bpy.data.images.load(str(path))
            if min(image.size) == 0:
                raise ValueError(f"Unreadable texture: {path}")
            image.colorspace_settings.name = "sRGB" if kind == "diff" else "Non-Color"
            image.pack()
            image.filepath_raw = "//maps/" + path.name
            # Blender also records the original source in each packed entry.
            for entry in image.packed_files:
                entry.filepath = image.filepath_raw
            maps[name][kind] = image
    return maps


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


def material(name, dark, light, *, transmission=0, grain=0, metal=False, maps=None):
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
    if maps:
        slug, metres, height = SURFACES[name]
        mat["texture_set"] = slug
        # One stationary coordinate frame across separate blocks avoids identical edges.
        position = node("NewGeometry", -1150, 0)
        scale = node("VectorMath", -940, 0)
        scale.operation = "SCALE"
        links.new(position.outputs["Position"], scale.inputs[0])
        scale.inputs["Scale"].default_value = 1/metres
        for i, (kind, image) in enumerate(maps.items()):
            tile = node("TexImage", -650, 320-i*330)
            tile.image = image
            tile.projection = "BOX"
            tile.projection_blend = .12
            links.new(scale.outputs[0], tile.inputs["Vector"])
            if kind == "disp":
                bump = node("Bump", -170, -330)
                bump.inputs["Distance"].default_value = height
                bump.inputs["Strength"].default_value = .72
                links.new(tile.outputs[0], bump.inputs["Height"])
                links.new(bump.outputs[0], bsdf.inputs["Normal"])
            else:
                socket = "Base Color" if kind == "diff" else "Roughness"
                links.new(tile.outputs[0], bsdf.inputs[socket])
        links.new(bsdf.outputs[0], output.inputs["Surface"])
        return mat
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


def thin_sheet(mat, petal):
    """Shade from attached longitudinal/lateral coordinates, including after deformation."""
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    def node(kind, x, y):
        n = nodes.new("ShaderNode"+kind)
        n.location = x, y
        return n

    def math_node(op, a, b, x, y):
        n = node("Math", x, y)
        n.operation = op
        links.new(a, n.inputs[0])
        if isinstance(b, (float, int)):
            n.inputs[1].default_value = b
        else:
            links.new(b, n.inputs[1])
        return n.outputs[0]

    attrib = node("Attribute", -2910, 900)
    attrib.attribute_name = "blade_frame"
    axes = node("SeparateXYZ", -2700, 900)
    links.new(attrib.outputs["Vector"], axes.inputs[0])
    t, lateral, phase = axes.outputs
    edge = math_node("ABSOLUTE", lateral, 0, -2490, 700)
    if petal:
        # Fibres fan out from the attachment. Each ray has its own offset.
        across = math_node("MULTIPLY", lateral, 26, -2290, 1150)
        shift = math_node("ADD", phase, t, -2290, 940)
        line = math_node("ADD", across, shift, -2090, 1150)
    else:
        # Arch the secondaries from the midrib to each margin.
        slant = math_node("POWER", edge, 1.35, -2290, 950)
        origin = math_node("MULTIPLY", slant, .095, -2090, 950)
        line = math_node("SUBTRACT", t, origin, -1890, 1150)
        line = math_node("MULTIPLY", line, 49, -1690, 1150)
    wave = math_node("COSINE", line, 0, -1490, 1150)
    positive = math_node("MAXIMUM", wave, 0, -1290, 1150)
    veins = math_node("POWER", positive, 5, -1090, 1150)
    if not petal:
        radius = math_node("MULTIPLY", edge, 18, -1490, 870)
        rib = math_node("SUBTRACT", radius, 1, -1290, 870)
        rib = math_node("MULTIPLY", rib, -1, -1090, 870)
        veins = math_node("MAXIMUM", veins, rib, -890, 1150)
    relief = math_node("MULTIPLY", veins, .135 if petal else .22, -680, 1150)
    base = next(n for n in nodes if n.type == "ATTRIBUTE" and n.attribute_name == "pigment")
    base.location = (-860, 330)
    pigment = math_node("ADD", base.outputs["Fac"], relief, -470, 330)
    ramp = next(n for n in nodes if n.type == "VALTORGB")
    links.new(pigment, ramp.inputs["Fac"])
    wear = node("Attribute", -850, -590)
    wear.attribute_name = "weathering"
    stain = node("MixRGB", -50, -590)
    stain.label = "Dry margin and freckles"
    stain.inputs[2].default_value = (.26, .098, .026, 1)
    links.new(wear.outputs["Fac"], stain.inputs[0])
    links.new(ramp.outputs[0], stain.inputs[1])
    for surface in nodes:
        if surface.type in {"BSDF_PRINCIPLED", "BSDF_TRANSLUCENT"}:
            links.new(stain.outputs[0], surface.inputs[0])

    # A thin rim admits more light. The midrib and side veins attenuate it.
    tip = math_node("MULTIPLY", t, .32 if petal else .13, -2190, 500)
    rim = math_node("MULTIPLY", edge, .17 if petal else .11, -1990, 290)
    thin = math_node("ADD", tip, rim, -1790, 500)
    thin = math_node("ADD", thin, .24 if petal else .18, -1590, 500)
    weight = math_node("SUBTRACT", thin, relief, -410, 700)
    weight.node.use_clamp = True
    weight.node.label = "Diffuse transmission"
    mix = next(n for n in nodes if n.type == "MIX_SHADER")
    links.new(weight, mix.inputs[0])
    noise = node("TexNoise", -1090, -150)
    links.new(attrib.outputs["Vector"], noise.inputs["Vector"])
    noise.inputs["Scale"].default_value = 34 if petal else 25
    noise.inputs["Detail"].default_value = 2
    grain = math_node("MULTIPLY", noise.outputs["Fac"], .31, -850, -150)
    height = math_node("ADD", grain, relief, -610, -150)
    bump = node("Bump", -280, -310)
    bump.inputs["Strength"].default_value = .38
    bump.inputs["Distance"].default_value = .00009 if petal else .00024
    links.new(height, bump.inputs["Height"])
    for n in nodes:
        if n.type in {"BSDF_PRINCIPLED", "BSDF_TRANSLUCENT"}:
            links.new(bump.outputs["Normal"], n.inputs["Normal"])
    mat["blade_detail"] = True


def aging(t, v, phase):
    """Sparse edge loss and dry pigment in the blade's own parameter space."""
    edge = abs(v)**6
    side = 1 if sin(phase) > 0 else -1
    mark = .55 + .27*cos(phase*3)
    nick = max(0, side*v)**5 * exp(-((t-mark)/.032)**2)
    age = .5 + .5*sin(phase*1.73)
    dry = max(0, (t-.83)/.17)**2 * (.32+.21*sin(12*v+phase))
    freckles = sum(exp(-((t-mark-.087*j)/.022)**2 - ((v-.57*cos(phase+j))/.117)**2)
                   for j in (-1, 0, 1))
    return .21*age*nick, min(.86, age*(dry+.11*edge*t+.83*nick+.78*freckles))


def blades(name, mat, rng, count, *, petals=False, opening=.2, clover=False):
    """Sweep lobed, ribbed strips in a local radial frame. +Z points out of the flower."""
    verts, faces, weights = [], [], []
    rows, cols = (14, 12) if petals else (16, 6)
    detail = mat.get("blade_detail", False)
    coordinates = []
    wear = []
    if detail and name == "Leaf":
        rows, cols = 64, 12
    if detail and petals:
        rows, cols = 18, 18
    for i in range(count):
        angle = tau*i/count + rng.uniform(-.07, .07)
        length = rng.uniform(.76, 1.03)
        width = rng.uniform(.138, .205) if petals else rng.uniform(.033, .09)
        bend = opening + rng.uniform(-.16, .2)
        twist = rng.uniform(-.5, .5)
        tone = rng.uniform(.68, 1)
        phase = 41*angle + 17*length + 6*bend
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
                    if detail:
                        w *= 1 + .13*v*sin(13*angle) + .04*sin(12*t+angle*7)
                        z += .052*t**3*sin(8*angle+3*v) + .017*t*t*cos(13*v+angle)
                        weight -= .065
                else:
                    ripple = .027 if detail and name == "Leaf" else .09
                    w = width * (.024 + sin(pi*t)**.82) * (1 + ripple*cos(32*t))
                    r = length*t
                    z = bend*t - .8*t*t + w*(.44*abs(v) + twist*t*v)
                    weight = tone*(.4 + .21*t + .18*(k == cols//2) + .07*cos(42*t-4*abs(v)))
                if detail:
                    nick, stain = aging(t, v, phase)
                    wear.append(stain)
                    if name in {"Corolla", "Daisy"}:
                        # Keep each ray inside its sector, including at its root.
                        half = pi/count - .072
                        w = min(w, r*tan(half)) * (1-.38*nick)
                        z *= min(1, (r/.48)**2)
                    elif name == "Leaf":
                        w *= (1-nick)*(1+.035*v*sin(9*t+phase))
                        z += .016*t*t*sin(4*t+phase)
                verts.append((r*cos(angle)-w*v*sin(angle), r*sin(angle)+w*v*cos(angle), z))
                weights.append(weight)
                if detail:
                    coordinates.extend((t, v, angle))
                n = len(verts)-1
                if j and k:
                    faces.append((n-cols-2, n-1, n, n-cols-1))
    data = mesh(name, verts, faces, mat, weights)
    if detail:
        frame = data.attributes.new("blade_frame", "FLOAT_VECTOR", "POINT")
        frame.data.foreach_set("vector", coordinates)
        data.attributes.new("weathering", "FLOAT", "POINT").data.foreach_set("value", wear)
    return data


def bell(mat, openness):
    """Five fused lobes around a tapered throat, with longitudinal ridges."""
    vertices, faces, weights = [], [], []
    steps = 50
    for j in range(17):
        t = j/16
        for k in range(steps):
            a = tau*k/steps
            lobe = .5 + .5*cos(5*a)
            radius = .03 + .38*sin(pi*t)**.65 + openness*t**4*(.34 + .34*lobe)
            radius *= 1 + .073*cos(5*a)
            z = 1.18*t + .24*t**4*lobe*openness
            vertices.append((radius*cos(a), radius*sin(a), z))
            weights.append(.1 + .58*t + .18*lobe)
            if j:
                p, q = j*steps+k, j*steps+(k+1)%steps
                faces.append((p-steps, q-steps, q, p))
    return mesh("Bell", vertices, faces, mat, weights)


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


def kit(seed, botanical_detail=False):
    rng = Random(seed)
    foliage = material("Sage", (.004, .029, .012), (.16, .35, .044), transmission=.24)
    blue = material("Cornflower", (.009, .009, .092), (.17, .42, .98), transmission=.36)
    periwinkle = material("Periwinkle", (.027, .021, .14), (.44, .48, 1), transmission=.32)
    ivory = material("Ivory", (.36, .16, .025), (.98, .96, .82), transmission=.32)
    # Buds use a different topology without the blade coordinate attribute.
    bud = blue.copy() if botanical_detail else blue
    if botanical_detail:
        for mat in (foliage, blue, ivory):
            thin_sheet(mat, mat != foliage)
    pollen = material("Amber", (.081, .018, .003), (1, .56, .025))
    stalk = material("Stem", (.02, .055, .008), (.17, .28, .04), grain=15)
    ring = [(cos(k*tau/8), sin(k*tau/8)) for k in range(8)]
    stem = mesh("Stalk", [(x, y, z) for z in (-.01, 1.01) for x, y in ring],
                [(k, (k+1)%8, (k+1)%8+8, k+8) for k in range(8)], stalk)
    return {
        "stem": stem, "centre": centre(pollen), "detail_seed": seed if botanical_detail else None,
        "bell": bell(periwinkle, 1), "bud": bell(bud, .04),
        "spray": blades("Star", ivory, Random(seed), 5, petals=True, opening=.36),
        "calyx": mesh("Calyx", [(0, 0, -.09)] + [(.22*x, .22*y, .106) for x, y in ring],
                      [(0, (k+1)%8+1, k+1) for k in range(8)], stalk),
        "leaf": [blades("Leaf", foliage, rng, 1, opening=b) for b in (.85, 1.3, 1.9)],
        "tuft": [blades("Tuft", foliage, rng, 13, opening=b) for b in (.9, 1.25, 1.75)],
        "clover": blades("Clover", foliage, Random(seed), 3, clover=True),
        "blue": [blades("Corolla", blue, rng, n, petals=True, opening=b)
                 for n, b in ((18, -.12), (16, .16), (13, .52), (19, .03))],
        "white": [blades("Daisy", ivory, rng, n, petals=True) for n in (9, 13)]
    }


def spray(parts, head, rng):
    """Keep a branched spray together under the movable flower head."""
    for n in range(11):
        a = 2.4*n
        r = .37*sqrt(n)
        tip = Vector((r*cos(a), r*sin(a), 1.18-.52*r*r+rng.uniform(-.12, .12)))
        twig = place("Pedicel", parts["stem"], (0, 0, 0), head)
        twig.rotation_euler = tip.to_track_quat("Z", "Y").to_euler()
        twig.scale = .015, .015, tip.length
        star = place("Star", parts["spray"], tip, head)
        star.rotation_euler = (-.36*tip.y, .36*tip.x, a)
        star.scale *= rng.uniform(.29, .53)


def plant(parts, index, origin, height, white=False, *, form=None):
    if form is None:
        form = "daisy" if white else "cornflower"
    if form not in {"daisy", "cornflower", "bell", "bud", "spray"}:
        raise ValueError(f"Unknown flower form: {form}")
    white = form in {"daisy", "spray"}
    rng = Random(index)
    # A separate stream preserves placement, stems and the primary motion.
    variation = Random(f"{parts['detail_seed']}/{index}") if parts.get("detail_seed") is not None else None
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
            if variation:
                leaf.scale.y *= variation.uniform(.73, 1.41)
                leaf.rotation_euler.x = variation.uniform(-.34, .34)
                leaf.rotation_euler.y = variation.uniform(-.17, .17)
    head = place(f"Flower.{index}", None, (0, 0, unit), controls[-1])
    head["form"] = form
    head.rotation_euler = (rng.uniform(.15, 1.04), rng.uniform(-.57, .57), 0)
    if index == 0:
        head.rotation_euler = (.83, .15, 0)
    head.scale *= height * (rng.uniform(.053, .087) if white else rng.uniform(.094, .139))
    place("Calyx", parts["calyx"], (0, 0, -.055), head)
    if form in {"bell", "bud"}:
        head.rotation_euler.x = rng.uniform(.95, 2.1) if form == "bell" else .24
        head.scale *= .86 if form == "bell" else .64
        place("Bell" if form == "bell" else "Bud", parts[form], (0, 0, 0), head)
        return controls
    if form == "spray":
        head.scale *= 1.4
        spray(parts, head, rng)
        return controls
    rays = parts["white" if white else "blue"]
    outer = rng.choice(rays)
    if variation:
        outer = blades("Daisy" if white else "Corolla", outer.materials[0], variation,
                       variation.randint(9, 14) if white else variation.randint(14, 21),
                       petals=True, opening=variation.uniform(-.09, .37))
    place("Outer", outer, (0, 0, 0), head)
    if not white:
        core = (blades("Corolla", rays[1].materials[0], variation, variation.randint(10, 15),
                       petals=True, opening=variation.uniform(.23, .55)) if variation else rays[1])
        inner = place("Inner", core, (0, 0, .068 if variation else .016), head)
        inner.rotation_euler.z = .17
        inner.scale *= .73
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


def weather_kerbs(blocks):
    """Add editable relief to fresh bevelled kerbs in the metre-scale study."""
    wear = bpy.data.textures.new("Weathered aggregate", "CLOUDS")
    wear.noise_scale = .06
    for obj in blocks:
        sub = obj.modifiers.new("Edge subdivisions", "SUBSURF")
        sub.subdivision_type = "SIMPLE"
        sub.levels, sub.render_levels = 2, 4
        pits = obj.modifiers.new("Pitted surface", "DISPLACE")
        pits.texture = wear
        pits.texture_coords = "GLOBAL"
        pits.strength = .021


def streetscape(rng, surfaces=None):
    surfaces = surfaces or {}
    stone = material("Concrete", (.05, .049, .04), (.45, .395, .31), grain=6,
                     maps=surfaces.get("Concrete"))
    soil = material("Earth", (.009, .003, .001), (.18, .081, .029), grain=18,
                    maps=surfaces.get("Earth"))
    road = material("Asphalt", (.009, .012, .015), (.11, .12, .127), grain=30,
                    maps=surfaces.get("Asphalt"))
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


def pail(parts, seed):
    """Lathed wall with a rolled rim and a separate hanging wire handle."""
    zinc = material("Oxidized zinc", (.008, .023, .027), (.17, .26, .23), grain=13, metal=True)
    trim = material("Bare rim", (.045, .031, .02), (.48, .38, .23), grain=24, metal=True)
    origin = (.89, -1.623, -.215)
    bucket = place("Flower pail", None, origin)
    profile = [(.132, 0), (.14, .003), (.14, .015), (.137, .018), (.154, .16),
               (.158, .164), (.155, .169), (.171, .30), (.178, .304), (.178, .312),
               (.17, .316), (.165, .31), (.131, .009)]
    sides = 64
    vertices = [(r*cos(tau*i/sides), r*sin(tau*i/sides), z)
                for r, z in profile for i in range(sides)]
    faces = []
    for j in range(len(profile)-1):
        for i in range(sides):
            p, q = sides*j+i, sides*j+(i+1)%sides
            faces.append((p, q, q+sides, p+sides))
    faces += [tuple(reversed(range(sides))), tuple(range(len(vertices)-sides, len(vertices)))]
    wall = mesh("Zinc", vertices, faces, zinc)
    wall.materials.append(trim)
    for face in wall.polygons[:-2]:
        face.use_smooth = True
        face.material_index = int(face.index//sides in (1, 8, 9))
    place("Wall", wall, (0, 0, 0), bucket)
    wire = bpy.data.curves.new("Wire", "CURVE")
    wire.dimensions, wire.bevel_depth, wire.bevel_resolution = "3D", .004, 3
    wire.materials.append(trim)
    arc = wire.splines.new("POLY")
    arc.points.add(32)
    for i, point in enumerate(arc.points):
        a = pi*i/32
        point.co = (.165*cos(a), -.186*sin(a), .264-.178*sin(a), 1)
    place("Handle", wire, (0, 0, 0), bucket)
    rng = Random(seed)
    for i in range(12):
        a = 2.4*i
        # Clip stems start inside the pail. Keep their control space aligned with the wind.
        base = (.041*cos(a), .041*sin(a), .009)
        controls = plant(parts, 88+i, base, rng.uniform(.405, .68),
                         form=("cornflower", "spray", "daisy", "bell")[i % 4])
        controls[0].parent = bucket
        spread = rng.uniform(.11, .23)
        for j, control in enumerate(controls):
            slope = (spread, 0, .09, .12)[j]
            control.rotation_euler = (-sin(a)*slope, cos(a)*slope, 0)
            for leaf in control.children:
                if leaf.name.startswith("Leaf") and j < 2:
                    leaf.scale *= .24


def litter(parts, seed):
    rng = Random(seed)
    dry = material("Ochre", (.09, .032, .008), (.84, .37, .062), transmission=.12)
    leaves = [blades("Fallen", dry, rng, 1, opening=.8) for _ in range(3)]
    petal = blades("Fallen blue", parts["blue"][0].materials[0], rng, 1, petals=True)
    for i in range(39):
        x, y = rng.uniform(-1.65, 1.8), rng.uniform(-1.96, -.92)
        if (x > -.2 and y > -1.49) or (x-.89)**2 + (y+1.623)**2 < .09:
            continue
        data = rng.choice(leaves) if i % 3 else petal
        item = place("Litter", data, (x, y, -.215))
        item.rotation_euler.z = rng.uniform(0, tau)
        size = rng.uniform(.082, .163) if data != petal else rng.uniform(.04, .08)
        item.scale = (size, 1.7*size, .41*size)
        item.location.z -= item.scale.z*min(v.co.z for v in data.vertices)


def garden(seed, surfaces=None, botanical_detail=False):
    parts = kit(seed, botanical_detail)
    rng = Random(seed)
    streetscape(rng, surfaces)
    scatter = Random(seed+107)
    patches = [(x, scatter.uniform(-.49, -.18), scatter.uniform(.31, .55))
               for x in (-1.72, -1.35, -.78, -.22, .27, .9, 1.15, 1.76)]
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
            px, py, ph = scatter.choice(patches)
            x, y = scatter.gauss(px, .135), max(-.57, scatter.gauss(py, .10))
            h = max(.2, scatter.gauss(ph, .077))
        if i <= 24:
            occupied.append((.874*x-.486*y, .27*x+.48*y+.83*h))
        if i <= 24:
            form = ("cornflower", "bell", "cornflower", "bud", "cornflower")[i % 5]
        else:
            form = "spray" if i % 3 else "daisy"
        plant(parts, i, (x, y, 0), h, form=form)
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
    for x in (-1.65, -.95, -.74, .38, 1.51, 1.7):
        for _ in range(rng.randint(6, 23)):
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
    pail(parts, seed)
    litter(parts, seed)
    return parts


def underplant(parts, seed, patches):
    """Add clustered stems to a fresh garden. Patches are (x, y, height, radius, count)."""
    scene = bpy.context.scene
    if "cluster_stems" in scene:
        raise ValueError("Add all patches in one pass on the static garden")
    rng = Random(f"patches/{seed}")
    index = 100  # 88 existing roots and 12 stems in the pail
    for x, y, height, radius, count in patches:
        offset = rng.uniform(0, tau)
        for j in range(count):
            # A jittered spiral keeps the core tall and the perimeter irregular.
            angle = offset + j*2.39996 + rng.uniform(-.24, .24)
            r = sqrt((j+rng.random())/count)
            origin = (x+radius*r*cos(angle), y+radius*r*sin(angle), 0)
            form = "spray" if j % 5 == 4 else "cornflower"
            h = height*(1-.29*r*r)*rng.uniform(.87, 1.1)
            if form == "spray":
                h *= .63
            plant(parts, index, origin, h, form=form)
            index += 1
    scene["cluster_stems"] = index-100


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


def build(out, seed, maps=None, look="neutral", botanical_detail=False, clusters=False,
          weathered_kerbs=False):
    if not bpy.app.background or bpy.data.filepath:
        raise RuntimeError("Use a new background process with --factory-startup and no input")
    if out.exists():
        raise FileExistsError(out)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    surfaces = load_surfaces(maps) if maps is not None else None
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
    scene["botanical_detail"] = botanical_detail
    parts = garden(seed, surfaces, botanical_detail)
    if weathered_kerbs:
        weather_kerbs(obj for obj in scene.objects if obj.name.partition(".")[0] == "Kerb")
    if clusters:
        underplant(parts, seed, [(-1.1, .18, .78, .42, 12), (-.33, .46, .83, .34, 9),
                                 (.35, -.06, .7, .31, 11), (1.14, .22, .91, .43, 14)])
    lighting(parts, seed)
    scene["garden_look"] = look
    if look == "sunbreak":
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
        scene.view_settings.exposure = .48
        sky.inputs[0].default_value = (.32, .43, .71, 1)
        sun = bpy.data.lights["Sun"]
        sun.energy, sun.color = 10, (1, .81, .6)
    aim("Portrait", (0, -3.55, 1.38), (0, 0, .81), 62, 1.5)
    scene.camera = aim("Street", (-2.36, -4.24, 3.63), (0, -.24, .43), 48, 5)
    bpy.context.view_layer.update()
    out.mkdir(parents=True, exist_ok=False)
    if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=str(out/"garden.blend")):
        raise RuntimeError("Could not save the scene")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=27)
    parser.add_argument("--maps", type=Path, help="Local directory of the nine Poly Haven maps")
    parser.add_argument("--look", choices=("neutral", "sunbreak"), default="neutral")
    parser.add_argument("--botanical-detail", action="store_true",
                        help="Vary each flower and shade the veins of thin plant surfaces")
    parser.add_argument("--clusters", action="store_true", help="Add four drifts of shorter flowers")
    parser.add_argument("--weathered-kerbs", action="store_true", help="Add relief to the bevelled kerbs")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    build(args.out.resolve(), args.seed, args.maps.resolve() if args.maps else None, args.look,
          args.botanical_detail, args.clusters, args.weathered_kerbs)
