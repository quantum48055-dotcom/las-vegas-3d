"""Hybrid light (WebGPU version, functions only): Cycles works out what is too heavy to trace live, the browser looks it up.

For each lighting state (day, golden, night) of data/lighting.json and each block of the detailed corridor this bakes, without the direct
sun or moon (the browser draws those live, with their shadows):
  ground   light falling on streets, lots and roofs, one value per 2 m (sky between the buildings, light bounced off walls, neon, LED shells, windows)
  volume   an ambient cube (light arriving from -x +x -y +y -z +z) every 25 m at 12 heights, for walls, trees, cars and people

Run: python3 blender/bake_light.py --state night [--blocks 0,3] [--samples 48] [--device OPTIX]     (pip bpy, or blender -b -P with --)
Output: build/light/<state>_<block>.npz; finished blocks are kept, so a stopped run carries on. Then: python3 -m geo.pack_light
"""
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
import bmesh  # noqa: E402  (after bpy, which brings it)
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

from assemble import import_tiles  # noqa: E402
from common import ROOT, load_json, reset_scene  # noqa: E402
from facade_nodes import apply_facades, build_facade_group  # noqa: E402
from ground import apply_ground_glow  # noqa: E402
from haze import below_horizon_world  # noqa: E402
from led_nodes import apply_led  # noqa: E402
from neon_nodes import apply_neon  # noqa: E402
from panos import option, use_device  # noqa: E402
from preview import cli_args  # noqa: E402
from props import bake as bake_props, prop_material, set_lamp_emission, tile_instances  # noqa: E402
from sky import key_light, sky_socket  # noqa: E402
from sun import sun_lamp_euler  # noqa: E402

sys.path.insert(0, ROOT)
from geo.terrain import mesh_y  # noqa: E402

CELL_M, GROUND_M, NODE_M = 500, 2.0, 25.0
LEVELS_M = (1.2, 4.5, 9, 15, 24, 36, 52, 74, 102, 140, 200, 300)  # above the ground
AXES = np.array([(-1, 0, 0), (1, 0, 0), (0, -1, 0), (0, 1, 0), (0, 0, -1), (0, 0, 1)], float)  # scene axes: x east, y up, z south
BLOCK = 4      # cells per block side
MARGIN_M = 900  # buildings around a block that shade and light it


def hero_cells(man):
    return sorted(tuple(int(v) for v in q.split("_")) for t in man["tiles"] if t["kind"] == "hero" for q in t["cells"])


