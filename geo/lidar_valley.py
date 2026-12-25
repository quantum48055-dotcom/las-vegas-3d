"""The whole valley at 20 m from the coarse octree levels of the 3DEP lidar (loop 22, functions only).

Per 20 m cell: ground return intensity, share of roof-like returns (off the ground, single return), share of tree-like returns (several
returns), water. Writes data/lidar/valley.webp (R intensity, G roof share, B tree share, water = pure white), the input of geo/valley.py.
Run: python3 -m geo.lidar_valley   (needs laspy[lazrs]; ~6000 small nodes, ~5 min)"""
import io
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import geo.lidar_fetch as lf
from geo.project import ROOT, load_json, origin_utm

OUT = os.path.join(ROOT, "data", "lidar", "valley.webp")
DEPTH = 8


def node_stats(args):
    name, ext, cell, (oe, on) = args
    import laspy
    from pyproj import Transformer
    las = laspy.read(io.BytesIO(lf.http(f"{lf.EPT}/ept-data/{name}.laz")))
    cls, nret = np.asarray(las.classification), np.asarray(las.number_of_returns)
    e, n = Transformer.from_crs("EPSG:3857", "EPSG:32611", always_xy=True).transform(np.asarray(las.x), np.asarray(las.y))
    e, n = np.asarray(e) - oe, np.asarray(n) - on
    ok = (cls != 7) & (cls != 18) & (e >= ext[0]) & (e < ext[2]) & (n >= ext[1]) & (n < ext[3])
    w = int((ext[2] - ext[0]) / cell)
    c = ((n[ok] - ext[1]) / cell).astype(np.int64) * w + ((e[ok] - ext[0]) / cell).astype(np.int64)
    u, inv = np.unique(c, return_inverse=True)
    cls, nret, inten = cls[ok], nret[ok], np.asarray(las.intensity)[ok].astype(float)
    g = cls == 2
    bc = lambda v: np.bincount(inv, weights=v.astype(float), minlength=len(u))  # noqa: E731
    return u, np.stack([bc(np.ones(len(cls))), bc(g), bc(g * inten), bc((~g) & (nret == 1) & (cls != 9)), bc((~g) & (nret > 1)), bc(cls == 9)])


def main():
    from PIL import Image
    from pyproj import Transformer
    from shapely.geometry import box
    t0, v = time.time(), load_json("data/valley.json")
    ext, cell, org = v["extent_en"], v["cell_m"], tuple(origin_utm())
    w, h = int((ext[2] - ext[0]) / cell), int((ext[3] - ext[1]) / cell)
    tr = Transformer.from_crs("EPSG:32611", "EPSG:3857", always_xy=True)
    a, b = tr.transform(ext[0] + org[0], ext[1] + org[1]), tr.transform(ext[2] + org[0], ext[3] + org[1])
    lf.CONTEXT_DEPTH = lf.HERO_DEPTH = DEPTH
    area = box(a[0] - 200, a[1] - 200, b[0] + 200, b[1] + 200)
    names = lf.list_nodes(area, area, json.loads(lf.http(lf.EPT + "/ept.json"))["bounds"])
    acc = np.zeros((6, w * h), np.float32)
    with ProcessPoolExecutor(int(os.environ.get("LV_JOBS", "20"))) as ex:
        for k, (u, s) in enumerate(ex.map(node_stats, [(nm, ext, cell, org) for nm in names], chunksize=8)):
            acc[:, u] += s
            if k % 1000 == 0:
                print(k, round(time.time() - t0), flush=True)
    n = np.maximum(acc[0], 1)
    inten = np.where(acc[1] > 0, np.sqrt(acc[2] / np.maximum(acc[1], 1) / 2000.0), 0)
    rgb = np.stack([inten, acc[3] / n, acc[4] / n], 0).reshape(3, h, w)
    out = (np.clip(rgb, 0, 1) * 254).astype(np.uint8)
    out[:, (acc[5] / n).reshape(h, w) > 0.5] = 255
    out[:, (acc[0] < 1).reshape(h, w)] = 0
    Image.fromarray(np.moveaxis(out, 0, -1)[::-1], "RGB").save(OUT, "WEBP", quality=88, method=6)
    print(json.dumps({"nodes": len(names), "cells_with_data": round(float((acc[0] > 0).mean()), 3), "mb": round(os.path.getsize(OUT) / 1e6, 2), "secs": round(time.time() - t0)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
