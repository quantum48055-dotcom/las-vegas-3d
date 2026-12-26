"""Extruded buildings from data/lidar/buildings.json.gz (USGS 3DEP roof levels) as facade meshes (functions only).

Facade convention (geo/export.py): TEXCOORD_0 = (u along the wall in metres, v height above ground), COLOR_0 = (seed, type/255,
style/255, wash index/255). Every wall edge spans a whole number of window bays, so windows never cut across corners; walls too short for a bay
keep u inside the window gap. Roofs carry type 0 (no windows). One primitive per tile.
"""
import gzip
import json
import math
import os
from functools import lru_cache

import numpy as np
import shapely
from shapely.geometry import Polygon

from geo.export import byte_exact, mesh_primitive
from geo.project import ROOT, load_json

CELL = 500
FACADE_TYPES = {"structure": 0, "resort": 1, "office": 2, "retail": 3, "residential": 4, "garage": 5}


@lru_cache(maxsize=1)
def load_cells():
    path = os.path.join(ROOT, "data", "lidar", "buildings.json.gz")
    if not os.path.exists(path):
        return {}
    with gzip.open(path, "rt") as f:
        return json.load(f)["cells"]


def decode(cell_key, f):
    """[z0, h, kind, ring, hole...] -> dict with rings in local metres (east, north)."""
    i, j = (int(v) for v in cell_key.split("_"))
    rings = [np.cumsum(np.asarray(r, float).reshape(-1, 2), 0) / 10.0 + [i * CELL, j * CELL] for r in f[3:]]
    return {"z0": f[0] / 10.0, "h": f[1] / 10.0, "kind": f[2], "rings": rings}


@lru_cache(maxsize=1)
def landmark_zones():
    """(east, north, radius) discs where a modelled landmark replaces the lidar massing; a negative radius drops only
    canopy-height structures (16-36 m), so the shops under the canopy stay."""
    from geo.landmarks import landmark_local
    out = []
    for lm in load_json("data/landmarks.json")["landmarks"]:
        if "profile" in lm:
            r = max(row[1] for row in lm["profile"]) * (0.75 if int(lm.get("segments", 48)) <= 8 else 1.0) + 8.0
        elif "wheel" in lm:
            r = lm["diameter_m"] / 2.0 + 6.0
        elif "lattice" in lm:
            r = 24.0
        elif "vault" in lm:  # discs along the axis
            a = lm["vault"]["axis_en"]
            out += [(a[0] + (a[2] - a[0]) * f, a[1] + (a[3] - a[1]) * f, -17.0) for f in np.linspace(0, 1, 60)]
            continue
        else:
            continue
        e, n = landmark_local(lm)
        out.append((e, n, r))
    return out


@lru_cache(maxsize=1)
def tower_overrides():
    """landmarks.json overrides (spec): for each published resort tower, the tallest nearby roof level (lidar) names the tower. Its lower
    levels keep the height the lidar saw; the top level gets a crown up to the published height (loop 45), which counts the plant floors
    and parapets above the roof. {(cell, index): (published height, landmark id, lidar roof, is the top level)}"""
    from geo.landmarks import landmark_local
    items = [(k, i, decode(k, f)) for k, fs in load_cells().items() for i, f in enumerate(fs) if f[1] >= 600]
    if not items:
        return {}
    c = np.array([b["rings"][0].mean(0) for _, _, b in items])
    h = np.array([b["h"] for _, _, b in items])
    area = np.array([Polygon(b["rings"][0]).area for _, _, b in items])
    out = {}
    for lm in load_json("data/landmarks.json")["landmarks"]:
        if lm.get("massing") != "osm_footprint_extrude":
            continue
        d = np.hypot(*(c - np.array(landmark_local(lm))).T)
        near = np.flatnonzero((d < 260) & (area > 250) & (h < lm["height_m"] * 1.08) & (h > lm["height_m"] * 0.75))
        if not len(near):
            continue
        close = near[d[near] < 160]
        pick = close if len(close) else near
        k = pick[np.argmax(h[pick])]
        same = np.flatnonzero((np.hypot(*(c - c[k]).T) < 130) & (h > h[k] * 0.88))
        for q in same:
            out[(items[q][0], items[q][1])] = (lm["height_m"], lm["id"], float(h[k]), q == k)
    return out


def seed_of(b):
    """Deterministic 0..1 seed from the footprint position (stable when other buildings change)."""
    x, y = b["rings"][0][0]
    v = math.sin(round(x) * 12.9898 + round(y) * 78.233) * 43758.5453
    return byte_exact(0.02 + 0.96 * (v - math.floor(v)))


def facade_type(b, area):
    if b["kind"] == 1:
        return "structure"
    if b["h"] >= 45:
        return "resort"
    if area < 700 and b["h"] < 13:
        return "residential"
    if b["h"] < 14:
        return "retail"
    if area > 5000 and b["h"] < 32:
        return "garage"
    return "office"


