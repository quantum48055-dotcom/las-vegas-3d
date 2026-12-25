# Loop 17 — context ring + far city (LOD2) with a dithered crossfade (#2 LOD, #7 corridor edge)

## Teacher
Inputs: loop 16 KEEP 68. Penalties: no LOD levels or crossfade (4), hard corridor edge against the procedural carpet (2).

**Objective:** the detailed city reaches 3 km around the corridor (92 context tiles) and an always-loaded far city (4 bands: one 4 m ground
atlas each + hulls of the larger buildings) covers the whole AOI, so nothing pops or ends at the streaming distance.

## Acceptance checks
1. 225 streamed tiles + 4 far tiles build; every tile ≤ 2 MB; initial load ≤ 12 MB; ≤ 250 draw calls.
2. eval/lod_check.mjs: cells unique, fade time = fade_s, a leaving tile turns around, fades and bytes agree.
3. G2 live: no errors on a full tour lap; streaming check passes with per-kind load distances.
4. Both renderers show a continuous city in every camera; Blender replaces far hulls where detailed tiles are loaded.

## Student
geo/farcity.py, web/lod.js, per-kind load_m/unload_m, material patch chain in main.js, facade UVs as 16-bit decimetres, joined far meshes
(geo/optimize.mjs), ground_y falls back to the ring DEM in nodata corners, determinism on a fixed 12-tile sample.

## Evaluator / Decide
Separate evaluator subagent: 71 (geo 22, day 10, night 10, web 16, code 13). Acceptance 1–4 pass. KEEP: 71 > 68.
