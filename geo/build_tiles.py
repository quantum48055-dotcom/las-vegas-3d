"""Build per-tile GLBs + web/tiles/manifest.json from data/ (functions only, fixed seeds).

Usage: python3 -m geo.build_tiles [--force]
Content-hash cache: a tile is rebuilt only when its inputs (tile spec, data files, geo code) change.
Raw GLBs go to build/raw/, then gltf-transform normalises them into web/tiles/.
"""
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

import numpy as np

from geo.export import mesh_primitive, write_glb
from geo.project import ROOT, load_json

RAW_DIR = os.path.join(ROOT, "build", "raw")
OUT_DIR = os.path.join(ROOT, "web", "tiles")
CACHE = os.path.join(OUT_DIR, ".cache.json")
DATA_INPUTS = ["data/aoi.json", "data/landmarks.json", "data/facade.json"]  # per-tile geometry inputs


def gltf_transform_bin():
    tools = os.environ.get("LV_TOOLS", os.path.expanduser("~/.lv3d_tools"))
    cand = os.path.join(tools, "node_modules", ".bin", "gltf-transform")
    return cand if os.path.exists(cand) else shutil.which("gltf-transform")


def tile_hash(tile):
    h = hashlib.sha256(json.dumps(tile, sort_keys=True).encode())
    for rel in DATA_INPUTS + sorted(glob.glob(os.path.join(ROOT, "geo", "*.py"))):
        path = rel if os.path.isabs(rel) else os.path.join(ROOT, rel)
        with open(path, "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:16]


def ground_quad(cx, cz, size, y=0.0):
    """Flat ground quad in scene axes, UVs in metres."""
    s = size / 2.0
    pos = [[cx - s, y, cz - s], [cx + s, y, cz - s], [cx + s, y, cz + s], [cx - s, y, cz + s]]
    uv = [[0, 0], [size, 0], [size, size], [0, size]]
    return mesh_primitive(pos, [0, 2, 1, 0, 3, 2], normals=[[0, 1, 0]] * 4, uvs=uv,
                          colors=[[0, 0, 0, 1]] * 4, material=0)


def build_placeholder(tile, raw_path):
    cx, cn = tile["center_en"]
    prim = ground_quad(cx, -cn, tile["size_m"])
    mats = [{"name": "desert_ground", "pbrMetallicRoughness":
             {"baseColorFactor": [0.62, 0.52, 0.40, 1.0], "metallicFactor": 0.0, "roughnessFactor": 0.95}}]
    return write_glb(raw_path, [(tile["id"] + "_ground", [prim])], mats,
                     extras={"tile": tile["id"], "kind": tile["kind"]})


BUILDERS = {"placeholder": build_placeholder}


def finalize(raw_path, out_path):
    gt = gltf_transform_bin()
    if gt:
        r = subprocess.run([gt, "copy", raw_path, out_path], capture_output=True, text=True)
        if r.returncode == 0:
            return "gltf-transform"
        sys.stderr.write(r.stderr)
    shutil.copyfile(raw_path, out_path)
    return "copy"


def tile_stats(path):
    from geo.export import read_glb_json
    g = read_glb_json(path)
    tris = sum(g["accessors"][p["indices"]]["count"] // 3 for m in g["meshes"] for p in m["primitives"])
    prims = sum(len(m["primitives"]) for m in g["meshes"])
    return {"bytes": os.path.getsize(path), "tris": tris, "primitives": prims}


def build_all(force=False):
    t0 = time.time()
    os.makedirs(RAW_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) and not force else {}
    aoi = load_json("data/aoi.json")
    manifest = {"crs": aoi["crs"], "origin": aoi["origin"], "datum_m": aoi["datum_m"],
                "credits": ["© OpenStreetMap contributors", "USGS 3DEP"],
                "facade": load_json("data/facade.json"), "lighting": load_json("data/lighting.json"),
                "cameras": load_json("data/cameras.json"), "tour": load_json("data/splines.json")["tour"],
                "tiles": []}
    rebuilt = 0
    for tile in aoi["tiles"]:
        h = tile_hash(tile)
        out = os.path.join(OUT_DIR, tile["id"] + ".glb")
        if cache.get(tile["id"]) != h or not os.path.exists(out):
            raw = os.path.join(RAW_DIR, tile["id"] + ".glb")
            BUILDERS[tile["kind"]](tile, raw)
            finalize(raw, out)
            cache[tile["id"]] = h
            rebuilt += 1
        st = tile_stats(out)
        cx, cn = tile["center_en"]
        manifest["tiles"].append({"id": tile["id"], "url": "tiles/" + tile["id"] + ".glb",
                                  "kind": tile["kind"], "center": [cx, 0.0, -cn],
                                  "size_m": tile["size_m"], "hash": h, **st})
    with open(os.path.join(OUT_DIR, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)
    with open(CACHE, "w") as f:
        json.dump(cache, f, indent=2)
    summary = {"tiles": len(manifest["tiles"]), "rebuilt": rebuilt, "build_s": round(time.time() - t0, 2)}
    print(json.dumps(summary))
    return summary


if __name__ == "__main__":
    np.random.seed(1959)
    build_all(force="--force" in sys.argv)
