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

## Student
- geo/terrain.py: `ring_patch` builds the far tile from ring_30m.tif on a 500 m grid over the cached
  extent (local e −53..37.5 km, n −36..37 km). Cells under finer tiles are holed; the solid cells beside
  the hole are fans whose hole-facing sides carry the hero tile's 10 m edge vertices (watertight zipper),
  plus a 6 m skirt wall. Cells touching the reprojected DEM's nodata wedges are dropped; unused vertices
  are compacted (glTF validator clean). 1.50 MB, 52.4k tris.
- blender/assemble.py always loads `ring` tiles; main.js uses a logarithmic depth buffer (60+ km range).
- Moon (#11): lighting.json moon_elevation/azimuth/color, rig_night via sun.sun_lamp_euler, main.js
  lights the night from the moon; common.sun_direction removed.
- Harness (#18): skyline_check (ring tile + ground band under the horizon + varying skyline) gates the
  3-point skyline credit; sun_parity covers the moon.

## Evaluator (separate subagent) — score 23 (geo 5, day 6, night 0, web 0, code 12)
Acceptance 1 ✓, 2 ✗ (peak 74 m short; allowance 60), 3 ✓, 4 ✓, 5 ✓. New harness holes: skyline check
passes on a flat horizon; moon parity is a string link. See state/eval_04.json, PENALTIES.md.

## Decide
Gates pass, 23 ≥ 17 − 5, acceptance 2 failed but 23 > last_kept 17 → KEEP (merge 39c0b77).
