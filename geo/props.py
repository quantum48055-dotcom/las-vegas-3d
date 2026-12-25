"""Prop instances per tile (loops 20, 23, functions only): lidar trees, streetlights, rooftop units, parked cars, lane paint -> <tile>.props binaries.

Record, 12 bytes little-endian: x, z (uint16, 2 cm from the tile's west / north edge), y (int16, dm, scene height), type (uint8), yaw
(uint8, 256 steps, counter-clockwise from +x), height (uint8, 0.2 m), radius (uint8, 0.1 m), shade (uint8, colour variation), spare."""
import gzip
import json
import math
import os
from functools import lru_cache

import numpy as np
import shapely

from geo.buildings import landmark_zones
from geo.project import ROOT, load_json
from geo.terrain import mesh_y

REC = np.dtype([("x", "<u2"), ("z", "<u2"), ("y", "<i2"), ("t", "u1"), ("yaw", "u1"), ("h", "u1"), ("r", "u1"), ("s", "u1"), ("pad", "u1")])


@lru_cache(maxsize=1)
def tree_cells():
    p = os.path.join(ROOT, "data", "lidar", "trees.json.gz")
    return json.load(gzip.open(p, "rt"))["cells"] if os.path.exists(p) else {}


def hash01(e, n, salt):
    v = np.sin(np.round(np.asarray(e, float), 1) * 12.9898 + np.round(np.asarray(n, float), 1) * 78.233 + salt) * 43758.5453
    return v - np.floor(v)


def tree_rows(cells, cfg):
    """(east, north, y, type, yaw, height, radius)."""
    out = []
    for q in cells:
        t = np.asarray(tree_cells().get(q, []), float).reshape(-1, 4)
        if not len(t):
            continue
        i, j = (int(v) for v in q.split("_"))
        e, n, r, h = i * 500 + t[:, 0] / 10, j * 500 + t[:, 1] / 10, t[:, 2] / 10, t[:, 3] / 10
        palm = (h >= cfg["palm_h_m"]) & (r < h * cfg["palm_ratio"])
        kind = np.where(palm, 1, np.where(h < cfg["bush_h_m"], 2, 0))
        r = np.where(palm, np.clip(r, 1.9, 3.2), np.clip(r, 0.9, 8.0))
        out.append(np.stack([e, n, mesh_y(e, n) - 0.1, kind, hash01(e, n, 3.0) * 2 * math.pi, h, r], 1))
    return out


def lamp_rows(lamps, cfg):
    if not lamps:
        return []
    a = np.array([[x, y, 3 if k == "road" else 4, yaw] for x, y, k, yaw in lamps], float)
    road = a[:, 2] == 3
    h = np.where(road, cfg["lamp"]["road_h_m"], cfg["lamp"]["lot_h_m"])
    return [np.stack([a[:, 0], a[:, 1], mesh_y(a[:, 0], a[:, 1]) - 0.1, a[:, 2], a[:, 3], h, np.where(road, 2.6, 1.4)], 1)]


@lru_cache(maxsize=1)
def car_cells():
    p = os.path.join(ROOT, "data", "lidar", "cars.json.gz")
    return json.load(gzip.open(p, "rt"))["cells"] if os.path.exists(p) else {}


def car_rows(cells, cfg):
    out = []
    for q in cells:
        c = np.asarray(car_cells().get(q, []), float).reshape(-1, 3)
        if not len(c):
            continue
        i, j = (int(v) for v in q.split("_"))
        e, n = i * 500 + c[:, 0] / 10, j * 500 + c[:, 1] / 10
        turn = np.where(hash01(e, n, 5.0) < 0.5, 0, math.pi)
        out.append(np.stack([e, n, mesh_y(e, n), np.full(len(c), 6), np.radians(c[:, 2]) + turn, np.full(len(c), cfg["car"]["height_m"]) * (0.95 + 0.3 * hash01(e, n, 6.0) ** 3),
                             np.full(len(c), cfg["car"]["length_m"] / 2) * (0.92 + 0.16 * hash01(e, n, 7.0))], 1))
    return out


def stall_rows(cells, cfg):
    """Bay lines of the parking rows: one on the left of every parked car that has a neighbour, one more at the row's right end."""
    from scipy.spatial import cKDTree
    c, out = cfg["stall"], []
    for q in cells:
        a = np.asarray(car_cells().get(q, []), float).reshape(-1, 3)
        if len(a) < 2:
            continue
        i, j = (int(v) for v in q.split("_"))
        p, yaw = np.stack([i * 500 + a[:, 0] / 10, j * 500 + a[:, 1] / 10], 1), np.radians(a[:, 2])
        side = np.stack([-np.sin(yaw), np.cos(yaw)], 1)
        near = cKDTree(p).query_ball_point(p, c["row_m"])
        left = np.array([any((p[m] - p[k]) @ side[k] > 1.5 for m in n) for k, n in enumerate(near)])
        right = np.array([any((p[m] - p[k]) @ side[k] < -1.5 for m in n) for k, n in enumerate(near)])
        row = left | right
        for s, sel in ((1, row), (-1, row & ~right)):
            e, n = (p[sel] + side[sel] * s * c["offset_m"]).T
            out.append(np.stack([e, n, mesh_y(e, n), np.full(len(e), 7), yaw[sel], np.full(len(e), 0.2), np.full(len(e), c["half_m"])], 1))
    return out


