"""Prop instances per tile (loops 20, 23, functions only): lidar trees, streetlights, rooftop units, parked cars, lane paint -> <tile>.props binaries
(shipped packed as <tile>.props.z, geo/pack.py).

Record, 12 bytes little-endian: x, z (uint16, 2 cm from the tile's west / north edge), y (int16, dm, scene height), type (uint8), yaw
(uint8, 256 steps, counter-clockwise from +x), height (uint8, 0.2 m), radius (uint8, 0.1 m), shade (uint8, colour variation), spare."""
import gzip
import json
import math
import os
from functools import lru_cache

import numpy as np
import shapely
import shapely.ops

from geo.buildings import landmark_zones
from geo.pack import REC, shade, unpack_props
from geo.project import ROOT, load_json
from geo.terrain import mesh_y


@lru_cache(maxsize=1)
def tree_cells():
    """The lidar's trees without those in the middle of a street junction, where the road map and the survey disagree (loop 49)."""
    from geo.pavement import crossings, strips_and_tips
    p = os.path.join(ROOT, "data", "lidar", "trees.json.gz")
    if not os.path.exists(p):
        return {}
    cells = {q: np.asarray(v, float).reshape(-1, 4) for q, v in json.load(gzip.open(p, "rt"))["cells"].items()}
    mid = shapely.union_all([shapely.make_valid(shapely.Polygon(h)) for h in crossings()]).difference(
        shapely.union_all(shapely.buffer(shapely.points([t[1] for t in strips_and_tips()[1]]), 7.0)))
    shapely.prepare(mid)
    return {q: v[~shapely.contains_xy(mid, *(v[:, :2] / 10 + [int(c) * 500 for c in q.split("_")]).T)].tolist() for q, v in cells.items()}


@lru_cache(maxsize=1)
def car_cells():
    p = os.path.join(ROOT, "data", "lidar", "cars.json.gz")
    return clear_cars(json.load(gzip.open(p, "rt"))["cells"]) if os.path.exists(p) else {}


def clear_cars(cells):
    """The lidar's cars without those a moving car would drive through, those that stand across a street and those inside another one (loop 49)."""
    from scipy.spatial import cKDTree

    from geo.roads import normals, resample, road_lines
    from geo.traffic import lanes
    a = {q: np.asarray(v, float).reshape(-1, 3) for q, v in cells.items()}
    own = np.concatenate([np.full(len(v), k) for k, v in enumerate(a.values())])
    p = np.concatenate([v[:, :2] / 10 + [int(c) * 500 for c in q.split("_")] for q, v in a.items()])
    yaw = np.radians(np.concatenate([v[:, 2] for v in a.values()]))
    line = [np.concatenate([q[:-1] + (q[1:] - q[:-1]) * f for f in (0, 0.25, 0.5, 0.75)]) for _, q in lanes()]
    head = np.concatenate([np.tile(np.arctan2(*(q[1:] - q[:-1]).T[::-1]), 4) for _, q in lanes()])
    d, k = cKDTree(np.concatenate(line)).query(p)
    keep = d > 1.2 + np.abs(np.cos(yaw - head[k])) * 0.9 + np.abs(np.sin(yaw - head[k])) * 2.3  # half a lane's car and what this one reaches towards it
    r = [(k, w, resample(q, 4.0)) for k, w, q in road_lines() if k <= 2]
    r = [v for v in r if v[2] is not None and len(v[2]) > 2]
    d, k = cKDTree(np.concatenate([q for _, _, q in r])).query(p)
    wide, main, nrm = (np.concatenate([f(v) for v in r])[k] for f in (lambda v: np.full(len(v[2]), v[1] / 2), lambda v: np.full(len(v[2]), v[0] <= 1), lambda v: normals(v[2])))
    keep &= (d > wide - 1.0) | (~main & (np.abs(np.cos(yaw) * nrm[:, 0] + np.sin(yaw) * nrm[:, 1]) < 0.5))  # no parking on the Strip, along the kerb elsewhere
    pairs = cKDTree(p).query_pairs(4.9, output_type="ndarray")
    d, hit, half = p[pairs[:, 1]] - p[pairs[:, 0]], np.ones(len(pairs), bool), (2.2, 0.9)
    for s in (0, 1):  # separating axes of two rectangles
        for turn in (0, math.pi / 2):
            t = yaw[pairs[:, s]] + turn
            reach = sum(np.abs(np.cos(t - yaw[pairs[:, k]])) * half[0] + np.abs(np.sin(t - yaw[pairs[:, k]])) * half[1] for k in (0, 1))
            hit &= np.abs(d[:, 0] * np.cos(t) + d[:, 1] * np.sin(t)) < reach
    for i, j in np.sort(pairs[hit], 1)[np.argsort(pairs[hit].min(1))]:
        if keep[i] and keep[j]:
            keep[j] = False
    return {q: v[keep[own == k]].astype(int).ravel().tolist() for k, (q, v) in enumerate(a.items())}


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


