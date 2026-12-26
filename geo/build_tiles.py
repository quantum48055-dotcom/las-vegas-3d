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
from geo.pack import REC, deflate_file, pack_props
from geo.export import merge_primitives, mesh_primitive, write_glb
from geo.neon import neon_primitive
from geo.project import ROOT, load_json
from geo.prop_shapes import manifest_shapes
from geo.tour import build_tour

RAW_DIR = os.path.join(os.environ["LV_TILES_OUT"], "raw") if os.environ.get("LV_TILES_OUT") else os.path.join(ROOT, "build", "raw")
OUT_DIR = os.environ.get("LV_TILES_OUT") or os.path.join(ROOT, "web", "tiles")
CACHE = os.path.join(OUT_DIR, ".cache.json")
DATA_INPUTS = ["data/aoi.json", "data/landmarks.json", "data/facade.json", "data/dem/hero_10m.tif",
               "data/dem/ring_30m.tif", "data/lidar/buildings.json.gz", "data/lidar/trees.json.gz", "data/ground.json", "data/neon.json", "data/props.json", "data/road_lines.json.gz", "data/lidar/cars.json.gz", "data/valley.json", "data/lidar/valley.webp"]  # per-tile geometry inputs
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
    out = [t for t in aoi["tiles"] if t["kind"] in ("ring", "far")] + [t for t in aoi["grid_tiles"] if t["kind"] in aoi["build_kinds"]]
    only = os.environ.get("LV_ONLY")  # comma-separated tile ids (eval determinism sample)
    return [t for t in out if t["id"] in only.split(",")] if only else out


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
NEON = {"name": "neon", "pbrMetallicRoughness": {"baseColorFactor": [0.05, 0.05, 0.055, 1.0], "metallicFactor": 0.0, "roughnessFactor": 0.5}}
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


def landmark_material(name, spec):
    em = {"emissiveFactor": spec["emissiveFactor"]} if "emissiveFactor" in spec else {}
    return {"name": name, "pbrMetallicRoughness": {k: v for k, v in spec.items() if k != "emissiveFactor"}, **em}


