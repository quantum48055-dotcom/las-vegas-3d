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


def chains():
    """Road lines joined through junctions: at every shared raw endpoint the two straightest segments of one class become one line, so
    traffic does not end at each crossing. [(class, width, points)]"""
    lines = road_lines()
    with gzip.open(RAW, "rt") as f:
        raw = [decode(s) for s in json.load(f)["segments"]]
    raw = [(c, p) for c, p in raw if resample(p) is not None]
    ends = {}
    for k, (c, p) in enumerate(raw):
        for side, q, t in ((0, p[0], p[min(1, len(p) - 1)] - p[0]), (1, p[-1], p[max(0, len(p) - 2)] - p[-1])):
            ends.setdefault((c, round(q[0], 1), round(q[1], 1)), []).append((k, side, t / max(np.hypot(*t), 1e-6)))
    link = {}
    for key in sorted(ends):
        e = ends[key]
        pairs = sorted((float(a[2] @ b[2]), a[0], a[1], b[0], b[1]) for x, a in enumerate(e) for b in e[x + 1:] if a[0] != b[0])
        for dot, ka, sa, kb, sb in pairs:
            if dot < -0.8 and (ka, sa) not in link and (kb, sb) not in link:
                link[(ka, sa)], link[(kb, sb)] = (kb, sb), (ka, sa)
    out, done = [], set()
    for start in range(len(raw)):
        if start in done:
            continue
        k, side, seen = start, 0, {start}
        while (k, side) in link and link[(k, side)][0] not in seen:  # walk back to the chain's first segment
            k, side = link[(k, side)]
            side = 1 - side
            seen.add(k)
        run, side = [], side
        while k not in done:
            done.add(k)
            p = lines[k][2]
            run.append((lines[k][1] * len(p), len(p), p if side == 0 else p[::-1]))
            nxt = link.get((k, 1 - side))
            if nxt is None:
                break
            k, side = nxt
        pts = np.concatenate([r[2] for r in run])
        keep = np.r_[True, np.hypot(*np.diff(pts, axis=0).T) > 0.5]
        out.append((raw[start][0], sum(r[0] for r in run) / sum(r[1] for r in run), pts[keep]))
    return out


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
    if knots is not None:
        zebra = crossings(roads, knots, c["zebra"])
        bars = np.concatenate([q[q[:, 2] == 12] for q in zebra] or [np.zeros((0, 5))])
        if len(bars) and out:  # lane marks end at the stop line (loop 50)
            a = np.concatenate(out)
            along = np.stack([np.cos(a[:, 3]), np.sin(a[:, 3])], 1) * a[:, 4:]
            near = np.min([cKDTree(bars[:, :2]).query(a[:, :2] + along * f)[0] for f in np.linspace(-1, 1, 7)], axis=0)
            out = [a[near > c["zebra"]["clear_m"]]]
        out += zebra
    return np.concatenate(out) if out else np.zeros((0, 5))


def crossings(roads, knots, z):
    """Zebra bars (kind 12) and a stop line (a long dash, kind 7) where a wide road reaches a junction (loop 47)."""
    from scipy.spatial import cKDTree
    main, out = cKDTree(np.array([p for cl, _, q in roads if cl == 1 for p in (q[0], q[-1])])), []
    mids = [resample(q, 4.0) for _, _, q in roads]
    mids = [np.asarray(q, float) if m is None else m for m, (_, _, q) in zip(mids, roads)]
    every, owner = cKDTree(np.concatenate(mids)), np.concatenate([np.full(len(m), k) for k, m in enumerate(mids)])
    half = np.concatenate([np.full(len(m), r[1] / 2) for m, r in zip(mids, roads)])

    def free(xy, k):
        """Points that lie on no other road."""
        d, i = every.query(xy, k=24, distance_upper_bound=20)
        i = np.minimum(i, len(owner) - 1)
        return ~((owner[i] != k) & (d < half[i] - 1.0)).any(1)
    placed = []
    for k, (cl, w, q) in enumerate(roads):
        if cl not in (1, 2) or w < z["min_road_m"]:
            continue
        for p in (np.asarray(q, float), np.asarray(q, float)[::-1]):
            if knots.query(p[0])[0] > 14 or main.query(p[0])[0] > 14:  # signals stand where a main street is involved
                continue
            s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
            if s[-1] < 2.5 * z["from_junction_m"]:
                continue
            at = lambda d: np.array([np.interp(d, s, p[:, 0]), np.interp(d, s, p[:, 1])])  # noqa: E731
            off, bars = np.arange(-w / 2 + 0.6, w / 2 - 0.5, z["every_m"]), None
            for far in np.arange(z["from_junction_m"], min(0.45 * s[-1], 46), 4.0):  # the first place outside every other road
                a, b = at(far), at(far + 4)
                d = (b - a) / max(np.hypot(*(b - a)), 1e-6)
                n, yaw = np.array([-d[1], d[0]]), np.arctan2(d[1], d[0])
                x = a + off[:, None] * n
                if free(np.concatenate([x, b[None] + d * 3]), k).all():
                    bars = x
                    break
            if bars is None or (placed and cKDTree(np.concatenate(placed)).query(bars)[0].min() < 4.5):  # none, or over an earlier crossing
                continue
            placed.append(bars)
            out.append(np.stack([bars[:, 0], bars[:, 1], np.full(len(off), 12), np.full(len(off), yaw), np.full(len(off), z["bar_m"] / 2)], 1))
            stop = b + d * 1.2 - n * w / 4  # right-hand traffic: the half that drives towards the junction
            out.append(np.array([[stop[0], stop[1], 7, yaw + np.pi / 2, w / 4 - 0.4]]))
    return out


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
