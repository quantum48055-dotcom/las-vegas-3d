# Loop 15 — real buildings for the hero corridor from USGS 3DEP lidar (#4)

## Teacher
Inputs: STATE.json (loop 15, last_kept 51), PENALTIES.md: #4 (no buildings, 12 pts) is the top item. OSM hosts stay blocked and
are not retried or mirrored. The spec's second geodata source, USGS 3DEP, also publishes the April 2023 Clark County lidar
(project NV_ClarkCo_2_B22, public domain) on its AWS open-data bucket, which this machine can read. Lidar gives measured roof
heights and outlines, so the hero corridor can have real massing without OSM. OSM would still add names and road classes.

**Objective:** every hero tile (133) carries extruded real buildings: lidar → 1 m raster (not committed) → roof-level polygons
(data/lidar/buildings.json.gz, committed) → facade meshes in the tiles; web tiles meshopt-compressed.

## Acceptance checks
1. Polygons cover ≥ 95 % of the lidar building area (> 4 m, ≥ 100 m²) in the hero corridor; ≤ 5 % of polygon area off-building.
2. All 133 hero tiles build, deterministic, full rebuild ≤ 2 min; data/ ≤ 60 MB.
3. G3 holds: initial load ≤ 12 MB, tile ≤ 2 MB, ≤ 250 draw calls, ≤ 2.5 M tris, measured in the live viewer.
4. Published heights vs lidar: median error over the resort towers ≤ 5 %.
5. Day and night previews in both renderers show the Strip's real layout; previous landmark checks still pass.

## Student
- geo/lidar_fetch.py (EPT octree nodes → 1 m raster: top, ground, intensity, returns, bridge deck, water), geo/lidar_features.py
  (ground fill, height above ground, tree/wire/deck removal, roof levels, polygons; also ground surface codes + trees for loops 16+).
- geo/buildings.py (whole-bay facade UVs, seeds, types, published-height override for 14 resort towers), geo/build_tiles.py (parallel,
  hero grid, sunk base ground so unloaded tiles leave no hole), geo/optimize.mjs (meshopt), viewer MeshoptDecoder, Blender loads raw tiles.
- night_street camera moved onto the real Boulevard; night occupancy 0.45 → 0.30, emission 2.0 → 1.3.

## Evaluator / Decide
Separate evaluator subagent: 64 (geo 18, day 9, night 10, web 14, code 13). Acceptance 1–5 pass (4: median 4.6 %). KEEP: 64 > 51.
