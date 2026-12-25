"""Road centrelines on the lidar ground (loop 23, functions only): data/roads.json.gz (National Map) shifted onto the asphalt the lidar
sees, with a measured width, -> data/road_lines.json.gz; lane paint instances for geo/props.py. Snap run: python3 -m geo.roads"""
import gzip
import json
import math
import os
from functools import lru_cache

import numpy as np
from scipy import ndimage as ndi

from geo.ground import CELL, surface_cell
from geo.project import ROOT, load_json

RAW, SNAPPED = (os.path.join(ROOT, "data", f) for f in ("roads.json.gz", "road_lines.json.gz"))
STEP, REACH = 6.0, 22


def tone_mosaic():
    """(smoothed lidar tone at 1 m, origin e, origin n) over every surface cell; roofs, trees and water read bright."""
    import glob
    keys = [tuple(int(v) for v in os.path.basename(p)[:-5].split("_")) for p in glob.glob(os.path.join(ROOT, "data", "lidar", "surface", "*.webp"))]
    i0, j0 = min(k[0] for k in keys), min(k[1] for k in keys)
    out = np.full(((max(k[1] for k in keys) - j0 + 1) * CELL, (max(k[0] for k in keys) - i0 + 1) * CELL), 255, np.uint8)  # 255: no lidar tile here
    for i, j in keys:
        c = surface_cell(i, j)
        t = np.where((c >> 5 == 0) | (c >> 5 == 4), c & 31, 31).astype(np.float32)
        out[(j - j0) * CELL:(j - j0 + 1) * CELL, (i - i0) * CELL:(i - i0 + 1) * CELL] = ndi.uniform_filter(t, 3)
    return out, i0 * CELL, j0 * CELL


def resample(p, step=STEP):
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    if s[-1] < 1:
        return None
    t = np.linspace(0, s[-1], max(2, int(round(s[-1] / step)) + 1))
    return np.stack([np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])], 1)


def normals(p):
    d = np.gradient(p, axis=0)
    d /= np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-6)[:, None]
    return np.stack([-d[:, 1], d[:, 0]], 1)


def snap(p, mosaic, limit):
    """(shifted points, width, median shift, points within 3 m of asphalt before the shift, points over lidar tiles) from cross profiles of the tone."""
    tone, e0, n0 = mosaic
    nrm, off = normals(p), np.arange(-REACH, REACH + 1)
    q = p[:, None] + nrm[:, None] * off[None, :, None]
    y, x = np.clip((q[..., 1] - n0).astype(int), 0, tone.shape[0] - 1), np.clip((q[..., 0] - e0).astype(int), 0, tone.shape[1] - 1)
    v = tone[y, x]
    dark, seen = v < limit, (v < 255)[:, REACH]
    near = np.abs(off) <= 9
    shift, width = np.full(len(p), np.nan), np.full(len(p), np.nan)
    for k, row in enumerate(dark):
        cand = np.flatnonzero(row & near)
        if not len(cand):
            continue
        a = b = cand[np.argmin(np.abs(off[cand]))]
        while a > 0 and row[max(0, a - 1):a].any():
            a -= 1
        while b < len(off) - 1 and row[b + 1:b + 2].any():
            b += 1
        if b - a >= 3:
            shift[k], width[k] = (off[a] + off[b]) / 2, b - a + 1
    ok = ~np.isnan(shift)
    if ok.sum() < 2:
        return p, 0.0, 0.0, 0, int(seen.sum())
    w = float(np.median(width[ok]))
    good = ok & (np.abs(width - w) < 0.35 * w + 1.5)  # junctions and parking aprons widen the profile: leave them out
    good = good if good.sum() >= 2 else ok
    k = np.arange(len(p))
    s = ndi.uniform_filter1d(ndi.median_filter(np.interp(k, k[good], shift[good]), 9, mode="nearest"), 7, mode="nearest")
    s = np.clip(s, -9, 9)
    return p + nrm * s[:, None], w, float(np.median(np.abs(shift[good]))), int((dark[:, REACH - 3:REACH + 4].any(1) & seen).sum()), int(seen.sum())


def decode(seg):
    return seg[0], np.cumsum(np.asarray(seg[1:], float).reshape(-1, 2), 0) / 10.0


@lru_cache(maxsize=1)
def road_lines():
    """[(class, width m, points (n, 2))] on the lidar asphalt."""
    if not os.path.exists(SNAPPED):
        return []
    with gzip.open(SNAPPED, "rt") as f:
        return [(s[0], s[1] / 10.0, np.cumsum(np.asarray(s[2:], float).reshape(-1, 2), 0) / 10.0) for s in json.load(f)["segments"]]


