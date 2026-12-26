"""Reflection pictures (blender/bake_mirrors.py, build/mirrors/) -> webgpu/light/mirrors_<state>.webp + the table that says which two serve a place (functions only).
Run: python3 -m geo.pack_mirrors (after geo.pack_light)"""
import base64
import json
import os

import numpy as np

from geo.pack_light import OUT, STATES, grid_picture, store
from geo.project import ROOT

SRC, CELL_M, FULL_M, NONE_M, ACROSS = os.path.join(ROOT, "build", "mirrors"), 20.0, 110.0, 170.0, 8


def radii(P):
    """How far off the walls round each place stand (m, geometric mean over 36 directions): the sphere the browser hangs the picture on."""
    from shapely import STRtree, linestrings, points
    from geo.buildings import tile_buildings
    man = json.load(open(os.path.join(ROOT, "web", "tiles", "manifest.json")))
    cells = sorted({f"{int(x // 500) + i}_{int(-z // 500) + j}" for x, _, z in P for i in (-1, 0, 1) for j in (-1, 0, 1)} & {c for t in man["tiles"] if t["kind"] == "hero" for c in t.get("cells", [])})
    walls = [b["poly"] for b in tile_buildings(cells) if b["h"] > 6]
    tree, out = STRtree(walls), []
    a = np.arange(36) * np.pi / 18
    for x, _, z in P:
        rays = linestrings([[(x, -z), (x + 160 * np.cos(t), -z + 160 * np.sin(t))] for t in a])
        far = np.full(36, 160.0)
        for r, w in zip(*tree.query(rays, predicate="intersects")):
            far[r] = min(far[r], rays[r].intersection(walls[w]).distance(points(x, -z)))
        out.append(float(np.exp(np.log(np.maximum(far, 4)).mean())))
    for zone in man["zones"]:  # under a luminous vault its own width counts
        o, d = np.array(zone["a"]), np.array(zone["b"]) - np.array(zone["a"])
        if d @ d > 1:
            off = P - o - np.clip((P - o) @ d / (d @ d), 0, 1)[:, None] * d
            out = [min(r, zone["r"] * 1.2) if np.hypot(q[0], q[2]) < zone["r"] * 1.5 else r for r, q in zip(out, off)]
    return np.clip(out, 14, 120)


def main():
    P = np.array(json.load(open(os.path.join(SRC, "places.json"))))
    pics = {s: np.stack([np.load(os.path.join(SRC, f"{s}_{k:02d}.npy")).astype(np.float32) for k in range(len(P))]) for s in STATES}
    west, south = P[:, 0].min() - 200, (-P[:, 2]).min() - 200
    w, h = int(np.ceil((np.ptp(P[:, 0]) + 400) / CELL_M)), int(np.ceil((np.ptp(P[:, 2]) + 400) / CELL_M))
    e, n = np.meshgrid(west + (np.arange(w) + 0.5) * CELL_M, south + (np.arange(h) + 0.5) * CELL_M)
    d = np.hypot(e[..., None] - P[:, 0], n[..., None] + P[:, 2])
    two = np.argsort(d, -1)[..., :2]
    a, b = (np.take_along_axis(d, two[..., k:k + 1], -1)[..., 0] for k in (0, 1))
    share = np.clip((1 / a ** 2) / (1 / a ** 2 + 1 / b ** 2), 0.5, 1)
    know = np.clip((NONE_M - a) / (NONE_M - FULL_M), 0, 1)
    table = np.stack([two[..., 0], two[..., 1], np.round(share * 255), np.round(know * 255)], -1).astype(np.uint8)
    path = os.path.join(OUT, "light.json")
    info, stores = json.load(open(path)), [store(f"mirrors_{s}.webp", grid_picture(np.clip(pics[s], 0, 60), ACROSS), max(np.percentile(pics[s], 99.9), 1.0), 84) for s in STATES]
    info["mirrors"] = {"urls": [s["url"] for s in stores], "peaks": [s["peak"] for s in stores], "size": [pics["day"].shape[2], pics["day"].shape[1]], "across": ACROSS,
                       "places": [[*map(float, p), round(float(r), 1)] for p, r in zip(P, radii(P))], "box": [float(west), float(south), w * CELL_M, h * CELL_M], "near_size": [w, h], "near": base64.b64encode(table.tobytes()).decode()}
    json.dump(info, open(path, "w"))
    print("MIRRORS_OK", len(P), "places", [s["bytes"] for s in stores], "table", w, h, f"{(know > 0).mean() * 100:.0f} % covered")


if __name__ == "__main__":
    main()
