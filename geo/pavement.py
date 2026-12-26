"""Kerbs and pavements (loop 28, functions only): raised strips on both sides of the hero streets, from the measured road lines
(geo/roads.py), open at junctions, off where a building or another carriageway stands."""
from functools import lru_cache

import numpy as np
import shapely
from scipy.spatial import cKDTree

from geo.export import mesh_primitive
from geo.project import load_json
from geo.roads import normals, resample, road_lines
from geo.terrain import mesh_y


@lru_cache(maxsize=1)
def strips():
    """Every pavement piece as quads (n, 4, 2): inner start, inner end, outer end, outer start."""
    c = load_json("data/props.json")["pavement"]
    roads = [(k, w, resample(q, c["step_m"])) for k, w, q in road_lines() if k in (1, 2) and w >= c["min_road_m"]]
    roads = [r for r in roads if r[2] is not None and len(r[2]) > 2]
    ends = np.array([p for _, _, q in roads for p in (q[0], q[-1])])
    knots = cKDTree(ends[[len(n) >= 3 for n in cKDTree(ends).query_ball_point(ends, 14.0)]])
    pts, ids = np.concatenate([r[2] for r in roads]), np.concatenate([np.full(len(r[2]), i) for i, r in enumerate(roads)])
    half = np.concatenate([np.full(len(r[2]), r[1] / 2) for r in roads])
    tree, out = cKDTree(pts), []
    for i, (_, w, p) in enumerate(roads):
        nrm = normals(p)
        for side in (-1, 1):
            a = p + nrm * side * (w / 2 + 0.1)
            b = a + nrm * side * c["width_m"]
            d, near = tree.query((a + b) / 2, k=6)
            other = ((ids[near] != i) & (d < half[near] + 1.0)).any(1)  # would lie on another road
            ok = (knots.query(p)[0] > w / 2 + 9.0) & ~other
            ok = ok[:-1] & ok[1:]
            q = np.stack([a[:-1], a[1:], b[1:], b[:-1]], 1)[ok]
            out.append(q if side > 0 else q[:, [1, 0, 3, 2]])
    return np.concatenate(out)


def tile_strips(tile, blds):
    """The strips whose middle lies in the tile, without those that touch a building."""
    q = strips()
    m, s = q.mean(1), tile["size_m"] / 2
    q = q[(np.abs(m[:, 0] - tile["center_en"][0]) <= s) & (np.abs(m[:, 1] - tile["center_en"][1]) <= s)]
    if len(q) and blds:
        t = shapely.STRtree([b["poly"] for b in blds])
        hit = np.zeros(len(q), bool)
        hit[t.query(shapely.polygons(q), predicate="intersects")[0]] = True
        q = q[~hit]
    return q


def pavement_primitive(q, tile, material):
    """Raised strips with the ground texture's UVs (geo/ground.py paints the same strips into it): no draw call of their own."""
    if not len(q):
        return None
    c = load_json("data/props.json")["pavement"]
    y = mesh_y(q[..., 0], q[..., 1])
    top = np.stack([q[..., 0], y + c["kerb_m"], -q[..., 1]], -1)  # walking surface
    kerb = np.stack([top[:, 1], top[:, 0], top[:, 0], top[:, 1]], 1)  # face towards the road
    kerb[:, 2:, 1] -= c["kerb_m"] + 0.15
    n = np.cross(kerb[:, 1] - kerb[:, 0], kerb[:, 2] - kerb[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    pos = np.concatenate([top.reshape(-1, 3), kerb.reshape(-1, 3)])
    nrm = np.concatenate([np.tile([0.0, 1.0, 0.0], (len(q) * 4, 1)), np.repeat(n, 4, 0)])
    i = np.arange(len(q))[:, None] * 4
    up = i + np.array([0, 1, 2, 0, 2, 3])
    first = np.cross(top[0, 1] - top[0, 0], top[0, 2] - top[0, 0])[1]
    up = up if first > 0 else up[:, ::-1]
    uv = np.stack([(pos[:, 0] - tile["center_en"][0]) / tile["size_m"] + 0.5, 0.5 + (pos[:, 2] + tile["center_en"][1]) / tile["size_m"]], 1)  # the tile's lamp-light texture
    return mesh_primitive(pos, np.concatenate([up, i + len(q) * 4 + np.array([0, 1, 2, 0, 2, 3])]).ravel(), normals=nrm, uvs=np.clip(uv, 0, 1), material=material)
