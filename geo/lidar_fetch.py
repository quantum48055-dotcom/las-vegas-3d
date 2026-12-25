"""Rasterise USGS 3DEP lidar (public domain) over the AOI into one cached 1 m local grid (functions only).

Source: the USGS 3DEP point-cloud bucket on AWS Open Data (EPT octree, project NV_ClarkCo_2_B22, flown Apr 2023).
Only octree nodes that touch the AOI are read, coarse to fine: every node down to CONTEXT_DEPTH inside the context
ring, one level deeper inside the hero corridor. Each node becomes per-cell aggregates on a 1 m grid aligned to the
local origin; the merged raster goes to build/lidar/aoi_1m.npz (gitignored: it only feeds geo/lidar_features.py, whose
compact outputs are committed, so later runs never download again).

Run: python3 -m geo.lidar_fetch   (needs laspy[lazrs]; ~10 min, 20 workers, network bound)
"""
import io
import json
import math
import os
import sys
import time
import urllib.request
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

import numpy as np

from geo.aoi_grid import corridor_geoms
from geo.project import ROOT, load_json, origin_utm

EPT = "https://usgs-lidar-public.s3.amazonaws.com/NV_ClarkCo_2_B22"
CONTEXT_DEPTH, HERO_DEPTH = 10, 11
CELL_M = 1.0
OUT = os.path.join(ROOT, "build", "lidar", "aoi_1m.npz")
TALL_Z = 740.0  # the vendor flags everything ~150 m above ground as high noise (18), tower tops included: keep those (birds go in
#                 the median filter of geo/lidar_features.py)


def http(url, tries=5):
    for k in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read()
        except Exception:
            if k == tries - 1:
                raise
            time.sleep(2 ** k)


def aoi_3857():
    """Context and hero polygons in EPSG:3857 plus the local grid extent (metres, whole hundreds)."""
    import shapely
    from pyproj import Transformer
    _, hero, context = corridor_geoms(load_json("data/aoi.json"))
    oe, on = origin_utm()
    tr = Transformer.from_crs("EPSG:32611", "EPSG:3857", always_xy=True)

    def to3857(g):
        return shapely.transform(g, lambda c: np.stack(tr.transform(c[:, 0] + oe, c[:, 1] + on), 1))
    b = context.bounds
    ext = [math.floor(b[0] / 100) * 100, math.floor(b[1] / 100) * 100, math.ceil(b[2] / 100) * 100, math.ceil(b[3] / 100) * 100]
    return to3857(context), to3857(hero), ext


def node_box(key, bounds):
    from shapely.geometry import box
    d, x, y, _ = key
    s = (bounds[3] - bounds[0]) / 2 ** d
    return box(bounds[0] + x * s, bounds[1] + y * s, bounds[0] + (x + 1) * s, bounds[1] + (y + 1) * s)


def list_nodes(context, hero, bounds):
    """Walk the EPT hierarchy: nodes that intersect the context (<= CONTEXT_DEPTH) or the hero (<= HERO_DEPTH)."""
    out, todo = set(), ["0-0-0-0"]
    with ThreadPoolExecutor(24) as ex:
        while todo:
            pages, todo = list(zip(todo, ex.map(lambda r: json.loads(http(f"{EPT}/ept-hierarchy/{r}.json")), todo))), []
            for root, h in pages:
                for name, cnt in h.items():
                    key = tuple(int(v) for v in name.split("-"))
                    if key[0] > HERO_DEPTH or not node_box(key, bounds).intersects(context if key[0] <= CONTEXT_DEPTH else hero):
                        continue
                    if cnt == -1:
                        if name != root:
                            todo.append(name)
                    elif cnt > 0:
                        out.add(name)
    return sorted(out)


