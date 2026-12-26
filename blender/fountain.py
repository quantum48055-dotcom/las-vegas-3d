"""The water show at one moment in Cycles (loop 30, functions only): the jets of the manifest as camera-facing ribbons with the
viewer's shape (web/fountain.js); light and see-through share sit in vertex colours."""
import math
import os
import sys

import bpy
import numpy as np

from common import ROOT, load_json

NX, NY = 9, 40


def jet_noise(x, seed):
    fr = lambda v: v - np.floor(v)  # noqa: E731
    i, f = np.floor(x), x - np.floor(x)
    s = f * f * (3 - 2 * f)
    return fr(np.sin(i * 91.7 + seed) * 4375.5) * (1 - s) + fr(np.sin((i + 1) * 91.7 + seed) * 4375.5) * s


def add_lake(man):
    """The lake as rippled glossy water (viewer: web/lake.js)."""
    me = bpy.data.meshes.new("lake")
    me.from_pydata([(e, n, man["lake_y"]) for e, n in man["lake"]], [], [tuple(range(len(man["lake"])))])
    me.update()
    m = bpy.data.materials.new("LV_lake")
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*man["water"], 1)
    b.inputs["Roughness"].default_value = 0.05
    b.inputs["IOR"].default_value = 1.33
    geo, tex, bump = (nt.nodes.new("ShaderNode" + n) for n in ("NewGeometry", "TexNoise", "Bump"))
    tex.inputs["Scale"].default_value, tex.inputs["Detail"].default_value = 0.8, 3.0
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.5, 0.12
    nt.links.new(geo.outputs["Position"], tex.inputs["Vector"])
    nt.links.new(tex.outputs[0], bump.inputs["Height"])
    nt.links.new(bump.outputs[0], b.inputs["Normal"])
    me.materials.append(m)
    ob = bpy.data.objects.new("lake", me)
    if me.polygons[0].normal.z < 0:
        me.flip_normals()
    bpy.context.scene.collection.objects.link(ob)
    return ob.name


def add_fountain(cam_pos, preset, t=16.0):
    man = load_json("web/tiles/manifest.json").get("fountain")
    cam = np.asarray(cam_pos, float)
    if not man or np.linalg.norm(np.array(man["jets"][0][:3]) - cam) > man["far_m"]:
        return []
    sys.path.insert(0, ROOT)
    from geo.fountain import height, lean
    j = np.array(man["jets"], float)
    h = j[:, 6] * height(j, t, man)
    to = cam - j[:, :3]
    d = np.hypot(to[:, 0], to[:, 2])
    side = np.stack([to[:, 2], np.zeros(len(j)), -to[:, 0]], 1) / d[:, None]
    X, Y = np.meshgrid(np.linspace(-1, 1, NX), np.linspace(0, 1, NY))
    x, y = X.ravel(), Y.ravel()
    wide = np.maximum(j[:, 7:8] * (0.3 + 0.5 * y + 1.3 * y * y), d[:, None] * 0.0006)
    p = j[:, None, :3] + side[:, None] * (x * wide)[..., None]
    out = j[:, [0, 2]] - j[j[:, 3] == 0][:, [0, 2]].mean(0)
    out = out / np.hypot(*out.T).clip(1e-6)[:, None] * (lean(j, t, man) * h)[:, None]
    p[..., 0] += out[:, :1] * y * y
    p[..., 1] += y * (1 - 0.12 * y) * h[:, None]
    p[..., 2] += out[:, 1:] * y * y
    seed = (j[:, 0] * 0.37 + j[:, 2] * 0.11)[:, None]
    top = np.clip((y - 0.55) / 0.45, 0, 1)
    body = (1 - x * x) ** 2 * (1 - top * top * (3 - 2 * top)) * (0.35 + 0.65 * (1 - y))
    drops = 0.35 + 0.65 * jet_noise(y * h[:, None] * 0.7 - t * 9.0 + x * 2.5, seed) * (0.7 + 0.6 * jet_noise(x * 4.0 + y * h[:, None] * 0.25 - t * 3.0, seed))
    a = np.clip(body * drops, 0, 0.85)
    sun = max(0.0, math.sin(math.radians(preset["sun_elevation"]))) * min(1.0, preset["sun_strength"] / 3.0)
    col = man["day"] * sun + np.array(man["color"]) * man["glow"] * preset.get("landmark_glow", 0) * (0.25 + 0.75 * np.exp(-2.2 * y))[:, None]
    f = np.array([(r * NX + c, r * NX + c + 1, (r + 1) * NX + c + 1, (r + 1) * NX + c) for r in range(NY - 1) for c in range(NX - 1)])
    faces = (f[None] + (np.arange(len(j)) * NX * NY)[:, None, None]).reshape(-1)
    pos = p.reshape(-1, 3)
    me = bpy.data.meshes.new("fountain")
    me.vertices.add(len(pos))
    me.vertices.foreach_set("co", np.stack([pos[:, 0], -pos[:, 2], pos[:, 1]], 1).astype(np.float32).ravel())
    me.loops.add(len(faces))
    me.loops.foreach_set("vertex_index", faces.astype(np.int32))
    me.polygons.add(len(faces) // 4)
    me.polygons.foreach_set("loop_start", np.arange(0, len(faces), 4, dtype=np.int32))
    me.update(calc_edges=True)
    rgba = np.concatenate([np.broadcast_to(col, (len(j), len(y), 3)), a[..., None]], -1).astype(np.float32)
    me.attributes.new("lv_jet", "FLOAT_COLOR", "POINT").data.foreach_set("color", rgba.ravel())
    m = bpy.data.materials.new("LV_fountain")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    at, em, tr, mix, out = (nt.nodes.new("ShaderNode" + n) for n in ("Attribute", "Emission", "BsdfTransparent", "MixShader", "OutputMaterial"))
    at.attribute_name = "lv_jet"
    nt.links.new(at.outputs["Color"], em.inputs["Color"])
    nt.links.new(at.outputs["Alpha"], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    m["LV_haze"] = True
    me.materials.append(m)
    ob = bpy.data.objects.new("fountain", me)
    bpy.context.scene.collection.objects.link(ob)
    return [ob.name, add_lake(man)]
