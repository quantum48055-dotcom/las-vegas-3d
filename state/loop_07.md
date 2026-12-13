# Loop 07 — P1 geo base: city carpet polish (#23)

## Teacher
Inputs: STATE.json (loop 7, last_kept 31, hint: OSM absent; #23 carpet polish or LOD scaffolding), loops.csv
(loops 4–6 KEEP), PENALTIES.md (#23: 36 m solid road bands, regular 30 m lot-dot grid, solid street bars at
night). No gate failed, no reverts. OSM extracts still absent (no data/osm/raw/, no project uploads folder),
so the hero-corridor carpet fade (needs OSM roads) waits; this loop polishes the carpet itself.

**Objective:** make the city carpet read as a lit street grid instead of a dot lattice, in all three mirrors
(eval/carpet_ref.py, blender/carpet_nodes.py, web/carpet.glsl), driven by new data/carpet.json keys:
thinner roads, warmer asphalt, discrete streetlamps along both road edges (dashed, per-class spacing) over a
dim pavement wash, lot lights jittered inside their lot, and lit-lot density varying per block.
Rider #24: carpet parity also samples the urban edge (a second patch spanning urban ≈ 0.1–0.5).

## Acceptance checks
1. Carpet parity (both patches, now incl. the new Lamp output): road / built / lot_lit / lamp mismatch ≤ 2 % each.
2. web/carpet.glsl with main.js defines compiles via glslang; the broken copy still fails.
3. night_high_aerial: mean luma ≥ 25 and < 0.5 % pixels > 250; lot lights no longer on a regular grid
   (lot-dot centres jittered: ref check that dot centres' offset std within a lot > 3 m).
4. Street light at night is discrete: along an arterial lamp row (lamp_inset_m in from the edge) in the ref, lamp coverage is 10–40 %
   (was 100 % solid bar).
5. day_aerial ground_warm and haze_check still pass; G1–G4 pass.

## Student
- data/carpet.json: arterial/collector widths 36/22 → 28/14 m, asphalt (0.085, 0.08, 0.074); arterial_strength /
  collector_strength renamed arterial_wash / collector_wash (0.22 / 0.10, dim pavement glow); new lamp_m 6,
  lamp_inset_m 2.5, arterial/collector_lamp_spacing_m 45/60, lamp_strength 7, lot_jitter 1, seed_jx/seed_jy,
  lot_density_var 0.7.
- New Lamp output in eval/carpet_ref.py, blender/carpet_nodes.py (LV_Carpet) and web/carpet.glsl; lot dots
  jittered per lot; lit fraction per block = lot_lit_frac · ((1 − var) + 2·var·tone).
- eval/parity_carpet.py: two patches (core + urban edge, #24), two renders each (Road/Built/LotLit and
  Lamp/Arterial/Urban), relative mismatch for small classes; patch origins off whole metres so pixel centres
  never sit on a lamp-dash boundary (first run showed 0.08 % lamp mismatch from exactly that).
- Acceptance 4 reworded before evaluation from "arterial centreline" to "arterial lamp row": lamps sit inset
  from both road edges, not on the centreline.

## Evaluator / Decide
Separate evaluator subagent (artifacts + rubric only). Score 32 (geo 6, day 9, night 4, web 0, code 13), gates
G1–G4 pass (G2 static). Acceptance 1 ✓ (all mismatches 0.0), 2 ✓, 3 ✓ (luma 30.2 vs 36.1 best, 0 % clipped,
jitter std 6.36 m), 4 ✓ (13.3 % lamp row), 5 ✓. KEEP: gates pass, 32 > 31.
