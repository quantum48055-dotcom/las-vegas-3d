"""Independent look at the tower heights (loop 48, one-off, functions only): the highest laser returns over each published tower, straight from
the 1 m raster of geo/lidar_fetch.py, before any building was made -> data/lidar/tower_tops.json, which eval/run_eval.py compares with the
published heights and with the built city. Run: python3 -m geo.tower_tops"""
import json
import os

import numpy as np
import shapely
from scipy import ndimage as ndi

from geo.project import ROOT, load_json

OUT = os.path.join(ROOT, "data", "lidar", "tower_tops.json")


def towers():
    """Footprint of every published resort tower: all its building parts, crowns left out."""
    from geo.buildings import load_cells, tile_buildings, tower_overrides
    out = {}
    for b in tile_buildings(sorted({k for k, _ in tower_overrides()} & set(load_cells()))):
        if b.get("landmark"):
            out.setdefault(b["landmark"], []).append(b)
    return out


def tops(parts, dsm, ground, ext):
    """Height of the highest 5 x 5 m patch of the tower of which three quarters lie at or above it, over the lowest ground around: a crown or
    a machine room counts, a bird, a mast or a stray return does not."""
    poly = shapely.union_all([b["poly"] for b in parts]).buffer(3)
    x0, y0, x1, y1 = (int(v) for v in poly.buffer(60).bounds)
    i0, j0 = int(x0 - ext[0]), int(y0 - ext[1])
    d, g = dsm[j0:j0 + y1 - y0, i0:i0 + x1 - x0], ground[j0:j0 + y1 - y0, i0:i0 + x1 - x0]
    X, Y = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
    level = ndi.rank_filter(np.where(np.isfinite(d), d, -1e3), 6, size=5)
    return {"laser_top_m": round(float(level[shapely.contains_xy(poly, X, Y)].max()) - float(np.nanpercentile(g, 10)), 1)}


def main():
    z = np.load(os.path.join(ROOT, "build", "lidar", "aoi_1m.npz"))
    dsm, ground, ext = z["dsm"], z["ground"], z["extent"]
    pub = {x["id"]: x["height_m"] for x in load_json("data/landmarks.json")["landmarks"]}
    out = {k: {"published_m": pub[k], **tops(v, dsm, ground, ext)} for k, v in sorted(towers().items())}
    json.dump({"_note": __doc__.split("\n")[0], "towers": out}, open(OUT, "w"), indent=1)
    for k, v in out.items():
        print(k, v, round(100 * (v["laser_top_m"] / v["published_m"] - 1), 1), "%")


if __name__ == "__main__":
    main()
