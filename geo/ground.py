"""Ground from USGS 3DEP lidar surface codes (functions only): data/lidar/surface/<i>_<j>.webp -> per-tile textures.

A surface code is class * 32 + tone: class ground / water / roof / tree / bridge deck, tone 0..31 = sqrt of the lidar return
intensity (asphalt returns little, concrete more, bare soil and lawns most). From it, per tile:
  albedo   RGB WebP: asphalt, lane paint, concrete, desert soil, lawn, water, planting beds (day look, both renderers)
  glow     RGB WebP: night light pools under streetlights and over lit lots (emissive texture, scaled per lighting preset)
Streetlights are placed on the real roads: greedy spacing along the edge of wide asphalt. Deterministic, numpy + scipy only.
"""
import io
import os
from functools import lru_cache

import numpy as np
from scipy import ndimage as ndi

from geo.project import ROOT, load_json

SURF_DIR = os.path.join(ROOT, "data", "lidar", "surface")
CELL = 500
PAD = 40


@lru_cache(maxsize=1)
def bare_soil():
    """(mask, first i, first j) of the bright ground that is soil, not grass (geo/lawns.py), row 0 = south; None before its first run."""
    from PIL import Image
    p, cells = os.path.join(ROOT, "data", "lidar", "bare_soil.webp"), [f[:-5].split("_") for f in os.listdir(SURF_DIR) if f.endswith(".webp")]
    if not os.path.exists(p):
        return None
    return np.asarray(Image.open(p).convert("L")) > 127, min(int(c[0]) for c in cells), min(int(c[1]) for c in cells)


@lru_cache(maxsize=256)
def surface_cell(i, j, raw=False):
    """500 x 500 surface codes, row 0 = south, or None. Context cells are stored at 2 m and repeated to 1 m. Soil as bright as grass is toned
    down to soil (raw: as measured)."""
    from PIL import Image
    p = os.path.join(SURF_DIR, f"{i}_{j}.webp")
    if not os.path.exists(p):
        return None
    a = np.asarray(Image.open(p).convert("RGB"))[..., 0][::-1]
    a = a if a.shape[0] == CELL else np.repeat(np.repeat(a, 2, 0), 2, 1)
    if raw or bare_soil() is None:
        return a
    m, i0, j0 = bare_soil()
    k = CELL // 4
    m = np.repeat(np.repeat(m[(j - j0) * k:(j - j0 + 1) * k, (i - i0) * k:(i - i0 + 1) * k], 4, 0), 4, 1)
    return np.where(m & (a < 32), np.minimum(a, 27), a).astype(np.uint8)


