# PENALTIES — Loop 11 evaluation

Score **43/100** (geo 7, day 9, night 7, web 7, code 13). Gates G1–G4 pass (G1 9 tiles, 5 previews, no errors; G2 static,
no issues, node --check ok on hotspots.js, main.js, tod.js; G3 initial 5.48 MB (+0.01, manifest.hotspots), max tile
1.59 MB, 24 draw calls, 103 k tris; G4 automated clean, no brand terms in web/ source, labels reach the viewer only
through the manifest; G4 visual: all five previews checked, no logos, brand signage, typography or show content, the
lit pod is a random window mosaic; hotspot labels are plain-text place names from landmarks.json, the five blurbs in
data/hotspots.json are factual one-liners with no marketing wording). Acceptance 1–5 ✓ (eval re-run here, 40.8 s).
- 1: manifest.hotspots = the 5 built landmarks, labels equal landmarks.json, every anchor 12 m above the measured top;
  eval/hotspot_check.mjs: base and top of each landmark inside its own 640×360 fly-to frame with 5 % margin, height
  0.448 (Sphere) to 0.596 (STRAT, lattice) of the frame, cameras 41–120 m above the ground under them.
- 2: markers (#spots), Places list, card, Fly here and Panorama slot wired in main.js / index.html (static only); all
  text via textContent, no innerHTML; config.json panos is {} so the Panorama button stays disabled.
- 3: all 5 rings of strat_tower__pod span u = 150.0 m = 50 bays (re-built here through geo/landmarks.py); night_street
  pod box x 295–345, y 65–125: 37 warm blobs (R ≥ 120, R−B ≥ 20; 608 px, 33 of ≥ 2 px; best 31 at the same threshold),
  region max 217, 0 px at 255 in any preview. The bowl streaks are gone: in y 95–125 there are 10 separate blobs of
  ≥ 6 px vs 2 merged streaks in best, and vertical-edge energy |gx|/|gy| is 1.23 vs 0.85; columns read vertical.
- 4: lv_facade_aa (fwidth box filter, smoothstep fade to the cell mean between 4 and 2 px per bay) is what main.js
  injects; glslang compiles it (1823 SPIR-V words, was 1445), --self-test-broken fails; Blender parity mismatch 0.0.
- 5: day_aerial, strip_south and west_skyline are byte-identical to best (mean 0.000, max 0). Night diffs: the pod
  only in night_street (1 px elsewhere), plus 80 px of Cycles noise outside the pod in night_high_aerial (#35).
Last kept 39 → score is above it.

## Loop 11 changes
- Hotspots (#6, first half): data/hotspots.json (azimuth, fill, blurb, pano key) + geo/hotspots.py → manifest.hotspots
  (label, facts, anchor, base, fly-to view, pano). Viewer: orange screen-space markers projected every frame with
  web/hotspots.js projectPoint (pure functions, also run in Node by eval/hotspot_check.mjs), Places list, card with
  facts and blurb, Fly here, Panorama slot (back-faced 400 m sphere from config.json panos, empty until P6), Esc
  closes, tour highlights the nearest marker within tour.highlight_m (900 m), window.__hotspots hooks.
- #36 fixed: smooth facade parts (> 8 segments) use one u span, the largest ring's perimeter snapped to whole bays.
- #37 implemented: lv_facade_aa in web/facade.glsl; Cycles keeps lv_facade.
- Web +3: hotspots are a real, wired, data-driven feature with a projection test, but nothing runs in a browser (no
  click, layout or marker-overlay check), markers are not occlusion-tested and there are no panos; capped well short
  of the 9 points #6 carried. The AA filter compiles but its output is never run numerically, so it earns nothing yet.
- Night +1: the STRAT pod in night_street (x 295–345, y 65–125) is now a clean vertical window grid instead of
  diagonal bowl streaks. Still one framed lit part, no neon, trails or bloom. New #40: the pyramid's flat-face u
  collapses to 0 at the apex, so its windows shear; the new fly-to view frames it, so it shows in the viewer at night.
- Geo, day, code unchanged: no geometry change outside the pod's u; day previews byte-identical to best; code stays
  functions-only, deterministic and data-driven with README current, but adds a hard-coded `segs > 8` smooth/flat
  switch and an in-function import (#43), and the new checks are projection math + string match (#42).

| # | item | pts | effort | ratio |
|---|---|---|---|---|
| 4 | No OSM buildings, so no scale or context (BLOCKED: NEEDS-YOU) | 12 | L | 3.0 |
| 2 | No neon/LED, light trails or bloom | 8 | L | 2.0 |
| 7 | No streaming/LOD: every tile loads up front (initial load 5.48 MB with 8 hero tiles), no frustum/distance streaming, LRU unload or LOD crossfade | 8 | L | 2.0 |
| 5 | 16 of 21 landmarks not modelled: 14 resort towers (BLOCKED on OSM footprints), welcome sign, Fremont canopy (needs OSM centreline); lattice replica is a solid frustum (no arches/open lattice), no sphinx silhouette | 4 | M | 2.0 |
| 8 | Road alignment not built (BLOCKED on OSM) | 4 | M | 2.0 |
| 23 | Carpet remainder: night pavement wash reads as solid bars with dotted lamps (night_high_aerial, full frame grid); day roads still blue-grey bands across the Strip (day_aerial, strip_south) | 2 | S | 2.0 |
| 6 | Hotspots remainder: no panos (config.json panos {}; P6); hotspot runtime never run in a browser (clicks, card layout, marker overlay on #ui); markers draw through terrain and landmarks (no occlusion test); fly-to is a jump, no eased flight | 6 | L | 1.5 |
| 40 | Pyramid window grid shears: flat parts (≤ 8 segments) keep per-ring arc u, and the apex ring has r = 0, so every apex vertex gets u = 0 while the base edges run 0–720 m (geo/landmarks.py lathe / landmark_meshes line 120); each face's columns fan diagonally to the apex. No night preview frames it, but the new pyramid fly-to view and the time-of-day slider show it in the viewer. Use u from the face's own base edge (per-face planar u) | 1 | S | 1.0 |
| 1 | Viewer controls remainder: runtime never verified in a browser; no tour scrub/progress | 2 | M | 1.0 |
| 9 | Day horizon remainder: flat white horizon band, neutral grey haze (west_skyline y≈165–185, day_aerial y≈40–55) | 2 | M | 1.0 |
| 26 | Near-field lot dots render as flat white slabs (night_street x≈0–110 and 520–580, y≈335–345) | 1 | S | 1.0 |
| 10 | Data-driven gaps in main.js: sun ×0.75 and elevation clamp still hard-coded in lightFor; hemi colours constant | 1 | S | 1.0 |
| 3 | Window lights remainder: only 2 facade parts carry them (STRAT pod, pyramid; OSM buildings blocked under #4); one occupancy for every part (no per-building variation); viewer runtime and lv_facade_aa output unverified (no browser); pod bays narrow on the smaller rings (one u span per part) | 1 | M | 0.5 |
| 11 | HARNESS: GLSL parity is compile + string match only (no numeric run of lv_facade or lv_facade_aa: box filter, cell-mean fade and its continuity untested); the glslang wrapper is hand-built GLSL 450 (uniforms lifted into a block), not the program three.js builds; the injection is pulled from main.js by a brittle regex, and its pass test now accepts either lv_facade( or lv_facade_aa( (eval/glsl_facade_check.mjs line 28) | 1 | M | 0.5 |
| 12 | Flat PBR factors; no material variation | 1 | L | 0.25 |
| 41 | Panorama slot latent bugs (unreachable until P6 fills config.json panos): exitPano (web/main.js line 308) leaves controls.target 1 m in front of the camera (set at line 302), so after Exit the orbit pivots on the camera; the pano MeshBasicMaterial (line 297) keeps toneMapped true, so an already tone-mapped Cycles equirect gets AgX twice; zoom and pan stay enabled inside the 400 m pano sphere, so dolly moves the eye off its centre | 0 | S | 0.0 |
| 42 | HARNESS: G4 brand scan covers web/, blender/, geo/ and data/signage but not data/hotspots.json blurbs or the built manifest, which are display text; eval/hotspot_check.mjs is projection math on landmark axis points (no silhouette width, no occlusion) and string-match wiring (no DOM or click run) | 0 | S | 0.0 |
| 43 | Code: smooth vs flat facade u chosen by a hard-coded `segs > 8` (geo/landmarks.py line 120) instead of a landmarks.json/facade.json flag; in-function import of geo.hotspots in geo/build_tiles.py line 157 | 0 | S | 0.0 |
| 32 | New landmark looks (pyramid moved to a dark glass material in loop 10, not re-scored) (check camera only, will cost once a scored camera, tour or pano frames them; the new fly-to views do): pyramid reads dark blue-grey at strip_south x≈248–272, y≈156–168; wheel is a pale ring on pale haze and nearly vanishes (strip_south x≈418–442, y≈175–200); Sphere flat dark blue-grey (x≈420–460, y≈205–235) | 0 | S | 0.0 |
| 33 | HARNESS: preview_checks visibility samples a 3×3 box against a ring 10–14 px out, which lies inside large landmarks: the Sphere "passes" on its own dome shading, the wheel samples the mostly empty axis. Silhouette never tested; use the *_mask.png alpha or a ring outside the projected extent | 0 | S | 0.0 |
| 34 | HARNESS: preview_checks' radius filter measures to the landmark point while blender/assemble.py tiles_near admits tiles by extent (d − 0.71·size ≤ radius), so the two disagree near the edge | 0 | S | 0.0 |
| 35 | HARNESS/perf: radius-based assembly loads tiles behind the night_high_aerial camera, so its Cycles noise shifts between loops (this loop 80 px > 8 LSB outside the pod, max 150); best-vs-latest comparison has no noise tolerance or frustum cull | 0 | S | 0.0 |
| 30 | HARNESS: viewer_controls_check wiring is string match; tour tests tautological (flat y, knots by construction); blendLight and OrbitControls/setCamera interplay untested | 0 | S | 0.0 |
| 27 | Carpet hash linear in lot index: periodic, correlated jitter/lit | 0 | S | 0.0 |
| 25 | HARNESS: acceptance metrics (lot jitter, lamp coverage, luma) not in eval; parity at 2 m/px | 0 | S | 0.0 |
| 13 | Eval rewrites the tracked state/previews/latest (now + 5 mask PNGs) and state/metrics.json | 0 | S | 0.0 |
| 14 | Viewer colour space of haze/sky differs from Blender (runtime-unverified) | 0 | S | 0.0 |
| 15 | HARNESS: skyline_check misses voids above a dipping skyline, tiny bumps pass, tautological self-test | 0 | S | 0.0 |
| 16 | HARNESS: haze_parity JS link is a substring test, swallows NaN, checks only the factor; haze_check has no upper bound | 0 | S | 0.0 |
| 17 | HARNESS: preview_checks pass vacuously when the manifest has no landmarks | 0 | S | 0.0 |
| 18 | HARNESS: landmark_err_pct averages only built landmarks (0.284 over 5 of 21) and auto-credits geo 11 vs evaluator 7 | 0 | S | 0.0 |
| 19 | HARNESS: sun_parity links to the renderers by string match (sun and moon) | 0 | S | 0.0 |
| 20 | HARNESS: Blender parity skips the glTF attribute path | 0 | S | 0.0 |
| 21 | HARNESS: G2/G3 are static estimates (no Chromium) | 0 | S | 0.0 |
| 22 | HARNESS: Blender API differences guarded by try/except/hasattr | 0 | S | 0.0 |
| 38 | HARNESS: the pod blob count, clipping and shear checks (loop-10 acceptance 3, loop-11 acceptance 3) are not in eval/metrics.json (evaluator measured by hand); Blender parity covers the node group only, not apply_windows' scene wiring (V = 1 − uv.y, seed attribute, COLOR_0.g gate, emission sum) nor its equality with the main.js injection | 0 | S | 0.0 |
| 39 | Cool subset tied to occupancy: cool = h < occupancy·cool_share, so scrubbing golden (0.2) -> night (0.45) flips windows with 0.05 ≤ h < 0.1125 from warm to cool; cool windows also read near-white after AgX (pod: 116 cool-ish px vs 608 warm). Use a second hash bit for colour | 0 | S | 0.0 |
