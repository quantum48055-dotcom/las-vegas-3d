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


def ring_y(east, north):
    """Scene y from the 30 m ring DEM (far terrain + mountains)."""
    return sample_dem(east, north, rel="data/dem/ring_30m.tif") - load_json("data/aoi.json")["datum_m"]


def hole_cells(e0, n0, step, ni, nj, finer_tiles):
    """Boolean [j, i] mask of ring cells whose centre lies inside any finer (hero/context) tile."""
    ce = e0 + (np.arange(ni) + 0.5) * step
    cn = n0 + (np.arange(nj) + 0.5) * step
    CE, CN = np.meshgrid(ce, cn)
    mask = np.zeros(CE.shape, bool)
    for t in finer_tiles:
        tx, tn = t["center_en"]
        h = t["size_m"] / 2.0
        mask |= (np.abs(CE - tx) < h) & (np.abs(CN - tn) < h)
    return mask


def ring_patch(tile, finer_tiles, material=0, skirt_m=6.0, hero_step_m=10.0):
    """Far-terrain height field over tile['extent_en'] on a tile['step_m'] grid, with a hole where finer
    tiles exist. Hole-edge vertices take hero-DEM heights (they coincide with hero tile edge vertices);
    a skirt hangs skirt_m below the hole edge so sub-metre interpolation gaps never show sky."""
    e0, n0, e1, n1 = tile["extent_en"]
    step = tile["step_m"]
    ni, nj = int(round((e1 - e0) / step)), int(round((n1 - n0) / step))
    k = ni + 1
    es, ns = e0 + np.arange(ni + 1) * step, n0 + np.arange(nj + 1) * step
    E, N = np.meshgrid(es, ns)
    Y = ring_y(E, N)
    hole = hole_cells(e0, n0, step, ni, nj, finer_tiles)
    used_hole = np.zeros(E.shape, bool)
    used_solid = np.zeros(E.shape, bool)
    for dj in (0, 1):
        for di in (0, 1):
            used_hole[dj:dj + nj, di:di + ni] |= hole
            used_solid[dj:dj + nj, di:di + ni] |= ~hole
    edge = used_hole & used_solid
    if edge.any():
        Y[edge] = ground_y(E[edge], N[edge])
    # The UTM-reprojected DEM has nodata wedges along its edges: drop cells touching them (never invent terrain).
    nod = np.isnan(Y)
    bad = nod[:-1, :-1] | nod[:-1, 1:] | nod[1:, :-1] | nod[1:, 1:]
    Y = np.where(nod, 0.0, Y)  # only unreferenced vertices
    solid = ~hole & ~bad
    padded = np.pad(hole, 1)
    near = padded[:-2, 1:-1] | padded[2:, 1:-1] | padded[1:-1, :-2] | padded[1:-1, 2:]
    zip_cells = solid & near
    pos = np.stack([E, Y, -N], -1).reshape(-1, 3)
    j, i = np.nonzero(solid & ~zip_cells)
    a = j * k + i
    b, c, d = a + 1, a + k, a + k + 1
    idx = list(np.stack([a, b, c, b, d, c], 1).ravel())
    # Zipper: a solid cell beside the hole becomes a fan from its centre; its hole-facing sides carry the
    # hero tile's edge vertices (hero step), its other sides stay coarse, so both seams are watertight.
    extra = []
    nseg = int(round(step / hero_step_m))
    t = np.linspace(0.0, 1.0, nseg + 1)
    for jj, ii in zip(*np.nonzero(zip_cells)):
        ce, cn = es[ii] + step / 2, ns[jj] + step / 2
        centre = len(pos) + len(extra)
        extra.append([ce, float(ring_y(ce, cn)), -cn])
        ring_ids = []
        corners = [(jj, ii), (jj, ii + 1), (jj + 1, ii + 1), (jj + 1, ii)]  # CCW seen from +y in (e, n)
        neigh = [(jj - 1, ii), (jj, ii + 1), (jj + 1, ii), (jj, ii - 1)]
        for q in range(4):
            p0, p1 = corners[q], corners[(q + 1) % 4]
            ring_ids.append(p0[0] * k + p0[1])
            nj_, ni_ = neigh[q]
            if 0 <= nj_ < nj and 0 <= ni_ < ni and hole[nj_, ni_]:
                se = E[p0] + (E[p1] - E[p0]) * t[1:-1]
                sn = N[p0] + (N[p1] - N[p0]) * t[1:-1]
                for e_, n_, y_ in zip(se, sn, ground_y(se, sn)):
                    ring_ids.append(len(pos) + len(extra))
                    extra.append([e_, float(y_), -n_])
        for q in range(len(ring_ids)):
            idx += [centre, ring_ids[q], ring_ids[(q + 1) % len(ring_ids)]]
    if extra:
        pos = np.concatenate([pos, np.asarray(extra)])
    idx = np.asarray(idx, np.int64)
    # Orientation: every triangle must face +y (the grid's CCW-from-above order).
    tri = idx.reshape(-1, 3)
    nrm = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
    flip = nrm[:, 1] < 0
    tri[flip] = tri[flip][:, [0, 2, 1]]
    idx = tri.ravel()
    used, idx = np.unique(idx, return_inverse=True)  # drop vertices under the hole / in nodata wedges
    pos = pos[used]
    uv = np.stack([pos[:, 0] - e0, -pos[:, 2] - n0], -1)
    prims = [mesh_primitive(pos, idx, normals=vertex_normals(pos, idx), uvs=uv, material=material)]
    # Skirt: along every hole-cell side shared with a solid cell, a wall whose top follows the hero tile
    # edge at the hero step (identical vertices) and whose bottom sits skirt_m below the lower of the
    # hero edge and the coarse ring edge, so the coarse/fine seam never opens a gap either way.
    sp, si = [], []
    nseg = int(round(step / hero_step_m))
    t = np.linspace(0.0, 1.0, nseg + 1)
    for jj, ii in zip(*np.nonzero(hole)):
        sides = [((jj, ii), (jj, ii + 1), jj - 1, ii), ((jj + 1, ii + 1), (jj + 1, ii), jj + 1, ii),
                 ((jj + 1, ii), (jj, ii), jj, ii - 1), ((jj, ii + 1), (jj + 1, ii + 1), jj, ii + 1)]
        for p0, p1, nj_, ni_ in sides:
            if 0 <= nj_ < nj and 0 <= ni_ < ni and hole[nj_, ni_]:
                continue
            se = E[p0] + (E[p1] - E[p0]) * t
            sn = N[p0] + (N[p1] - N[p0]) * t
            top = ground_y(se, sn)
            bot = np.minimum(top, Y[p0] + (Y[p1] - Y[p0]) * t) - skirt_m
            v = len(sp)
            sp += [[a, b, -c] for a, b, c in zip(se, top, sn)] + [[a, b, -c] for a, b, c in zip(se, bot, sn)]
            m = nseg + 1
            for q in range(nseg):
                si += [v + q, v + m + q, v + q + 1, v + q + 1, v + m + q, v + m + q + 1]
    if sp:
        sp = np.asarray(sp)
        prims.append(mesh_primitive(sp, si, normals=vertex_normals(sp, si),
                                    uvs=np.stack([sp[:, 0] - e0, sp[:, 1]], -1), material=material))
    return prims
