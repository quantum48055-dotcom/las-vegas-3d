"""Build per-tile GLBs + web/tiles/manifest.json from data/ (functions only, fixed seeds).

Usage: python3 -m geo.build_tiles [--force]
Content-hash cache: a tile is rebuilt only when its inputs (tile spec, data files, geo code) change.
Raw GLBs go to build/raw/, then geo/optimize.mjs compresses them into web/tiles/ (Blender loads the raw ones).
"""
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from geo.buildings import buildings_primitive, tile_buildings
from geo.export import mesh_primitive, write_glb
from geo.project import ROOT, load_json

RAW_DIR = os.path.join(os.environ["LV_TILES_OUT"], "raw") if os.environ.get("LV_TILES_OUT") else os.path.join(ROOT, "build", "raw")
OUT_DIR = os.environ.get("LV_TILES_OUT") or os.path.join(ROOT, "web", "tiles")
CACHE = os.path.join(OUT_DIR, ".cache.json")
DATA_INPUTS = ["data/aoi.json", "data/landmarks.json", "data/facade.json", "data/dem/hero_10m.tif",
               "data/dem/ring_30m.tif", "data/lidar/buildings.json.gz", "data/ground.json"]  # per-tile geometry inputs
GROUND = {"name": "desert_ground", "pbrMetallicRoughness":
          {"baseColorFactor": [0.38, 0.25, 0.14, 1.0], "metallicFactor": 0.0, "roughnessFactor": 0.95}}  # linear (sRGB ~165,137,105)


def input_hash():
    """Hash of every input all tiles share (data files + the geo code that shapes meshes)."""
    h = hashlib.sha256()
    code = sorted(p for p in glob.glob(os.path.join(ROOT, "geo", "*")) if p.endswith((".py", ".mjs")) and "lidar_" not in p)
    for path in [os.path.join(ROOT, rel) for rel in DATA_INPUTS] + code:
        if os.path.exists(path):
            with open(path, "rb") as f:
                h.update(f.read())
    return h.hexdigest()


def tile_hash(tile, base):
    return hashlib.sha256((base + json.dumps(tile, sort_keys=True)).encode()).hexdigest()[:16]


def build_list(aoi):
    """Tiles to emit: the far ring plus every grid tile of the kinds switched on in aoi.json build_kinds."""
    return [t for t in aoi["tiles"] if t["kind"] == "ring"] + [t for t in aoi["grid_tiles"] if t["kind"] in aoi["build_kinds"]]


def surface_hash():
    """Hash of the committed ground surface codes (one for all tiles; they change only when the lidar step is re-run)."""
    h = hashlib.sha256()
    for p in sorted(glob.glob(os.path.join(ROOT, "data", "lidar", "surface", "*.webp"))):
        h.update(f"{os.path.basename(p)}{os.path.getsize(p)}".encode())
    return h.hexdigest()


def cells_of(tile):
    """500 m lidar cells a tile owns: itself (hero, id h_i_j) or its listed quadrants (context)."""
    return [q[2:] for q in tile.get("quadrants", [tile["id"]])]