@lru_cache(maxsize=1)
def lane_paint():
    """Every lane marking of the area as (east, north, kind, yaw, half length): kind 7 dash, 8 white line, 9 double yellow."""
    from scipy.spatial import cKDTree
    c = load_json("data/props.json")["lanes"]
    roads = [r for r in road_lines() if r[0] <= 2 and len(r[2]) > 1]
    ends = np.array([p for _, _, q in roads for p in (q[0], q[-1])])
    if not len(ends):
        return np.zeros((0, 5))
    tree = cKDTree(ends)
    knots = ends[[len(n) >= 3 for n in tree.query_ball_point(ends, 14.0)]]
    knots = cKDTree(knots) if len(knots) else None
    main = [(k, q) for k, (cl, _, q) in enumerate(roads) if cl <= 1]
    mid = np.concatenate([q for _, q in main])
    mid_id = np.concatenate([np.full(len(q), k) for k, q in main])
    mids = cKDTree(mid)
    out = []
    for k, (cl, w, q) in enumerate(roads):
        if w < 9.5 or (cl == 2 and w < 12):
            continue
        p = resample(q, c["dash_every_m"])
        if p is None or len(p) < 3:
            continue
        nrm = normals(p)
        yaw = np.arctan2(-nrm[:, 0], nrm[:, 1])
        near = mids.query_ball_point(p[len(p) // 2], 34.0)
        divided = cl == 0 or (cl == 1 and any(mid_id[m] != k and np.hypot(*(mid[m] - p[len(p) // 2])) > 8 for m in near))
        rows = []
        if divided:
            n = max(1, int(round((w - 1.0) / c["lane_m"])))
            rows += [((s - n / 2) * c["lane_m"], 7, c["dash_m"] / 2) for s in range(1, n)]
            rows += [(s * n / 2 * c["lane_m"], 8, c["dash_every_m"] / 2) for s in (-1, 1)] if cl == 0 else []
        else:
            n = max(1, int(round((w / 2 - 0.6) / c["lane_m"])))
            rows += [(0.0, 9, c["dash_every_m"] / 2)] + [(s * m * c["lane_m"], 7, c["dash_m"] / 2) for m in range(1, n) for s in (-1, 1)]
        clear = np.ones(len(p), bool) if knots is None else knots.query(p)[0] > c["junction_m"]
        for off, kind, half in rows:
            x = p[clear] + nrm[clear] * off
            out.append(np.stack([x[:, 0], x[:, 1], np.full(len(x), kind), yaw[clear], np.full(len(x), half)], 1))
    return np.concatenate(out) if out else np.zeros((0, 5))


def main():
    with gzip.open(RAW, "rt") as f:
        segs = json.load(f)["segments"]
    mosaic, limit = tone_mosaic(), load_json("data/ground.json")["asphalt_tone"] + 1.5
    out, st = [], []
    for seg in segs:
        c, p = decode(seg)
        p = resample(p)
        if p is None:
            continue
        p, w, moved, on, seen = snap(p, mosaic, limit)
        d = np.round(p * 10).astype(int)
        keep = np.r_[np.arange(0, len(d) - 1, 2), len(d) - 1]
        d = d[keep]
        out.append([c, int(round(w * 10))] + np.concatenate([d[:1], np.diff(d, axis=0)]).ravel().tolist())
        st.append((c, w, moved, on, seen))
    a = np.array(st)
    n = np.maximum(a[:, 4], 0)
    stats = {"on_asphalt_pct": round(100 * float(a[:, 3].sum() / n.sum()), 2), "median_offset_m": round(float(np.median(a[a[:, 1] > 0, 2])), 2),
             "length_km": round(float(n.sum() * STEP / 1000), 1), "median_width_m": [round(float(np.median(a[(a[:, 0] == c) & (a[:, 1] > 0), 1])), 1) for c in range(5)]}
    blob = json.dumps({"_note": "data/roads.json.gz moved onto the lidar asphalt (geo/roads.py): [class, width dm, x, y, dx, dy, ...] local decimetres.", "stats": stats, "segments": out}, separators=(",", ":")).encode()
    with open(SNAPPED, "wb") as f:
        f.write(gzip.compress(blob, 9, mtime=0))
    print(json.dumps(stats), round(os.path.getsize(SNAPPED) / 1e6, 2))


if __name__ == "__main__":
    main()