def weed_rows(cells, cfg):
    """Low desert shrubs in patches on bare ground (loop 47): the lidar's tree classes start above them. Never on asphalt, lawns or water."""
    from geo.ground import ground_classes, surface_cell
    w, g, out = cfg["weeds"], load_json("data/ground.json"), []
    for q in cells:
        i, j = (int(v) for v in q.split("_"))
        code = surface_cell(i, j)
        if code is None:
            continue
        c = ground_classes(code, g)
        k = np.arange(w["every_m"] / 2, 500, w["every_m"])
        x, y = (v.ravel() for v in np.meshgrid(k, k))
        x, y = x + (hash01(i * 500 + x, j * 500 + y, 71.0) - 0.5) * w["every_m"], y + (hash01(i * 500 + x, j * 500 + y, 72.0) - 0.5) * w["every_m"]
        ix, iy = np.clip(x, 0, 499).astype(int), np.clip(y, 0, 499).astype(int)
        bare = ndi_erode(~(c["asphalt"] | c["lawn"] | c["water"] | c["roof"] | c["tree"]) & (c["med"] > g["asphalt_tone"] + w["soil_tone"]))[iy, ix]
        e, n = i * 500 + x, j * 500 + y
        patch = np.sin(e / 31.0 + 1.7 * np.sin(n / 47.0)) * np.cos(n / 38.0 - 1.3 * np.sin(e / 59.0))
        s = bare & (patch + 0.8 * hash01(e, n, 73.0) > w["patchy"])
        e, n = e[s], n[s]
        if len(e):
            out.append(np.stack([e, n, mesh_y(e, n) - 0.05, np.full(len(e), 2), hash01(e, n, 74.0) * 2 * math.pi, 0.35 + 0.6 * hash01(e, n, 75.0), 0.35 + 0.75 * hash01(e, n, 76.0) ** 2], 1))
    return out


def ndi_erode(m):
    from scipy import ndimage as ndi
    return ndi.binary_erosion(m, np.ones((5, 5)))


def lane_rows(tile):
    from geo.roads import lane_paint
    a, s = lane_paint(), tile["size_m"] / 2
    a = a if tile["kind"] == "hero" else a[a[:, 2] != 12]
    a = a[(np.abs(a[:, 0] - tile["center_en"][0]) <= s) & (np.abs(a[:, 1] - tile["center_en"][1]) <= s)]
    return [np.stack([a[:, 0], a[:, 1], mesh_y(a[:, 0], a[:, 1]), a[:, 2], a[:, 3], np.full(len(a), 0.2), a[:, 4]], 1)] if len(a) else []


