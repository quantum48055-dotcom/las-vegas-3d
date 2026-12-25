"""Real massing from USGS 3DEP lidar (public domain): build/lidar/aoi_1m.npz (geo/lidar_fetch.py) -> compact committed
features in data/lidar/ (functions only, deterministic).

buildings.json.gz: {"cells": {"<i>_<j>": [[z0, h, kind, [x0, y0, dx, dy, ...], [hole, ...]], ...]}} per 500 m cell (cell of the polygon's
representative point), integer decimetres relative to the cell's south-west corner; z0 = ground (m above datum, decimetres),
h = height above ground (decimetres); kind 0 building, 1 thin structure (walkway, elevated track, canopy). One polygon per roof level: a podium with a tower gives two polygons.

With --surface it also writes surface/<i>_<j>.webp (ground surface codes) and trees.json.gz.

Steps: ground raster filled under buildings -> height above ground -> noise, tree and wire removal -> roof levels
(connected areas of similar height) -> polygons simplified to ~1 m. Run: python3 -m geo.lidar_features (~2 min)
"""
import gzip
import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy import ndimage as ndi

from geo.project import ROOT, load_json

RASTER = os.path.join(ROOT, "build", "lidar", "aoi_1m.npz")
OUT_DIR = os.path.join(ROOT, "data", "lidar")
P = {"min_h": 2.6, "min_area": 45, "level_step": 2.2, "min_level_area": 60, "simplify_m": 1.1, "veg_multi": 0.45, "cell": 500, "pad": 120}


def load_raster():
    z = np.load(RASTER)
    return {k: z[k] for k in z.files}


def fill_nearest(a, mask, max_d=None):
    """Fill cells where mask is True from the nearest unmasked cell."""
    d, (iy, ix) = ndi.distance_transform_edt(mask, return_indices=True)
    out = a[iy, ix]
    if max_d is not None:
        out = np.where(mask & (d > max_d), np.nan, out)
    return out


def ground_model(r):
    """Bare-earth raster without holes: lidar ground cells, gaps filled by a normalised blur of the ground around them."""
    g = r["ground"]
    ok = np.isfinite(g)
    base = np.where(ok, g, 0.0).astype(np.float64)
    out = np.where(ok, g, np.nan)
    if not ok.any():
        return np.full(g.shape, np.nan, np.float32)
    for s in (2, 6, 18, 54):
        need = ~np.isfinite(out)
        if not need.any():
            break
        w = ndi.gaussian_filter(ok.astype(np.float64), s, truncate=3)
        v = ndi.gaussian_filter(base, s, truncate=3)
        est = np.where(w > 0.02, v / np.maximum(w, 1e-9), np.nan)
        out = np.where(need, est, out)
    bad = ~np.isfinite(out)
    return (fill_nearest(np.where(bad, 0, out), bad) if bad.any() else out).astype(np.float32)


def height_above_ground(r, ground):
    h = r["dsm"] - ground
    miss = ~np.isfinite(h)
    h = fill_nearest(np.where(miss, 0, h), miss, 2.5)
    # Dark glass roofs return nothing: a hole ringed by high roof edges takes the roof height of its rim.
    hole = ~np.isfinite(h)
    lab, k = ndi.label(hole)
    if k:
        size = np.bincount(lab.ravel())
        slices = ndi.find_objects(lab)
        for i in range(1, k + 1):
            sl = tuple(slice(max(0, s.start - 3), s.stop + 3) for s in slices[i - 1])
            m = lab[sl] == i
            if size[i] > 12000:
                h[sl][m] = 0.0
                continue
            rim = ndi.binary_dilation(m, iterations=2) & ~m
            v = h[sl][rim]
            v = v[np.isfinite(v)]
            top = np.percentile(v, 80) if len(v) else 0.0
            h[sl][m] = top if top > 8 else 0.0
    h = ndi.median_filter(h.astype(np.float32), 3)
    return np.clip(h, 0, 400)


def building_mask(r, h):
    """High cells that are not trees, wires, poles or road bridges."""
    m = h > P["min_h"]
    n = np.maximum(ndi.uniform_filter(r["n"].astype(np.float32), 5), 1e-3)
    multi = ndi.uniform_filter(r["multi"].astype(np.float32), 5) / n
    smooth = ndi.median_filter(h, 5)
    rough = ndi.uniform_filter(np.abs(h - smooth), 5)
    veg = (multi > P["veg_multi"]) & (rough > 0.45) & (h < 25)
    m &= ~veg
    if "c17" in r:
        deck = ndi.binary_dilation(ndi.uniform_filter((r["c17"] > 0).astype(np.float32), 5) > 0.25, iterations=2)
        m &= ~deck
    m = ndi.binary_opening(m, np.ones((4, 4)))
    lab, k = ndi.label(m)
    size = np.bincount(lab.ravel(), minlength=k + 1)
    return m & (size >= P["min_area"])[lab]