def lane_rows(tile):
    from geo.roads import lane_paint
    a, s = lane_paint(), tile["size_m"] / 2
    a = a[(np.abs(a[:, 0] - tile["center_en"][0]) <= s) & (np.abs(a[:, 1] - tile["center_en"][1]) <= s)]
    return [np.stack([a[:, 0], a[:, 1], mesh_y(a[:, 0], a[:, 1]), a[:, 2], a[:, 3], np.full(len(a), 0.2), a[:, 4]], 1)] if len(a) else []


def roof_rows(blds, cfg):
    """Air handlers on flat roofs, larger housings on towers: fixed random points inside the roof level, 3 m from its edge."""
    out, rc = [], cfg["roof"]
    for b in blds:
        area = b["poly"].area
        if b["type"] in ("residential", "structure") or area < rc["min_area_m2"] or b["h"] < 3.5:
            continue
        inner = b["poly"].buffer(-3.2)
        if inner.is_empty:
            continue
        rng = np.random.default_rng(int(b["seed"] * 1e6) + int(area))
        want = int(min(rc["max_units"], max(1, area / rc["area_per_unit_m2"])))
        x0, y0, x1, y1 = inner.bounds
        pts = rng.uniform([x0, y0], [x1, y1], (want * 5, 2))
        pts = pts[shapely.contains_xy(inner, pts[:, 0], pts[:, 1])][:want]
        if not len(pts):
            continue
        ring = np.asarray(b["poly"].minimum_rotated_rectangle.exterior.coords)
        yaw = math.atan2(*(ring[1] - ring[0])[::-1])
        r = rng.uniform(1.1, 2.3, len(pts)) * (1.25 if area > 3000 else 1.0)
        h = rng.uniform(1.3, 2.4, len(pts))
        if b["h"] > rc["tower_penthouse_h_m"]:
            r[0], h[0] = min(6.0, 0.25 * math.sqrt(area)), 4.2
        k = len(pts)
        out.append(np.stack([pts[:, 0], pts[:, 1], np.full(k, b["z0"] + b["h"]), np.full(k, 5), np.full(k, yaw) + (rng.random(k) < 0.3) * math.pi / 2, h, r], 1))
    return out


def tile_props(tile, cells, blds, lamps):
    """Structured array of every prop in the tile, sorted by type then position (deterministic)."""
    cfg = load_json("data/props.json")
    s = tile["size_m"]
    w, north = tile["center_en"][0] - s / 2, tile["center_en"][1] + s / 2
    rows = tree_rows(cells, cfg) + lamp_rows(lamps, cfg) + roof_rows(blds, cfg) + car_rows(cells, cfg) + stall_rows(cells, cfg) + lane_rows(tile)
    a = np.concatenate(rows) if rows else np.zeros((0, 7))
    a = a[(a[:, 0] >= w) & (a[:, 0] < w + s) & (a[:, 1] <= north) & (a[:, 1] > north - s)]
    for e, n, r in landmark_zones():  # nothing grows inside a landmark or through the canopy
        a = a[np.hypot(a[:, 0] - e, a[:, 1] - n) > abs(r)] if len(a) else a
    if len(a) and blds:  # no lamp or tree trunk inside a building
        tree = shapely.STRtree([b["poly"] for b in blds])
        hit = np.zeros(len(a), bool)
        hit[tree.query(shapely.points(a[:, 0], a[:, 1]), predicate="within")[0]] = True
        a = a[~hit | (a[:, 3] == 5)]
    out = np.zeros(len(a), REC)
    if len(a):
        a = a[np.lexsort((a[:, 1], a[:, 0], a[:, 3]))]
        out["x"], out["z"] = np.round((a[:, 0] - w) * 50), np.round((north - a[:, 1]) * 50)
        out["y"], out["t"] = np.round(a[:, 2] * 10), a[:, 3]
        out["yaw"] = np.round((a[:, 4] % (2 * math.pi)) / (2 * math.pi) * 256).astype(int) % 256
        out["h"], out["r"] = np.clip(np.round(a[:, 5] * 5), 1, 255), np.clip(np.round(a[:, 6] * 10), 1, 255)
        out["s"] = (hash01(a[:, 0], a[:, 1], 9.0) * 255).astype(int)
    return out


def read_props(path, tile):
    """(east, y, north, type, yaw, h, r, shade) floats of a .props file (Blender and eval)."""
    a = np.fromfile(path, REC)
    s = tile["size_m"]
    w, north = tile["center"][0] - s / 2, -tile["center"][2] + s / 2
    return np.stack([w + a["x"] / 50.0, a["y"] / 10.0, north - a["z"] / 50.0, a["t"], a["yaw"] / 256.0 * 2 * math.pi, a["h"] / 5.0, a["r"] / 10.0, a["s"] / 255.0], 1)
