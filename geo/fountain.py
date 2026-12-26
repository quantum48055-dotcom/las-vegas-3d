"""Water show on the lake (loop 30, functions only): the jets of data/fountain.json as rows for the manifest, and the height function."""
import numpy as np

from geo.project import load_json


def jets(cfg):
    """[x, y, z, group, u (0..1 along its group), r (0..1 distance from the show's middle), height, width] per jet, scene axes."""
    mid, out = np.array(cfg["groups"][0]["c"], float), []
    for g, q in enumerate(cfg["groups"]):
        if q["kind"] == "ring":
            u = np.arange(q["n"]) / q["n"]
            p = np.array(q["c"]) + np.stack([q["rx"] * np.cos(2 * np.pi * u), q["ry"] * np.sin(2 * np.pi * u)], 1)
        else:
            u = np.arange(q["n"]) / (q["n"] - 1)
            a, b = np.array(q["from"], float), np.array(q["to"], float)
            d = b - a
            side = np.array([-d[1], d[0]]) / np.hypot(*d)
            p = a + d * u[:, None] + side * (np.sin(np.pi * u) * q["bow"])[:, None]
        r = np.minimum(np.hypot(*(p - mid).T) / 150, 1)
        out += [[round(float(v), 3) for v in (x, cfg["level_y"], -y, g, uu, rr, q["height_m"], q["width_m"])] for (x, y), uu, rr in zip(p, u, r)]
    return out


def lake_outline(cfg):
    """Shore line [[east, north] ...] of the lidar water body in cfg['lake_window'], smoothed to about 1 m."""
    import rasterio.features
    from affine import Affine
    from scipy import ndimage as ndi
    from shapely.geometry import shape
    from geo.ground import surface_window
    e0, n0, s = cfg["lake_window"]
    m = surface_window(e0, n0, s, 0) >> 5 == 1
    lab, _ = ndi.label(m)
    size = np.bincount(lab.ravel())
    size[0] = 0
    m = ndi.binary_opening(ndi.binary_closing(lab == size.argmax(), np.ones((9, 9))), np.ones((7, 7)))
    g = max((shape(g) for g, _ in rasterio.features.shapes(m.astype(np.uint8), mask=m, transform=Affine(1, 0, e0, 0, 1, n0))), key=lambda g: g.area)
    return [[round(float(x), 1), round(float(y), 1)] for x, y in g.buffer(3).buffer(-3).simplify(1.2).exterior.coords[:-1]]


def height(j, t, cfg):
    """Height share (0..1) of jet rows j [n, 8] at time t. The same expression stands in web/fountain.js."""
    i, u, r = np.arange(len(j)), j[:, 4], j[:, 5]
    tau, m = 2 * np.pi, cfg["move_s"]
    moves = np.stack([
        0.25 + 0.75 * np.maximum(0, np.sin(tau * (2 * u - t / 5))) ** 2,                       # a wave runs along every line
        0.12 + 0.88 * np.exp(-((r - (t / 4 - np.floor(t / 4)) * 1.3) ** 2) / 0.02),              # rings open from the middle
        0.2 + 0.8 * (0.5 + 0.5 * np.sin(tau * t / 3.5 + np.pi * (i % 2))) ** 1.5,               # neighbours answer each other
        0.72 + 0.28 * np.sin(tau * (3 * u + t / 2.2))])                                          # everything up
    k = int(np.floor(t / m)) % 4
    w = np.clip((t / m - np.floor(t / m)) * m / cfg["fade_s"], 0, 1)
    w = w * w * (3 - 2 * w)
    return moves[(k + 3) % 4] * (1 - w) + moves[k] * w


def lean(j, t, cfg):
    """Swing of the jets' tops as a share of their height; the same expression stands in web/fountain_height.js."""
    g = j[:, 3].astype(int)
    return np.array(cfg["lean"])[g] * np.sin(2 * np.pi * (t / cfg["lean_s"] + np.array(cfg["lean_waves"])[g] * j[:, 4]))


def manifest_entry():
    cfg = load_json("data/fountain.json")
    return {k: cfg[k] for k in ("move_s", "fade_s", "color", "glow", "day", "far_m", "mirror_m", "mirror_near_m", "water", "lean", "lean_s", "lean_waves")} | {"jets": jets(cfg), "lake": lake_outline(cfg), "lake_y": cfg["level_y"] + cfg["lake_lift_m"]}
