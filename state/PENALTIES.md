# PENALTIES — Loop 8 evaluation

Score **36/100** (geo 6, day 9, night 4, web 4, code 13). Gates G1–G4 pass (G2 static; G4 visual: previews match
best within 1 LSB, no logos, brand signage, typography or show content). Acceptance 1–4 ✓ (2 weak, 3 static only).
Last kept 32 → KEEP, best refreshed.

## Loop 8 changes
- Viewer controls (#1): time-of-day slider blending the lighting presets (data/lighting.json `time_of_day.stops`,
  exact at each stop), tour play/pause along a closed Catmull-Rom of data/splines.json (look_at, duration_s,
  time_of_day), buttons + keys 1–3 for the scored cameras, OrbitControls (pinned three 0.187.0). Pure math in
  web/tod.js, tested in Node by eval/viewer_controls_check.mjs (now in run_eval as `viewer_controls`).
- Rider #10 (part): hemisphere fill per preset (`hemi_strength` 0.6 / 0.45 / 0.03), no longer full at night.
- G3 shell now counts tod.js, carpet.glsl and OrbitControls.js (initial 4.48 MB).
- Evaluator found #29 (OrbitControls maxPolarAngle clamp popped up-looking cameras: night_street 2.5 → 155 m)
  and #31 (__tourAt re-aimed by controls.update(); keys dead while the slider has focus). Both fixed after
  scoring (clamp removed, tour sets the controls target, keys pass through the range input); not re-scored and
  not browser-verified, so they are dropped from the table but the score stays 36.
- #1 re-scoped to the remainder: runtime never verified in a browser; no tour scrub/progress.

| # | item | pts | effort | ratio |
|---|---|---|---|---|
| 3 | Window occupancy lighting not wired | 6 | M | 3.0 |
| 4 | No OSM buildings, so no scale or context (BLOCKED: NEEDS-YOU) | 12 | L | 3.0 |
| 5 | 20 of 21 landmarks not modelled | 5 | M | 2.5 |
| 6 | No hotspots or panos | 9 | L | 2.25 |
| 23 | Carpet remainder: night pavement wash reads as solid bars; day roads still blue-grey bands across the Strip | 2 | S | 2.0 |
| 2 | No neon/LED, light trails or bloom | 8 | L | 2.0 |
| 7 | No streaming/LOD | 8 | L | 2.0 |
| 8 | Road alignment not built (BLOCKED on OSM) | 4 | M | 2.0 |
| 1 | Viewer controls remainder: runtime never verified in a browser; no tour scrub/progress | 2 | M | 1.0 |
| 26 | Near-field lot dots render as flat white slabs (night_street) | 1 | S | 1.0 |
| 10 | Data-driven gaps in main.js: sun ×0.75 and elevation clamp still hard-coded in lightFor; hemi colours constant | 1 | S | 1.0 |
| 9 | Day horizon remainder: flat white horizon band, neutral grey haze | 2 | M | 1.0 |
| 11 | HARNESS: GLSL parity is compile + string match only (no numeric run) | 1 | M | 0.5 |
| 12 | Flat PBR factors; no material variation | 1 | L | 0.25 |
| 30 | HARNESS: viewer_controls_check wiring is string match; tour tests tautological (flat y, knots by construction); blendLight and OrbitControls/setCamera interplay untested | 0 | S | 0.0 |
| 27 | Carpet hash linear in lot index: periodic, correlated jitter/lit | 0 | S | 0.0 |
| 25 | HARNESS: acceptance metrics (lot jitter, lamp coverage, luma) not in eval; parity at 2 m/px | 0 | S | 0.0 |
| 28 | README documents neither the city carpet nor the viewer controls (slider, tour, keys, hooks) | 0 | S | 0.0 |
| 13 | Eval rewrites the tracked state/previews/latest (now + 4 mask PNGs) | 0 | S | 0.0 |
| 14 | Viewer colour space of haze/sky differs from Blender (runtime-unverified) | 0 | S | 0.0 |
| 15 | HARNESS: skyline_check misses voids above a dipping skyline, tiny bumps pass, tautological self-test | 0 | S | 0.0 |
| 16 | HARNESS: haze_parity JS link is a substring test, swallows NaN, checks only the factor; haze_check has no upper bound | 0 | S | 0.0 |
| 17 | HARNESS: preview_checks pass vacuously when the manifest has no landmarks | 0 | S | 0.0 |
| 18 | HARNESS: landmark_err_pct is self-referential and auto-credits 7 pts for 1/21 landmarks | 0 | S | 0.0 |
| 19 | HARNESS: sun_parity links to the renderers by string match (sun and moon) | 0 | S | 0.0 |
| 20 | HARNESS: Blender parity skips the glTF attribute path | 0 | S | 0.0 |
| 21 | HARNESS: G2/G3 are static estimates (no Chromium) | 0 | S | 0.0 |
| 22 | HARNESS: Blender API differences guarded by try/except/hasattr | 0 | S | 0.0 |
