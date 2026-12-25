"""Far city, LOD2 (functions only): an always-loaded layer over the whole AOI (hero + context), so the city never ends at the
streaming distance. Coarse ground with one baked atlas (4 m texels, from the per-cell thumbnails the tile builds leave in
build/raw) plus simple hulls of the larger buildings, one mesh per 500 m cell (far_<i>_<j>). The viewer joins them and fades a cell out with
a dither while its detailed tile fades in; Blender deletes the cells it replaces with detailed tiles (blender/assemble.py)."""
import os

import numpy as np
from shapely.geometry import Polygon

from geo.buildings import buildings_primitive, tile_buildings
from geo.export import mesh_primitive, write_glb
from geo.ground import srgb8, webp
from geo.terrain import ground_y, vertex_normals

CELL, THUMB = 500, 125
SINK_M = 2.5
MIN_H, MIN_AREA = 11.0, 1800.0


def far_cells(tiles):
    return sorted({tuple(int(v) for v in q[2:].split("_")) for t in tiles for q in t.get("quadrants", [t["id"]])})


def hull(b):
    """The footprint as its minimum rotated rectangle when that is close, else simplified to 3 m, without holes."""
    p = Polygon(b["rings"][0])
    if not p.is_valid:
        p = p.buffer(0)
    if p.is_empty or p.geom_type != "Polygon":
        return None
    r = p.minimum_rotated_rectangle
    q = r if p.area / max(r.area, 1e-6) > 0.72 else p.simplify(3.0)
    if q.geom_type != "Polygon" or q.is_empty:
        return None
    ring = np.asarray(q.exterior.coords)[:-1]
    return {**b, "rings": [ring], "poly": Polygon(ring)}


def far_ground(cells, raw_dir):
    """(primitive, albedo webp, glow webp): 100 m grid per cell, UV over one atlas of the AOI bounding box."""
    i0, j0 = min(c[0] for c in cells), min(c[1] for c in cells)
    ni, nj = max(c[0] for c in cells) - i0 + 1, max(c[1] for c in cells) - j0 + 1
    alb, glow = np.full((nj * THUMB, ni * THUMB, 3), 0.2, np.float32), np.zeros((nj * THUMB, ni * THUMB, 3), np.float32)
    pos, uv, idx = [], [], []
    g = np.arange(0, CELL + 1, 100.0)
    X, Y = np.meshgrid(g, g)
    k = len(g)
    a = (np.arange(k - 1)[:, None] * k + np.arange(k - 1)).ravel()
    quad = np.stack([a, a + 1, a + k, a + 1, a + k + 1, a + k], 1).ravel()
    for i, j in cells:
        t = np.load(os.path.join(raw_dir, f"thumb_{i}_{j}.npy"))
        sl = (slice((j - j0) * THUMB, (j - j0 + 1) * THUMB), slice((i - i0) * THUMB, (i - i0 + 1) * THUMB))
        alb[sl], glow[sl] = t[..., :3], t[..., 3:]
        E, N = i * CELL + X, j * CELL + Y
        idx.append(quad + len(pos) * k * k)
        pos.append(np.stack([E, ground_y(E, N) - SINK_M, -N], -1).reshape(-1, 3))
        uv.append(np.stack([(E - i0 * CELL) / (ni * CELL), 1.0 - (N - j0 * CELL) / (nj * CELL)], -1).reshape(-1, 2))
    pos, idx = np.concatenate(pos), np.concatenate(idx)
    prim = mesh_primitive(pos, idx, normals=vertex_normals(pos, idx), uvs=np.concatenate(uv), material=0)
    return prim, webp(srgb8(alb), 48), webp(srgb8(glow[::2, ::2]), 50)


def build_far(tile, rows, tiles, raw_path, building_material):
    cells = [c for c in far_cells(tiles) if rows[0] <= c[1] < rows[1]]  # far_<k> tiles split the AOI into north-south bands
    ground, alb, glow = far_ground(cells, os.path.dirname(raw_path))
    meshes = [("far_ground", [ground])]
    for i, j in cells:
        blds = [h for h in (hull(b) for b in tile_buildings([f"{i}_{j}"]) if b["h"] >= MIN_H or b["poly"].area >= MIN_AREA) if h]
        prim = buildings_primitive(blds, 1)
        if prim:
            meshes.append((f"far_{i}_{j}", [prim]))
    mats = [{"name": "far_ground_" + tile["id"], "emissiveFactor": [1.0, 1.0, 1.0], "emissiveTexture": {"index": 1},
             "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0.0, "roughnessFactor": 0.95}},
            {**building_material, "name": "far_building"}]
    return write_glb(raw_path, meshes, mats, extras={"tile": tile["id"], "kind": tile["kind"]},
                     images=[("lidar_albedo_" + tile["id"], alb), ("lidar_glow_" + tile["id"], glow)])
