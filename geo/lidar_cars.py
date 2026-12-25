"""Parked cars seen by the lidar (loop 23, functions only): low blobs (0.9 to 2.6 m high, car-sized) on asphalt in build/lidar/aoi_1m.npz ->
data/lidar/cars.json.gz, cell-relative [x dm, y dm, heading deg 0..179]. Run: python3 -m geo.lidar_cars"""
import gzip
import json
import math
import os

import numpy as np
from scipy import ndimage as ndi

from geo.lidar_features import RASTER, ground_model
from geo.project import ROOT, load_json

CELL, PAD = 500, 12
OUT = os.path.join(ROOT, "data", "lidar", "cars.json.gz")


def cell_cars(win, limit):
    """Cars of one padded window: connected cells of car height whose surroundings are asphalt."""
    g = ground_model(win)
    h = np.nan_to_num(win["dsm"] - g, nan=0.0)
    ok = win["intensity"] > 0
    t = np.sqrt(np.clip(win["intensity"].astype(np.float32) / 2000.0, 0, 1)) * 31
    w = ndi.uniform_filter(ok.astype(np.float32), 9)
    tone = ndi.uniform_filter(np.where(ok, t, 0), 9) / np.maximum(w, 1e-3)
    m = (h > 0.85) & (h < 2.7) & (tone < limit) & (w > 0.15)
    lab, k = ndi.label(m)
    out = []
    if not k:
        return out
    size = np.bincount(lab.ravel(), minlength=k + 1)
    tall = ndi.maximum(ndi.maximum_filter(h, 3), lab, np.arange(k + 1))
    for q, sl in enumerate(ndi.find_objects(lab), 1):
        if not 4 <= size[q] <= 60 or tall[q] > 3.4:
            continue
        yy, xx = np.nonzero(lab[sl] == q)
        yy, xx = yy + sl[0].start, xx + sl[1].start
        c = np.cov(np.stack([xx, yy])) if len(xx) > 2 else np.eye(2)
        val, vec = np.linalg.eigh(c)
        a = math.atan2(vec[1, 1], vec[0, 1])
        length, wide = 3.46 * math.sqrt(max(val[1], 0.08)), 3.46 * math.sqrt(max(val[0], 0.08))
        if size[q] <= 15:
            out.append((xx.mean() + 0.5, yy.mean() + 0.5, a, length / max(wide, 0.5)))
        elif wide < 7.5:  # a row of cars side by side: spaced 2.75 m along the blob, headed across it
            n = max(1, int(round(length / 2.75)))
            for s in (np.arange(n) - (n - 1) / 2) * length / n:
                out.append((xx.mean() + 0.5 + s * math.cos(a), yy.mean() + 0.5 + s * math.sin(a), a + math.pi / 2, 9.0))
    return out


def main():
    z = np.load(RASTER)
    ext, r = z["extent"], {k: z[k] for k in ("dsm", "ground", "intensity")}
    limit = load_json("data/ground.json")["asphalt_tone"] + 1.0
    cells = json.load(gzip.open(os.path.join(ROOT, "data", "lidar", "trees.json.gz"), "rt"))["cells"]
    out, total = {}, 0
    for key in sorted(cells):
        i, j = (int(v) for v in key.split("_"))
        x0, y0 = i * CELL - int(ext[0]), j * CELL - int(ext[1])
        sl = (slice(max(0, y0 - PAD), y0 + CELL + PAD), slice(max(0, x0 - PAD), x0 + CELL + PAD))
        cars = cell_cars({k: a[sl] for k, a in r.items()}, limit)
        ox, oy = sl[1].start - x0, sl[0].start - y0
        cars = [(x + ox, y + oy, a, e) for x, y, a, e in cars if 0 <= x + ox < CELL and 0 <= y + oy < CELL]
        if len(cars) > 2:  # 1 m cells say little about one car's heading: neighbours vote (doubled angles)
            from scipy.spatial import cKDTree
            p, ang = np.array([c[:2] for c in cars]), np.array([c[2] for c in cars])
            wgt = np.clip(np.array([c[3] for c in cars]) - 1.0, 0.05, 2.0)
            v = wgt * np.exp(4j * ang)  # rows stand parallel or square to each other: four-fold symmetry first
            four = np.array([np.angle(v[n].sum()) / 4 for n in cKDTree(p).query_ball_point(p, 22)])
            two = np.array([np.angle((wgt[n] * np.exp(2j * ang[n])).sum()) / 2 for n in cKDTree(p).query_ball_point(p, 9)])
            turn = np.round((two - four) / (math.pi / 2))
            cars = [(x, y, float(f + s * math.pi / 2), 0) for (x, y, _, _), f, s in zip(cars, four, turn)]
        out[key] = [int(v) for x, y, a, _ in cars for v in (round(x * 10), round(y * 10), round(math.degrees(a)) % 180)]
        total += len(cars)
    blob = json.dumps({"_note": "geo/lidar_cars.py: [x dm, y dm, heading deg] per car, flat, per 500 m cell", "cells": out}, separators=(",", ":")).encode()
    with open(OUT, "wb") as f:
        f.write(gzip.compress(blob, 9, mtime=0))
    print(json.dumps({"cars": total, "mb": round(os.path.getsize(OUT) / 1e6, 2)}))


if __name__ == "__main__":
    main()
