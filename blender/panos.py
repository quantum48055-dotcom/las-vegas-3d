"""360 degree pictures for the hotspots (loop 39): data/panos.json -> build/panos/<id>.png + web/panos/<id>.webp (functions only).

Run: python3 blender/panos.py [--only id,id] [--size 1024] [--samples 16] [--out dir] [--work dir] [--device OPTIX]      (pip bpy, or blender -b -P with --)
A picture whose recipe (data/panos.json entry, size, samples, tiles) has not changed is skipped, so a stopped run carries on where
it was. Equirect layout: the middle column looks west, u grows clockwise (west, north, east, south), as web/pano.js maps it.
"""
import hashlib
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

from assemble import assemble_for_camera  # noqa: E402
from bloom import apply_bloom  # noqa: E402
from common import ROOT, load_json, reset_scene, scene_to_blender  # noqa: E402
from facade_nodes import build_facade_group  # noqa: E402
from footing import add_deck, pave  # noqa: E402
from fountain import add_fountain  # noqa: E402
from overlook import add_overlook  # noqa: E402
from props import bake, prop_material  # noqa: E402
from preview import cli_args, setup_render  # noqa: E402
from rig_day import apply_day_rig  # noqa: E402
from rig_night import apply_night_rig  # noqa: E402
from traffic import add_traffic  # noqa: E402


def option(args, name, default):
    return args[args.index(name) + 1] if name in args else default


def recipe(pano, size, samples, man):
    near = [[t["id"], t["bytes"]] for t in man["tiles"] if t["kind"] in ("ring", "far") or
            math.hypot(t["center"][0] - pano["pos"][0], t["center"][2] - pano["pos"][2]) < pano["radius_m"] + t["size_m"]]
    return hashlib.sha256(json.dumps([pano, size, samples, near], sort_keys=True).encode()).hexdigest()[:16]


def add_pano_camera(scene, pos):
    data = bpy.data.cameras.new("pano")
    data.type = "PANO"
    data.panorama_type = "EQUIRECTANGULAR"
    data.clip_end = 200000.0
    ob = bpy.data.objects.new("pano", data)
    ob.location = scene_to_blender(pos)
    ob.rotation_euler = (math.radians(90), 0.0, math.radians(90))  # looks west, level
    scene.collection.objects.link(ob)
    scene.camera = ob


def radial_haze():
    """The haze follows the distance along the view axis in a flat picture; all round it is the straight distance."""
    for nt in [m.node_tree for m in bpy.data.materials if m.use_nodes] + [g for g in bpy.data.node_groups if g.bl_idname == "ShaderNodeTree"]:
        for link in [x for x in nt.links if x.from_socket.name == "View Z Depth"]:
            nt.links.new(link.from_node.outputs["View Distance"], link.to_socket)


def add_crowd(pos, count):
    """Visitors around the camera on open ground: the city's own person prop, kept out of buildings."""
    import numpy as np
    sys.path.insert(0, ROOT)
    from geo.terrain import mesh_y
    rng = np.random.default_rng(1959)
    r, a = 5 + 50 * rng.random(count * 3), rng.random(count * 3) * 2 * np.pi
    e, n = pos[0] + r * np.cos(a), -pos[2] + r * np.sin(a)
    dg = bpy.context.evaluated_depsgraph_get()
    free = [k for k in range(len(e)) if (h := bpy.context.scene.ray_cast(dg, (e[k], n[k], 900.0), (0, 0, -1))[1]).z < mesh_y(e[k], n[k]) + 0.6][:count]
    inst = np.column_stack([e, mesh_y(e, n), -n, np.zeros(len(e)), rng.random(len(e)) * 2 * np.pi, 1.6 + 0.25 * rng.random(len(e)), 0.42 + 0.06 * rng.random(len(e)), rng.random(len(e))])[free]
    kind = next(t for t in load_json("web/tiles/manifest.json")["props"] if t["name"] == "person")
    bake("crowd", kind["near"], inst, bpy.data.materials.get("LV_props") or prop_material(), 1e9, r[free], kind.get("tints"))


def use_device(scene, kind):
    """OPTIX / CUDA / HIP / METAL on a graphics card; None keeps the CPU settings of the previews."""
    if not kind:
        return
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = kind
    prefs.get_devices()
    if not any(d.type == kind for d in prefs.devices):
        raise SystemExit(f"no {kind} device here")
    for d in prefs.devices:
        d.use = d.type == kind
    scene.cycles.device = "GPU"
    scene.cycles.denoiser = "OPTIX" if kind == "OPTIX" else "OPENIMAGEDENOISE"


def render_pano(pano, size, samples, path, device=None):
    scene = reset_scene()
    build_facade_group()
    preset = load_json("data/lighting.json")["presets"][pano["preset"]]
    assemble_for_camera(pano, pano["radius_m"])
    if "overlook" in pano:
        pano = {**pano, "pos": [pano["pos"][0], add_overlook(pano["pos"], pano["overlook"]) + pano["eye_m"], pano["pos"][2]]}
    if "crowd" in pano:
        add_crowd(pano["pos"], pano["crowd"])
    add_traffic(pano["pos"], preset)
    add_fountain(pano["pos"], preset)
    (apply_night_rig if pano["preset"] == "night" else apply_day_rig)(scene, pano["preset"])
    if "paving" in pano:
        pave(pano["pos"], pano["paving"])
    if "deck" in pano:
        add_deck(pano["pos"][1] - 1.7, pano["deck"])
    radial_haze()
    apply_bloom(scene, preset)
    add_pano_camera(scene, pano["pos"])
    setup_render(scene, (size, size // 2))
    scene.cycles.samples = samples
    scene.cycles.time_limit = 0
    use_device(scene, device)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def to_webp(png, webp, quality):
    from PIL import Image
    os.makedirs(os.path.dirname(webp), exist_ok=True)
    Image.open(png).convert("RGB").save(webp, quality=quality, method=6)


def main():
    args = cli_args()
    man, cfg = load_json("web/tiles/manifest.json"), load_json("data/panos.json")
    size, samples = int(option(args, "--size", cfg["size"])), int(option(args, "--samples", cfg["samples"]))
    only, out = option(args, "--only", None), option(args, "--out", os.path.join(ROOT, "web", "panos"))
    work = os.path.abspath(option(args, "--work", os.path.join(ROOT, "build", "panos")))
    os.makedirs(work, exist_ok=True)
    done = []
    for pano in man["panos"]:
        if only and pano["id"] not in only.split(","):
            continue
        png, note = os.path.join(work, f"{pano['id']}_{size}.png"), os.path.join(work, f"{pano['id']}_{size}.json")
        key, t0 = recipe(pano, size, samples, man), time.time()
        if not (os.path.exists(png) and os.path.exists(note) and json.load(open(note))["recipe"] == key):
            render_pano(pano, size, samples, png, option(args, "--device", None))
            with open(note, "w") as f:
                json.dump({"recipe": key, "secs": round(time.time() - t0, 1)}, f)
        webp = os.path.join(out, pano["id"] + ".webp")
        to_webp(png, webp, cfg["webp_quality"])
        done.append({"id": pano["id"], "secs": round(time.time() - t0, 1), "mb": round(os.path.getsize(webp) / 1e6, 2)})
        print("PANO " + json.dumps(done[-1]), flush=True)
    print("PANOS_OK " + json.dumps(done))


if __name__ == "__main__":
    main()
