"""Props in Cycles (loop 20, functions only): the instances of the .props files near the camera, baked into one mesh per prop type from the
same prototypes the viewer uses (manifest.props)."""
import math
import os
import sys

import bpy
import numpy as np

from common import ROOT, load_json

sys.path.insert(0, ROOT)
from geo.pack import unpack_props  # noqa: E402


def tile_instances(tile):
    """(x, y, z, type, yaw, height, radius, shade) in scene axes; the mirror of web/props.js parseProps."""
    p = os.path.join(ROOT, "web", tile["url"][:-6] + ".props.z")
    if not os.path.exists(p):
        return np.zeros((0, 8))
    with open(p, "rb") as f:
        a, s = unpack_props(f.read()), tile["size_m"] / 2
    return np.stack([tile["center"][0] - s + a["x"] / 50, a["y"] / 10, tile["center"][2] - s + a["z"] / 50, a["t"], a["yaw"] / 256 * 2 * math.pi,
                     a["h"] / 5, a["r"] / 10, a["s"] / 255], 1)


def bake(name, shape, inst, mat, max_m, dist, tints=None):
    """One mesh holding every instance: positions, flat colours (r, g, b, glow)."""
    p, c = np.array(shape["p"]).reshape(-1, 3), np.array(shape["c"]).reshape(-1, 4)
    i, nv, k = np.array(shape["i"]).reshape(-1, 3), len(shape["p"]) // 3, len(inst)
    i = i[np.abs(c[i[:, 0], 3] + 0.365) > 0.03]  # the painted shade under cars is for the viewer only (geo/prop_shapes.py)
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


def leaves(nt, at, b):
    """Alpha -1 marks leaves: clumps and gaps from the same two noise scales as web/props.js."""
    def node(kind, **kw):
        n = nt.nodes.new("ShaderNode" + kind)
        for k, v in kw.items():
            setattr(n, k, v)
        return n
    geo = node("NewGeometry")
    noise = []
    for s in (2.6, 8.0):
        t = node("TexNoise")
        t.inputs["Scale"].default_value, t.inputs["Detail"].default_value = s, 0.0
        nt.links.new(geo.outputs["Position"], t.inputs["Vector"])
        noise.append(t.outputs[0])
    is_leaf = node("Math", operation="LESS_THAN")
    is_leaf.inputs[1].default_value = -0.5
    nt.links.new(at.outputs["Alpha"], is_leaf.inputs[0])
    mean = node("Math", operation="ADD")
    nt.links.new(noise[0], mean.inputs[0]), nt.links.new(noise[1], mean.inputs[1])
    gap = node("Math", operation="LESS_THAN")
    gap.inputs[1].default_value = 0.86  # Cycles' noise is narrower around 0.5 than the viewer's: same share of gaps
    nt.links.new(mean.outputs[0], gap.inputs[0])
    hole = node("Math", operation="MULTIPLY")
    nt.links.new(gap.outputs[0], hole.inputs[0]), nt.links.new(is_leaf.outputs[0], hole.inputs[1])
    shade = node("Math", operation="MULTIPLY_ADD")  # 0.45 + 1.1 b on leaves, 1 elsewhere
    nt.links.new(noise[1], shade.inputs[0])
    shade.inputs[1].default_value, shade.inputs[2].default_value = 1.1, 0.45
    mix = node("Mix", data_type="FLOAT")
    nt.links.new(is_leaf.outputs[0], mix.inputs["Factor"])
    fl = [i for i in mix.inputs if i.type == "VALUE" and i.name in ("A", "B")]
    fl[0].default_value = 1.0
    nt.links.new(shade.outputs[0], fl[1])
    mul = node("VectorMath", operation="SCALE")
    nt.links.new(at.outputs["Color"], mul.inputs[0])
    nt.links.new(next(o for o in mix.outputs if o.type == "VALUE"), mul.inputs["Scale"])
    nt.links.new(mul.outputs[0], b.inputs["Base Color"])
    alpha = node("Math", operation="SUBTRACT")
    alpha.inputs[0].default_value = 1.0
    nt.links.new(hole.outputs[0], alpha.inputs[1])
    nt.links.new(alpha.outputs[0], b.inputs["Alpha"])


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
    pos = nt.nodes.new("ShaderNodeMath")
    pos.operation = "MAXIMUM"
    pos.inputs[1].default_value = 0.0
    nt.links.new(mul.outputs[0], pos.inputs[0])
    nt.links.new(pos.outputs[0], b.inputs["Emission Strength"])
    leaves(nt, at, b)
    return m


def paint_material(m):
    """Lane paint (loop 49). At night the light on the road is baked into the ground as emission, which a thin sheet of paint would cover up: then
    the sheet lets that light through and brightens it, as white paint reflects more of a lamp than asphalt does."""
    p = m.copy()
    p.name = "LV_paint"
    nt = p.node_tree
    at, b = (next(n for n in nt.nodes if n.type == t) for t in ("ATTRIBUTE", "BSDF_PRINCIPLED"))
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    scale, clear, add = nt.nodes.new("ShaderNodeVectorMath"), nt.nodes.new("ShaderNodeBsdfTransparent"), nt.nodes.new("ShaderNodeAddShader")
    scale.operation, scale.label = "SCALE", "LV_paint_night"
    scale.inputs["Scale"].default_value = 0.0
    nt.links.new(at.outputs["Color"], scale.inputs[0])
    nt.links.new(scale.outputs[0], clear.inputs["Color"])
    nt.links.new(b.outputs[0], add.inputs[0])
    nt.links.new(clear.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs["Surface"])
    return p


def set_lamp_emission(preset):
    m, p = bpy.data.materials.get("LV_props"), bpy.data.materials.get("LV_paint")
    if p:
        next(n for n in p.node_tree.nodes if n.label == "LV_paint_night").inputs["Scale"].default_value = 0.0 if preset.get("sun_strength", 0.0) > 0 else 2.4
    if m:
        next(n for n in m.node_tree.nodes if n.label == "LV_lamp_emission").inputs[1].default_value = float(preset.get("lamp_emission", 0.0))


FLAT = ("lane_dash", "lane_line", "lane_yellow", "zebra")


def add_props(tiles, cam_pos):
    """cam_pos: one camera position or a path of them (the nearest counts)."""
    types = load_json("web/tiles/manifest.json").get("props", [])
    rows = [tile_instances(t) for t in tiles if t.get("props")]
    if not types or not rows:
        return []
    a, mat, out = np.concatenate(rows), prop_material(), []
    paint = paint_material(mat)
    d = np.min([np.linalg.norm(a[:, :3] - p, axis=1) for p in np.atleast_2d(cam_pos)], axis=0)
    for k, t in enumerate(types):
        for key, sel in (("near", d < t["near_m"]), ("simple", (d >= t["near_m"]) & (d < t["max_m"]))):
            q = sel & (a[:, 3] == k)
            if q.any():
                ob = bake(f"props_{t['name']}_{key}", t[key], a[q], paint if t["name"] in FLAT else mat, t["max_m"], d[q], t.get("tints"))
                if t["name"] in FLAT:  # paint lies a few centimetres above the road mesh: it must not shade it
                    ob.visible_shadow = ob.visible_diffuse = ob.visible_glossy = False
                out.append(ob.name)
    return out