def build_hero(tile, raw_path):
    """Hero tile: DEM terrain patch + profiled landmarks whose anchor lies in the tile (OSM buildings in P1)."""
    from geo.landmarks import landmark_meshes, landmarks_in_tile
    from geo.terrain import terrain_patch
    lm_mats = load_json("data/landmarks.json")["materials"]
    names = sorted(k for k in lm_mats if not k.startswith("_"))
    from geo.ground import tile_textures
    s = tile["size_m"]
    e0, n0 = tile["center_en"][0] - s / 2, tile["center_en"][1] - s / 2
    levels = tile_buildings(cells_of(tile))
    from geo.pavement import pavement_primitive, tile_strips
    walks = tile_strips(tile, levels) if tile["kind"] == "hero" else []
    alb, glow, lamps, thumb = tile_textures(e0, n0, s, GROUND_PX, np.load(os.path.join(RAW_DIR, "lamps.npy")), levels, walks)
    for q in cells_of(tile):  # 4 m thumbnails per 500 m cell for the far-city atlas (geo/farcity.py)
        i, j = (int(v) for v in q.split("_"))
        x, y = int((i * 500 - e0) / 4), int((j * 500 - n0) / 4)
        np.save(os.path.join(RAW_DIR, f"thumb_{q}.npy"), thumb[y:y + 125, x:x + 125])
    ground = {"name": "lidar_ground_" + tile["id"], "emissiveFactor": [1.0, 1.0, 1.0], "emissiveTexture": {"index": 1},
              "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0.0, "roughnessFactor": 0.92}}
    mats = [ground] + [landmark_material(k, lm_mats[k]) for k in names]
    index = {k: i + 1 for i, k in enumerate(names)}
    keep = {tuple(int(v) for v in q.split("_")) for q in cells_of(tile)}
    from geo.buildings import roofs_primitive
    extra = [p for p in (roofs_primitive(levels, tile, 0), pavement_primitive(walks, tile, 0)) if p]  # same texture and draw call as the ground
    meshes = [(tile["id"] + "_terrain", [merge_primitives([terrain_patch(tile, step_m=TERRAIN_STEP_M, material=0, unit_uv=True, cells=keep)] + extra)])]
    for k, lm in enumerate(landmarks_in_tile(tile)):
        seed = ((k + 1) * 0.6180339887 + 0.1959) % 1.0  # fixed, deterministic
        meshes += landmark_meshes(lm, index, seed)[0]
    from geo.props import tile_props
    tile_props(tile, cells_of(tile), levels, lamps).tofile(raw_path[:-4] + ".props")
    blds = buildings_primitive(levels, len(mats), roofs=False)
    if blds:
        mats.append(BUILDING)
        meshes.append((tile["id"] + "_buildings", [blds]))
    neon = neon_primitive(levels, len(mats))
    if neon:
        mats.append(NEON)
        meshes.append((tile["id"] + "_neon", [neon]))
    return write_glb(raw_path, meshes, mats, extras={"tile": tile["id"], "kind": tile["kind"]},
                     images=[("lidar_albedo_" + tile["id"], alb), ("lidar_glow_" + tile["id"], glow)])


def landmark_report(manifest_tiles):
    """Measure each built landmark's top above its DEM base from the shipped GLBs."""
    from geo.export import read_glb_json
    from geo.landmarks import anchor, is_built
    from geo.terrain import ground_y
    lms = {lm["id"]: lm for lm in load_json("data/landmarks.json")["landmarks"] if is_built(lm)}
    out = []
    for t in manifest_tiles:
        g = read_glb_json(os.path.join(RAW_DIR, t["id"] + ".glb"))
        for lid, lm in lms.items():
            tops = [g["accessors"][p["attributes"]["POSITION"]]["max"][1]
                    for m in g["meshes"] if m["name"].startswith(lid + "__") for p in m["primitives"]]
            if not tops:
                continue
            base = float(ground_y(*anchor(lm)))
            meas = max(tops) - base
            out.append({"id": lid, "tile": t["id"], "base_y": round(base, 3), "measured_m": round(meas, 2),
                        "height_m": lm["height_m"], "err_pct": round(abs(meas - lm["height_m"]) / lm["height_m"] * 100, 3)})
    return out


def light_zones(built):
    """Glowing capsules of the big light sources (web/zones.js): the canopy vault, the sphere, the sign; colour = mean radiance at scale 1."""
    led = load_json("data/led.json")
    mean = [(a + b) / 2 * (led["base"] + (1 - led["base"]) * 0.375) for a, b in zip(led["color_a"], led["color_b"])]
    lms, out = {x["id"]: x for x in load_json("data/landmarks.json")["landmarks"]}, []
    from geo.landmarks import anchor
    for b in built:
        lm = lms[b["id"]]
        e, n = anchor(lm)
        if "vault" in lm:
            x0, y0, x1, y1 = lm["vault"]["axis_en"]
            y = b["base_y"] + b["measured_m"] - 5.0
            out.append({"id": b["id"], "kind": "led", "a": [x0, y, -y0], "b": [x1, y, -y1], "r": lm["vault"]["width_m"] / 2, "color": [round(c * k, 4) for c, k in zip(mean, (1.3, 1.05, 1.0))]})  # plus what the houses and the pink paving throw back
        elif b["id"] == "sphere":
            r = lm["diameter_m"] / 2 if "diameter_m" in lm else lm["width_m"] / 2
            c = [round(e, 2), b["base_y"] + b["measured_m"] - r, round(-n, 2)]
            out.append({"id": b["id"], "kind": "led", "a": c, "b": c, "r": r, "color": mean})
        elif "sign" in lm:
            c = [round(e, 2), b["base_y"] + b["measured_m"] * 0.6, round(-n, 2)]
            out.append({"id": b["id"], "kind": "glow", "a": c, "b": c, "r": 2.2, "color": [0.4, 0.34, 0.27]})
    return out


def build_ring(tile, raw_path):
    """Far terrain ring: the 30 m ring DEM on a coarse grid, holed where finer tiles exist (P1 #2)."""
    from geo.terrain import ring_patch
    aoi = load_json("data/aoi.json")
    finer = [t for t in aoi["grid_tiles"] if t["kind"] in aoi["build_kinds"]]
    from geo.valley import ring_assets, split_ring
    prims = split_ring(ring_patch(tile, finer, material=0, hero_step_m=TERRAIN_STEP_M), tile["extent_en"], load_json("data/valley.json")["extent_en"])
    mats, images = ring_assets(tile["extent_en"])
    return write_glb(raw_path, [(tile["id"] + "_valley", prims[:1]), (tile["id"] + "_mountains", prims[1:])], mats, images=images,
                     extras={"tile": tile["id"], "kind": tile["kind"]})


def build_far_tile(tile, raw_path):
    from geo.farcity import build_far
    aoi = load_json("data/aoi.json")
    rows = tile["cell_rows"]
    return build_far(tile, rows, [t for t in aoi["grid_tiles"] if t["kind"] in aoi["build_kinds"]], raw_path, BUILDING)


BUILDERS = {"placeholder": build_placeholder, "hero": build_hero, "context": build_hero, "ring": build_ring, "far": build_far_tile}


def optimize_tiles(jobs):
    """raw GLB -> web GLB (geo/optimize.mjs: quantise + meshopt), split over 4 Node processes; plain copy without the tools."""
    tools = os.environ.get("LV_TOOLS", os.path.expanduser("~/.lv3d_tools"))
    if not jobs:
        return "cached"
    if not os.path.isdir(os.path.join(tools, "node_modules", "@gltf-transform")):
        for j in jobs:
            deflate_file(j["raw"], j["out"])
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
    prims = len({(p["material"], m["name"] if not m["name"].startswith("far_") else "") for m in g["meshes"] for p in m["primitives"]})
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
                "facade": load_json("data/facade.json"), "neon": load_json("data/neon.json"), "led": load_json("data/led.json"), "led_materials": sorted({sp["material"] for lm in load_json("data/landmarks.json")["landmarks"] for sp in lm.get("parts", {}).values() if sp.get("led")}), "lighting": load_json("data/lighting.json"),
                "cameras": load_json("data/cameras.json"), "tour": build_tour(),
                "streaming": load_json("data/streaming.json"), "quality": load_json("data/quality.json"), "props": manifest_shapes(load_json("data/props.json")), "tiles": []}
    tiles = build_list(aoi)
    base, path = input_hash() + surface_hash(), lambda d, t: os.path.join(d, t["id"] + (".glb.z" if d == OUT_DIR else ".glb"))  # noqa: E731
    hashes = {t["id"]: tile_hash(t, base) for t in tiles}
    stale = [t for t in tiles if cache.get(t["id"]) != hashes[t["id"]] or not os.path.exists(path(OUT_DIR, t)) or not os.path.exists(path(RAW_DIR, t))]
    with ProcessPoolExecutor(4) as ex:
        if stale:
            from geo.ground import cell_lamps
            keys = sorted({tuple(int(v) for v in q.split("_")) for t in aoi["grid_tiles"] if t["kind"] in ("hero", "context") for q in cells_of(t)})
            np.save(os.path.join(RAW_DIR, "lamps.npy"), np.array([x for c in ex.map(cell_lamps, keys, chunksize=8) for x in c], float))
        list(ex.map(build_raw, [t for t in stale if t["kind"] != "far"], chunksize=2))
    for t in stale:  # needs every tile's ground thumbnail
        if t["kind"] == "far":
            build_raw(t)
    optimize_tiles([{"raw": path(RAW_DIR, t), "out": path(OUT_DIR, t), "join": t["kind"] == "far"} for t in stale])
    for t in stale:
        if t["kind"] in ("hero", "context"):
            with open(path(OUT_DIR, t)[:-6] + ".props.z", "wb") as f:
                f.write(pack_props(np.fromfile(path(RAW_DIR, t)[:-4] + ".props", REC)))
    cache = {t["id"]: hashes[t["id"]] for t in tiles}
    for f in set(glob.glob(os.path.join(OUT_DIR, "*.glb*"))) - {path(OUT_DIR, t) for t in tiles}:
        [os.remove(p) for p in (f, f.split(".glb")[0] + ".props.z") if os.path.exists(p)]  # tiles that left the grid
    for tile in tiles:
        h, out = hashes[tile["id"]], path(OUT_DIR, tile)
        st = tile_stats(out, path(RAW_DIR, tile))
        cx, cn = tile["center_en"]
        manifest["tiles"].append({"id": tile["id"], "url": "tiles/" + tile["id"] + ".glb.z",
                                  "kind": tile["kind"], "center": [cx, 0.0, -cn],
                                  "size_m": tile["size_m"], "hash": h, **st,
                                  **({"cells": cells_of(tile), "props": os.path.getsize(path(RAW_DIR, tile)[:-4] + ".props") // 12, "props_bytes": os.path.getsize(out[:-6] + ".props.z")} if tile["kind"] in ("hero", "context") else {}),
                                  **({"extent_en": tile["extent_en"], "step_m": tile["step_m"]}
                                     if tile["kind"] == "ring" else {})})
    manifest["landmarks"] = landmark_report(manifest["tiles"])
    manifest["landmark_err_pct"] = max((x["err_pct"] for x in manifest["landmarks"]), default=None)
    manifest["buildings"] = sum(len(tile_buildings(cells_of(t))) for t in tiles if t["kind"] not in ("ring", "far"))
    stats = lidar_stats()
    manifest["coverage_pct"] = stats.get("hero_coverage_pct") if any(t["kind"] == "hero" for t in tiles) else None
    manifest["coverage_ref"] = "USGS 3DEP lidar building mask"
    import gzip
    manifest["roads"] = json.load(gzip.open(os.path.join(ROOT, "data", "road_lines.json.gz"), "rt"))["stats"]
    from geo.traffic import write_traffic
    manifest["traffic"] = {"url": "tiles/traffic.json", **write_traffic(os.path.join(OUT_DIR, "traffic.json"))}
    from geo.openness import write_openness
    manifest["openness"] = write_openness(os.path.join(OUT_DIR, "openness.webp"), sorted({q for t in tiles for q in (cells_of(t) if t["kind"] in ("hero", "context") else [])}), 500, RAW_DIR)
    from geo.fountain import manifest_entry
    manifest["fountain"] = manifest_entry()
    manifest["zones"] = light_zones(manifest["landmarks"])
    from geo.hotspots import build_hotspots, pano_places
    manifest["hotspots"] = build_hotspots(manifest["landmarks"])
    manifest["panos"] = pano_places()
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