def style_index():
    return {st["name"]: k for k, st in enumerate(load_json("data/facade.json")["styles"])}


STYLE_POOL = {"resort": ("resort_tan", "resort_white", "resort_bronze_glass", "resort_blue_glass", "resort_terracotta", "resort_tan", "resort_white"),
              "office": ("office_concrete", "office_glass", "resort_tan", "office_concrete", "resort_white"),
              "retail": ("retail_stucco", "retail_white", "retail_stucco"), "garage": ("garage",), "structure": ("structure",),
              "residential": ("house_tan", "house_white", "house_rose", "house_tan")}
ROOF_POOL = {"residential": ("roof_tile", "roof_tan", "roof_tile", "roof_grey"), "structure": ("structure",)}


def pick(pool, seed, salt):
    v = math.sin(seed * 91.7 + salt) * 9301.13
    return pool[int((v - math.floor(v)) * len(pool)) % len(pool)]


def assign_styles(blds):
    """One facade style per building: touching roof levels (podium parts, tower setbacks) of the same type share it, and a
    published tower brings the style data/landmarks.json gives it. Deterministic (geometry order + footprint seeds)."""
    lm_style = {lm["id"]: lm["style"] for lm in load_json("data/landmarks.json")["landmarks"] if "style" in lm}
    names = style_index()
    tree = shapely.STRtree([b["poly"] for b in blds])
    group = list(range(len(blds)))

    def root(k):
        while group[k] != k:
            group[k] = group[group[k]]
            k = group[k]
        return k
    pairs = tree.query([b["poly"] for b in blds], predicate="dwithin", distance=1.5).T if blds else []
    for a, b in pairs:
        if a < b and blds[a]["type"] == blds[b]["type"]:
            ra, rb = root(a), root(b)
            group[max(ra, rb)] = min(ra, rb)
    fixed = {root(k): lm_style[b["landmark"]] for k, b in enumerate(blds) if b.get("landmark") in lm_style}
    for k, b in enumerate(blds):
        r = root(k)
        s0 = blds[r]["seed"]
        b["style"] = names[fixed.get(r) or pick(STYLE_POOL[b["type"]], s0, 1.0)]
        b["gseed"] = s0
        b["roof"] = names[pick(ROOF_POOL.get(b["type"], ("roof_light", "roof_light", "roof_tan", "roof_grey")), s0, 2.0)]
    return blds


def tile_buildings(cell_keys):
    out = []
    zones = landmark_zones()
    for key in cell_keys:
        for i, f in enumerate(load_cells().get(key, [])):
            b = decode(key, f)
            crown = None
            if (key, i) in tower_overrides():
                published, b["landmark"], roof, top = tower_overrides()[(key, i)]
                b["h"] = min(b["h"], published)
                crown = published if top and published > roof else None
            c = b["rings"][0].mean(0)
            if any(math.hypot(c[0] - e, c[1] - n) < abs(r) and (r > 0 or 16 < b["h"] < 36) for e, n, r in zones):
                continue
            b["poly"] = Polygon(b["rings"][0], b["rings"][1:])
            if not b["poly"].is_valid:
                b["poly"] = b["poly"].buffer(0)
                if b["poly"].geom_type != "Polygon" or b["poly"].is_empty:
                    continue
            b["type"] = facade_type(b, b["poly"].area)
            b["seed"] = seed_of(b)
            out.append(b)
            if crown:
                out.append(crown_of(b, crown))
    return assign_styles(out)


def crown_of(b, height):
    """The setback top of a tower: its own outline drawn in by a tenth of its width (at most 4 m), up to the published height."""
    for inset in (min(4.0, 0.1 * math.sqrt(b["poly"].area)), 1.0, 0.0):
        p = b["poly"].buffer(-inset, join_style="mitre")
        p = max(p.geoms, key=lambda g: g.area) if p.geom_type == "MultiPolygon" else p
        if not p.is_empty and p.area > 0.4 * b["poly"].area:
            break
    return {**b, "h": height, "poly": p, "rings": [np.asarray(r.coords)[:-1] for r in (p.exterior, *p.interiors)], "crown": True}


def ccw(ring, want=True):
    a = 0.5 * float(np.sum(ring[:, 0] * np.roll(ring[:, 1], -1) - np.roll(ring[:, 0], -1) * ring[:, 1]))
    return ring if (a > 0) == want else ring[::-1]