def unit_outline(u):
    """Footprint of a rooftop unit row: the box of geo/prop_shapes.py, 2 by 1.4 half lengths, turned."""
    c, s = math.cos(u[4]) * u[6], math.sin(u[4]) * u[6]
    return shapely.Polygon([(u[0] + a * c - b * 0.7 * s, u[1] + a * s + b * 0.7 * c) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


def seat_unit(u, polys):
    """A unit stands on its roof with all four corners: moved inwards, then made smaller, else dropped (loop 46; some hung over the street)."""
    roof = shapely.union_all(polys)
    for k in (1.0, 0.8, 0.6, 0.4):
        v = np.array(u)
        v[6] = max(u[6] * k, 0.9)
        for inset in (None, 0.75, 1.0, 1.25):
            if inset is not None:
                inner = roof.buffer(-inset * v[6])
                if inner.is_empty:
                    break
                p = shapely.ops.nearest_points(inner, shapely.Point(u[0], u[1]))[0]
                v[0], v[1] = p.x, p.y
            if roof.covers(unit_outline(v)):
                return v
    return None


def roof_rows(cells, blds, cfg):
    """Rooftop plant where the lidar saw it (loop 32): raised blobs of the roof relief in the surface codes, the largest per cell."""
    from scipy import ndimage as ndi
    from geo.ground import surface_cell
    rc, out = cfg["roof"], []
    keep = [b for b in blds if b["type"] not in ("residential", "structure") and b["h"] >= 3.5]
    if not keep:
        return out
    tree = shapely.STRtree([b["poly"] for b in keep])
    for q in cells:
        i, j = (int(v) for v in q.split("_"))
        code = surface_cell(i, j)
        if code is None:
            continue
        rel = np.where(code >> 5 == 2, (code & 31).astype(np.float32) - 16, 0) / 6
        lab, k = ndi.label(rel > rc["min_m"])
        rows = []
        for n, sl in enumerate(ndi.find_objects(lab), 1):
            yy, xx = np.nonzero(lab[sl] == n)
            if not rc["min_cells"] <= len(yy) <= rc["max_cells"]:
                continue
            c = np.cov(np.stack([xx, yy])) + np.eye(2) / 12
            val, vec = np.linalg.eigh(c)
            half = 1.732 * math.sqrt(val[1])
            if half > 9:  # parapets and walls
                continue
            rows.append([i * 500 + xx.mean() + sl[1].start + 0.5, j * 500 + yy.mean() + sl[0].start + 0.5, float(rel[sl][lab[sl] == n].max()), math.atan2(vec[1, 1], vec[0, 1]), half, len(yy)])
        rows = np.array(sorted(rows, key=lambda r: (-r[5] * r[2], r[0], r[1]))[:rc["per_cell"]]).reshape(-1, 6)
        at = tree.query(shapely.points(rows[:, 0], rows[:, 1]), predicate="within") if len(rows) else np.zeros((2, 0), int)
        top = {}
        for r, b in at.T:
            top[r] = max(top.get(r, -1e9), keep[b]["z0"] + keep[b]["h"])
        if top:
            r = np.array(sorted(top))
            a = np.stack([rows[r, 0], rows[r, 1], [top[k] for k in r], np.full(len(r), 5), rows[r, 3], np.clip(rows[r, 2] * 1.15, 1.0, 3.6), np.clip(rows[r, 4], 0.9, 8)], 1)
            out.append(np.array([v for v in (seat_unit(u, [keep[b]["poly"] for q2, b in at.T if q2 == k]) for u, k in zip(a, r)) if v is not None]).reshape(-1, 7))
    return out


def people_rows(tile, cfg):
    """Pedestrians standing on the pavements: dense along the Boulevard and under the canopy, sparse elsewhere."""
    from geo.pavement import strips
    c, s, (cx, cn) = cfg["people"], tile["size_m"] / 2, tile["center_en"]
    q = strips()
    m = q.mean(1)
    q = q[(np.abs(m[:, 0] - cx) <= s) & (np.abs(m[:, 1] - cn) <= s)]
    out = []
    if len(q):
        m = q.mean(1)
        east = np.interp(m[:, 1], *np.array(c["boulevard_ne"], float).T)  # the Boulevard's course: north -> east
        n = np.where(np.abs(m[:, 0] - east) < c["boulevard_half_m"], c["per_strip_busy"], c["per_strip"])
        for k in range(int(math.ceil(n.max()))):
            use = hash01(m[:, 0], m[:, 1], 20.0 + k) < n - k
            u, v = hash01(m[:, 0], m[:, 1], 30.0 + k)[:, None], 0.15 + 0.7 * hash01(m[:, 0], m[:, 1], 40.0 + k)[:, None]
            p = (q[:, 0] * (1 - u) + q[:, 1] * u) * (1 - v) + (q[:, 3] * (1 - u) + q[:, 2] * u) * v
            out.append(p[use])
    lm = next(x for x in load_json("data/landmarks.json")["landmarks"] if "vault" in x)
    x0, y0, x1, y1 = lm["vault"]["axis_en"]
    k = np.arange(c["canopy"], dtype=float)
    u, v = (k * 0.6180339887) % 1, hash01(k, k * 3.0, 50.0) - 0.5
    d = np.array([x1 - x0, y1 - y0])
    p = np.array([x0, y0]) + d * u[:, None] + np.array([-d[1], d[0]]) / np.hypot(*d) * (v * (lm["vault"]["width_m"] - 5))[:, None]
    under = len(out)
    out.append(p[(np.abs(p[:, 0] - cx) <= s) & (np.abs(p[:, 1] - cn) <= s)])
    kerb = [np.full(len(o), 0.0 if i == under else 0.15) for i, o in enumerate(out)]
    p, kerb = np.concatenate(out), np.concatenate(kerb)
    if not len(p):
        return []
    e, n = p.T
    return [np.stack([e, n, mesh_y(e, n) + kerb, np.full(len(p), 11), hash01(e, n, 60.0) * 2 * math.pi, 1.55 + 0.4 * hash01(e, n, 61.0), np.full(len(p), 0.3)], 1)]


def tile_props(tile, cells, blds, lamps):
    """Structured array of every prop in the tile, sorted by type then position (deterministic)."""
    cfg = load_json("data/props.json")
    s = tile["size_m"]
    w, north = tile["center_en"][0] - s / 2, tile["center_en"][1] + s / 2
    rows = tree_rows(cells, cfg) + lamp_rows(lamps, cfg) + roof_rows(cells, blds, cfg) + car_rows(cells, cfg) + stall_rows(cells, cfg) + lane_rows(tile) + (weed_rows(cells, cfg) if tile["kind"] == "hero" else [])
    a = np.concatenate(rows) if rows else np.zeros((0, 7))
    a = a[(a[:, 0] >= w) & (a[:, 0] < w + s) & (a[:, 1] <= north) & (a[:, 1] > north - s)]
    for e, n, r in landmark_zones():  # nothing grows inside a landmark or through the canopy
        a = a[np.hypot(a[:, 0] - e, a[:, 1] - n) > abs(r)] if len(a) else a
    people = people_rows(tile, cfg) if tile["kind"] == "hero" else []
    if people:
        p = people[0]
        a = np.concatenate([a, p[(p[:, 0] >= w) & (p[:, 0] < w + s) & (p[:, 1] <= north) & (p[:, 1] > north - s)]])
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
        out["s"] = shade(out["x"], out["z"])
    return out


def read_props(path, tile):
    """(east, y, north, type, yaw, h, r, shade) floats of a .props file (Blender and eval)."""
    with open(path, "rb") as f:
        a = unpack_props(f.read())
    s = tile["size_m"]
    w, north = tile["center"][0] - s / 2, -tile["center"][2] + s / 2
    return np.stack([w + a["x"] / 50.0, a["y"] / 10.0, north - a["z"] / 50.0, a["t"], a["yaw"] / 256.0 * 2 * math.pi, a["h"] / 5.0, a["r"] / 10.0, a["s"] / 255.0], 1)
