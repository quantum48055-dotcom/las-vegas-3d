"""Rocks and desert floor around a far overlook (loop 39): the 30 m terrain of the mountain ring, taken finer around one camera with
sandstone beds and boulders from noise. Only for the 360 degree picture there; the viewer keeps the coarse ring."""
import math
import os
import sys

import bpy
import numpy as np

from common import ROOT, load_json
from props import bake, prop_material

sys.path.insert(0, ROOT)
from geo.terrain import ground_y  # noqa: E402


def lattice(ix, iy, seed):
    v = np.sin(ix * 127.1 + iy * 311.7 + seed * 74.7) * 43758.5453
    return v - np.floor(v)


def noise(x, y, seed):
    """Smooth value noise in 0..1."""
    ix, iy = np.floor(x), np.floor(y)
    fx, fy = x - ix, y - iy
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = lattice(ix, iy, seed), lattice(ix + 1, iy, seed)
    c, d = lattice(ix, iy + 1, seed), lattice(ix + 1, iy + 1, seed)
    return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy


def ridges(x, y, size, octaves, seed):
    """Folded noise: sharp crests, 0..1."""
    out, amp, total = np.zeros_like(x), 1.0, 0.0
    for k in range(octaves):
        out += amp * (1 - np.abs(2 * noise(x / size, y / size, seed + k) - 1))
        total, amp, size = total + amp, amp * 0.5, size / 2.1
    return out / total


def steps(y, bed, wobble):
    """Height moved toward the steps of beds `bed` metres thick: flat ledges, steep faces."""
    q = y / bed + wobble
    f = q - np.floor(q)
    return bed * (np.clip((f - 0.62) / 0.38, 0, 1) - f)


def rock_height(e, n, cfg):
    """Terrain with rock: steep places and those standing above their surroundings are rock, the rest is wash and sand."""
    base, d = ground_y(e, n), 40.0
    slope = np.hypot(ground_y(e + d, n) - ground_y(e - d, n), ground_y(e, n + d) - ground_y(e, n - d)) / (2 * d)
    around = sum(ground_y(e + 320 * math.cos(k), n + 320 * math.sin(k)) for k in np.linspace(0, 2 * np.pi, 8, endpoint=False)) / 8
    patchy = 0.35 * (noise(e / 60, n / 60, 31) - 0.5)
    rocky = np.clip(np.maximum((slope - cfg["rock_from"]) / 0.16, (base - around - 14) / 30) + patchy, 0, 1)
    rocky = rocky * rocky * (3 - 2 * rocky)
    fold, crag = ridges(e, n, 170.0, 5, 3), ridges(e, n, 24.0, 5, 17)
    lift = cfg["fold_m"] * (fold - 0.6) + 5.5 * (crag - 0.6)
    y = base + rocky * lift
    y = y + rocky * (0.75 * steps(y, cfg["bed_m"], 0.9 * noise(e / 85, n / 85, 7)) + 0.8 * steps(y, 1.3, 0.6 * noise(e / 11, n / 11, 9)))
    return y + (ridges(e, n, 3.0, 3, 11) - 0.6) * (0.10 + 0.45 * rocky), rocky, crag


def colours(e, n, y, rocky, crag):
    red, cream, rust = np.array([0.50, 0.20, 0.10]), np.array([0.62, 0.45, 0.30]), np.array([0.34, 0.10, 0.05])
    sand = np.array([0.43, 0.28, 0.18])
    band = 0.5 + 0.5 * np.sin(y / 3.1 + 6.0 * noise(e / 130, n / 130, 41))
    pale = np.clip((noise(e / 620, n / 620, 51) - 0.52) * 5, 0, 1)
    rock = red + (cream - red) * (pale * (0.6 + 0.4 * band))[..., None] + (rust - red) * ((1 - pale) * band * 0.8)[..., None]
    rock = rock * (0.6 + 0.65 * crag)[..., None]
    floor = sand * (0.75 + 0.3 * noise(e / 5, n / 5, 71) + 0.2 * noise(e / 0.7, n / 0.7, 73))[..., None]
    return floor + (rock - floor) * np.clip(rocky * 1.8, 0, 1)[..., None]


