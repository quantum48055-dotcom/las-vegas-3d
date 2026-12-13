# Loop 04 — P1 geo base: DEM terrain ring + mountain skyline

## Teacher
Inputs read: STATE.json (loop 4, last_kept 17, best 17, hint: DEM ring + skyline), loops.csv (loops 1–3
KEEP, no reverts), PENALTIES.md (#2 no mountain skyline / below-horizon void, 7 pts, M; #18 harness
credits the skyline for DEM files alone; #11 night moon mismatch, S). No gate failed last loop.
OSM extracts still absent (data/osm/raw/ empty, no uploads in the project folder): stay on placeholders.

**Objective:** far terrain ring from data/dem/ring_30m.tif. One `ring` tile (kind "ring") covering
the cached ring DEM on a 500 m grid (y = elevation − datum), with a hole over the bounding rectangle of
the finer tiles the build emits, edge heights taken from the hero DEM and a short skirt so no crack
shows. Loaded by Blender regardless of the per-camera radius and by the viewer. Harness rider (#18):
the skyline credit needs a ring tile in the manifest and a non-sky band under the horizon in
day_aerial. Rider (#11, S): moon direction from lighting.json through sun.py in both renderers.

Student budget: ≤ 25 min.

## Acceptance checks
1. `python3 -m geo.build_tiles --force` emits the ring tile (kind "ring") ≤ 2 MB; its vertices match
   the ring DEM sample − datum within ±1 m away from the hole, and the hole edge vertices match the hero
   DEM within ±1 m (no crack with the hero tiles).
2. The ring reaches Mount Charleston: its max y is within 60 m of 3632 − 620 = 3012 m (500 m grid
   decimation allowance), and its extent covers ≥ 35 km west of the origin.
3. day_aerial preview: in the rows between the old horizon (y≈47) and the plate top (y≈170), ≥ 90 % of
   sampled pixels are ground-coloured (not the below-horizon sky navy), and a terrain skyline above the
   flat horizon is visible (sky/ground boundary row varies across columns).
4. Blender LV_moon to-moon vector equals main.js night light direction (angle < 1°) (#11).
5. Gates G1–G4 pass; initial load ≤ 12 MB.