def node_cells(args):
    """One node -> per-cell aggregates: index, max z, ground z sum + count, intensity sum, n, n multi-return, bridge-deck n (17), water n (9)."""
    name, ext, (oe, on) = args
    import laspy
    from pyproj import Transformer
    las = laspy.read(io.BytesIO(http(f"{EPT}/ept-data/{name}.laz")))
    cls = np.asarray(las.classification)
    e, n = Transformer.from_crs("EPSG:3857", "EPSG:32611", always_xy=True).transform(np.asarray(las.x), np.asarray(las.y))
    e, n, z = np.asarray(e) - oe, np.asarray(n) - on, np.asarray(las.z)
    w, h = int((ext[2] - ext[0]) / CELL_M), int((ext[3] - ext[1]) / CELL_M)
    ok = (cls != 7) & ((cls != 18) | (np.asarray(las.z) > TALL_Z)) & (e >= ext[0]) & (e < ext[2]) & (n >= ext[1]) & (n < ext[3]) & (z > 400) & (z < 1100)
    if not ok.any():
        return None
    e, n, z, cls = e[ok], n[ok], z[ok], cls[ok]
    inten, nret = np.asarray(las.intensity)[ok].astype(np.float64), np.asarray(las.number_of_returns)[ok]
    c = ((n - ext[1]) / CELL_M).astype(np.int64) * w + ((e - ext[0]) / CELL_M).astype(np.int64)
    u, inv = np.unique(c, return_inverse=True)
    top = np.full(len(u), -np.inf)
    np.maximum.at(top, inv, z)
    g = cls == 2
    bc = lambda wt: np.bincount(inv, weights=wt, minlength=len(u))  # noqa: E731
    hist = np.bincount(cls, minlength=32)[:32]
    return u, top.astype(np.float32), bc(z * g), bc(g.astype(float)), bc(inten * g), bc(np.ones(len(z))), \
        bc((nret > 1).astype(float)), bc((cls == 17).astype(float)), bc((cls == 9).astype(float)), hist


def main():
    t0 = time.time()
    context, hero, ext = aoi_3857()
    bounds = json.loads(http(EPT + "/ept.json"))["bounds"]
    names = list_nodes(context, hero, bounds)
    print(json.dumps({"nodes": len(names), "extent": ext, "list_s": round(time.time() - t0, 1)}), flush=True)
    w, h = int((ext[2] - ext[0]) / CELL_M), int((ext[3] - ext[1]) / CELL_M)
    top = np.full(w * h, -np.inf, np.float32)
    acc = {k: np.zeros(w * h, np.float32) for k in ("gz", "gn", "gi", "n", "multi", "c17", "c9")}
    hist = np.zeros(32, np.int64)
    org = tuple(origin_utm())
    with ProcessPoolExecutor(int(os.environ.get("LV_JOBS", "20"))) as ex:
        for k, r in enumerate(ex.map(node_cells, [(nm, ext, org) for nm in names], chunksize=4)):
            if k % 500 == 0:
                print(k, round(time.time() - t0), flush=True)
            if r is None:
                continue
            u = r[0]
            top[u] = np.maximum(top[u], r[1])
            for key, v in zip(("gz", "gn", "gi", "n", "multi", "c17", "c9"), r[2:9]):
                acc[key][u] += (v - 600.0 * r[3] if key == "gz" else v).astype(np.float32)
            hist += r[9]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    gn = np.maximum(acc["gn"], 1)
    np.savez_compressed(OUT, extent=np.array(ext), dsm=np.where(np.isinf(top), np.nan, top).reshape(h, w).astype(np.float32),
                        ground=np.where(acc["gn"] > 0, acc["gz"] / gn + 600.0, np.nan).reshape(h, w).astype(np.float32),
                        intensity=np.where(acc["gn"] > 0, acc["gi"] / gn, 0).reshape(h, w).astype(np.uint16),
                        n=np.minimum(acc["n"], 255).reshape(h, w).astype(np.uint8),
                        multi=np.minimum(acc["multi"], 255).reshape(h, w).astype(np.uint8),
                        c17=np.minimum(acc["c17"], 255).reshape(h, w).astype(np.uint8), c9=np.minimum(acc["c9"], 255).reshape(h, w).astype(np.uint8), class_hist=hist)
    print(json.dumps({"class_hist": {str(i): int(v) for i, v in enumerate(hist) if v}, "secs": round(time.time() - t0, 1)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
