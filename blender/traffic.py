"""Traffic in Cycles (loop 24, functions only): web/traffic.js at one moment. The same lanes, the same car positions, the same streaks,
as one mesh of light on the road (transparent + emission) and one of car bodies."""
import math
import os

import bpy
import numpy as np

from common import ROOT, load_json
from props import bake, prop_material


def js_hash(x):
    v = np.sin(np.asarray(x, float) * 127.1 + 311.7) * 43758.5453
    return v - np.floor(v)


def cars_at(data, t, cam, far):
    """(x, y, z, yaw, size, id) of every car within `far` of the camera."""
    out = []
    for k, l in enumerate(data["lanes"]):
        p = np.cumsum(np.array(l[1:], float).reshape(-1, 3), 0) / 10.0
        lo, hi = p.min(0), p.max(0)
        if np.hypot(*(np.maximum(np.maximum(lo - cam, cam - hi), 0)[[0, 2]])) > far:
            continue
        c, length = data["classes"][str(l[0])], (len(p) - 1) * data["step_m"]
        n = max(1, int(length // c["gap_m"]))
        q = np.arange(n)
        s = ((q + 0.85 * js_hash(k * 31.7 + q)) * length / n + c["speed"] * (0.9 + 0.2 * float(js_hash(k + 0.5))) * t) % length
        i = np.minimum(len(p) - 2, np.floor(s / data["step_m"])).astype(int)
        w, d = (s / data["step_m"] - i)[:, None], p[i + 1] - p[i]
        out.append(np.column_stack([p[i] + d * w, np.arctan2(-d[:, 2], d[:, 0]), np.minimum(1, np.minimum(s, length - s) / data["ends_m"]), k * 1000 + q]))
    a = np.concatenate(out) if out else np.zeros((0, 6))
    return a[np.linalg.norm(a[:, :3] - cam, axis=1) < far]


def streak_mesh(a, data, cam, glow, haze):
    k = data["streak"]
    d = np.linalg.norm(a[:, :3] - cam, axis=1)
    wide = np.maximum(k["half_wid"], d * k["widen"])
    far = np.clip((d / data["far_m"] - 0.85) / 0.15, 0, 1)
    reach = np.clip(d * k["stretch"], k["half_len"], k["max_len"])
    gain = k["half_wid"] / wide * np.sqrt(k["half_len"] / reach) * np.exp(-(haze * d) ** 2) * (1 - far * far * (3 - 2 * far)) * glow
    u, v = np.meshgrid(np.array([-1, -0.8, -0.6, -0.4, -0.2, -0.199, 0.199, 0.2, 0.4, 0.6, 0.8, 1]), np.array([-1, -0.5, 0, 0.5, 1]))
    u, v = u.ravel(), v.ravel()
    b, r = np.clip((u - 0.2) / 0.8, 0, 1), np.clip((-u - 0.2) / 0.8, 0, 1)
    col = ((u >= 0.2) * (1 - b) ** 2)[:, None] * np.array(k["beam"]) * k["beam_l"] + ((u <= -0.2) * (1 - r) ** 1.5)[:, None] * np.array(k["tail"]) * k["tail_l"]
    col = col * (1 - v * v)[:, None]
    lx, lz = u[None] * reach[:, None] * a[:, 4:5], v[None] * wide[:, None] * a[:, 4:5]
    c, s = np.cos(a[:, 3:4]), np.sin(a[:, 3:4])
    x, z = a[:, 0:1] + c * lx + s * lz, a[:, 2:3] - s * lx + c * lz
    pos = np.stack([x, -z, np.repeat(a[:, 1:2] + 0.22, len(u), 1)], -1).reshape(-1, 3)
    nu, nv = 12, 5
    f = np.array([(j * nu + i, j * nu + i + 1, (j + 1) * nu + i + 1, (j + 1) * nu + i) for j in range(nv - 1) for i in range(nu - 1)])
    faces = (f[None] + (np.arange(len(a)) * len(u))[:, None, None]).reshape(-1)
    me = bpy.data.meshes.new("traffic_streaks")
    me.vertices.add(len(pos))
    me.vertices.foreach_set("co", pos.astype(np.float32).ravel())
    me.loops.add(len(faces))
    me.loops.foreach_set("vertex_index", faces.astype(np.int32))
    me.polygons.add(len(faces) // 4)
    me.polygons.foreach_set("loop_start", np.arange(0, len(faces), 4, dtype=np.int32))
    me.update(calc_edges=True)
    rgba = np.ones((len(a), len(u), 4), np.float32)
    rgba[..., :3] = col[None] * gain[:, None, None]
    me.attributes.new("lv_streak", "FLOAT_COLOR", "POINT").data.foreach_set("color", rgba.ravel())
    m = bpy.data.materials.new("LV_streak")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    at, em, tr, add, out = (nt.nodes.new("ShaderNode" + n) for n in ("Attribute", "Emission", "BsdfTransparent", "AddShader", "OutputMaterial"))
    at.attribute_name = "lv_streak"
    nt.links.new(at.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs[0], add.inputs[0])
    nt.links.new(tr.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs["Surface"])
    m["LV_haze"] = True  # haze is already in the colours: blender/haze.py leaves this material alone
    me.materials.append(m)
    ob = bpy.data.objects.new("traffic_streaks", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def add_traffic(cam_pos, preset, t=0.0):
    path = os.path.join(ROOT, "web", "tiles", "traffic.json")
    if not os.path.exists(path):
        return []
    data, cam = load_json("web/tiles/traffic.json"), np.asarray(cam_pos, float)
    a, names = cars_at(data, t, cam, data["far_m"]), []
    if preset.get("traffic_glow", 0) > 0 and len(a):
        names.append(streak_mesh(a, data, cam, preset["traffic_glow"], preset["haze_density"]).name)
    d = np.linalg.norm(a[:, :3] - cam, axis=1)
    near = a[d < data["car_m"]]
    if len(near):
        t6 = next(x for x in load_json("web/tiles/manifest.json")["props"] if x["name"] == "traffic_car")
        inst = np.column_stack([near[:, :3], np.zeros(len(near)), near[:, 3], 1.5 * near[:, 4], 2.3 * near[:, 4], js_hash(near[:, 5])])
        names.append(bake("traffic_cars", t6["near"], inst, bpy.data.materials.get("LV_props") or prop_material(), 1e9, d[d < data["car_m"]], t6["tints"]).name)
    return names
