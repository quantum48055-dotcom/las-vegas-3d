"""Reflection pictures (blender/bake_mirrors.py, build/mirrors/) -> webgpu/light/mirrors_<state>.webp + the table that says which two serve a place (functions only).
Run: python3 -m geo.pack_mirrors (after geo.pack_light)"""
import base64
import json
import os

import numpy as np

from geo.pack_light import OUT, STATES, grid_picture, store
from geo.project import ROOT

SRC, CELL_M, FULL_M, NONE_M, ACROSS = os.path.join(ROOT, "build", "mirrors"), 20.0, 110.0, 170.0, 8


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
                       "places": [[*map(float, p), 70.0] for p in P], "box": [float(west), float(south), w * CELL_M, h * CELL_M], "near_size": [w, h], "near": base64.b64encode(table.tobytes()).decode()}
    json.dump(info, open(path, "w"))
    print("MIRRORS_OK", len(P), "places", [s["bytes"] for s in stores], "table", w, h, f"{(know > 0).mean() * 100:.0f} % covered")


if __name__ == "__main__":
    main()