def scrub(x, n0, cfg, height):
    """Desert shrubs on the sand around the camera: the bush of the city's plants, a few thousand times."""
    rng = np.random.default_rng(1959)
    r, a = 6 + 900 * rng.random(9000) ** 0.75, rng.random(9000) * 2 * np.pi
    e, n = x + r * np.cos(a), n0 + r * np.sin(a)
    y, rocky, _ = height(e, n, cfg)
    keep = (rocky < 0.45) & (noise(e / 25, n / 25, 67) + 0.4 * rng.random(9000) > 0.55)
    size = 0.35 + 0.75 * rng.random(9000)
    return np.column_stack([e, y - 0.05, -n, np.zeros(9000), a, size, size * 0.9, rng.random(9000)])[keep], r[keep]


def cut_ring(x, z, radius):
    """Takes the coarse terrain away where the fine patch lies."""
    import bmesh
    for ob in [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(("ring", "terrain", "far"))]:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        near = [f for f in bm.faces if all(math.hypot((ob.matrix_world @ v.co).x - x, (ob.matrix_world @ v.co).y + z) < radius for v in f.verts)]
        bmesh.ops.delete(bm, geom=near, context="FACES")
        bm.to_mesh(ob.data)
        bm.free()


def add_overlook(pos, cfg):
    """Polar grid around the camera: 0.5 m steps at the feet, wider outwards; returns the ground height under the camera."""
    x, _, z = pos
    r = np.concatenate([[0.0], np.geomspace(0.8, cfg["radius_m"], 620)])
    a = np.linspace(0, 2 * np.pi, 1100, endpoint=False)
    R, A = np.meshgrid(r, a, indexing="ij")
    e, n = x + R * np.cos(A), -z + R * np.sin(A)
    y, rocky, crag = rock_height(e, n, cfg)
    calm = np.clip((R - cfg["calm_m"]) / (3 * cfg["calm_m"]), 0, 1)  # a flat rock to stand on: no ledges at the feet (loop 47)
    y = y[0, 0] + (y - y[0, 0]) * calm * calm * (3 - 2 * calm) + 0.05 * (crag - 0.5)
    y = y - 25.0 * np.clip((R / cfg["radius_m"] - 0.93) / 0.07, 0, 1)  # the rim dives under the coarse ring
    rgb = colours(e, n, y, rocky, crag)
    nr, na = R.shape
    i, j = np.meshgrid(np.arange(nr - 1), np.arange(na), indexing="ij")
    j2 = (j + 1) % na
    faces = np.stack([i * na + j, (i + 1) * na + j, (i + 1) * na + j2, i * na + j2], -1).reshape(-1, 4)
    me = bpy.data.meshes.new("overlook")
    me.vertices.add(nr * na)
    me.vertices.foreach_set("co", np.stack([e, n, y], -1).astype(np.float32).ravel())
    me.loops.add(faces.size)
    me.loops.foreach_set("vertex_index", faces.astype(np.int32).ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set("loop_start", np.arange(0, faces.size, 4, dtype=np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    rgba = np.ones((nr * na, 4), np.float32)
    rgba[:, :3] = rgb.reshape(-1, 3)
    me.attributes.new("lv_rock", "FLOAT_COLOR", "POINT").data.foreach_set("color", rgba.ravel())
    m = bpy.data.materials.new("LV_overlook")
    m.use_nodes = True
    nt = m.node_tree
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "lv_rock"
    bsdf = next(k for k in nt.nodes if k.type == "BSDF_PRINCIPLED")
    nt.links.new(at.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.92
    grain, bump = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeBump")
    grain.inputs["Scale"].default_value, grain.inputs["Detail"].default_value = 1.7, 9.0
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.6, 0.25
    pos = nt.nodes.new("ShaderNodeNewGeometry")
    nt.links.new(pos.outputs["Position"], grain.inputs["Vector"])
    nt.links.new(grain.outputs[0], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    me.materials.append(m)
    ob = bpy.data.objects.new("overlook", me)
    bpy.context.scene.collection.objects.link(ob)
    cut_ring(x, z, cfg["radius_m"] * 0.93)
    inst, r = scrub(x, -z, cfg, rock_height)
    kind = next(t for t in load_json("web/tiles/manifest.json")["props"] if t["name"] == "bush")
    bake("overlook_scrub", kind["near"], inst, bpy.data.materials.get("LV_props") or prop_material(), 1e9, r, kind.get("tints"))
    return float(y[0, 0])