def surface_window(e0, n0, size, pad=PAD, raw=False):
    """Codes over [e0 - pad, e0 + size + pad) x [n0 - pad, ...) at 1 m; missing cells read as bare soil (tone 24)."""
    w = size + 2 * pad
    out = np.full((w, w), 24, np.uint8)
    x0, y0 = int(e0 - pad), int(n0 - pad)
    for j in range(y0 // CELL, (y0 + w - 1) // CELL + 1):
        for i in range(x0 // CELL, (x0 + w - 1) // CELL + 1):
            c = surface_cell(i, j, raw)
            if c is None:
                continue
            ax, ay = i * CELL - x0, j * CELL - y0
            sx, sy = max(0, -ax), max(0, -ay)
            ex, ey = min(CELL, w - ax), min(CELL, w - ay)
            out[ay + sy:ay + ey, ax + sx:ax + ex] = c[sy:ey, sx:ex]
    return out


def nearest_fill(img, bad):
    if not bad.any() or bad.all():
        return img
    iy, ix = ndi.distance_transform_edt(bad, return_distances=False, return_indices=True)
    return img[iy, ix]


def ground_classes(code, g):
    """Masks from the codes with the thresholds in data/ground.json."""
    cls, tone = code >> 5, (code & 31).astype(np.float32)
    tone = nearest_fill(tone, cls == 2)  # roof cells hold relief, not brightness
    med = ndi.median_filter(tone, 7)
    land = cls != 1
    asphalt = land & (med < g["asphalt_tone"])
    paint = asphalt & (tone - med > g["paint_delta"]) & (cls == 0)
    lawn = ndi.binary_opening(land & (cls != 2) & (ndi.uniform_filter(tone, 9) > g["lawn_tone"]), np.ones((g["lawn_min_m"], g["lawn_min_m"])))
    return {"water": cls == 1, "asphalt": asphalt, "paint": paint, "lawn": lawn, "tree": cls == 3, "roof": cls == 2, "tone": tone, "med": med}


def albedo_map(code, g, seed):
    c = ground_classes(code, g)
    t = np.clip((c["med"] * 0.6 + c["tone"] * 0.4 - g["asphalt_tone"]) / (31 - g["asphalt_tone"]), 0, 1)[..., None]
    col = lambda k: np.asarray(g[k], np.float32)  # noqa: E731
    out = col("concrete") + (col("soil") - col("concrete")) * np.clip(t * 1.6 - 0.2, 0, 1)
    a = np.clip(c["tone"] / g["asphalt_tone"], 0, 1.4)[..., None]
    out = np.where(c["asphalt"][..., None], col("asphalt") * (0.55 + 0.6 * a), out)
    out = np.where(c["paint"][..., None], col("paint"), out)
    out = np.where(c["lawn"][..., None], col("lawn") * (0.8 + 0.4 * t), out)
    out = np.where(c["tree"][..., None], out * 0.55 + col("planting") * 0.45, out)
    out = np.where(c["roof"][..., None], col("concrete") * 0.6, out)
    # What the laser saw finer than the classes: tyre tracks, patches, bay lines, trodden soil (loop 44).
    fine = np.clip((ndi.gaussian_filter(c["tone"], 1.0) - ndi.gaussian_filter(c["tone"], 14)) / 3, -1, 1) * np.where(c["roof"], 0, np.where(c["asphalt"], g["detail_asphalt"], g["detail"]))
    out = out * (1.0 + fine[..., None])
    rng = np.random.default_rng(seed)
    out = out * (1.0 + g["grain"] * (ndi.gaussian_filter(rng.standard_normal(code.shape), 1.2)[..., None] * 2.0))
    return np.where(c["water"][..., None], col("water"), out)


def road_wear(lin, code, g, e0, n0, res):
    """The measured roadways (geo/roads.py) where the lidar saw bright concrete: grey with tyre wear, no sand or pavement white (loop 44).
    Footbridges the lidar saw above a road (roof cells) get it too; real roofs are drawn over it afterwards."""
    from PIL import Image, ImageDraw

    from geo.pavement import crossings
    from geo.roads import road_lines
    n = lin.shape[0]
    im = Image.new("L", (n, n))
    d = ImageDraw.Draw(im)
    far = n * res + 60
    for cl, w, p in road_lines():
        q = p - (e0 - PAD, n0 - PAD)
        if w > (45.1, 45.1, 30, 16, 16)[cl] or np.hypot(*np.diff(p, axis=0).T).sum() < 2 * w:  # the width of a yard, not of a street
            continue
        if (q.max(0) > -60).all() and (q.min(0) < far).all():
            d.line([tuple(v) for v in q / res], fill=255, width=max(2, int(round((w - 1.0) / res))), joint="curve")
    inner = Image.new("L", (n, n))
    for h in crossings():
        q = (h - (e0 - PAD, n0 - PAD)) / res
        if (q.max(0) > 0).all() and (q.min(0) < n).all():
            ImageDraw.Draw(inner).polygon([tuple(v) for v in q], fill=255)
    c = ground_classes(code, g)
    m = ndi.gaussian_filter(np.asarray(inner, np.float32) / 255 * ~(c["roof"] | c["water"]), 0.9 / res)[..., None] * 0.85
    lin = lin * (1 - m) + np.asarray(g["asphalt"], np.float32) * m
    m = ndi.gaussian_filter(np.asarray(im, np.float32) / 255 * (c["roof"] | ~(c["asphalt"] | c["water"])), 0.9 / res)[..., None] * g["road_wear"]
    return lin * (1 - m) + np.asarray(g["road_concrete"], np.float32) * (0.8 + 0.4 * np.clip(c["tone"] / 31, 0, 1))[..., None] * m


def roof_albedo(code, base, roofs, g, res):
    """Roofs in the ground texture (loop 29): each building's roof colour, a brightness of its own, and the relief the lidar measured on it:
    plant rooms, ducts, skylights and parapets stand out, their feet are darker. roofs = [(row slice, column slice, mask, seed, colour)]."""
    p = g["roof"]
    rel = np.where(code >> 5 == 2, (code & 31).astype(np.float32) - 16, 0) / 6  # metres above the roof's level
    foot = np.clip(ndi.gaussian_filter(rel, 1.6 / res) - rel, 0, 1.5)
    shade = np.clip(1 + p["raised"] * np.clip(rel, -1, 1.5) - p["foot"] * foot, 0.45, 1.5)
    out, mask = base.copy(), np.zeros(code.shape, bool)
    for ys, xs, m, seed, col in roofs:
        gain = p["dark"] + (p["bright"] - p["dark"]) * ((seed * 7.13) % 1.0)
        out[ys, xs] = np.where(m[..., None], np.asarray(col, np.float32) * gain * shade[ys, xs][..., None], out[ys, xs])
        mask[ys, xs] |= m
    return np.where(mask[..., None], out, base)


def paint_strips(lin, quads, color, mix, e0, n0, res):
    """Pavement quads (local metres) drawn into the albedo window."""
    from PIL import Image, ImageDraw
    n = lin.shape[0]
    im = Image.new("L", (n, n))
    d = ImageDraw.Draw(im)
    for q in quads:
        d.polygon([((x - e0 + PAD) / res - 0.5, (y - n0 + PAD) / res - 0.5) for x, y in q], fill=255)
    m = (np.asarray(im, np.float32) / 255 * mix)[..., None]
    return lin * (1 - m) + np.asarray(color, np.float32) * m


def roof_masks(blds, e0, n0, size, res):
    """Rasterised footprints in window pixels, low roofs first."""
    import shapely
    n, out, styles = (size + 2 * PAD) // res, [], load_json("data/facade.json")["styles"]
    for b in sorted(blds, key=lambda b: b["z0"] + b["h"]):
        x0, y0, x1, y1 = b["poly"].bounds
        i0, i1 = max(0, int((x0 - e0 + PAD) / res)), min(n, int((x1 - e0 + PAD) / res) + 1)
        j0, j1 = max(0, int((y0 - n0 + PAD) / res)), min(n, int((y1 - n0 + PAD) / res) + 1)
        if i1 <= i0 or j1 <= j0:
            continue
        X, Y = np.meshgrid(e0 - PAD + (np.arange(i0, i1) + 0.5) * res, n0 - PAD + (np.arange(j0, j1) + 0.5) * res)
        out.append((slice(j0, j1), slice(i0, i1), shapely.contains_xy(b["poly"], X, Y), b["seed"], styles[b["roof"]]["wall"]))
    return out


def streetlights(code, g, res=1):
    """Lamp positions (x, y, class, yaw towards the road) in window metres: local ridges of the distance to the road edge, thinned to a fixed spacing.
    Roads = asphalt no wider than max_road_m (parking lots are wider and get lot lights on a grid instead)."""
    c = ground_classes(code, g)
    asphalt = ndi.binary_closing(c["asphalt"] & ~c["roof"], np.ones((3, 3)))
    d = ndi.distance_transform_edt(asphalt) * res
    edge = asphalt & (d > 1.0 * res) & (d <= 2.2 * res)
    core = ndi.maximum_filter(d, 24 // res + 1)
    pts = []
    taken = np.zeros(code.shape, bool)
    for kind, sel, gap in (("road", edge & (core >= g["min_road_m"] / 2) & (core <= g["max_road_m"] / 2), g["road_gap_m"]),
                           ("lot", asphalt & (d > g["max_road_m"] / 2), g["lot_gap_m"])):
        yy, xx = np.nonzero(sel)
        if not len(yy):
            continue
        gap = gap // res
        order = np.lexsort((xx * 7919 % 104729, (yy // gap) * 100000 + xx // gap))
        r = int(gap * 0.9)
        for q in order:
            y, x = yy[q], xx[q]
            if taken[y, x]:
                continue
            w = d[max(0, y - 3):y + 4, max(0, x - 3):x + 4]  # the arm points to the middle of the road
            gy, gx = np.unravel_index(np.argmax(w), w.shape)
            yaw = float(np.arctan2(gy - min(y, 3), gx - min(x, 3)))
            pts.append((x + 0.5, y + 0.5, kind, yaw))
            taken[max(0, y - r):y + r + 1, max(0, x - r):x + r + 1] = True
    return pts


def cell_lamps(key):
    """Streetlights owned by one 500 m cell as [east, north, kind (0 road, 1 lot), yaw]: one list for the whole city, so tiles agree at their edges."""
    i, j = key
    if surface_cell(i, j) is None:
        return []
    pts = streetlights(surface_window(i * CELL, j * CELL, CELL), load_json("data/ground.json"))
    pts = [[x - PAD + i * CELL, y - PAD + j * CELL, 0 if k == "road" else 1, round(w, 3)] for x, y, k, w in pts if PAD <= x < PAD + CELL and PAD <= y < PAD + CELL]
    return [[round(float(x), 1), round(float(y), 1), k, w] for x, y, k, w in clear_lamps(pts)]


def clear_lamps(pts):
    """Lamps that would stand on the asphalt inside a junction move to the nearest pavement (loop 50)."""
    from geo.pavement import inside_crossing, pavement_tree
    if not pts:
        return pts
    tree, mid = pavement_tree()
    p = np.array([q[:2] for q in pts])
    far, k = tree.query(p)
    for q, hit, d, n in zip(pts, inside_crossing(p), far, k):
        if hit and d > 1.0:
            q[3] = round(float(np.arctan2(*(np.array(q[:2]) - mid[n])[::-1])), 3)  # the arm still reaches over the road
            q[:2] = mid[n]
    return pts


def glow_map(code, g, pts, step=2, res=1):
    """Night light pools (linear RGB) at step metres: a soft pool plus a small bright glint per lamp, dimmed on water and roofs."""
    n = code.shape[0] // step
    out, glint = np.zeros((n, n, 3), np.float32), np.zeros((n, n, 3), np.float32)
    for kind in ("road", "lot"):
        m = np.zeros((n, n), np.float32)
        for x, y, k, _ in pts:
            if k == kind:
                m[min(n - 1, int(y / step)), min(n - 1, int(x / step))] += 1
        s = g[kind + "_pool_m"] / (step * res)
        pool = ndi.gaussian_filter(m, s, truncate=3) * 2 * np.pi * s * s
        core = ndi.gaussian_filter(m, 0.6, truncate=3) * 2 * np.pi * 0.36
        out += (pool * g[kind + "_strength"])[..., None] * np.asarray(g[kind + "_light"], np.float32)
        glint += core[..., None] * np.asarray(g[kind + "_light"], np.float32) * g["lamp_glint"]
    c = ground_classes(code, g)
    # Light lands on real surfaces: bright paving returns more than asphalt; roofs and water little.
    refl = np.where(c["water"], 0.12, np.where(c["roof"], 0.2, 0.35 + 0.65 * np.clip(c["med"] / 31, 0, 1)))[::step, ::step]
    return out * refl[..., None] + glint


def srgb8(lin):
    lin = np.clip(lin, 0, 1)
    s = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(np.maximum(lin, 1e-9), 1 / 2.4) - 0.055)
    return (s * 255 + 0.5).astype(np.uint8)


def webp(rgb8, quality):
    from PIL import Image
    b = io.BytesIO()
    Image.fromarray(rgb8[::-1], "RGB").save(b, "WEBP", quality=quality, method=4)  # row 0 = north
    return b.getvalue()


def tile_textures(e0, n0, size, px, lamps, blds=(), walks=()):
    """(albedo webp, glow webp, lamps [[east, north, kind]], linear 4 m thumbnail [n, n, albedo + glow]) for one square tile."""
    from PIL import Image
    g = load_json("data/ground.json")
    res = 2 if size > 500 else 1  # 1 km context tiles are stored at 2 m
    code = surface_window(e0, n0, size)[::res, ::res]
    pad, n = PAD // res, size // res
    s = slice(pad, pad + n)
    lin = albedo_map(code, g, abs(int(e0) * 73856093 ^ int(n0) * 19349663) % (2 ** 32))
    lin = road_wear(lin, code, g, e0, n0, res)
    if len(blds):
        lin = roof_albedo(code, lin, roof_masks(blds, e0, n0, size, res), g, res)
    if len(walks):
        lin = paint_strips(lin, walks, *(load_json("data/props.json")["pavement"][k] for k in ("color", "mix")), e0, n0, res)
    lin = lin[s, s]
    alb = srgb8(lin)
    if px != n:
        alb = np.asarray(Image.fromarray(alb).resize((px, px), Image.LANCZOS if px < n else Image.BICUBIC))
    a = np.asarray(lamps, float).reshape(-1, 4)
    a = a[(a[:, 0] > e0 - PAD) & (a[:, 0] < e0 + size + PAD) & (a[:, 1] > n0 - PAD) & (a[:, 1] < n0 + size + PAD)]
    pts, step = [((x - e0 + PAD) / res, (y - n0 + PAD) / res, "lot" if k else "road", w) for x, y, k, w in a], 2 // res
    gl = glow_map(code, g, pts, step, res)[pad // step:(pad + n) // step, pad // step:(pad + n) // step]
    gp = max(64, px // 2)
    gl8 = np.asarray(Image.fromarray(srgb8(gl)).resize((gp, gp), Image.BICUBIC))
    own = (a[:, 0] >= e0) & (a[:, 0] < e0 + size) & (a[:, 1] >= n0) & (a[:, 1] < n0 + size)
    lamps = [[x, y, "lot" if k else "road", w] for x, y, k, w in a[own]]
    mean = lambda a, k: a.reshape(a.shape[0] // k, k, a.shape[1] // k, k, 3).mean((1, 3))  # noqa: E731
    thumb = np.concatenate([mean(lin, 4 // res), mean(gl, 2)], -1).astype(np.float32)
    return webp(alb, g["webp_quality"]), webp(gl8, g["glow_quality"]), lamps, thumb
