"""Kerbs and pavements (loop 28, functions only): raised strips on both sides of the hero streets, from the measured road lines
(geo/roads.py), open at junctions, off where a building or another carriageway stands."""
import math
from functools import lru_cache

import numpy as np
import shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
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
    links = coo_matrix(knots.sparse_distance_matrix(knots, 28.0, output_type="coo_matrix"))
    junction = connected_components(links, directed=False)[1]  # the ends that meet at one crossing
    pts, ids = np.concatenate([r[2] for r in roads]), np.concatenate([np.full(len(r[2]), i) for i, r in enumerate(roads)])
    half = np.concatenate([np.full(len(r[2]), r[1] / 2) for r in roads])
    tree, out, tips = cKDTree(pts), [], []
    for i, (_, w, p) in enumerate(roads):
        nrm = normals(p)
        for side in (-1, 1):
            a = p + nrm * side * (w / 2 + 0.1)
            b = a + nrm * side * c["width_m"]
            d, near = tree.query((a + b) / 2, k=6)
            other = ((ids[near] != i) & (d < half[near] + 1.0)).any(1)  # would lie on another road
            far, knot = knots.query(p)
            ok = (far > w / 2 + 9.0) & ~other
            tips += [(int(junction[knot[k]]), a[k], b[k], (p[k] - p[j]) / np.linalg.norm(p[k] - p[j]), side * (k - j))
                     for j, k in zip(range(len(p) - 1), range(1, len(p))) if ok[k] and not ok[j] and far[j] < 40]
            tips += [(int(junction[knot[j]]), a[j], b[j], (p[j] - p[k]) / np.linalg.norm(p[j] - p[k]), side * (j - k))
                     for j, k in zip(range(len(p) - 1), range(1, len(p))) if ok[j] and not ok[k] and far[k] < 40]
            ok = ok[:-1] & ok[1:]
            q = np.stack([a[:-1], a[1:], b[1:], b[:-1]], 1)[ok]
            out.append(q if side > 0 else q[:, [1, 0, 3, 2]])
    return np.concatenate(out + corners(tips, tree, half))


def corners(tips, tree, half):
    """Pavement round the corners of junctions (loop 48). tips: (junction, kerb point, outer point, direction away from the junction, side) where a
    strip stops; the strip on the left of one arm runs in a curve to the strip on the right of the next arm."""
    at, out = {}, []
    for t in tips:
        at.setdefault(t[0], []).append(t)
    turn = lambda u, v: math.atan2(u[0] * v[1] - u[1] * v[0], float(u @ v)) % (2 * math.pi)  # noqa: E731
    for arms in at.values():
        left = [t for t in arms if (t[2] - t[1]) @ np.array([-t[3][1], t[3][0]]) > 0]
        right = [t for t in arms if (t[2] - t[1]) @ np.array([-t[3][1], t[3][0]]) < 0]
        for u in left:
            nxt = [(turn(u[3], v[3]), k) for k, v in enumerate(right) if 0.6 < turn(u[3], v[3]) < 2.6]
            if not nxt:
                continue
            v = right[min(nxt)[1]]
            if np.linalg.norm(u[1] - v[1]) > 45:
                continue
            f = np.linspace(0, 1, 4)[:, None]
            det = u[3][0] * v[3][1] - u[3][1] * v[3][0]
            line = []
            for k in (1, 2):  # kerb line, outer line: curves that leave each strip straight on
                w = v[k] - u[k]
                mid = u[k] + u[3] * (w[0] * v[3][1] - w[1] * v[3][0]) / det
                line.append((1 - f) ** 2 * u[k] + 2 * f * (1 - f) * mid + f ** 2 * v[k])
            a, b = line
            d, near = tree.query((a + b) / 2, k=1)
            if (d < half[near] * 0.8).any():
                continue
            q = np.stack([a[:-1], a[1:], b[1:], b[:-1]], 1)
            x = q - q[:, :1]
            area = (x[:, 1, 0] * x[:, 2, 1] - x[:, 1, 1] * x[:, 2, 0]) + (x[:, 2, 0] * x[:, 3, 1] - x[:, 2, 1] * x[:, 3, 0])
            out.append(np.where((area > 0)[:, None, None], q, q[:, [1, 0, 3, 2]]))
    return out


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
