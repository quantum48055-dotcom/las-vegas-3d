"""Derive the hero-corridor + context-ring tile grid into data/aoi.json["grid"]. Functions only.

Corridor = buffer around the Boulevard polyline (data/aoi.json "corridor") plus point buffers.
Hero cells (hero_tile_m) intersect the hero buffer; context cells (context_tile_m) intersect the
context buffer and keep the quadrants not already covered by hero cells. Cells align to the local
origin, ids are deterministic: h_<i>_<j> / c_<i>_<j> with i = floor(east/size), j = floor(north/size).
Run: python3 -m geo.aoi_grid
"""
import json
import math
import os
import sys

from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union

from geo.project import lonlat_to_local

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def corridor_geoms(aoi):
    cor = aoi["corridor"]
    line = LineString([lonlat_to_local(lon, lat) for lat, lon in cor["polyline_latlon"]])
    extras = [Point(*lonlat_to_local(p["lon"], p["lat"])).buffer(p["buffer_m"]) for p in cor["extra_points"]]
    g = aoi["grid"]
    hero = unary_union([line.buffer(g["hero_buffer_m"])] + extras)
    context = unary_union([line.buffer(g["context_buffer_m"]), hero])
    return line, hero, context


def cells(geom, size):
    minx, miny, maxx, maxy = geom.bounds
    out = []
    for i in range(math.floor(minx / size), math.floor(maxx / size) + 1):
        for j in range(math.floor(miny / size), math.floor(maxy / size) + 1):
            b = box(i * size, j * size, (i + 1) * size, (j + 1) * size)
            if b.intersects(geom) and b.intersection(geom).area > 1.0:
                out.append((i, j, b))
    return out


def build_grid(aoi):
    g = aoi["grid"]
    hs, cs = g["hero_tile_m"], g["context_tile_m"]
    line, hero, context = corridor_geoms(aoi)
    hero_cells = cells(hero, hs)
    hero_ids = {(i, j) for i, j, _ in hero_cells}
    tiles = [{"id": f"h_{i}_{j}", "kind": "hero", "size_m": hs,
              "center_en": [(i + 0.5) * hs, (j + 0.5) * hs]} for i, j, _ in hero_cells]
    ratio = cs // hs
    for i, j, b in cells(context, cs):
        quads = [(i * ratio + a, j * ratio + c) for a in range(ratio) for c in range(ratio)]
        keep = [q for q in quads if q not in hero_ids]
        if keep:
            tiles.append({"id": f"c_{i}_{j}", "kind": "context", "size_m": cs,
                          "center_en": [(i + 0.5) * cs, (j + 0.5) * cs],
                          "quadrants": [f"h_{a}_{c}" for a, c in keep]})
    stats = {"hero_tiles": len(hero_cells), "context_tiles": len(tiles) - len(hero_cells),
             "corridor_len_m": round(line.length, 1), "hero_area_km2": round(hero.area / 1e6, 2),
             "context_area_km2": round(context.area / 1e6, 2)}
    return tiles, stats


def main():
    path = os.path.join(ROOT, "data", "aoi.json")
    aoi = json.load(open(path))
    tiles, stats = build_grid(aoi)
    aoi["grid_tiles"] = tiles
    aoi["grid_stats"] = stats
    with open(path, "w") as f:
        json.dump(aoi, f, indent=2)
    print(json.dumps(stats))
    return 0


if __name__ == "__main__":
    sys.exit(main())
