"""Traffic lanes (loop 24, functions only): the joined road lines (geo/roads.py chains) split into driving lanes, right-hand traffic, on the
terrain mesh -> web/tiles/traffic.json, read by web/traffic.js and blender/traffic.py. Cars are placed by one formula in both:
position(k, t) = (k + jitter(k)) * gap + speed * t, modulo the lane length."""
import json

import numpy as np
from scipy.spatial import cKDTree

from geo.project import load_json
from geo.roads import chains, normals, resample
from geo.terrain import mesh_y


def lanes():
    t, lane_m = load_json("data/traffic.json"), load_json("data/props.json")["lanes"]["lane_m"]
    roads = [(c, w, resample(p, t["step_m"])) for c, w, p in chains() if str(c) in t["classes"] and w >= t["min_width_m"][str(c)]]
    roads = [(c, w, p) for c, w, p in roads if p is not None and len(p) * t["step_m"] >= t["min_chain_m"]]
    main = [k for k, r in enumerate(roads) if r[0] <= 1]
    pts, ids = np.concatenate([roads[k][2] for k in main]), np.concatenate([np.full(len(roads[k][2]), k) for k in main])
    tree, out = cKDTree(pts), []
    for k, (c, w, p) in enumerate(roads):
        side = 0.0  # where the other carriageway lies: + left of the digitised direction
        if c <= 1:
            nrm = normals(p)
            for q in range(0, len(p), 5):
                for m in tree.query_ball_point(p[q], 36.0):
                    v = pts[m] - p[q]
                    if ids[m] != k and np.hypot(*v) > 7 and abs(v @ nrm[q]) > 0.8 * np.hypot(*v):
                        side += np.sign(v @ nrm[q])
        if c == 0 or abs(side) > 2:  # one carriageway: right-hand traffic keeps the other one on the left
            p = p if side >= 0 else p[::-1]
            n = max(1, int(round((w - 1.0) / lane_m)))
            rows = [((s - (n - 1) / 2) * lane_m, p) for s in range(n)]
        else:
            n = max(1, int(round((w / 2 - 0.6) / lane_m)))
            rows = [(-(s + 0.5) * lane_m, q) for q in (p, p[::-1]) for s in range(n)]  # right of the centre line, both ways
        for off, q in rows:
            z = q + normals(q) * off
            out.append((c, z))
    return out


def write_traffic(path):
    """Points as decimetres [x, y, z] in scene axes, delta coded, every step_m metres."""
    t, out, km = load_json("data/traffic.json"), [], 0.0
    for c, p in lanes():
        d = np.round(np.stack([p[:, 0], mesh_y(p[:, 0], p[:, 1]), -p[:, 1]], 1) * 10).astype(int)
        out.append([c] + np.concatenate([d[:1], np.diff(d, axis=0)]).ravel().tolist())
        km += (len(p) - 1) * t["step_m"] / 1000
    with open(path, "w") as f:
        json.dump({**{k: v for k, v in t.items() if k != "_note"}, "lanes": out}, f, separators=(",", ":"))
    return {"lanes": len(out), "lane_km": round(km, 1)}
