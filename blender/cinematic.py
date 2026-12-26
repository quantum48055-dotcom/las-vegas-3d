"""Clips and hero stills (loops 42 to 44): data/cinematic.json -> build/cinematic/<id>/<frame>.png, <id>.mp4 and stills/<id>.png.

Run: python3 blender/cinematic.py [--clips id,id | --stills id,id | --stills all] [--quality previews|finals] [--out dir] [--device OPTIX]
Every finished frame stays on disk and is skipped the next time, so a stopped run (Colab session, power cut) carries on where it was.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

import led_nodes  # noqa: E402
import neon_nodes  # noqa: E402
from assemble import import_tiles, tiles_near  # noqa: E402
from bloom import apply_bloom  # noqa: E402
from common import ROOT, load_json, look_at, reset_scene, scene_to_blender  # noqa: E402
from facade_nodes import build_facade_group  # noqa: E402
from fountain import add_fountain  # noqa: E402
from panos import option, use_device  # noqa: E402
from preview import add_camera, cli_args, setup_render  # noqa: E402
from props import add_props  # noqa: E402
from rig_day import apply_day_rig  # noqa: E402
from rig_night import apply_night_rig  # noqa: E402
from traffic import add_traffic  # noqa: E402

MOVING = ("traffic_streaks", "traffic_cars", "fountain", "lake")


def spline(points, closed, w):
    """Catmull-Rom through points, w in 0..1: the same curve as web/tod.js tourPoint."""
    n = len(points)
    s = w * (n if closed else n - 1)
    i = min(int(math.floor(s)), n - 1 if closed else n - 2)
    f = s - i
    at = (lambda k: points[k % n]) if closed else (lambda k: points[min(max(k, 0), n - 1)])
    a, b, c, d = (at(i + k) for k in (-1, 0, 1, 2))
    return [0.5 * (2 * b[k] + (c[k] - a[k]) * f + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * f * f + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * f ** 3) for k in range(3)]


def clip_view(clip, tour, w):
    """Camera {pos, target, fov_deg} at share w of a clip."""
    if clip["kind"] == "tour":
        u = clip["u0"] + (clip["u1"] - clip["u0"]) * w
        return {"pos": spline(tour["points"], tour["closed"], u), "target": spline(tour["looks"], tour["closed"], u), "fov_deg": clip["fov_deg"]}
    e = w * w * w * (w * (6 * w - 15) + 10)
    a, b = clip["from"], clip["to"]
    mix = lambda p, q: [x + (y - x) * e for x, y in zip(p, q)]  # noqa: E731
    return {"pos": mix(a["pos"], b["pos"]), "target": mix(a["target"], b["target"]), "fov_deg": a["fov_deg"] + (b["fov_deg"] - a["fov_deg"]) * e}


def build_scene(path, reach, preset_name, res, samples, device):
    """The city around a whole camera path, lit; returns the scene with a camera."""
    scene = reset_scene()
    build_facade_group()
    preset = load_json("data/lighting.json")["presets"][preset_name]
    tiles = list({t["id"]: t for p in path for t in tiles_near(p, reach)}.values())
    import_tiles(tiles)
    add_props(tiles, path)
    move_things(path[0], preset, 0.0)
    (apply_night_rig if preset_name == "night" else apply_day_rig)(scene, preset_name)
    apply_bloom(scene, preset)
    add_camera(scene, {"id": "cine", "pos": path[0], "target": path[-1] if len(path) > 1 else [0, 0, 0], "fov_deg": 50})
    setup_render(scene, res)
    scene.cycles.samples, scene.cycles.time_limit = samples, 0
    scene.render.use_persistent_data = True
    use_device(scene, device)
    return scene, preset


def move_things(cam, preset, t):
    """Traffic and the water show at time t (new meshes, the materials of the first frame stay)."""
    keep = {}
    for name in MOVING:
        ob = bpy.data.objects.get(name)
        if ob:
            keep[name] = list(ob.data.materials)
            me = ob.data
            bpy.data.objects.remove(ob, do_unlink=True)
            bpy.data.meshes.remove(me)
    add_traffic(cam, preset, t)
    add_fountain(cam, preset, t + 16.0)
    for name, mats in keep.items():
        ob = bpy.data.objects.get(name)
        if ob:
            for k, m in enumerate(mats):
                ob.data.materials[k] = m


def aim(scene, view):
    ob = scene.camera
    ob.location = scene_to_blender(view["pos"])
    look_at(ob, scene_to_blender(view["target"]))
    ob.data.angle = math.radians(view["fov_deg"])


def render_clip(clip, q, fps, out, device):
    tour = load_json("web/tiles/manifest.json")["tour"]
    count, folder = int(clip["seconds"] * fps), os.path.join(out, clip["id"])
    frames = [k for k in range(0, count, q["step"])]
    todo = [k for k in frames if not os.path.exists(os.path.join(folder, f"{k:04d}.png"))]
    os.makedirs(folder, exist_ok=True)
    if todo:
        path = [clip_view(clip, tour, k / 12)["pos"] for k in range(13)]
        scene, preset = build_scene(path, clip["reach_m"], clip["preset"], q["size"], q["samples"], device)
        for k in todo:
            view, t = clip_view(clip, tour, k / (count - 1)), k / fps
            move_things(view["pos"], preset, t)
            led_nodes.set_led_time(t)
            neon_nodes.set_neon_time(t)
            aim(scene, view)
            scene.cycles.seed = k
            part = os.path.join(folder, "part.png")
            scene.render.filepath = part
            bpy.ops.render.render(write_still=True)
            os.replace(part, os.path.join(folder, f"{k:04d}.png"))  # a frame counts only when it is whole
            print(f"FRAME {clip['id']} {k}", flush=True)
    return encode(folder, frames, fps / q["step"], os.path.join(out, clip["id"] + ".mp4"))


def encode(folder, frames, rate, path):
    """PNG frames -> H.264 with ffmpeg where there is one."""
    if not shutil.which("ffmpeg"):
        return None
    lst = os.path.join(folder, "frames.txt")
    with open(lst, "w") as f:
        f.write("".join(f"file '{k:04d}.png'\nduration {1 / rate:.6f}\n" for k in frames))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-i", lst, "-vf", f"fps={rate:g}", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", path], check=True)
    return path


def render_still(still, q, out, device):
    path = os.path.join(out, "stills", still["id"] + ".png")
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        scene, _ = build_scene([still["pos"]], still["radius_m"], still["preset"], q["still_size"], q["still_samples"], device)
        aim(scene, still)
        scene.render.filepath = path[:-4] + ".part.png"
        bpy.ops.render.render(write_still=True)
        os.replace(path[:-4] + ".part.png", path)
    return path


def main():
    args, cfg = cli_args(), load_json("data/cinematic.json")
    q, device = cfg[option(args, "--quality", "previews")], option(args, "--device", None)
    out = os.path.abspath(option(args, "--out", os.path.join(ROOT, "build", "cinematic")))
    pick = lambda flag, rows: [r for r in rows if option(args, flag, "") == "all" or r["id"] in option(args, flag, "").split(",")]  # noqa: E731
    done = []
    for clip in pick("--clips", cfg["clips"]):
        t0 = time.time()
        done.append({"clip": clip["id"], "file": render_clip(clip, q, cfg["fps"], out, device), "secs": round(time.time() - t0)})
    for still in pick("--stills", cfg["stills"]):
        t0 = time.time()
        done.append({"still": still["id"], "file": render_still(still, q, out, device), "secs": round(time.time() - t0)})
        print("STILL " + json.dumps(done[-1]), flush=True)
    print("CINEMATIC_OK " + json.dumps(done))


if __name__ == "__main__":
    main()
