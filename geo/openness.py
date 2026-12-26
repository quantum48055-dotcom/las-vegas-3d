"""How much sky the ground and the roofs see (loop 40): one coarse map of the city from the lidar buildings, for the viewer's ambient light
(web/zones.js). Cycles traces this; the viewer multiplies the sky light by it. Written to web/tiles/openness.webp, 255 = open sky."""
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


def write_openness(path, cells, size_m):
    from PIL import Image
    top, west, north = height_map(cells, size_m)
    img = Image.fromarray(np.round(sky_share(top) * 255).astype(np.uint8))
    img.save(path, quality=70, method=6)
    return {"url": "tiles/" + os.path.basename(path), "west": float(west), "north": float(north), "width_m": img.width * CELL_M, "depth_m": img.height * CELL_M,
            "bytes": os.path.getsize(path)}


if __name__ == "__main__":
    import json
    m = json.load(open(os.path.join(ROOT, "web", "tiles", "manifest.json")))
    print(write_openness(os.path.join(ROOT, "web", "tiles", "openness.webp"), sorted({q for t in m["tiles"] for q in t.get("cells", [])}), 500))
