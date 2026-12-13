"""Landmark massing from data/landmarks.json (functions only).

A landmark with a "profile" is lathed: rows [h_m, radius_m, lobe, part]. lobe > 0 gives a three-lobed
section r(t) = r * (1 - lobe * (1 - cos 3t) / 2). Each run of rows with the same part becomes one
primitive whose material is parts[part].material (landmarks.json "materials"). Facade parts carry the facade convention:
TEXCOORD_0 = (perimeter metres, height metres), COLOR_0 = (seed, facade_type / 255, 0, 1).
"""
import math
from itertools import groupby

import numpy as np

from geo.export import mesh_primitive
from geo.project import load_json, lonlat_to_local
from geo.terrain import ground_y, vertex_normals

SEGMENTS = 48


def landmark_local(lm):
    return lonlat_to_local(lm["lon"], lm["lat"])


def landmarks_in_tile(tile):
    cx, cn = tile["center_en"]
    s = tile["size_m"] / 2.0
    out = []
    for lm in load_json("data/landmarks.json")["landmarks"]:
        if "profile" not in lm:
            continue
        e, n = landmark_local(lm)
        if cx - s <= e < cx + s and cn - s <= n < cn + s:
            out.append(lm)
    return out


def ring(cx, cz, y, r, lobe, segments=SEGMENTS):
    t = np.linspace(0.0, 2.0 * math.pi, segments + 1)  # seam vertex duplicated for UVs
    rr = r * (1.0 - lobe * (1.0 - np.cos(3.0 * t)) / 2.0)
    pts = np.stack([cx + rr * np.cos(t), np.full_like(t, y), cz - rr * np.sin(t)], 1)
    u = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    return pts, u


def lathe(cx, cz, base_y, rows, cap=True):
    """rows: [[h, r, lobe], ...] bottom to top. Returns positions, uvs, indices (CCW outward)."""
    k = SEGMENTS + 1
    pos, uv = [], []
    for h, r, lobe in rows:
        pts, u = ring(cx, cz, base_y + h, r, lobe)
        pos.append(pts)
        uv.append(np.stack([u, np.full_like(u, h)], 1))
    pos, uv = np.concatenate(pos), np.concatenate(uv)
    idx = []
    for j in range(len(rows) - 1):
        for i in range(SEGMENTS):
            a, b = j * k + i, j * k + i + 1
            c, d = a + k, b + k
            idx += [a, b, c, b, d, c]  # t runs counter-clockwise seen from above -> outward faces
    if cap:
        top = len(pos)
        h_top = rows[-1][0]
        pos = np.vstack([pos, [[cx, base_y + h_top, cz]]])
        uv = np.vstack([uv, [[0.0, h_top]]])
        j = len(rows) - 1
        for i in range(SEGMENTS):
            idx += [j * k + i, j * k + i + 1, top]
    return pos, uv, np.asarray(idx, np.uint32)


def landmark_meshes(lm, material_index, seed):
    """Return (meshes, info) for one profiled landmark. material_index: material name -> glTF material id."""
    e, n = landmark_local(lm)
    base = float(ground_y(e, n))
    cx, cz = e, -n
    prof = lm["profile"]
    groups = [(part, [r[:3] for r in rows]) for part, rows in groupby(prof, key=lambda r: r[3])]
    meshes = []
    for gi, (part, rows) in enumerate(groups):
        pos, uv, idx = lathe(cx, cz, base, rows, cap=gi == len(groups) - 1)
        spec = lm["parts"][part]
        colors = None
        if spec.get("facade_type") is not None:
            colors = np.tile([seed, spec["facade_type"] / 255.0, 0.0, 1.0], (len(pos), 1))
        prim = mesh_primitive(pos, idx, normals=vertex_normals(pos, idx), uvs=uv, colors=colors,
                              material=material_index[spec["material"]])
        meshes.append((f"{lm['id']}__{part}", [prim]))
    info = {"id": lm["id"], "base_y": round(base, 3), "height_m": lm["height_m"]}
    return meshes, info
