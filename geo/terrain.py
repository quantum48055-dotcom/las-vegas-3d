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
    z = np.asarray(sample_dem(east, north))
    if np.isnan(z).any():  # nodata corners of the reprojected hero DEM: the ring DEM covers them
        z = np.where(np.isnan(z), sample_dem(east, north, rel="data/dem/ring_30m.tif"), z)
    return z - load_json("data/aoi.json")["datum_m"]


def mesh_y(east, north, step=25.0):
    """Height of the shipped terrain mesh (terrain_patch triangles on the `step` lattice), so flat props lie on it, not on the DEM."""
    e, n = np.asarray(east, float), np.asarray(north, float)
    i, j = np.floor(e / step), np.floor(n / step)
    fx, fy = e / step - i, n / step - j
    a, b, c, d = (ground_y((i + di) * step, (j + dj) * step) for dj, di in ((0, 0), (0, 1), (1, 0), (1, 1)))
    return np.where(fx + fy <= 1, a + (b - a) * fx + (c - a) * fy, d + (c - d) * (1 - fx) + (b - d) * (1 - fy))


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


def overlap(quads, k, by=0.2):
    """(east, north) push of the vertices on the rim of a patch: neighbours overlap by a hand's breadth, else the sky glints through hairline
    gaps where their rounded coordinates differ (loop 48). quads: lower left vertex of each quad on a k x k lattice."""
    has = np.zeros((k + 1, k + 1))
    has[quads // k + 1, quads % k + 1] = 1  # quad (j, i) stored at (j + 1, i + 1)
    sw, se, nw, ne = has[:-1, :-1], has[:-1, 1:], has[1:, :-1], has[1:, 1:]  # the four quads around each vertex
    return by * np.stack([np.sign(sw + nw - se - ne), np.sign(sw + se - nw - ne)], -1).reshape(-1, 2)


def terrain_patch(tile, step_m=10.0, material=0, unit_uv=False, cells=None):
    """Height-field primitive covering the tile on a step_m grid. UVs in metres (tile-local), or 0..1 with v down for textures."""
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
    if cells is not None:  # only the 500 m cells this tile owns (context tiles beside hero tiles)
        ce, cn_ = es[i.ravel()] + step_m / 2, ns[j.ravel()] + step_m / 2
        a = a[[(int(e // 500), int(n // 500)) in cells for e, n in zip(ce, cn_)]]
    b, c, d = a + 1, a + k, a + k + 1
    idx = np.stack([a, b, c, b, d, c], 1).ravel()  # CCW seen from +y
    pos[:, [0, 2]] += overlap(a, k)[:, [0, 1]] * (1, -1)
    uv = np.stack([E - (cx - s / 2), N - (cn - s / 2)], -1).reshape(-1, 2)
    if unit_uv:
        uv = np.stack([uv[:, 0] / s, 1.0 - uv[:, 1] / s], -1)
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


def dem_summits(rel="data/dem/ring_30m.tif", block_px=17, prominence_m=150.0, top_n=40):
    """DEM summits as local (east, north, elevation): block maxima that are also the max of their 3x3 block
    neighbourhood and rise prominence_m above that neighbourhood's minimum. numpy only, deterministic."""
    arr, inv = load_dem(rel)
    fwd = ~inv
    h, w = arr.shape
    bh, bw = h // block_px, w // block_px
    a = arr[:bh * block_px, :bw * block_px].reshape(bh, block_px, bw, block_px)
    a = np.where(np.isnan(a), -np.inf, a)
    flat = a.transpose(0, 2, 1, 3).reshape(bh, bw, -1)
    bmax, barg = flat.max(-1), flat.argmax(-1)
    bmin = np.where(np.isinf(flat), np.inf, flat).min(-1)
    pm = np.pad(bmax, 1, constant_values=-np.inf)
    pn = np.pad(bmin, 1, constant_values=np.inf)
    nmax = np.max([pm[1 + dj:1 + dj + bh, 1 + di:1 + di + bw] for dj in (-1, 0, 1) for di in (-1, 0, 1)], 0)
    nmin = np.min([pn[1 + dj:1 + dj + bh, 1 + di:1 + di + bw] for dj in (-1, 0, 1) for di in (-1, 0, 1)], 0)
    ok = np.isfinite(bmax) & (bmax >= nmax) & (bmax - nmin > prominence_m)
    oe, on = origin_utm()
    out = []
    for bj, bi in zip(*np.nonzero(ok)):
        r = bj * block_px + barg[bj, bi] // block_px
        c = bi * block_px + barg[bj, bi] % block_px
        e, n = fwd * (c + 0.5, r + 0.5)
        out.append((float(e - oe), float(n - on), float(bmax[bj, bi])))
    out.sort(key=lambda x: -x[2])
    return out[:top_n]


def snap_summits(E, N, Y, movable, summits, step):
    """Pull the nearest movable grid node onto each summit (P1 #7). The node keeps the bilinear ring sample
    at its new position, so the grid stays on the DEM while the skyline keeps its peaks. A node stays in its
    own Voronoi square and |dx + dy| <= 0.85 cell, so it never crosses its link hexagon (the grid diagonal
    runs from (i+1, j) to (i, j+1)) and no neighbouring triangle folds."""
    e0, n0 = E[0, 0], N[0, 0]
    moved = []
    for se, sn, _z in summits:
        i, j = int(round((se - e0) / step)), int(round((sn - n0) / step))
        if not (0 <= j < E.shape[0] and 0 <= i < E.shape[1]) or not movable[j, i]:
            continue
        dx, dy = (se - E[j, i]) / step, (sn - N[j, i]) / step
        if abs(dx + dy) > 0.85:
            continue
        y = float(ring_y(se, sn))
        if not np.isfinite(y) or y <= Y[j, i]:
            continue
        E[j, i], N[j, i], Y[j, i] = se, sn, y
        movable[j, i] = False
        moved.append((j, i))
    return moved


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
    # Summit nodes: only nodes whose 4 cells are all plain solid (no zipper fan, hole edge or nodata).
    plain = solid & ~zip_cells
    movable = np.ones(E.shape, bool)
    for dj in (0, 1):
        for di in (0, 1):
            movable[dj:dj + nj, di:di + ni] &= plain
    movable[0, :] = movable[-1, :] = movable[:, 0] = movable[:, -1] = False
    E, N = E.copy(), N.copy()
    snap_summits(E, N, Y, movable, dem_summits(), step)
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
