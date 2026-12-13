# Loop 06 — P1 geo base: procedural city carpet

## Teacher
Inputs: STATE.json (loop 6, last_kept 26, hint: OSM absent, #9 below-horizon strip), loops.csv (loops 1–5
KEEP), PENALTIES.md. No gate failed. OSM extracts still absent (no data/osm/raw/, no uploads folder), so a
P1 item that needs no OSM: the "city carpet" the spec puts beyond the tiled area.

**Objective:** one procedural city-carpet function of world position (east, north, height) drawn on the
terrain material in both renderers: urban extent (radial + elevation ramps, placeholder until OSM landuse),
1-mile section-line arterials + half-mile collectors, quarter-mile blocks built by a sine-free hash with
roof tones, lot lights. Day = albedo; night = emission scaled by lighting.json carpet_emission.
Source of truth data/carpet.json; numpy reference eval/carpet_ref.py; Blender node group
blender/carpet_nodes.py; GLSL web/carpet.glsl injected by main.js. Rider #9: sharpen the world horizon fade.

## Acceptance checks
1. Carpet parity: Blender LV_Carpet vs eval/carpet_ref.py on a 1200×675 px patch, road/built/lot mismatch ≤ 2 %.
2. web/carpet.glsl with the defines main.js generates compiles (glslang → SPIR-V); a broken copy fails.
3. night_high_aerial mean luma ≥ 3× best (12.8) with < 0.5 % pixels > 250.
4. day_aerial: ground_warm and haze_check still pass.
5. Rider #9: day_aerial x 620, y 46–52 is no longer bluish lower sky (b − r ≤ 5).

## Student
- data/carpet.json, eval/carpet_ref.py, blender/carpet_nodes.py (node group + apply_carpet on desert_ground*,
  called from rig_day/rig_night before the haze mix), web/carpet.glsl + main.js onBeforeCompile (CP_* defines
  from manifest.carpet, uCarpetEmission per preset), manifest.carpet in geo/build_tiles.py.
- eval/parity_carpet.py, eval/glsl_carpet_check.mjs (@webgpu/glslang in the tools dir), run_eval carpet_parity.
- blender/haze.py horizon fade −0.026 → −0.006.
- Tuned twice on previews: night streets blew out (strengths 4/2 → 1.4/0.6); AgX turned light roofs neutral
  grey and broke ground_warm/haze_check (roofs darker and warmer).

## Evaluator / Decide
Evaluator ran inline (no separate subagent: time box). Score 31 (geo 6, day 9, night 3, web 0, code 13), gates
G1–G4 pass (G2 static). Acceptance 1 ✓ (0 / 0 / 1.05 %), 2 ✓, 3 ✓ (40.6, 0 %), 4 ✓ (ground 151,144,138;
haze 31 %), 5 ✓ (179,180,182). KEEP: gates pass, 31 > 26.
