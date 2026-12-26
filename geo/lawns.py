"""Which bright ground is grass and which is desert soil (loop 44, functions only): to the lidar's near-infrared laser pale soil is as bright as
a lawn. Grass in Las Vegas is planted, so a bright patch without trees around it is soil. -> data/lidar/bare_soil.webp, a mask of the city at
STEP metres which geo/ground.py surface_cell uses. One-off run after geo.lidar_features: python3 -m geo.lawns"""
import glob
import json
import os

import numpy as np
from scipy import ndimage as ndi

from geo.project import ROOT, load_json

STEP = 4
OUT = os.path.join(ROOT, "data", "lidar", "bare_soil.webp")


def main():
    from PIL import Image

    from geo.ground import CELL, SURF_DIR, ground_classes, surface_window
    g = load_json("data/ground.json")
    keys = sorted(tuple(int(v) for v in os.path.basename(p)[:-5].split("_")) for p in glob.glob(os.path.join(SURF_DIR, "*.webp")))
    lo, hi, n = np.min(keys, 0), np.max(keys, 0), CELL // STEP
    lawn, tree = (np.zeros(((hi[1] - lo[1] + 1) * n, (hi[0] - lo[0] + 1) * n), np.float32) for _ in range(2))
    for i, j in keys:
        c = ground_classes(surface_window(i * CELL, j * CELL, CELL, raw=True), g)
        for whole, part in ((lawn, "lawn"), (tree, "tree")):
            a = c[part][40:-40, 40:-40].reshape(n, STEP, n, STEP).mean((1, 3))
            whole[(j - lo[1]) * n:(j - lo[1] + 1) * n, (i - lo[0]) * n:(i - lo[0] + 1) * n] = a
    lab, count = ndi.label(ndi.binary_closing(lawn > 0.5, iterations=1), np.ones((3, 3)))
    near = ndi.grey_dilation(lab, size=(9, 9))  # the patch and 16 m around it
    ids = np.arange(1, count + 1)
    area = ndi.sum_labels(np.ones_like(tree), near, ids)
    green = ndi.sum_labels(tree, near, ids) / np.maximum(area, 1)
    soil = np.concatenate([[False], green < g["lawn_trees"]])[near]
    Image.fromarray((soil * 255).astype(np.uint8)).save(OUT, lossless=True)
    print("LAWNS_OK " + json.dumps({"patches": count, "soil": int((green < g["lawn_trees"]).sum()), "soil_km2": round(float(soil[lawn > 0.5].sum()) * STEP ** 2 / 1e6, 2),
                                    "lawn_km2": round(float((lawn > 0.5).sum()) * STEP ** 2 / 1e6, 2), "corner": [int(lo[0]), int(lo[1])], "bytes": os.path.getsize(OUT)}))


if __name__ == "__main__":
    main()
