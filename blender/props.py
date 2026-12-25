"""Props in Cycles (loop 20, functions only): the instances of the .props files near the camera, baked into one mesh per prop type from the
same prototypes the viewer uses (manifest.props)."""
import math
import os

import bpy
import numpy as np

from common import ROOT, load_json

REC = np.dtype([("x", "<u2"), ("z", "<u2"), ("y", "<i2"), ("t", "u1"), ("yaw", "u1"), ("h", "u1"), ("r", "u1"), ("s", "u1"), ("pad", "u1")])


def tile_instances(tile):
    """(x, y, z, type, yaw, height, radius, shade) in scene axes; the mirror of web/props.js parseProps."""
    p = os.path.join(ROOT, "web", tile["url"][:-4] + ".props")
    if not os.path.exists(p):
        return np.zeros((0, 8))
    a, s = np.fromfile(p, REC), tile["size_m"] / 2
    return np.stack([tile["center"][0] - s + a["x"] / 50, a["y"] / 10, tile["center"][2] - s + a["z"] / 50, a["t"], a["yaw"] / 256 * 2 * math.pi,
                     a["h"] / 5, a["r"] / 10, a["s"] / 255], 1)


def bake(name, shape, inst, mat, max_m, dist, tints=None):
    """One mesh holding every instance: positions, flat colours (r, g, b, glow)."""
    p, c = np.array(shape["p"]).reshape(-1, 3), np.array(shape["c"]).reshape(-1, 4)
    i, nv, k = np.array(shape["i"]).reshape(-1, 3), len(shape["p"]) // 3, len(inst)
    t = np.clip((dist / max_m - 0.8) / 0.2, 0, 1)
    fade = (1 - t * t * (3 - 2 * t))[:, None]
    co, si = np.cos(inst[:, 4:5]), np.sin(inst[:, 4:5])
    r, h = inst[:, 6:7] * fade, inst[:, 5:6] * fade
    x = inst[:, 0:1] + (p[:, 0] * co + p[:, 2] * si) * r
    z = inst[:, 2:3] + (-p[:, 0] * si + p[:, 2] * co) * r
    y = inst[:, 1:2] + p[:, 1] * h
    pos = np.stack([x, -z, y], -1).reshape(-1, 3).astype(np.float32)
    tri = (i[None] + (np.arange(k) * nv)[:, None, None]).reshape(-1)
    f = (0.72 + 0.56 * inst[:, 7:8])
    tint = np.asarray(tints)[np.minimum((inst[:, 7] * len(tints)).astype(int), len(tints) - 1)] if tints else f * [1, 1, 0.96]
    col = np.empty((k, nv, 4), np.float32)
    col[..., :3], col[..., 3] = np.where(c[None, :, 3:] > 0, c[None, :, :3], c[None, :, :3] * tint[:, None]), c[:, 3]
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(pos))
    me.vertices.foreach_set("co", pos.ravel())
    me.loops.add(len(tri))
    me.loops.foreach_set("vertex_index", tri.astype(np.int32))
    me.polygons.add(len(tri) // 3)
    me.polygons.foreach_set("loop_start", np.arange(0, len(tri), 3, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", np.full(len(tri) // 3, name.startswith(("props_tree", "props_bush")), bool))
    me.update(calc_edges=True)
    me.attributes.new("lv_prop", "FLOAT_COLOR", "POINT").data.foreach_set("color", col.ravel())
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def prop_material():
    m = bpy.data.materials.new("LV_props")
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = 0.85
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "lv_prop"
    nt.links.new(at.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(at.outputs["Color"], b.inputs["Emission Color"])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation, mul.label = "MULTIPLY", "LV_lamp_emission"
    mul.inputs[1].default_value = 0.0
    nt.links.new(at.outputs["Alpha"], mul.inputs[0])
    nt.links.new(mul.outputs[0], b.inputs["Emission Strength"])
    return m


def set_lamp_emission(preset):
    m = bpy.data.materials.get("LV_props")
    if m:
        next(n for n in m.node_tree.nodes if n.label == "LV_lamp_emission").inputs[1].default_value = float(preset.get("lamp_emission", 0.0))


def add_props(tiles, cam_pos):
    types = load_json("web/tiles/manifest.json").get("props", [])
    rows = [tile_instances(t) for t in tiles if t.get("props")]
    if not types or not rows:
        return []
    a, mat, out = np.concatenate(rows), prop_material(), []
    d = np.linalg.norm(a[:, :3] - np.asarray(cam_pos), axis=1)
    for k, t in enumerate(types):
        for key, sel in (("near", d < t["near_m"]), ("simple", (d >= t["near_m"]) & (d < t["max_m"]))):
            q = sel & (a[:, 3] == k)
            if q.any():
                out.append(bake(f"props_{t['name']}_{key}", t[key], a[q], mat, t["max_m"], d[q], t.get("tints")).name)
    return out
