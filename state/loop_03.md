# Loop 03 — P0 walking skeleton

## Teacher
Inputs read: STATE.json (loop 3, last_kept 13, best 13), loops.csv (loops 1–2 KEEP, no reverts),
PENALTIES.md (#2 landmarks not modelled, #5 no terrain tile, #9 COLOR_0 blackens albedo, #10 sun azimuth
mismatch). No gate failed last loop. OSM extracts are still not in data/osm/raw/ (NEEDS-YOU stands), so
the skeleton runs on DEM + landmarks.json only. Phase item L3 applies.

**Objective:** walking skeleton around the STRAT. The tower's tile (h_2_6) plus its three neighbours
(h_2_5, h_3_5, h_3_6, terrain only) replace the harness fixture: DEM terrain patch from
data/dem/hero_10m.tif (10 m grid, y = elevation − datum) + STRAT massing (three-lobed shaft, pod,
mast, profile in landmarks.json) at its verified lat/lon, base on the DEM → GLB → gltf-transform →
manifest (with measured landmark height) → viewer + Blender previews from cameras re-aimed at the
tower → scored. Riders (S fixes, same code paths): #9 COLOR_0 no longer multiplies albedo, #10 one
sun-azimuth convention in both renderers.

Student budget: ≤ 25 min.

## Acceptance checks
1. `python3 -m geo.build_tiles --force` builds 4 hero tiles (no placeholder); terrain vertex y matches
   the DEM sample − datum within ±1 m at the tower base, and every tile passes the glTF validator.
2. manifest.json lists strat_tower with measured height within ±3 % of 350.2 m (landmark_err_pct ≤ 3)
   and base y = DEM sample − datum (±1 m).
3. Blender previews: the tower is visible in all 3 previews (non-background pixels in a box around
   its projection); day_aerial ground pixel is warm (R > B by ≥ 10), not grey (#9).
4. Blender to-sun vector equals main.js sunVector() for day and golden presets (angle < 1°) (#10).
5. Gates G1–G4 pass.
