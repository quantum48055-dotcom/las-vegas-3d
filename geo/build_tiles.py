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

RAW_DIR = os.path.join(os.environ["LV_TILES_OUT"], "raw") if os.environ.get("LV_TILES_OUT") else os.path.join(ROOT, "build", "raw")
OUT_DIR = os.environ.get("LV_TILES_OUT") or os.path.join(ROOT, "web", "tiles")
CACHE = os.path.join(OUT_DIR, ".cache.json")
DATA_INPUTS = ["data/aoi.json", "data/landmarks.json", "data/facade.json", "data/dem/hero_10m.tif",
               "data/dem/ring_30m.tif"]  # per-tile geometry inputs
GROUND = {"name": "desert_ground", "pbrMetallicRoughness":
          {"baseColorFactor": [0.38, 0.25, 0.14, 1.0], "metallicFactor": 0.0, "roughnessFactor": 0.95}}  # linear (sRGB ~165,137,105)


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
    return mesh_primitive(pos, [0, 2, 1, 0, 3, 2], normals=[[0, 1, 0]] * 4, uvs=uv, material=0)


def build_placeholder(tile, raw_path):
    cx, cn = tile["center_en"]
    prim = ground_quad(cx, -cn, tile["size_m"])
    mats = [GROUND]
    return write_glb(raw_path, [(tile["id"] + "_ground", [prim])], mats,
                     extras={"tile": tile["id"], "kind": tile["kind"]})


def build_hero(tile, raw_path):
    """Hero tile: DEM terrain patch + profiled landmarks whose anchor lies in the tile (OSM buildings in P1)."""
    from geo.landmarks import landmark_meshes, landmarks_in_tile
    from geo.terrain import terrain_patch
    lm_mats = load_json("data/landmarks.json")["materials"]
    names = sorted(k for k in lm_mats if not k.startswith("_"))
    mats = [GROUND] + [{"name": k, "pbrMetallicRoughness": lm_mats[k]} for k in names]
    index = {k: i + 1 for i, k in enumerate(names)}
    meshes = [(tile["id"] + "_terrain", [terrain_patch(tile, material=0)])]
    for k, lm in enumerate(landmarks_in_tile(tile)):
        seed = ((k + 1) * 0.6180339887 + 0.1959) % 1.0  # fixed, deterministic
        meshes += landmark_meshes(lm, index, seed)[0]
    return write_glb(raw_path, meshes, mats, extras={"tile": tile["id"], "kind": tile["kind"]})


def landmark_report(manifest_tiles):
    """Measure each built landmark's top above its DEM base from the shipped GLBs."""
    from geo.export import read_glb_json
    from geo.landmarks import landmark_local
    from geo.terrain import ground_y
    lms = {lm["id"]: lm for lm in load_json("data/landmarks.json")["landmarks"] if "profile" in lm or "wheel" in lm}
    out = []
    for t in manifest_tiles:
        g = read_glb_json(os.path.join(OUT_DIR, t["id"] + ".glb"))
        for lid, lm in lms.items():
            tops = [g["accessors"][p["attributes"]["POSITION"]]["max"][1]
                    for m in g["meshes"] if m["name"].startswith(lid + "__") for p in m["primitives"]]
            if not tops:
                continue
            base = float(ground_y(*landmark_local(lm)))
            meas = max(tops) - base
            out.append({"id": lid, "tile": t["id"], "base_y": round(base, 3), "measured_m": round(meas, 2),
                        "height_m": lm["height_m"], "err_pct": round(abs(meas - lm["height_m"]) / lm["height_m"] * 100, 3)})
    return out


def build_ring(tile, raw_path):
    """Far terrain ring: the 30 m ring DEM on a coarse grid, holed where finer tiles exist (P1 #2)."""
    from geo.terrain import ring_patch
    finer = [t for t in load_json("data/aoi.json")["tiles"] if t["kind"] not in ("ring",)]
    return write_glb(raw_path, [(tile["id"] + "_terrain", ring_patch(tile, finer, material=0))], [GROUND],
                     extras={"tile": tile["id"], "kind": tile["kind"]})


BUILDERS = {"placeholder": build_placeholder, "hero": build_hero, "ring": build_ring}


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
    # Loop 12 (#7): world-space box from the POSITION accessor min/max (nodes carry no transforms), for streaming.
    pa = [g["accessors"][p["attributes"]["POSITION"]] for m in g["meshes"] for p in m["primitives"]]
    lo = [round(min(a["min"][i] for a in pa), 2) for i in range(3)]
    hi = [round(max(a["max"][i] for a in pa), 2) for i in range(3)]
    return {"bytes": os.path.getsize(path), "tris": tris, "primitives": prims, "bbox": [lo, hi]}


def build_all(force=False):
    t0 = time.time()
    os.makedirs(RAW_DIR, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) and not force else {}
    aoi = load_json("data/aoi.json")
    manifest = {"crs": aoi["crs"], "origin": aoi["origin"], "datum_m": aoi["datum_m"],
                "credits": ["© OpenStreetMap contributors", "USGS 3DEP"],
                "facade": load_json("data/facade.json"), "led": load_json("data/led.json"), "led_materials": sorted({sp["material"] for lm in load_json("data/landmarks.json")["landmarks"] for sp in lm.get("parts", {}).values() if sp.get("led")}), "carpet": load_json("data/carpet.json"), "lighting": load_json("data/lighting.json"),
                "cameras": load_json("data/cameras.json"), "tour": load_json("data/splines.json")["tour"],
                "streaming": load_json("data/streaming.json"), "tiles": []}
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
                                  "size_m": tile["size_m"], "hash": h, **st,
                                  **({"extent_en": tile["extent_en"], "step_m": tile["step_m"]}
                                     if tile["kind"] == "ring" else {})})
    manifest["landmarks"] = landmark_report(manifest["tiles"])
    manifest["landmark_err_pct"] = max((x["err_pct"] for x in manifest["landmarks"]), default=None)
    from geo.hotspots import build_hotspots
    manifest["hotspots"] = build_hotspots(manifest["landmarks"])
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