def wall_arrays(ring, z0, z1, ground, bay):
    """Quads for one closed ring (outward when CCW): positions, normals, uvs. Bays per edge are whole."""
    p, q = ring, np.roll(ring, -1, 0)
    d = q - p
    ln = np.linalg.norm(d, axis=1)
    ok = ln > 0.05
    p, q, d, ln = p[ok], q[ok], d[ok], ln[ok]
    nb = np.round(ln / bay)
    span = np.where(nb > 0, nb * bay, np.minimum(ln, bay * 0.18))
    u0 = np.concatenate([[0.0], np.cumsum(np.maximum(nb, 1) * bay)[:-1]])
    k = len(p)
    pos = np.empty((k, 4, 3))
    pos[:, 0], pos[:, 1] = np.stack([p[:, 0], np.full(k, z0), -p[:, 1]], 1), np.stack([q[:, 0], np.full(k, z0), -q[:, 1]], 1)
    pos[:, 2], pos[:, 3] = np.stack([q[:, 0], np.full(k, z1), -q[:, 1]], 1), np.stack([p[:, 0], np.full(k, z1), -p[:, 1]], 1)
    nrm = np.repeat(np.stack([d[:, 1] / ln, np.zeros(k), d[:, 0] / ln], 1)[:, None], 4, 1)
    uv = np.empty((k, 4, 2))
    uv[:, 0], uv[:, 1] = np.stack([u0, np.full(k, z0 - ground)], 1), np.stack([u0 + span, np.full(k, z0 - ground)], 1)
    uv[:, 2], uv[:, 3] = np.stack([u0 + span, np.full(k, z1 - ground)], 1), np.stack([u0, np.full(k, z1 - ground)], 1)
    return pos.reshape(-1, 3), nrm.reshape(-1, 3), uv.reshape(-1, 2)


def roof_arrays(poly, z):
    tris = shapely.constrained_delaunay_triangles(poly)
    pts = np.asarray([np.asarray(t.exterior.coords)[:3] for t in tris.geoms])
    if not len(pts):
        return None
    p, q = pts[:, 1] - pts[:, 0], pts[:, 2] - pts[:, 0]
    a = p[:, 0] * q[:, 1] - p[:, 1] * q[:, 0]
    pts[a < 0] = pts[a < 0][:, ::-1]
    flat = pts.reshape(-1, 2)
    u, inv = np.unique(np.round(flat, 3), axis=0, return_inverse=True)
    pos = np.stack([u[:, 0], np.full(len(u), z), -u[:, 1]], 1)
    return pos, inv.ravel().astype(np.uint32)


def roofs_primitive(blds, tile, material):
    """Flat roofs of a tile with the ground texture's own UVs (0..1 over the tile, v down), so the lidar's roof detail lies on them."""
    s, (cx, cn) = tile["size_m"], tile["center_en"]
    P, I, off = [], [], 0
    for b in blds:
        r = roof_arrays(b["poly"], b["z0"] + b["h"])
        if r is None:
            continue
        P.append(r[0]), I.append(r[1] + off)
        off += len(r[0])
    if not P:
        return None
    p = np.concatenate(P)
    uv = np.clip(np.stack([(p[:, 0] - cx) / s + 0.5, 0.5 + (p[:, 2] + cn) / s], 1), 0, 1)
    return mesh_primitive(p, np.concatenate(I), normals=np.tile([0.0, 1.0, 0.0], (len(p), 1)), uvs=uv, material=material)


def buildings_primitive(blds, material, roofs=True):
    """All buildings of a tile as one primitive (walls first, then roofs)."""
    if not blds:
        return None
    from geo.neon import wash_of
    fp, neon = load_json("data/facade.json"), load_json("data/neon.json")
    P, N, U, C, I, off = [], [], [], [], [], 0
    R = []
    for b in blds:
        ground, top = b["z0"], b["z0"] + b["h"]
        t, st = FACADE_TYPES[b["type"]] / 255.0, fp["styles"][b["style"]]
        scale = np.array([fp["bay_w_m"] / st["bay_m"], fp["floor_h_m"] / st["floor_m"]])  # real cells -> shader cells
        for k, ring in enumerate(b["rings"]):
            pos, nrm, uv = wall_arrays(ccw(ring, k == 0), ground - 1.5, top, ground, st["bay_m"])
            q = np.arange(len(pos) // 4, dtype=np.uint32)[:, None] * 4 + off
            I.append((q + np.array([0, 1, 2, 0, 2, 3], np.uint32)).ravel())
            P.append(pos), N.append(nrm), U.append(uv * scale)
            C.append(np.tile([b["seed"], t, b["style"] / 255.0, wash_of(b, neon) / 255.0], (len(pos), 1)))
            off += len(pos)
        if roofs:
            R.append((b, top))
    for b, top in R:
        r = roof_arrays(b["poly"], top)
        if r is None:
            continue
        pos, idx = r
        P.append(pos), N.append(np.tile([0.0, 1.0, 0.0], (len(pos), 1))), U.append(np.zeros((len(pos), 2)))
        C.append(np.tile([b["seed"], 0.0, b["roof"] / 255.0, 1.0], (len(pos), 1)))
        I.append(idx + off)
        off += len(pos)
    return mesh_primitive(np.concatenate(P), np.concatenate(I), normals=np.concatenate(N), uvs=np.concatenate(U),
                          colors=np.concatenate(C), material=material)