SURF = {"ground": 0, "water": 1, "roof": 2, "tree": 3, "deck": 4}


def surface_and_trees(r, h, m, own, cx, cy):
    """Ground surface code per cell (class * 32 + tone 0..31, tone = sqrt of the lidar return intensity; asphalt is dark, concrete
    and soil bright; roofs: height relief) and trees as [x, y, crown radius, height] in decimetres relative to the cell corner."""
    hole = ~np.isfinite(r["dsm"])
    ok = r["intensity"] > 0
    tone = np.sqrt(np.clip(r["intensity"].astype(np.float32) / 2000.0, 0, 1)) * 31
    if ok.any():
        tone = fill_nearest(np.where(ok, tone, 0), ~ok)
    deck = ndi.uniform_filter((r["c17"] > 0).astype(np.float32), 3) > 0.4
    water = ndi.uniform_filter((r["c9"] > 0).astype(np.float32), 5) > 0.35
    still = ndi.binary_opening(hole & ~ndi.binary_dilation(m, iterations=2), np.ones((3, 3)))  # pools and fountains return nothing
    lab, k = ndi.label(still)
    if k:
        size = np.bincount(lab.ravel(), minlength=k + 1)
        still &= ((size >= 25) & (size < 40000))[lab]
    water = ndi.binary_closing(water | still, np.ones((3, 3))) & ~m
    veg = (h > 2.2) & ~m & ~deck
    n = np.maximum(ndi.uniform_filter(r["n"].astype(np.float32), 3), 1e-3)
    veg &= ndi.uniform_filter(r["multi"].astype(np.float32), 3) / n > 0.12  # drops cars, signs, walls
    if m.any():  # roofs carry their relief instead (loop 29): 16 = the roof's own level, 6 steps per metre above or below it
        roof = fill_nearest(np.where(m, h, 0).astype(np.float32), ~m)
        tone = np.where(m, 16 + 6 * (roof - ndi.median_filter(roof, 15)), tone)
    code = np.full(h.shape, SURF["ground"], np.uint8)
    code[veg], code[water], code[m], code[deck] = SURF["tree"], SURF["water"], SURF["roof"], SURF["deck"]
    surf = (code * 32 + np.clip(np.round(tone), 0, 31).astype(np.uint8))[own]
    s = ndi.gaussian_filter(np.where(veg, h, 0), 0.8)
    top = (ndi.maximum_filter(s, 5) == s) & veg & (s > 1.6)
    trees = []
    oy, ox = own[0].start, own[1].start
    area = ndi.uniform_filter(veg.astype(np.float32), 7) * 49
    for yy, xx in zip(*np.nonzero(top)):
        if own[0].start <= yy < own[0].stop and own[1].start <= xx < own[1].stop:
            trees.append([(int(xx) - ox) * 10 + 5, (int(yy) - oy) * 10 + 5, int(min(60, 10 * max(1.2, math.sqrt(area[yy, xx] / 3.2)))),
                          int(min(250, round(float(h[yy, xx]) * 10)))])
    return surf, trees


def write_surface(res):
    """data/lidar/surface/<i>_<j>.webp: lossless surface codes, 1 m in the hero corridor, 2 m in the context ring, north up."""
    from PIL import Image
    d = os.path.join(OUT_DIR, "surface")
    os.makedirs(d, exist_ok=True)
    grid = load_json("data/aoi.json")["grid_tiles"]
    hero = {t["id"][2:] for t in grid if t["kind"] == "hero"}
    ctx = {q[2:] for t in grid for q in t.get("quadrants", [])}
    total, trees = 0, {}
    for i, j, _, refs in res:
        key = f"{i}_{j}"
        if refs is None or key not in hero | ctx or refs[5].shape != (P["cell"], P["cell"]):
            continue
        a = refs[5][::-1]
        if key not in hero:
            a = a[::2, ::2]
        path = os.path.join(d, key + ".webp")
        Image.fromarray(a, "L").convert("RGB").save(path, lossless=True, quality=90, method=4)
        total += os.path.getsize(path)
        if refs[6]:
            trees[key] = refs[6]
    n = write_gz(os.path.join(OUT_DIR, "trees.json.gz"), {"_note": "cell-relative decimetres [x, y, crown radius, height]", "cells": trees})
    return {"surface_mb": round(total / 1e6, 2), "trees": sum(len(t) for t in trees.values()), "trees_mb": round(n / 1e6, 2)}


