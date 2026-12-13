# PENALTIES — Loop 9 evaluation

Score **37/100** (geo 7, day 9, night 4, web 4, code 13). Gates G1–G4 pass (G2 static; G3 initial 5.47 MB, max tile
1.59 MB (ring), new tiles ≤ 0.39 MB, 24 draw calls, 103 k tris; G4 visual: all five previews checked, no logos,
brand signage, typography or show content; the Sphere shell is plain dark, no sphinx). Acceptance 1–4 ✓
(1: tops measured independently from the shipped GLB buffers: STRAT 350.2, Sphere 112.0, wheel 167.12 (−0.28 %),
lattice replica 165.0, pyramid 106.7; 3: lathe/square-lathe sides 100 % outward in the shipped GLBs, box_between
2424/2424 on random + vertical beams, uv_sphere 120/120, rim torus 1536/1536; 4 weak: the Sphere passes on its
own shading gradient and the wheel on 2 of 3 samples (see #33); day_aerial/west_skyline match best within 1 LSB,
night_street within 8, night_high_aerial differs by up to 25 on 45 px of the STRAT (Cycles noise, see #35)).
Last kept 36 → KEEP, best refreshed.

## Loop 9 changes
- Landmark massing (#5): Sphere (truncated sphere, 157 m wide), observation wheel (rim torus, hub, 56 cable spokes,
  28 cabins, one-sided A-frame), lattice tower replica (square tapering silhouette, two decks), pyramid (square,
  axis-aligned sides, ~180 m base), all data-driven from data/landmarks.json (profiles, `segments`/`rotation_deg`,
  wheel spec, 3 new materials). Landmarks built 1 → 5 of 21, all within ±3 %.
- Four new hero tiles (h_1_0, h_0_-1, h_0_-2, h_-1_-6) carry them; `strip_south` check camera (radius_m 6000).
- preview_checks: landmarks required only in cameras whose frame and radius hold them, plus `unseen_landmarks`.
- Geo +1 (proportional: 4 of the 20 missing landmarks; the 14 resort towers that make the skyline stay blocked on
  OSM, the replica is solid with no arches). Day/night/web/code unchanged: no scored camera frames a new landmark,
  the viewer tour is unchanged, and the new code is functions-only, deterministic and data-driven.

| # | item | pts | effort | ratio |
|---|---|---|---|---|
| 3 | Window occupancy lighting not wired | 6 | M | 3.0 |
| 4 | No OSM buildings, so no scale or context (BLOCKED: NEEDS-YOU) | 12 | L | 3.0 |
| 6 | No hotspots or panos | 9 | L | 2.25 |
| 23 | Carpet remainder: night pavement wash reads as solid bars; day roads still blue-grey bands across the Strip | 2 | S | 2.0 |
| 5 | 16 of 21 landmarks not modelled: 14 resort towers (BLOCKED on OSM footprints), welcome sign, Fremont canopy (needs OSM centreline); lattice replica is a solid frustum (no arches/open lattice), no sphinx silhouette | 4 | M | 2.0 |
| 2 | No neon/LED, light trails or bloom | 8 | L | 2.0 |
| 7 | No streaming/LOD (initial load now 5.47 MB with 8 hero tiles) | 8 | L | 2.0 |
| 8 | Road alignment not built (BLOCKED on OSM) | 4 | M | 2.0 |
| 1 | Viewer controls remainder: runtime never verified in a browser; no tour scrub/progress | 2 | M | 1.0 |
| 26 | Near-field lot dots render as flat white slabs (night_street) | 1 | S | 1.0 |
| 10 | Data-driven gaps in main.js: sun ×0.75 and elevation clamp still hard-coded in lightFor; hemi colours constant | 1 | S | 1.0 |
| 9 | Day horizon remainder: flat white horizon band, neutral grey haze | 2 | M | 1.0 |
| 11 | HARNESS: GLSL parity is compile + string match only (no numeric run) | 1 | M | 0.5 |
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
