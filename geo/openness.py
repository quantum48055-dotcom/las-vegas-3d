"""How much sky the ground and the roofs see (loop 40): one coarse map of the city from the lidar buildings, for the viewer's ambient light
(web/zones.js). Cycles traces this; the viewer multiplies the sky light by it. Written to web/tiles/openness.webp, 255 = open sky.
To its right stand two maps at half the resolution (loop 43): the street light lying on the ground (square root of its share of the
brightest) above, the ground's height below, so that the viewer can light walls, trees and cars from the lit street."""
import os

import numpy as np

from geo.buildings import tile_buildings
from geo.project import ROOT
from geo.terrain import ground_y

CELL_M = 6.0
REACH_M = (6, 12, 18, 27, 40, 60, 90, 135, 200, 300)
AZIMUTHS = 16


def height_map(cells, size_m):
    """Top height of ground and buildings on a CELL_M raster over `cells` ("i_j" of size_m): (array, west, north)."""
    from rasterio.features import rasterize
    from rasterio.transform import from_origin
    ij = np.array([[int(v) for v in q.split("_")] for q in cells])
    west, north = ij[:, 0].min() * size_m, (ij[:, 1].max() + 1) * size_m
    w, h = int((ij[:, 0].max() + 1) * size_m - west) // int(CELL_M) + 1, int(north - ij[:, 1].min() * size_m) // int(CELL_M) + 1
    e, n = np.meshgrid(west + (np.arange(w) + 0.5) * CELL_M, north - (np.arange(h) + 0.5) * CELL_M)
    top = ground_y(e, n).astype(np.float32)
    b = sorted(((x["z0"] + x["h"], x["poly"]) for x in tile_buildings(cells)), key=lambda t: t[0])
    roofs = rasterize([(p, z) for z, p in b], out_shape=(h, w), transform=from_origin(west, north, CELL_M, CELL_M), fill=-1e4, dtype="float32")
    return np.maximum(top, roofs), west, north


def sky_share(top):
    """Share of the cosine-weighted sky above each cell: mean over directions of cos^2 of the horizon angle."""
    total = np.zeros_like(top)
    for a in np.arange(AZIMUTHS) * 2 * np.pi / AZIMUTHS:
        steep = np.zeros_like(top)
        for d in REACH_M:
            dx, dy = int(round(np.cos(a) * d / CELL_M)), int(round(np.sin(a) * d / CELL_M))
            steep = np.maximum(steep, (np.roll(top, (dy, dx), (0, 1)) - top) / np.hypot(dx, dy).clip(1) / CELL_M)
        total += 1 / (1 + steep * steep)
    return total / AZIMUTHS


def street_light(cells, size_m, west, north, shape, raw_dir):
    """(glow, height) on a raster of 2 x CELL_M: the red channel of the tiles' night glow (4 m thumbnails, row 0 = south), blurred to what a wall
    above it sees, and the terrain height."""
    from PIL import Image
    from scipy import ndimage as ndi
    h, w = shape
    step = 2 * CELL_M
    glow = np.zeros((int(np.ceil(h * step / 4)), int(np.ceil(w * step / 4))), np.float32)
    n = size_m // 4
    for q in cells:
        i, j = (int(v) for v in q.split("_"))
        p, r, c = os.path.join(raw_dir, f"thumb_{q}.npy"), int((north - (j + 1) * size_m) / 4), int((i * size_m - west) / 4)
        if os.path.exists(p):
            t = np.load(p)[::-1, :, 3]
            glow[r:r + n, c:c + n] = t[:glow.shape[0] - r, :glow.shape[1] - c]
    glow = ndi.gaussian_filter(glow, 2.0)
    glow = np.asarray(Image.fromarray(glow).resize((w, h), Image.BOX, (0, 0, w * step / 4, h * step / 4)))
    e, y = np.meshgrid(west + (np.arange(w) + 0.5) * step, north - (np.arange(h) + 0.5) * step)
    return glow, ground_y(e, y).astype(np.float32)


def write_openness(path, cells, size_m, raw_dir):
    from PIL import Image
    top, west, north = height_map(cells, size_m)
    sky = np.round(sky_share(top) * 255).astype(np.uint8)
    h, w = sky.shape[0] // 2, (sky.shape[1] + 1) // 2
    glow, y = street_light(cells, size_m, west, north, (h, w), raw_dir)
    peak, low, span = float(np.percentile(glow, 99.9)), float(y.min()), float(np.ptp(y))
    side = np.concatenate([np.sqrt(np.clip(glow / peak, 0, 1)), (y - low) / span])
    sky = sky[:2 * h]
    img = Image.fromarray(np.concatenate([sky, np.round(side * 255).astype(np.uint8)], 1))
    img.save(path, quality=70, method=6)
    return {"url": "tiles/" + os.path.basename(path), "west": float(west), "north": float(north), "width_m": sky.shape[1] * CELL_M, "depth_m": sky.shape[0] * CELL_M,
            "sky_part": sky.shape[1] / img.width, "street": {"peak": round(peak, 5), "low_m": round(low, 2), "span_m": round(span, 2)},
            "bytes": os.path.getsize(path)}


if __name__ == "__main__":
    import json
    m = json.load(open(os.path.join(ROOT, "web", "tiles", "manifest.json")))
    print(write_openness(os.path.join(ROOT, "web", "tiles", "openness.webp"), sorted({q for t in m["tiles"] for q in t.get("cells", [])}), 500, os.path.join(ROOT, "build", "raw")))
