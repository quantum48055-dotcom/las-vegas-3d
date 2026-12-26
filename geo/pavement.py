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


def strips():
    return strips_and_tips()[0]


@lru_cache(maxsize=1)
def strips_and_tips():
    """Every pavement piece as quads (n, 4, 2): inner start, inner end, outer end, outer start; and the points where the strips stop."""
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
    bends = corners(tips, tree, half)
    return np.concatenate(out + bends + noses(tips)), tips, bends


@lru_cache(maxsize=1)
def crossings():
    """The paved inside of every junction: the hull of the points where its kerbs stop, less the ground behind its corners (geo/ground.py greys it)."""
    at = {}
    _, tips, bends = strips_and_tips()
    for t in tips:
        at.setdefault(t[0], []).append(t[1])
    hulls = [shapely.convex_hull(shapely.multipoints(np.array(v))) for v in at.values() if len(v) > 2]
    hulls = [h for h in hulls if h.geom_type == "Polygon" and max(h.bounds[2] - h.bounds[0], h.bounds[3] - h.bounds[1]) < 90]
    behind = [shapely.convex_hull(shapely.multipoints(q[:, 2:].reshape(-1, 2))) for q in bends]
    tree = shapely.STRtree(behind)
    cut = [h.difference(shapely.union_all([behind[k] for k in tree.query(h)])) for h in hulls]
    return [np.array(g.exterior.coords) for h in cut for g in getattr(h, "geoms", [h]) if g.geom_type == "Polygon" and g.area > 60]


@lru_cache(maxsize=1)
def pavement_tree():
    """KD-tree and middles of all pavement pieces."""
    mid = strips().mean(1)
    return cKDTree(mid), mid


@lru_cache(maxsize=1)
def crossing_shape():
    shape = shapely.union_all([shapely.make_valid(shapely.Polygon(h)) for h in crossings()])
    shapely.prepare(shape)
    return shape


def inside_crossing(p):
    return shapely.contains_xy(crossing_shape(), p[:, 0], p[:, 1])


def noses(tips):
    """Round heads of the medians: from the inner kerb of one carriageway to the inner kerb of the other (loop 49)."""
    out = []
    for k, u in enumerate(tips):
        if (u[2] - u[1]) @ np.array([-u[3][1], u[3][0]]) < 0:
            continue
        near = [v for v in tips if v[0] == u[0] and (v[2] - v[1]) @ np.array([-v[3][1], v[3][0]]) < 0 and u[3] @ v[3] > 0.9
                and 1.0 < (v[1] - u[1]) @ np.array([-u[3][1], u[3][0]]) < 22 and abs((v[1] - u[1]) @ u[3]) < 12]
        if not near:
            continue
        v = min(near, key=lambda v: float(np.linalg.norm(v[1] - u[1])))
        t = np.linspace(0, math.pi, 7)[:, None]
        mid, r, fwd = (u[1] + v[1]) / 2, (u[1] - v[1]) / 2, -(u[3] + v[3]) / 2
        a = mid + r * np.cos(t) + fwd * np.sin(t) * min(float(np.linalg.norm(r)), 5.0)
        out.append(np.stack([a[:-1], a[1:], mid + (a[1:] - mid) * 0.05, mid + (a[:-1] - mid) * 0.05], 1)[:, [1, 0, 3, 2]])
    return out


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
            nxt = [(turn(u[3], v[3]), k) for k, v in enumerate(right) if 0.6 < turn(u[3], v[3]) < 3.8]
            if not nxt:
                continue
            v = min((right[k] for t, k in nxt if t < min(nxt)[0] + 0.5), key=lambda v: float(np.linalg.norm(u[1] - v[1])))  # of a dual carriageway the near side
            gap, through = np.linalg.norm(u[1] - v[1]), turn(u[3], v[3]) > 2.6  # through: the side of a junction where no street leaves
            if gap > (75 if through else 45):
                continue
            f = np.linspace(0, 1, max(4, int(gap / 5) + 1) if through else 4)[:, None]
            det = u[3][0] * v[3][1] - u[3][1] * v[3][0]
            line = []
            for k in (1, 2):  # kerb line, outer line: curves that leave each strip straight on
                w = v[k] - u[k]
                mid = u[k] + (w / 2 if through else u[3] * (w[0] * v[3][1] - w[1] * v[3][0]) / det)
                line.append((1 - f) ** 2 * u[k] + 2 * f * (1 - f) * mid + f ** 2 * v[k])
            a, b = line
            d, near = tree.query((a + b) / 2, k=1)
            if (d < (6.5 if through else half[near] * 0.8)).any():  # a street crosses here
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
    out = top[:, [3, 2]] - top[:, [0, 1]]
    out = out * [1, 0, 1] / np.maximum(np.linalg.norm(out * [1, 0, 1], axis=2), 1e-6)[..., None] * 0.6 - [0, c["kerb_m"] + 0.05, 0]
    bank = np.concatenate([top[:, [3, 2]], top[:, [2, 3]] + out[:, ::-1]], 1)  # the ground rises to the back of the pavement: nobody looks under it (loop 50)
    pos = np.concatenate([top.reshape(-1, 3), kerb.reshape(-1, 3), bank.reshape(-1, 3)])
    nrm = np.concatenate([np.tile([0.0, 1.0, 0.0], (len(q) * 4, 1)), np.repeat(n, 4, 0), np.tile([0.0, 1.0, 0.0], (len(q) * 4, 1))])
    i = np.arange(len(q))[:, None] * 4
    up = i + np.array([0, 1, 2, 0, 2, 3])
    first = np.cross(top[0, 1] - top[0, 0], top[0, 2] - top[0, 0])[1]
    up = up if first > 0 else up[:, ::-1]
    turn = [0, 1, 2, 0, 2, 3] if np.cross(bank[0, 1] - bank[0, 0], bank[0, 2] - bank[0, 0])[1] > 0 else [2, 1, 0, 3, 2, 0]
    at = pos.copy()  # where the texture is read: the kerb face darkens towards the gutter, else nobody sees it from street level (loop 49)
    at[len(q) * 4:len(q) * 8] += np.repeat(n, 4, 0) * [1, 0, 1] * np.tile([0.5, 0.5, 1.4, 1.4], len(q))[:, None]
    uv = np.stack([(at[:, 0] - tile["center_en"][0]) / tile["size_m"] + 0.5, 0.5 + (at[:, 2] + tile["center_en"][1]) / tile["size_m"]], 1)  # the tile's lamp-light texture
    return mesh_primitive(pos, np.concatenate([up, i + len(q) * 4 + np.array([0, 1, 2, 0, 2, 3]), i + len(q) * 8 + np.array(turn)]).ravel(), normals=nrm, uvs=np.clip(uv, 0, 1), material=material)