BUILDING = {"name": "building", "pbrMetallicRoughness": {"baseColorFactor": [0.42, 0.36, 0.29, 1.0], "metallicFactor": 0.0, "roughnessFactor": 0.8}}
GROUND_PX = 512  # albedo texels per 500 m tile side (~1 m, the lidar cell)
TERRAIN_STEP_M = 25.0  # the valley floor is nearly flat: 25 m keeps the DEM within centimetres at a sixth of the triangles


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
    from geo.ground import tile_textures
    s = tile["size_m"]
    alb, glow, _ = tile_textures(tile["center_en"][0] - s / 2, tile["center_en"][1] - s / 2, s, GROUND_PX)
    ground = {"name": "lidar_ground_" + tile["id"], "emissiveFactor": [1.0, 1.0, 1.0], "emissiveTexture": {"index": 1},
              "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0.0, "roughnessFactor": 0.92}}
    mats = [ground] + [{"name": k, "pbrMetallicRoughness": lm_mats[k]} for k in names]
    index = {k: i + 1 for i, k in enumerate(names)}
    meshes = [(tile["id"] + "_terrain", [terrain_patch(tile, step_m=TERRAIN_STEP_M, material=0, unit_uv=True)])]
    for k, lm in enumerate(landmarks_in_tile(tile)):
        seed = ((k + 1) * 0.6180339887 + 0.1959) % 1.0  # fixed, deterministic
        meshes += landmark_meshes(lm, index, seed)[0]
    blds = buildings_primitive(tile_buildings(cells_of(tile)), len(mats))
    if blds:
        mats.append(BUILDING)
        meshes.append((tile["id"] + "_buildings", [blds]))
    return write_glb(raw_path, meshes, mats, extras={"tile": tile["id"], "kind": tile["kind"]},
                     images=[("lidar_albedo_" + tile["id"], alb), ("lidar_glow_" + tile["id"], glow)])


def landmark_report(manifest_tiles):
    """Measure each built landmark's top above its DEM base from the shipped GLBs."""
    from geo.export import read_glb_json
    from geo.landmarks import landmark_local
    from geo.terrain import ground_y
    lms = {lm["id"]: lm for lm in load_json("data/landmarks.json")["landmarks"] if "profile" in lm or "wheel" in lm}
    out = []
    for t in manifest_tiles:
        g = read_glb_json(os.path.join(RAW_DIR, t["id"] + ".glb"))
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
    aoi = load_json("data/aoi.json")
    finer = [t for t in build_list(aoi) if t["kind"] != "ring"]
    prims = ring_patch(tile, finer, material=0, hero_step_m=TERRAIN_STEP_M) + [base_patch(t) for t in merge_rows(finer)]
    return write_glb(raw_path, [(tile["id"] + "_terrain", merge_prims(prims))], [GROUND],
                     extras={"tile": tile["id"], "kind": tile["kind"]})


def merge_rows(tiles):
    """Finer tiles joined into west-east strips (one patch per strip instead of one per tile)."""
    out = []
    for t in sorted(tiles, key=lambda t: (t["size_m"], t["center_en"][1], t["center_en"][0])):
        (e, n), s = t["center_en"], t["size_m"]
        if out and out[-1]["n"] == n and out[-1]["s"] == s and abs(out[-1]["e1"] - (e - s / 2)) < 1:
            out[-1]["e1"] = e + s / 2
        else:
            out.append({"n": n, "s": s, "e0": e - s / 2, "e1": e + s / 2})
    return out


def base_patch(row, step=100.0, sink=3.0):
    """Loop 15: coarse ground under the finer tiles, sunk a little, so a tile that is not resident leaves no hole."""
    from geo.terrain import ground_y, vertex_normals
    es, ns = np.arange(row["e0"], row["e1"] + 1, step), np.arange(row["n"] - row["s"] / 2, row["n"] + row["s"] / 2 + 1, step)
    E, N = np.meshgrid(es, ns)
    pos = np.stack([E, ground_y(E, N) - sink, -N], -1).reshape(-1, 3)
    k = len(es)
    i, j = np.meshgrid(np.arange(k - 1), np.arange(len(ns) - 1))
    a = (j * k + i).ravel()
    idx = np.stack([a, a + 1, a + k, a + 1, a + k + 1, a + k], 1).ravel()
    return mesh_primitive(pos, idx, normals=vertex_normals(pos, idx), uvs=pos[:, [0, 2]], material=0)


def merge_prims(prims):
    """Same-material primitives as one (one draw call)."""
    off = np.cumsum([0] + [len(p["positions"]) for p in prims[:-1]])
    out = {k: np.concatenate([p[k] for p in prims]) for k in ("positions", "normals", "uvs")}
    return [{**out, "indices": np.concatenate([p["indices"] + np.uint32(o) for p, o in zip(prims, off)]), "material": prims[0]["material"]}]


BUILDERS = {"placeholder": build_placeholder, "hero": build_hero, "ring": build_ring}


def optimize_tiles(jobs):
    """raw GLB -> web GLB (geo/optimize.mjs: quantise + meshopt), split over 4 Node processes; plain copy without the tools."""
    tools = os.environ.get("LV_TOOLS", os.path.expanduser("~/.lv3d_tools"))
    if not jobs:
        return "cached"
    if not os.path.isdir(os.path.join(tools, "node_modules", "@gltf-transform")):
        for j in jobs:
            shutil.copyfile(j["raw"], j["out"])
        return "copy"
    procs = []
    for k in range(4):
        if jobs[k::4]:
            lst = os.path.join(RAW_DIR, f"jobs_{k}.json")
            json.dump(jobs[k::4], open(lst, "w"))
            procs.append(subprocess.Popen(["node", os.path.join(ROOT, "geo", "optimize.mjs"), lst], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True))
    for p in procs:
        _, err = p.communicate()
        if p.returncode:
            raise RuntimeError("optimize.mjs: " + err[-800:])
    return "meshopt"


def build_raw(tile):
    BUILDERS[tile["kind"]](tile, os.path.join(RAW_DIR, tile["id"] + ".glb"))
    return tile["id"]


def tile_stats(path, raw):
    """Counts and world box from the raw GLB (nodes without transforms); size of the shipped, compressed file."""
    from geo.export import read_glb_json
    g = read_glb_json(raw)
    tris = sum(g["accessors"][p["indices"]]["count"] // 3 for m in g["meshes"] for p in m["primitives"])
    prims = sum(len(m["primitives"]) for m in g["meshes"])
    # Loop 12 (#7): world-space box from the POSITION accessor min/max (nodes carry no transforms), for streaming.
    pa = [g["accessors"][p["attributes"]["POSITION"]] for m in g["meshes"] for p in m["primitives"]]
    lo = [round(min(a["min"][i] for a in pa), 2) for i in range(3)]
    hi = [round(max(a["max"][i] for a in pa), 2) for i in range(3)]
    return {"bytes": os.path.getsize(path), "tris": tris, "primitives": prims, "bbox": [lo, hi]}


def lidar_stats():
    import gzip
    p = os.path.join(ROOT, "data", "lidar", "stats.json.gz")
    return json.load(gzip.open(p, "rt")) if os.path.exists(p) else {}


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
    tiles = build_list(aoi)
    base, path = input_hash() + surface_hash(), lambda d, t: os.path.join(d, t["id"] + ".glb")  # noqa: E731
    hashes = {t["id"]: tile_hash(t, base) for t in tiles}
    stale = [t for t in tiles if cache.get(t["id"]) != hashes[t["id"]] or not os.path.exists(path(OUT_DIR, t)) or not os.path.exists(path(RAW_DIR, t))]
    with ProcessPoolExecutor(4) as ex:
        list(ex.map(build_raw, stale, chunksize=4))
    optimize_tiles([{"raw": path(RAW_DIR, t), "out": path(OUT_DIR, t)} for t in stale])
    cache = {t["id"]: hashes[t["id"]] for t in tiles}
    for f in set(glob.glob(os.path.join(OUT_DIR, "*.glb"))) - {path(OUT_DIR, t) for t in tiles}:
        os.remove(f)  # tiles that left the grid
    for tile in tiles:
        h, out = hashes[tile["id"]], path(OUT_DIR, tile)
        st = tile_stats(out, path(RAW_DIR, tile))
        cx, cn = tile["center_en"]
        manifest["tiles"].append({"id": tile["id"], "url": "tiles/" + tile["id"] + ".glb",
                                  "kind": tile["kind"], "center": [cx, 0.0, -cn],
                                  "size_m": tile["size_m"], "hash": h, **st,
                                  **({"extent_en": tile["extent_en"], "step_m": tile["step_m"]}
                                     if tile["kind"] == "ring" else {})})
    manifest["landmarks"] = landmark_report(manifest["tiles"])
    manifest["landmark_err_pct"] = max((x["err_pct"] for x in manifest["landmarks"]), default=None)
    manifest["buildings"] = sum(len(tile_buildings(cells_of(t))) for t in tiles if t["kind"] != "ring")
    stats = lidar_stats()
    manifest["coverage_pct"] = stats.get("hero_coverage_pct") if any(t["kind"] == "hero" for t in tiles) else None
    manifest["coverage_ref"] = "USGS 3DEP lidar building mask"
    from geo.hotspots import build_hotspots
    manifest["hotspots"] = build_hotspots(manifest["landmarks"])
    with open(os.path.join(OUT_DIR, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)
    with open(CACHE, "w") as f:
        json.dump(cache, f, indent=2)
    summary = {"tiles": len(manifest["tiles"]), "rebuilt": len(stale), "buildings": manifest["buildings"], "mb": round(sum(t["bytes"] for t in manifest["tiles"]) / 1e6, 2), "build_s": round(time.time() - t0, 2)}
    print(json.dumps(summary))
    return summary


if __name__ == "__main__":
    np.random.seed(1959)
    build_all(force="--force" in sys.argv)
