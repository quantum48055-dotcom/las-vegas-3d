"""DEM terrain patches from the cached USGS 3DEP GeoTIFFs (functions only).

Scene y = elevation_m - datum_m. Bilinear sampling on a fixed metre grid, so neighbouring tiles
share identical edge heights (no cracks).
"""
import os
from functools import lru_cache

import numpy as np

from geo.export import mesh_primitive
from geo.project import ROOT, load_json, origin_utm


@lru_cache(maxsize=4)
def load_dem(rel):
    import rasterio
    with rasterio.open(os.path.join(ROOT, rel)) as d:
        arr = d.read(1).astype(np.float64)
        nodata = d.nodata
        inv = ~d.transform
    if nodata is not None:
        arr[arr == nodata] = np.nan
    return arr, inv


def sample_dem(east, north, rel="data/dem/hero_10m.tif"):
    """Bilinear DEM sample at local east/north metres (arrays or scalars). Returns elevation in metres."""
    arr, inv = load_dem(rel)
    oe, on = origin_utm()
    e = np.asarray(east, np.float64) + oe
    n = np.asarray(north, np.float64) + on
    col, row = inv * (e, n)
    col, row = np.asarray(col) - 0.5, np.asarray(row) - 0.5  # pixel centres
    c0 = np.clip(np.floor(col).astype(int), 0, arr.shape[1] - 2)
    r0 = np.clip(np.floor(row).astype(int), 0, arr.shape[0] - 2)
    fc, fr = np.clip(col - c0, 0, 1), np.clip(row - r0, 0, 1)
    z = (arr[r0, c0] * (1 - fc) * (1 - fr) + arr[r0, c0 + 1] * fc * (1 - fr) +
         arr[r0 + 1, c0] * (1 - fc) * fr + arr[r0 + 1, c0 + 1] * fc * fr)
    return z


def ground_y(east, north):
    """Scene y of the terrain at local east/north."""
    return sample_dem(east, north) - load_json("data/aoi.json")["datum_m"]


def vertex_normals(pos, idx):
    """Area-weighted smooth vertex normals for an indexed triangle mesh."""
    pos = np.asarray(pos, np.float64).reshape(-1, 3)
    tri = np.asarray(idx, np.int64).reshape(-1, 3)
    fn = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
    vn = np.zeros_like(pos)
    for k in range(3):
        np.add.at(vn, tri[:, k], fn)
    ln = np.linalg.norm(vn, axis=1, keepdims=True)
    return vn / np.where(ln == 0, 1, ln)


def terrain_patch(tile, step_m=10.0, material=0):
    """Height-field primitive covering the tile on a step_m grid. UVs in metres (tile-local)."""
    cx, cn = tile["center_en"]
    s = tile["size_m"]
    k = int(round(s / step_m)) + 1
    es = cx - s / 2 + np.arange(k) * step_m
    ns = cn - s / 2 + np.arange(k) * step_m
    E, N = np.meshgrid(es, ns)  # [j(north), i(east)]
    Y = ground_y(E, N)
    pos = np.stack([E, Y, -N], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(k - 1), np.arange(k - 1))
    a = (j * k + i).ravel()
    b, c, d = a + 1, a + k, a + k + 1
    idx = np.stack([a, b, c, b, d, c], 1).ravel()  # CCW seen from +y
    uv = np.stack([E - (cx - s / 2), N - (cn - s / 2)], -1).reshape(-1, 2)
    return mesh_primitive(pos, idx, normals=vertex_normals(pos, idx), uvs=uv, material=material)
