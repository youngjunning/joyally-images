"""Inspect evaluated cornflower layers at every integer frame in a Blender study."""
import json


def inspect(scene):
    import bpy
    import numpy as np
    from mathutils.bvhtree import BVHTree

    def bvh(obj, graph):
        evaluated = obj.evaluated_get(graph)
        data = evaluated.data
        coordinates = np.empty(3*len(data.vertices), dtype=np.float32)
        data.vertices.foreach_get("co", coordinates)
        # A common local frame avoids precision loss on small, distant flowers.
        matrix = np.array(evaluated.matrix_local)
        points = coordinates.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]
        if obj not in topology:
            topology[obj] = [tuple(p.vertices) for p in data.polygons]
        return BVHTree.FromPolygons(points.tolist(), topology[obj])

    topology = {}
    pairs = []
    for flower in scene.objects:
        if flower.get("form") != "cornflower":
            continue
        outer, inner = ([c for c in flower.children if c.name.partition(".")[0] == name]
                        for name in ("Outer", "Inner"))
        if len(outer) != 1 or len(inner) != 1:
            raise ValueError(f"Expected one pair of layers on {flower.name}")
        for obj in outer + inner:
            if (obj.type != "MESH" or not obj.data.polygons or obj.modifiers
                    or not obj.data.shape_keys):
                raise ValueError(f"Expected an unmodified animated mesh on {obj.name}")
        pairs.append((outer[0], inner[0]))
    if not pairs:
        raise ValueError("No generated double-layer flowers to inspect")
    start = scene.frame_current
    controls = [(k, k.mute) for _, inner in pairs for k in inner.data.shape_keys.key_blocks
                if k.name.startswith("Contact ")]
    result = {"heads": len(pairs), "checks_per_pass": len(pairs)*(scene.frame_end-scene.frame_start+1)}
    try:
        for mode in ("without_contact", "as_saved"):
            for key, muted in controls:
                key.mute = mode == "without_contact" or muted
            count = 0
            first = None
            for frame in range(scene.frame_start, scene.frame_end+1):
                scene.frame_set(frame)
                graph = bpy.context.evaluated_depsgraph_get()
                for outer, inner in pairs:
                    if bvh(outer, graph).overlap(bvh(inner, graph)):
                        count += 1
                        if first is None:
                            first = [frame, inner.parent.name]
            result[mode] = {"intersecting_checks": count, "first": first}
    finally:
        for key, muted in controls:
            key.mute = muted
        scene.frame_set(start)
    return result


if __name__ == "__main__":
    import bpy
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError("Open the animated garden in a new background process")
    report = inspect(bpy.context.scene)
    print(json.dumps(report))
    if report["as_saved"]["intersecting_checks"]:
        raise RuntimeError("Petal intersections in the saved study")
