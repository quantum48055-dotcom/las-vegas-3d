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
4. Street light at night is discrete: along an arterial centreline in the ref, lamp coverage is 10–40 %
   (was 100 % solid bar).
5. day_aerial ground_warm and haze_check still pass; G1–G4 pass.
