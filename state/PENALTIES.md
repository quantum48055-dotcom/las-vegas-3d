# PENALTIES — Loop 10 evaluation

Score **39/100** (geo 7, day 9, night 6, web 4, code 13). Gates G1–G4 pass (G2 static; G3 initial 5.47 MB, max tile
1.59 MB (ring), 24 draw calls, 103 k tris, identical to loop 9; G4 visual: all five previews checked, no logos,
brand signage, typography or show content; the lit pod is a random window mosaic, no glyphs). Acceptance 1–4 ✓
(1: re-run here, window/lit/cool mismatch 0.0 on 16 800 px, lit share 0.4505 vs occupancy 0.45, lit_frac 0.231 vs
0.45 × 0.429 = 0.193 (±0.05 ✓), neighbour |corr| ≤ 0.0034; hash lag correlation also |r| ≤ 0.034 out to 388 cells;
2: glslang compile pass (1445 words), --self-test-broken fails, main.js wires isFacadeMesh/applyFacade and the
preset keys; 3: night_street pod box x 295–345, y 65–125: 36 warm blobs (575 px), max 217 (best: 0 blobs, max 63),
0 px at 255 in any preview; day_aerial / west_skyline / strip_south vs best max diff 1 LSB, mean 0.03;
4: G3 unchanged). Last kept 37 → KEEP.

