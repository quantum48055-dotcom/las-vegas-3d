# Loop 10 — occupancy-driven window lights on facade parts, Blender + three.js (#3)

## Teacher
Inputs: STATE.json (loop 10, last_kept 37, hint: #3 window lights M, #23 carpet remainder S, OSM-free landmarks),
loops.csv (loops 7–9 KEEP, no gate failures, no reverts), PENALTIES.md (#3 top unblocked item, 6 pts, ratio 3.0).
OSM extracts still absent (no data/osm/raw/*.osm.json.gz on main, nothing in /mnt/project-files/uploads/), so
#4/#8 and the resort towers stay blocked. The LV_Facade function exists in both renderers but no material uses it;
the STRAT pod (framed by night_street and night_high_aerial) and the pyramid carry facade UVs + COLOR_0 today,
and every OSM building will reuse the same wiring later. P4 item pulled forward.

**Objective:** wire occupancy window lighting: every facade part (COLOR_0.g > 0) emits from its lit windows in
Cycles and in three.js, from the same LV_Facade function, with per-preset `window_occupancy` / `window_emission`
in data/lighting.json (blended by the time-of-day slider) and a warm/cool window mix from the same hash.

## Acceptance checks
1. Facade parity extended to the third output (Cool): Blender node group vs numpy reference per pixel, mismatch
   ≤ 1 %; lit fraction of the reference grid at night occupancy within ±0.05 of window_occupancy × window share.
2. Viewer shader: web/facade.glsl compiles through glslang with the injection main.js uses (and a broken copy
   fails); main.js wires facade materials and the preset keys.
3. Blender night_street shows lit windows on the STRAT pod: ≥ 15 warm window blobs in the pod region, no new
   clipping (≤ 0.5 % pixels at 255); day previews unchanged within 2 LSB mean (day occupancy 0).
4. G1–G4 pass; G3 numbers unchanged (no geometry change).
