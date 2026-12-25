"""Textures of the far terrain ring (loop 22, functions only): the real valley from data/lidar/valley.webp (20 m lidar statistics) and the
mountains from the DEM (slope, height bands). Albedo and night glow, baked once, the same images in the viewer and Cycles."""
import os

import numpy as np
from scipy import ndimage as ndi

from geo.export import mesh_primitive
from geo.ground import srgb8, webp
from geo.project import ROOT, load_json
from geo.terrain import ring_y


def noise(shape, cell, seed):
    """Smooth value noise in -1..1: random grid of `cell` pixels, cubic zoom."""
    r = np.random.default_rng(seed)
    g = r.uniform(-1, 1, (shape[0] // cell + 4, shape[1] // cell + 4))
    return ndi.zoom(g, cell, order=3)[:shape[0], :shape[1]].astype(np.float32)


def terrain_colour(e, n, cell, v):
    """Desert floor, washes and rock from slope and height; e, n: 1-D pixel centres (n ascending)."""
    E, N = np.meshgrid(e, n)
    y = np.nan_to_num(ring_y(E, N).astype(np.float32))
    gy, gx = np.gradient(ndi.gaussian_filter(y, 30.0 / cell), cell)
    slope = np.hypot(gx, gy)
    c = lambda k: np.asarray(v[k], np.float32)  # noqa: E731
    f = noise(y.shape, max(4, int(700 / cell)), 11) * 0.5 + noise(y.shape, max(2, int(180 / cell)), 12) * 0.35
    out = c("desert") + (c("desert_dark") - c("desert")) * np.clip(0.35 + 0.5 * f, 0, 1)[..., None]
    rock = np.clip((slope - 0.12) / 0.3, 0, 1)
    band = 0.5 + 0.5 * np.sin((y + 60 * f) / 38.0)  # sediment layers follow the height
    red = np.exp(-(((E + 27000) / 9000) ** 2 + ((N - 1000) / 14000) ** 2))  # the sandstone escarpment west of the valley
    rc = c("rock") * (0.75 + 0.5 * band[..., None])
    rc = rc + (c("rock_red") * (0.8 + 0.5 * band[..., None]) - rc) * np.clip(red * 1.3, 0, 1)[..., None]
    out = out + (rc - out) * rock[..., None]
    wash = np.clip(ndi.gaussian_filter(y, 90.0 / cell) - y, 0, 6) / 6  # dry stream beds sit lower than their surroundings
    return out * (1 + 0.25 * wash[..., None]) * (1 + 0.06 * noise(y.shape, 2, 13)[..., None])


def valley_textures(v):
    """(albedo, glow) linear RGB, row 0 = south, over v['extent_en'] at v['cell_m'] (glow at twice that)."""
    from PIL import Image
    x0, y0, x1, y1 = v["extent_en"]
    cell = v["cell_m"]
    e, n = np.arange(x0, x1, cell) + cell / 2, np.arange(y0, y1, cell) + cell / 2
    base = terrain_colour(e, n, cell, v)
    a = np.asarray(Image.open(os.path.join(ROOT, "data", "lidar", "valley.webp")).convert("RGB"), np.float32)[::-1] / 254.0
    inten, roof, tree = a[..., 0], a[..., 1], a[..., 2]
    water, have = a.min(-1) > 0.97, a.max(-1) > 0.02
    roof, tree = np.where(water, 0, roof), np.where(water, 0, tree)
    # Built-up land: many returns off the ground over surfaces darker than bare desert (thresholds read off the lidar statistics).
    city = np.clip((ndi.gaussian_filter(roof + 0.6 * tree, 6) - 0.27) / 0.12, 0, 1) * np.clip((0.88 - ndi.gaussian_filter(inten, 6)) / 0.08, 0, 1) * have
    roof, tree = np.clip((roof - 0.12) * 1.3, 0, 1), np.clip((tree - 0.3) * 1.2, 0, 1)
    med = np.clip((inten - 0.35) / 0.55, 0, 1)
    c = lambda k: np.asarray(v[k], np.float32)  # noqa: E731
    built = c("street") + (c("desert") * 0.85 - c("street")) * med[..., None]
    built = built + (c("roof") - built) * np.clip(roof * 1.5, 0, 1)[..., None]
    built = built + (c("tree") - built) * np.clip(tree, 0, 0.5)[..., None]
    wild = base
    out = wild + (built - wild) * city[..., None]
    out = np.where(water[..., None], c("water"), out)
    half = lambda m: m[:m.shape[0] // 2 * 2, :m.shape[1] // 2 * 2].reshape(m.shape[0] // 2, 2, -1, 2).mean((1, 3))  # noqa: E731
    r, ci, ro = np.random.default_rng(22), half(city), half(roof)
    street = ci * np.clip(1 - half(med) * 1.5, 0, 1) * np.clip(1 - 2 * ro, 0, 1)
    lit = (r.random(ro.shape) < v["sparkle_share"]) * ci * np.clip(ro * 3, 0.15, 1) * r.random(ro.shape) ** 2.5
    tint = r.random(ro.shape)[..., None]
    glow = (v["wash"] * ci + 0.3 * street)[..., None] * c("warm") + v["sparkle"] * lit[..., None] * np.where(tint < 0.7, c("warm"), c("white"))
    return out, np.where(half(water.astype(np.float32))[..., None] > 0.5, 0, glow)


def outer_texture(extent, cell, v):
    return terrain_colour(np.arange(extent[0], extent[2], cell) + cell / 2, np.arange(extent[1], extent[3], cell) + cell / 2, cell, v)


def split_ring(prims, extent, inner):
    """Ring primitives -> two (valley, mountains), each with UVs over its own texture extent."""
    pos = np.concatenate([p["positions"] for p in prims])
    nrm = np.concatenate([p["normals"] for p in prims])
    off = np.cumsum([0] + [len(p["positions"]) for p in prims])
    tri = np.concatenate([p["indices"].reshape(-1, 3) + o for p, o in zip(prims, off)])
    mid = pos[tri].mean(1)
    inside = (mid[:, 0] > inner[0]) & (mid[:, 0] < inner[2]) & (-mid[:, 2] > inner[1]) & (-mid[:, 2] < inner[3])
    out = []
    for k, (sel, x) in enumerate(((inside, inner), (~inside, extent))):
        used, idx = np.unique(tri[sel], return_inverse=True)
        p = pos[used]
        uv = np.stack([(p[:, 0] - x[0]) / (x[2] - x[0]), 1 - (-p[:, 2] - x[1]) / (x[3] - x[1])], 1)
        out.append(mesh_primitive(p, idx.ravel(), normals=nrm[used], uvs=np.clip(uv, 0, 1), material=k))
    return out


def ring_assets(extent):
    """([valley material, mountain material], images) for geo/build_tiles.py build_ring."""
    v = load_json("data/valley.json")
    alb, glow = valley_textures(v)
    far = outer_texture(extent, v["outer_cell_m"], v)
    images = [("lidar_albedo_valley", webp(srgb8(alb), v["quality"])), ("lidar_glow_valley", webp(srgb8(glow), 45)),
              ("lidar_albedo_outer", webp(srgb8(far), v["quality"]))]
    mat = lambda name, k, em: {"name": name, "pbrMetallicRoughness": {"baseColorTexture": {"index": k}, "metallicFactor": 0.0, "roughnessFactor": 0.95},  # noqa: E731
                               **({"emissiveFactor": [1.0, 1.0, 1.0], "emissiveTexture": {"index": em}} if em is not None else {})}
    return [mat("far_ground_valley", 0, 1), mat("far_ground_outer", 2, None)], images
