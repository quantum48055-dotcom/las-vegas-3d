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

## Student
- data/facade.json: + cool_share, window_warm, window_cool, hash_seed; occupancy moved to the lighting presets.
  New 2-D sine-free window hash (the loop-1 hash depended on one linear combination of the cell, so lit
  windows formed diagonal stripes); the carpet keeps its own constants.
- data/lighting.json: window_occupancy / window_emission per preset (day 0/0, golden 0.2/1.0, night 0.45/2.0).
- blender/facade_nodes.py: LV_Facade gains a Cool output and the new hash; apply_windows() wires lit windows into
  every facade material's emission (UV V flipped, seed from the colour attribute, gated on facade_type > 0);
  called from rig_day / rig_night before the haze mix.
- geo/export.py byte_exact(): facade seeds snapped to values that survive Blender's sRGB byte COLOR_0 import.
- web/main.js: applyFacade() clones the material of each facade mesh and injects web/facade.glsl; uniforms from
  manifest.facade + the blended preset.
- eval: parity on window/lit/cool + occupancy share + neighbour independence; eval/glsl_facade_check.mjs compiles
  facade.glsl with the lines main.js injects (broken copy must fail); run_eval wires both.

## Evaluator / Decide
Separate evaluator subagent (artifacts + rubric only). Score 39 (geo 7, day 9, night 6, web 4, code 13), gates
G1–G4 pass (G2 static). Acceptance 1–4 ✓ (36 warm window blobs on the pod, no clipping, day previews within
1 LSB). KEEP: gates pass, 39 > 37. New penalties #36–#39 (pod window shear, unfiltered window edges, …).