## Loop 10 changes
- Occupancy window lights (#3): `apply_windows` (blender/facade_nodes.py) and `applyFacade` (web/main.js) light
  every facade part (COLOR_0.g > 0) from the shared LV_Facade function; `window_occupancy` / `window_emission` per
  preset in data/lighting.json (day 0/0, golden 0.2/1.0, night 0.45/2.0), blended by the slider; warm/cool mix from
  the same hash (`cool_share` 0.25, `window_warm` / `window_cool` in data/facade.json).
- Hash: 1-D diagonal-striping hash replaced by a 2-D sine-free hash in GLSL, Cycles nodes and numpy; seed snapped
  byte-exact (geo/export.py) so Blender's sRGB-byte COLOR_0 import hashes the same seed as three.js.
- Harness: parity extended to the Cool output, occupancy share and neighbour independence; new
  eval/glsl_facade_check.mjs compiles facade.glsl + the main.js injection through glslang with a broken self-test.
- Night +2: the STRAT pod now reads as a lit, occupied facade in night_street (x 295–345, y 65–125) and
  night_high_aerial (x≈305–330, y≈155–170), where it was a dark silhouette; capped because only one framed part is
  lit, the bowl shears the grid (#36) and there is still no neon, trails or bloom. Window lighting is weighed
  proportionally: 2 facade parts, OSM buildings blocked.
- Geo, day, web, code unchanged: no geometry change (G3 identical); day previews within 1 LSB of best; the viewer
  gains window lights but no streaming/LOD/hotspot/pano work and nothing runs in a browser (#37 unverified);
  code is functions-only, deterministic and data-driven, README updated, but the scene wiring is untested (#38).

| # | item | pts | effort | ratio |
|---|---|---|---|---|
| 4 | No OSM buildings, so no scale or context (BLOCKED: NEEDS-YOU) | 12 | L | 3.0 |
| 6 | No hotspots or panos | 9 | L | 2.25 |
| 2 | No neon/LED, light trails or bloom | 8 | L | 2.0 |
| 7 | No streaming/LOD (initial load now 5.47 MB with 8 hero tiles) | 8 | L | 2.0 |
| 5 | 16 of 21 landmarks not modelled: 14 resort towers (BLOCKED on OSM footprints), welcome sign, Fremont canopy (needs OSM centreline); lattice replica is a solid frustum (no arches/open lattice), no sphinx silhouette | 4 | M | 2.0 |
| 8 | Road alignment not built (BLOCKED on OSM) | 4 | M | 2.0 |
| 23 | Carpet remainder: night pavement wash reads as solid bars; day roads still blue-grey bands across the Strip | 2 | S | 2.0 |
| 3 | Window lights remainder: only 2 facade parts carry them (STRAT pod, pyramid; OSM buildings blocked under #4); the pyramid's windows are framed by no night camera, so unverified; one occupancy for every part (no per-building variation); viewer runtime unverified (no browser) | 2 | M | 1.0 |
| 1 | Viewer controls remainder: runtime never verified in a browser; no tour scrub/progress | 2 | M | 1.0 |
| 9 | Day horizon remainder: flat white horizon band, neutral grey haze | 2 | M | 1.0 |
| 26 | Near-field lot dots render as flat white slabs (night_street) | 1 | S | 1.0 |
| 10 | Data-driven gaps in main.js: sun ×0.75 and elevation clamp still hard-coded in lightFor; hemi colours constant | 1 | S | 1.0 |
| 36 | Window grid shears on the pod bowl and top taper: lathe u is per-ring arc length, so rings of different radius (232 m r 11 -> 244 m r 22; 282 m r 24 -> 290 m r 19) carry different bay counts and columns fan into diagonal streaks (night_street x≈300–340, y≈100–118). Use one reference radius per part (u = θ·r_ref) or snap bays per ring | 1 | S | 1.0 |
| 37 | Viewer window pattern unfiltered: lv_facade uses hard step() with no fwidth/distance fade, so distant facades will alias and shimmer in three.js (Cycles hides it with samples; the pod's 3 m bays are already ~1.5 px in night_street) | 1 | S | 1.0 |
| 11 | HARNESS: GLSL parity is compile + string match only (no numeric run); loop 10 compiles facade.glsl + the injected lines in a hand-built GLSL 450 wrapper (uniforms lifted into a block), not the program three.js builds after onBeforeCompile; the injection is pulled from main.js by a brittle regex | 1 | M | 0.5 |
| 12 | Flat PBR factors; no material variation | 1 | L | 0.25 |
| 32 | New landmark looks (after scoring: pyramid moved to a dark glass material, not re-scored) (check camera only, will cost once a scored camera, tour or pano frames them): pyramid glass reads pale sky-blue (strip_south x≈250–270, y≈155–168) where the real facade is dark glass; wheel is white on pale haze/ground and nearly vanishes (strip_south x≈420–445, y≈175–200); Sphere flat dark blue-grey | 0 | S | 0.0 |
| 33 | HARNESS: preview_checks visibility samples a 3×3 box against a ring 10–14 px out, which lies inside large landmarks: the Sphere "passes" on its own dome shading (contrast 9–14, both inside the ~40 px dome), the wheel samples the mostly empty axis (0.75 frac contrast 3.6, passes 2 of 3). Silhouette never tested; use the *_mask.png alpha or a ring outside the projected extent | 0 | S | 0.0 |
| 34 | HARNESS: (after scoring: flag `check_landmarks` in cameras.json replaces the hard-coded id; radius mismatch remains) preview_checks hard-codes `cam["id"] != "strip_south"` (not data-driven; use a cameras.json flag), and its radius filter measures to the landmark point while blender/assemble.py tiles_near admits tiles by extent (d − 0.71·size ≤ radius), so the two disagree near the edge | 0 | S | 0.0 |
| 35 | HARNESS/perf: radius-based assembly loads the 3 new tiles behind the night_high_aerial camera, changing its Cycles noise (max 25 on 45 px of the STRAT) and render time; best-vs-latest comparison has no noise tolerance or frustum cull | 0 | S | 0.0 |
| 30 | HARNESS: viewer_controls_check wiring is string match; tour tests tautological (flat y, knots by construction); blendLight and OrbitControls/setCamera interplay untested | 0 | S | 0.0 |
| 27 | Carpet hash linear in lot index: periodic, correlated jitter/lit | 0 | S | 0.0 |
| 25 | HARNESS: acceptance metrics (lot jitter, lamp coverage, luma) not in eval; parity at 2 m/px | 0 | S | 0.0 |
| 28 | (after scoring: landmark specs + strip_south now in README) README documents neither the city carpet, the viewer controls (slider, tour, keys, hooks), the wheel/square-lathe landmark specs nor the strip_south check camera | 0 | S | 0.0 |
| 13 | Eval rewrites the tracked state/previews/latest (now + 5 mask PNGs) | 0 | S | 0.0 |
| 14 | Viewer colour space of haze/sky differs from Blender (runtime-unverified) | 0 | S | 0.0 |
| 15 | HARNESS: skyline_check misses voids above a dipping skyline, tiny bumps pass, tautological self-test | 0 | S | 0.0 |
| 16 | HARNESS: haze_parity JS link is a substring test, swallows NaN, checks only the factor; haze_check has no upper bound | 0 | S | 0.0 |
| 17 | HARNESS: preview_checks pass vacuously when the manifest has no landmarks | 0 | S | 0.0 |
| 18 | HARNESS: landmark_err_pct averages only built landmarks (0.284 over 5 of 21) and auto-credits geo 11 vs evaluator 7 | 0 | S | 0.0 |
| 19 | HARNESS: sun_parity links to the renderers by string match (sun and moon) | 0 | S | 0.0 |
| 20 | HARNESS: Blender parity skips the glTF attribute path | 0 | S | 0.0 |
| 21 | HARNESS: G2/G3 are static estimates (no Chromium) | 0 | S | 0.0 |
| 22 | HARNESS: Blender API differences guarded by try/except/hasattr | 0 | S | 0.0 |
| 38 | HARNESS: loop-10 acceptance 3 (warm blob count in the pod, clipping, day ≤ 2 LSB) is not in eval/metrics.json (evaluator measured by hand); Blender parity covers the node group only, not apply_windows' scene wiring (V = 1 − uv.y, seed attribute, COLOR_0.g gate, emission sum) nor its equality with the main.js injection | 0 | S | 0.0 |
| 39 | Cool subset tied to occupancy: cool = h < occupancy·cool_share, so scrubbing golden (0.2) -> night (0.45) flips windows with 0.05 ≤ h < 0.1125 from warm to cool; cool windows also read near-white after AgX (pod: 95 cool-ish px vs 575 warm, ~14 % vs 25 % intended). Use a second hash bit for colour | 0 | S | 0.0 |
