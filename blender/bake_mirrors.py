"""What glass walls mirror (WebGPU version, functions only): 360 degree pictures rendered in Cycles between the tall glass buildings, for midday, golden hour and
night. The browser looks a mirrored ray up in the two nearest ones (webgpu/light.js), which costs it two reads in place of tracing the street.

Run: python3 blender/bake_mirrors.py [--state night,day,golden] [--samples 32] [--size 320] [--device OPTIX]   then: python3 -m geo.pack_mirrors
Output: build/mirrors/<state>_<n>.npy; finished ones are kept. Equirect layout as in blender/panos.py: the middle column looks west, u grows clockwise."""
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
import numpy as np  # noqa: E402

from bake_light import CELL_M, add_trees, hero_cells, light_state, load_city, sink_far_ground  # noqa: E402
from common import ROOT, load_json, reset_scene, scene_to_blender  # noqa: E402
from panos import add_pano_camera, option, use_device  # noqa: E402
from preview import cli_args  # noqa: E402

sys.path.insert(0, ROOT)
COUNT, REACH_M, EYE_M = 64, 95.0, 16.0
OUT = os.path.join(ROOT, "build", "mirrors")


def places(man):
    """COUNT points in the open, 24 m off glass walls, each standing where the most glass within REACH_M has no picture yet: (east, height, south)."""
    from shapely import STRtree, points
    from geo.buildings import tile_buildings
    from geo.terrain import mesh_y
    style = load_json("data/facade.json")["styles"]
    b = [x for x in tile_buildings([f"{i}_{j}" for i, j in hero_cells(man)]) if x["h"] > 4]
    tree, spots, glass = STRtree([x["poly"] for x in b]), [], []
    for x in b:
        s = style[x["style"]]
        if s["open"] < 0.5 or x["h"] < 12:
            continue
        ring = x["poly"].exterior
        for d in np.arange(0, ring.length, 18.0):
            p, q = ring.interpolate(d), ring.interpolate(min(d + 1.0, ring.length))
            t = np.array([q.x - p.x, q.y - p.y])
            n = np.array([t[1], -t[0]]) / max(np.hypot(*t), 1e-6) * (1 if ring.is_ccw else -1)
            spots.append((p.x + 24 * n[0], p.y + 24 * n[1]))
            glass.append(min(x["h"], 90) * s["open"])
    spots, glass = np.array(spots), np.array(glass)
    out_of_doors = np.ones(len(spots), bool)
    out_of_doors[np.unique(tree.query(points(spots), predicate="intersects")[0])] = False
    out_of_doors[np.unique(tree.query(points(spots), predicate="dwithin", distance=5.0)[0])] = False
    left, chosen, open_spots = glass.copy(), [], np.flatnonzero(out_of_doors)
    d2 = ((spots[open_spots][:, None] - spots[None]) ** 2).sum(-1) < REACH_M ** 2
    for _ in range(COUNT):
        gain = (d2 * left).sum(1)
        k = int(gain.argmax())
        if gain[k] <= 0:
            break
        chosen.append(spots[open_spots[k]])
        left[d2[k]] *= 0.08
    e, n = np.array(chosen).T
    return np.stack([e, mesh_y(e, n) + EYE_M, -n], 1)


def groups(P):
    """Neighbouring places share one loaded piece of city."""
    left, out = list(range(len(P))), []
    while left:
        a = left[0]
        g = [k for k in left if max(abs(P[k][0] - P[a][0]), abs(P[k][2] - P[a][2])) < 900][:16]
        out.append(g)
        left = [k for k in left if k not in g]
    return out


def main():
    a, man = cli_args(), load_json("web/tiles/manifest.json")
    size, samples = int(option(a, "--size", 320)), int(option(a, "--samples", 32))
    os.makedirs(OUT, exist_ok=True)
    P = places(man)
    json.dump([[round(float(v), 2) for v in p] for p in P], open(os.path.join(OUT, "places.json"), "w"))
    if "--list" in a:
        return
    for state in option(a, "--state", "night,day,golden").split(","):
        for g in groups(P):
            todo = [k for k in g if not os.path.exists(os.path.join(OUT, f"{state}_{k:02d}.npy"))]
            if not todo:
                continue
            t0, scene, q = time.time(), reset_scene(), P[todo]
            box = (q[:, 0].min() - 60, (-q[:, 2]).min() - 60, q[:, 0].max() + 60, (-q[:, 2]).max() + 60)
            tiles, _ = load_city(man, box)
            sink_far_ground(tiles)
            add_trees(man, tiles, box)
            light_state(scene, state)
            r, c = scene.render, scene.cycles
            r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.use_persistent_data = "CYCLES", size, size // 2, 100, True
            c.device, c.samples, c.use_denoising, c.max_bounces, c.sample_clamp_indirect = "CPU", samples, True, 4, 10.0
            use_device(scene, option(a, "--device", None))
            r.image_settings.file_format, r.image_settings.color_mode = "OPEN_EXR", "RGB"
            add_pano_camera(scene, P[todo[0]])
            for k in todo:
                scene.camera.location = scene_to_blender(P[k])
                r.filepath = tmp = os.path.join(OUT, "view.exr")
                bpy.ops.render.render(write_still=True)
                img = bpy.data.images.load(tmp)
                img.colorspace_settings.name = "Non-Color"
                px = np.empty(size * (size // 2) * 4, np.float32)
                img.pixels.foreach_get(px)
                bpy.data.images.remove(img)
                np.save(os.path.join(OUT, f"{state}_{k:02d}.npy"), px.reshape(size // 2, size, 4)[::-1, :, :3].astype(np.float16))  # top row first
            print("MIRRORS", state, len(todo), round(time.time() - t0, 1), "s", flush=True)
    assert math.pi and CELL_M


if __name__ == "__main__":
    main()