def blocks(cells):
    """[[cells of one block], ...] in a fixed order."""
    j0 = min(j for _, j in cells)
    i0 = min(i for i, _ in cells)
    out = {}
    for i, j in cells:
        out.setdefault(((j - j0) // BLOCK, (i - i0) // BLOCK), []).append((i, j))
    return [out[k] for k in sorted(out)]


def bounds(cells):
    a = np.array(cells)
    return a[:, 0].min() * CELL_M, a[:, 1].min() * CELL_M, (a[:, 0].max() + 1) * CELL_M, (a[:, 1].max() + 1) * CELL_M  # west, south, east, north


def load_city(man, box):
    w, s, e, n = box

    def away(t, reach):
        h = t["size_m"] / 2
        return max(w - (t["center"][0] + h), t["center"][0] - h - e, s - (-t["center"][2] + h), -t["center"][2] - h - n) > reach
    tiles = [t for t in man["tiles"] if t["kind"] in ("ring", "far") or not away(t, MARGIN_M)]
    build_facade_group()
    names = import_tiles(tiles)
    return tiles, names


def sink_far_ground(tiles):
    """The coarse far terrain lies above the lidar ground in places; the browser leaves it out where a tile is loaded, so the bake does too."""
    here = {tuple(int(v) for v in q.split("_")) for t in tiles if t["kind"] in ("hero", "context") for q in t["cells"]}
    for ob in bpy.data.objects:
        if ob.type != "MESH" or not any(m and m.name.startswith("far_ground") for m in ob.data.materials):
            continue
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        M = ob.matrix_world
        covered = {v: (math.floor((M @ v.co).x / CELL_M), math.floor((M @ v.co).y / CELL_M)) in here for v in bm.verts}
        gone = [f for f in bm.faces if all(covered[v] for v in f.verts)]
        bmesh.ops.delete(bm, geom=gone, context="FACES")
        up = M.inverted().to_3x3() @ Vector((0, 0, 1))
        for v in bm.verts:
            v.co -= up * 4.0
        bm.to_mesh(ob.data)
        bm.free()


def add_trees(man, tiles, box):
    """Trees, palms and roof units near the block, in their simple shapes; cars and people move, so they stay out of baked light."""
    w, s, e, n = box
    rows = [tile_instances(t) for t in tiles if t.get("props")]
    a, mat = np.concatenate(rows), prop_material()
    a = a[(a[:, 0] > w - 150) & (a[:, 0] < e + 150) & (-a[:, 2] > s - 150) & (-a[:, 2] < n + 150)]
    for k, t in enumerate(man["props"]):
        q = a[a[:, 3] == k]
        if t["name"] in ("tree", "palm", "roof_unit") and len(q):
            bake_props(f"props_{t['name']}", t["simple"], q, mat, t["max_m"], np.zeros(len(q)), t.get("tints"))


def light_state(scene, preset):
    p = load_json("data/lighting.json")["presets"][preset]
    world = bpy.data.worlds.new("LV_" + preset)
    world.use_nodes = True
    d, c = key_light(p)
    below_horizon_world(world, sky_socket(world, p, d, c), 1.0, p)
    scene.world = world
    apply_facades(p), apply_led(p), apply_ground_glow(p), apply_neon(p), set_lamp_emission(p)
    up = p.get("sun_strength", 0.0) > 0
    lamp = bpy.data.lights.new("LV_key", "SUN")
    lamp.energy, lamp.color, lamp.angle = p["sun_strength" if up else "moon_strength"], p["sun_color" if up else "moon_color"], 0.0093
    ob = bpy.data.objects.new("LV_key", lamp)
    ob.rotation_euler = sun_lamp_euler(*((p["sun_elevation"], p["sun_azimuth"]) if up else (p["moon_elevation"], p["moon_azimuth"])))
    scene.collection.objects.link(ob)
    return ob


def mesh_object(name, pos, uv):
    """One mesh of loose triangles or quads (k per face from the array shape: faces x k x 3) with a UV per corner and a white bake material."""
    f, k = pos.shape[:2]
    me = bpy.data.meshes.new(name)
    me.vertices.add(f * k)
    me.vertices.foreach_set("co", pos.astype(np.float32).ravel())
    me.loops.add(f * k)
    me.loops.foreach_set("vertex_index", np.arange(f * k, dtype=np.int32))
    me.polygons.add(f)
    me.polygons.foreach_set("loop_start", np.arange(0, f * k, k, dtype=np.int32))
    me.update(calc_edges=True)
    me.uv_layers.new(name="bake").data.foreach_set("uv", uv.astype(np.float32).ravel())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    for ray in ("camera", "diffuse", "glossy", "transmission", "volume_scatter", "shadow"):
        setattr(ob, "visible_" + ray, False)  # measures light, never blocks it
    return ob


def bake_image(ob, w, h):
    img = bpy.data.images.new(ob.name, w, h, float_buffer=True, alpha=True)
    img.colorspace_settings.name = "Non-Color"
    img.generated_color = (0, 0, 0, 0)
    m = bpy.data.materials.new(ob.name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    d, o, t = nt.nodes.new("ShaderNodeBsdfDiffuse"), nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeTexImage")
    d.inputs["Color"].default_value = (1, 1, 1, 1)
    nt.links.new(d.outputs[0], o.inputs[0])
    t.image = img
    nt.nodes.active = t
    ob.data.materials.append(m)
    return img


def ground_target(cells, box):
    """The ground and roof meshes of the block, lifted 3 cm, laid out from above."""
    w, s, e, n = box
    ids = {f"h_{i}_{j}" for i, j in cells}
    tris = []
    for ob in bpy.data.objects:
        if ob.type != "MESH" or not any(m and m.name.startswith("lidar_ground") for m in ob.data.materials):
            continue
        me, M = ob.data, np.array(ob.matrix_world)
        v = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", v)
        v = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        me.calc_loop_triangles()
        i = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get("vertices", i)
        t = v[i].reshape(-1, 3, 3)
        c = t.mean(1)
        t = t[(c[:, 0] > w - 20) & (c[:, 0] < e + 20) & (c[:, 1] > s - 20) & (c[:, 1] < n + 20)]
        nrm = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        flat = nrm[:, 2] > 0.25 * np.linalg.norm(nrm, axis=1)
        tris.append(t[flat])
    pos = np.concatenate(tris)
    pos = pos[np.argsort(pos[..., 2].min(1))]  # a roof is written after the ground under it: the picture keeps what is on top
    uv = np.stack([(pos[..., 0] - w) / (e - w), (pos[..., 1] - s) / (n - s)], -1)
    pos = pos.copy()
    pos[..., 2] += 0.03
    assert ids
    return mesh_object("lv_bake_ground", pos, uv), int((e - w) / GROUND_M), int((n - s) / GROUND_M)


def volume_nodes(box):
    """Node positions (rows from the south, columns from the west, levels): x, y up, z south of every probe."""
    w, s, e, n = box
    x, y = np.arange(w, e + 1, NODE_M), np.arange(s, n + 1, NODE_M)
    E, N = np.meshgrid(x, y)
    g = mesh_y(E.ravel(), N.ravel()).reshape(E.shape)
    P = np.empty((len(y), len(x), len(LEVELS_M), 3))
    P[..., 0], P[..., 2] = E[..., None], -N[..., None]
    P[..., 1] = g[..., None] + np.array(LEVELS_M)
    return P


def inside(scene, P):
    """True where a probe stands inside a building or a landmark: the first thing above it shows its back."""
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    out = np.zeros(P.shape[:3], bool)
    for k in np.ndindex(P.shape[:3]):
        x, y, z = P[k]
        hit, _, nrm, _, _, _ = scene.ray_cast(dg, (x, -z, y), (0, 0, 1), distance=600)
        out[k] = hit and nrm[2] > 0.0
    return out


def volume_target(P):
    q = P.reshape(-1, 3)
    k = len(q) * 6
    side = int(math.ceil(math.sqrt(k)))
    c = np.repeat(np.stack([q[:, 0], -q[:, 2], q[:, 1]], 1), 6, 0)
    nrm = np.tile(np.stack([AXES[:, 0], -AXES[:, 2], AXES[:, 1]], 1), (len(q), 1))
    a = np.where(np.abs(nrm[:, 2:3]) > 0.5, [[1.0, 0, 0]], [[0, 0, 1.0]])
    b = np.cross(nrm, a)
    r = 0.02
    pos = np.stack([c - r * a - r * b, c + r * a - r * b, c + r * a + r * b, c - r * a + r * b], 1)
    got = np.cross(pos[:, 1] - pos[:, 0], pos[:, 2] - pos[:, 1])
    flip = (got * nrm).sum(1) < 0
    pos[flip] = pos[flip][:, ::-1]
    n = np.arange(k)
    u, v = (n % side + 0.5) / side, (n // side + 0.5) / side
    h = 0.6 / side
    uv = np.stack([np.stack([u - h, v - h], 1), np.stack([u + h, v - h], 1), np.stack([u + h, v + h], 1), np.stack([u - h, v + h], 1)], 1)
    return mesh_object("lv_bake_volume", pos, uv), side, k


def unlink_key(key, targets):
    """The live sun or moon must not count twice: its direct light skips the measuring surfaces (Cycles light linking)."""
    col = bpy.data.collections.new("lv_measured")
    for t in targets:
        col.objects.link(t)
    key.light_linking.receiver_collection = col
    for c in col.collection_objects:
        c.light_linking.link_state = "EXCLUDE"


def pixels(img):
    w, h = img.size
    a = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(h, w, 4)


def bake_block(man, cells, state, samples, device, path):
    t0 = time.time()
    scene = reset_scene()
    box = bounds(cells)
    tiles, _ = load_city(man, box)
    sink_far_ground(tiles)
    P = volume_nodes(box)
    hidden = inside(scene, P)
    add_trees(man, tiles, box)
    key = light_state(scene, state)
    ground, gw, gh = ground_target(cells, box)
    volume, side, count = volume_target(P)
    gi, vi = bake_image(ground, gw, gh), bake_image(volume, side, side)
    unlink_key(key, [ground, volume])
    scene.render.engine = "CYCLES"
    c = scene.cycles
    c.device, c.use_adaptive_sampling, c.use_denoising = "CPU", False, False
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 4, 4, 1, 0, 8
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect = 10.0
    use_device(scene, device)
    scene.render.bake.margin = 0
    load_s = time.time() - t0
    for ob, spp in ((ground, samples), (volume, samples * 5 // 2)):
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        c.samples = spp
        bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, margin=0, use_clear=True)
    g, v = pixels(gi), pixels(vi)
    v = v.reshape(-1, 4)[:count, :3].reshape(*P.shape[:3], 6, 3)
    np.savez_compressed(path, ground=g.astype(np.float16), volume=v.astype(np.float16), inside=hidden, ground_y=P[:, :, 0, 1] - LEVELS_M[0], box=np.array(box), cells=np.array(cells))
    return {"load_s": round(load_s, 1), "total_s": round(time.time() - t0, 1), "ground": [gw, gh], "probes": int(np.prod(P.shape[:3])), "inside": int(hidden.sum())}


def main():
    a = cli_args()
    man = load_json("web/tiles/manifest.json")
    out = os.path.join(ROOT, "build", "light")
    os.makedirs(out, exist_ok=True)
    todo = blocks(hero_cells(man))
    only = [int(k) for k in option(a, "--blocks", ",".join(map(str, range(len(todo))))).split(",")]
    for state in option(a, "--state", "day,golden,night").split(","):
        for b in only:
            path = os.path.join(out, f"{state}_{b:02d}.npz")
            if os.path.exists(path):
                continue
            part = path[:-4] + ".part.npz"  # a killed run leaves no half file under the final name
            print("BAKE", state, b, len(todo[b]), bake_block(man, todo[b], state, int(option(a, "--samples", 48)), option(a, "--device", None), part), flush=True)
            os.replace(part, path)


if __name__ == "__main__":
    main()
