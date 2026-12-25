"""Night flyover (loop 25, functions only): data/splines.json keys -> evenly spaced camera and look-at samples for the viewer's tour, the
streaming test and the Cycles cinematic. The path is lifted where a lidar building comes closer than clear_m."""
import numpy as np
from scipy import ndimage as ndi

from geo.project import load_json


def catmull(p, per=60):
    """Closed Catmull-Rom through p, `per` points per segment."""
    n, s = len(p), np.linspace(0, 1, per, endpoint=False)[:, None]
    out = []
    for i in range(n):
        a, b, c, d = p[i - 1], p[i], p[(i + 1) % n], p[(i + 2) % n]
        out.append(0.5 * (2 * b + (c - a) * s + (2 * a - 5 * b + 4 * c - d) * s ** 2 + (3 * b - a - 3 * c + d) * s ** 3))
    return np.concatenate(out)


def lift(pos, clear):
    """Raise the path over building tops within `clear` metres of it, smoothly."""
    import shapely
    from geo.buildings import load_cells, tile_buildings
    cells = {f"{int(np.floor(x / 500)) + a}_{int(np.floor(-z / 500)) + b}" for x, _, z in pos for a in (-1, 0, 1) for b in (-1, 0, 1)}
    blds = [b for c in sorted(cells & set(load_cells())) for b in tile_buildings([c])]
    tops, tree = np.array([b["z0"] + b["h"] for b in blds]), shapely.STRtree([b["poly"] for b in blds])
    need = np.full(len(pos), -np.inf)
    q, t = tree.query(shapely.points(pos[:, 0], -pos[:, 2]), predicate="dwithin", distance=clear)
    np.maximum.at(need, q, tops[t] + clear)
    up = np.maximum(need - pos[:, 1], 0)
    up = ndi.maximum_filter1d(up, 15, mode="wrap")
    return pos + np.stack([0 * up, ndi.gaussian_filter1d(up, 5, mode="wrap"), 0 * up], 1), float(np.max(up))


def build_tour():
    t = load_json("data/splines.json")["tour"]
    k = np.array(t["keys"], float)
    both = catmull(k.reshape(len(k), 6))
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.concatenate([both, both[:1]]), axis=0)[:, :3], axis=1))])
    u = np.arange(t["samples"]) / t["samples"] * s[-1]
    ext = np.concatenate([both, both[:1]])
    p = np.stack([np.interp(u, s, ext[:, c]) for c in range(6)], 1)
    pos, up = lift(p[:, :3], t["clear_m"])
    look = ndi.gaussian_filter1d(p[:, 3:], 4, axis=0, mode="wrap")
    return {**{k: v for k, v in t.items() if k not in ("keys", "samples")}, "points": np.round(pos, 1).tolist(), "looks": np.round(look, 1).tolist(),
            "length_m": round(float(s[-1])), "lifted_m": round(up, 1)}