def roof_levels(h, m):
    """Label connected areas of similar height; small areas merge into the neighbour with the closest height."""
    q = ndi.median_filter(h, 5)
    edge = np.zeros_like(m)
    gy, gx = np.abs(np.diff(q, axis=0, prepend=q[:1])), np.abs(np.diff(q, axis=1, prepend=q[:, :1]))
    edge = (gy > P["level_step"]) | (gx > P["level_step"])
    lab, k = ndi.label(m & ~edge)
    size = np.bincount(lab.ravel(), minlength=k + 1)
    small = size < P["min_level_area"]
    small[0] = True
    keep = np.where(small[lab], 0, lab)
    med = np.zeros(k + 1)
    ids = np.flatnonzero(~small)
    if len(ids):
        med[ids] = ndi.median(q, keep, ids)
    # Unassigned building cells: nearest kept level, inside the mask only.
    miss = m & (keep == 0)
    if len(ids):
        near = fill_nearest(keep, keep == 0)
        keep = np.where(miss, near, keep)
    comp, nc = ndi.label(m)
    # Components with no kept level (small buildings) become one level each.
    has = np.zeros(nc + 1, bool)
    has[np.unique(comp[(keep > 0) & m])] = True
    lone = m & ~has[comp]
    keep = np.where(lone, comp + k + 1, keep)
    return keep


def cell_features(args):
    """Polygons for one 500 m cell from its padded raster window (buildings are never cut; a polygon belongs to the cell that
    holds its representative point), plus the raised-cell reference the coverage metric uses."""
    import rasterio.features
    from affine import Affine
    from shapely.geometry import shape
    i, j, r, x0, y0 = args
    ground = ground_model(r)
    if not np.isfinite(ground).all():
        return i, j, [], None
    h = height_above_ground(r, ground)
    m = building_mask(r, h)
    ref = m & (h > 4.0)
    rl, rk = ndi.label(ref)
    ref &= (np.bincount(rl.ravel(), minlength=rk + 1) >= 100)[rl]
    cx, cy, cs = i * P["cell"], j * P["cell"], P["cell"]
    own = (slice(max(0, cy - y0), cy - y0 + cs), slice(max(0, cx - x0), cx - x0 + cs))
    refs = (np.packbits(ref[own]), np.packbits(ndi.binary_dilation(h > P["min_h"], iterations=2)[own]), ref[own].shape,
            max(cx, x0), max(cy, y0))
    surf, trees = surface_and_trees(r, h, m, own, cx, cy)
    refs += (surf, trees)
    if not m.any():
        return i, j, [], refs
    lab = roof_levels(h, m).astype(np.int32)
    out = []
    for geom, v in rasterio.features.shapes(lab, mask=lab > 0, transform=Affine(1, 0, x0, 0, 1, y0)):
        g = shape(geom)
        if g.area < P["min_area"] * 0.6:
            continue
        rp = g.representative_point()
        if not (cx <= rp.x < cx + cs and cy <= rp.y < cy + cs):
            continue
        b = g.bounds
        sl = (slice(int(b[1] - y0), int(math.ceil(b[3] - y0))), slice(int(b[0] - x0), int(math.ceil(b[2] - x0))))
        inside = rasterio.features.geometry_mask([geom], (sl[0].stop - sl[0].start, sl[1].stop - sl[1].start),
                                                 Affine(1, 0, x0 + sl[1].start, 0, 1, y0 + sl[0].start), invert=True)
        hh, gg = h[sl][inside], ground[sl][inside]
        if not len(hh):
            continue
        height = float(np.percentile(hh, 65))
        s = g.buffer(0.5, join_style=2).simplify(P["simplify_m"]).buffer(-0.2, join_style=2)
        for part in (s.geoms if s.geom_type == "MultiPolygon" else [s]):
            if part.is_empty or part.area < 20 or height < P["min_h"]:
                continue
            width = 4.0 * part.area / max(part.length, 1e-6)  # ~ short side: walkways, monorail beams, cranes are thin
            if width < 6 and height > 32:
                continue
            kind = 1 if width < 7.5 and height < 25 else 0
            rings = [part.exterior] + [q for q in part.interiors if abs(shape({"type": "Polygon", "coordinates": [list(q.coords)]}).area) > 40]
            enc = []
            for ring in rings:
                pts = np.round((np.asarray(ring.coords)[:-1] - [cx, cy]) * 10).astype(int)
                d = np.vstack([pts[:1], np.diff(pts, axis=0)])
                enc.append([int(c) for c in d.ravel()])
            out.append([int(round((float(np.percentile(gg, 20)) - r["datum"]) * 10)), int(round(height * 10)), kind, *enc])
    out.sort(key=lambda f: (f[3][0], f[3][1], f[1]))
    return i, j, out, refs


