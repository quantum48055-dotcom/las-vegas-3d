"""Render the 3 fixed preview cameras (+ check cameras with role "check") (640x360, Cycles CPU, 16 spp + denoise, 120 s cap).

Run: python3 blender/preview.py [outdir] [--cams a,b]   (pip bpy)
     blender -b -P blender/preview.py -- [outdir] (Blender binary 5.2 / 5.3)
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

from assemble import assemble_for_camera  # noqa: E402
from common import ROOT, load_json, look_at, reset_scene, scene_to_blender  # noqa: E402
from bloom import apply_bloom  # noqa: E402
from facade_nodes import build_facade_group  # noqa: E402
from traffic import add_traffic  # noqa: E402
from fountain import add_fountain  # noqa: E402
from rig_day import apply_day_rig  # noqa: E402
from rig_night import apply_night_rig  # noqa: E402


def cli_args():
    argv = sys.argv
    return argv[argv.index("--") + 1:] if "--" in argv else argv[1:]


def setup_render(scene, res):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.cycles.time_limit = 120
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    try:
        scene.view_settings.view_transform = "AgX"
    except TypeError:
        pass


def add_camera(scene, cam):
    data = bpy.data.cameras.new(cam["id"])
    import math
    data.sensor_fit = "VERTICAL"  # fov_deg is vertical, as in three.js
    data.angle = math.radians(cam["fov_deg"])
    data.clip_end = 200000.0
    ob = bpy.data.objects.new(cam["id"], data)
    scene.collection.objects.link(ob)
    ob.location = scene_to_blender(cam["pos"])
    look_at(ob, scene_to_blender(cam["target"]))
    scene.camera = ob
    return ob


def render_mask(scene, path):
    """Geometry alpha mask (1 spp, transparent film): sky = 0, terrain/buildings = 1. Feeds the skyline checks."""
    scene.render.film_transparent = True
    scene.render.use_compositing = False  # geometry alpha only, no bloom
    scene.cycles.samples = 1
    scene.cycles.use_denoising = False
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    scene.render.film_transparent = False


def render_camera(cam, res, outdir):
    scene = reset_scene()
    build_facade_group()
    names = assemble_for_camera(cam, cam.get("radius_m", 3000.0))
    names += add_traffic(cam["pos"], load_json("data/lighting.json")["presets"][cam["preset"]])
    names += add_fountain(cam["pos"], load_json("data/lighting.json")["presets"][cam["preset"]])
    (apply_night_rig if cam["preset"] == "night" else apply_day_rig)(scene, cam["preset"])
    apply_bloom(scene, load_json("data/lighting.json")["presets"][cam["preset"]])  # loop 13: off by day
    add_camera(scene, cam)
    setup_render(scene, res)
    path = os.path.join(outdir, cam["id"] + ".png")
    scene.render.filepath = path
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    render_mask(scene, os.path.join(outdir, cam["id"] + "_mask.png"))
    return {"camera": cam["id"], "objects": len(names), "render_s": round(time.time() - t0, 2), "path": os.path.relpath(path, ROOT)}


def main():
    args = cli_args()
    only = args[args.index("--cams") + 1].split(",") if "--cams" in args else None
    outdir = args[0] if args and args[0] != "--cams" else os.path.join(ROOT, "state", "previews", "latest")
    os.makedirs(outdir, exist_ok=True)
    cams = load_json("data/cameras.json")
    results = [render_camera(c, cams["resolution"], outdir) for c in cams["cameras"] if only is None or c["id"] in only]
    info = {"blender": bpy.app.version_string, "renders": results}
    if only is None:
        with open(os.path.join(outdir, "preview.json"), "w") as f:
            json.dump(info, f, indent=2)
    print("PREVIEW_OK " + json.dumps(info))


if __name__ == "__main__":
    main()
