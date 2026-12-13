# Loop 05 — P1 geo base: aerial perspective + skyline completion

## Teacher
Inputs read: STATE.json (loop 5, last_kept 23, best 23, hint: summit, haze, skyline harness), loops.csv
(loops 1–4 KEEP, no reverts), PENALTIES.md (#7 skyline remainder 2 pts S; #8 no haze/aerial perspective,
horizon band 4 pts M; #15 skyline_check passes on a flat horizon). No gate failed last loop. OSM extracts
still absent (data/osm/raw/ empty; no uploads folder in the project files): stay on placeholders.

**Objective:** distance haze / aerial perspective from one shared function in both renderers, plus the
skyline remainder. Haze: lighting.json gets per-preset `haze_color` and `haze_density`; the factor is
`1 − exp(−(density·d)²)` (three.js FogExp2) in main.js and the same math in a Blender node group mixed
onto every imported material (Camera Data view distance). Below-horizon sky becomes the haze colour in
both renderers (Blender world mask, three.js gradient sky dome) so no camera sees the lower sky.
Skyline: DEM summits (block maxima, prominence > 150 m) pull their nearest ring grid node onto the
summit at its exact DEM height (nodes stay on the bilinear sample). Harness (#15): skyline_check reads a
1-spp sky alpha mask rendered per camera, needs real skyline variation, fails a flat-horizon self-test,
and fails any sky hole below the skyline. New check camera `west_skyline` (tower pod, az ~291°) proves
the Spring Mountains / Mount Charleston silhouette.

Student budget: ≤ 25 min.

## Acceptance checks
1. Ring max y within 60 m of 3012 m (Mount Charleston − datum); every grid node still equals ring_y at
   its (possibly moved) position within 1 m; ring tile ≤ 2 MB; hero seam still watertight.
2. day_aerial: the ridge rows (≤ 6 px under the mask skyline) move ≥ 15 % of the way from the
   foreground colour toward the sky colour above the skyline.
3. skyline_check: day_aerial mask has no sky pixel below the skyline (below-horizon strip gone), skyline
   range ≥ 5 px, and a synthetic flat-horizon mask fails the same check.
4. west_skyline: mask skyline at the projected Mount Charleston column sits within 4 px of the projected
   summit row, and the skyline varies ≥ 10 px across the frame.
5. Haze parity: Blender haze node factor equals the main.js formula at 1, 10, 40 km (|Δ| < 1e-3) for
   every preset; gates G1–G4 pass, initial load ≤ 12 MB.