def write_gz(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    raw = json.dumps(obj, separators=(",", ":")).encode()
    with open(path, "wb") as f, gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0, compresslevel=9) as z:
        z.write(raw)
    return os.path.getsize(path)


def windows(r, cells):
    ext, datum = r["extent"], load_json("data/aoi.json")["datum_m"]
    H, W = r["dsm"].shape
    for i, j in cells:
        a, b = i * P["cell"] - P["pad"] - int(ext[0]), j * P["cell"] - P["pad"] - int(ext[1])
        c, d = min(W, a + P["cell"] + 2 * P["pad"]), min(H, b + P["cell"] + 2 * P["pad"])
        a, b = max(0, a), max(0, b)
        sl = (slice(b, d), slice(a, c))
        if np.isfinite(r["dsm"][sl]).mean() < 0.05:
            continue
        yield i, j, {**{k: r[k][sl] for k in ("dsm", "ground", "intensity", "n", "multi", "c17", "c9") if k in r}, "datum": datum}, a + int(ext[0]), b + int(ext[1])


def grid_cells(ext):
    s = P["cell"]
    return [(i, j) for j in range(int(ext[1] // s), int(ext[3] // s) + 1) for i in range(int(ext[0] // s), int(ext[2] // s) + 1)
            if i * s < ext[2] and j * s < ext[3]]


def coverage(refs, feats, ext):
    """Area share of raised lidar cells (> 4 m, trees and bridge decks removed, >= 100 m2 clumps) covered by the shipped polygons,
    and share of polygon area off any raised cell, for the hero corridor and the whole AOI."""
    import rasterio.features
    from affine import Affine
    from shapely.geometry import Polygon
    from geo.aoi_grid import corridor_geoms
    shp = (int(ext[3] - ext[1]), int(ext[2] - ext[0]))
    ref, loose = np.zeros(shp, bool), np.zeros(shp, bool)
    for a, b, s, x, y, *_ in refs:
        sl = (slice(y - int(ext[1]), y - int(ext[1]) + s[0]), slice(x - int(ext[0]), x - int(ext[0]) + s[1]))
        ref[sl] = np.unpackbits(a, count=s[0] * s[1]).reshape(s)
        loose[sl] = np.unpackbits(b, count=s[0] * s[1]).reshape(s)
    tr = Affine(1, 0, int(ext[0]), 0, 1, int(ext[1]))
    polys = [Polygon(np.cumsum(np.asarray(p[3]).reshape(-1, 2), 0) / 10.0 + [int(v) * P["cell"] for v in key.split("_")])
             for key, f in feats.items() for p in f]
    got = rasterio.features.rasterize(polys, out_shape=shp, transform=tr, dtype=np.uint8) > 0
    _, hero, context = corridor_geoms(load_json("data/aoi.json"))
    out = {}
    for name, g in (("hero", hero), ("context", context)):
        inside = rasterio.features.rasterize([g], out_shape=shp, transform=tr, dtype=np.uint8) > 0
        a, b = ref & inside, got & inside
        out[name + "_coverage_pct"] = round(float((a & b).sum() / max(a.sum(), 1) * 100), 2)
        out[name + "_excess_pct"] = round(float((b & ~loose).sum() / max(b.sum(), 1) * 100), 2)
        out[name + "_building_km2"] = round(float(a.sum()) / 1e6, 3)
    return out


def main():
    t0 = time.time()
    r = load_raster()
    cells = grid_cells(r["extent"])
    print("raster", round(time.time() - t0, 1), flush=True)
    with ProcessPoolExecutor(4) as ex:
        res = list(ex.map(cell_features, windows(r, cells), chunksize=1))
    print("cells", round(time.time() - t0, 1), flush=True)
    feats = {f"{i}_{j}": f for i, j, f, _ in res if f}
    size = write_gz(os.path.join(OUT_DIR, "buildings.json.gz"),
                    {"_note": "USGS 3DEP lidar NV_ClarkCo_2_B22 (public domain), geo/lidar_features.py; cell-relative decimetres", "cells": feats})
    cov = coverage([x[3] for x in res if x[3]], feats, r["extent"])
    write_gz(os.path.join(OUT_DIR, "stats.json.gz"), cov)
    if "--surface" in sys.argv:
        print(json.dumps(write_surface(res)), flush=True)
    print(json.dumps({**cov, "cells": len(feats), "polygons": sum(len(f) for f in feats.values()), "bytes": size,
                      "tallest_m": max(p[1] for f in feats.values() for p in f) / 10, "secs": round(time.time() - t0, 1)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
