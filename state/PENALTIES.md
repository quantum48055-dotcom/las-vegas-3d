# PENALTIES — Loop 13 evaluation

Score **48/100** (geo 7, day 9, night 9, web 11, code 12). Gates G1–G4 pass (G1 9 tiles, 6 previews incl. new strip_night,
no errors; G2 static, node --check ok on every web/*.js; G3 initial 4.616 MB (start set; 5.502 MB all tiles), max tile 1.59 MB,
24 draw calls (GLB estimate, bloom passes not counted), 103 k tris; G4 automated clean, visual check of all 6 previews: no logos,
brand signage, typography or show content; the Sphere shell shows only abstract teal/pink drifting bands). Separate evaluator
subagent. Acceptance 1–5 ✓:
- 1: LV_LED node group vs eval/led_ref.py max abs err 4.6e-5 (≤ 1/255), seam 0; web/led.glsl + injected line compile with
  glslang (845 SPIR-V words), broken copy fails, main.js wiring complete. (Plane test bypasses apply_led's UV path; see #48.)
- 2: strip_night shell lum 0.56 vs ground median 0.077 (7.25×), hue spread 140° (teal ≈190° to pink ≈328°); no text/brand.
- 3: night means up (night_street 31.79 → 32.26, night_high_aerial 30.37 → 33.94), clipped 0.0 % on all three night views;
  day_aerial / west_skyline / strip_south mean diff ≤ 0.001, max 1 LSB vs best. Halo is mostly a veil (#46).
- 4: retry sim: recover_after_2 attempts 3, gaps [2, 4] s, loaded; never_recover 3 attempts = retry_max, gave up; repeat run identical.
- 5: G1–G4 pass; initial 4.61 → 4.616 MB (+0.1 %), draw calls 24 → 24.
Last kept 46 → score is above it.

## Loop 13 changes
- #2 partial: data/led.json → one LED function in web/led.glsl, blender/led_nodes.py (LV_LED) and eval/led_ref.py; Sphere shell
  part led: true gets UV (angle fraction, height fraction) in geo/landmarks.py; led_emission per preset (0 by day); viewer animates
  uLedTime, Cycles t = 0. Bloom from lighting.json: three.js EffectComposer + UnrealBloomPass + OutputPass, Blender compositor
  Glare Bloom (CPU); off by day. New night check camera strip_night; eval/parity_led.py, eval/glsl_led_check.mjs, led_bloom_check.
- #44 fixed in stream.js: markFailed keeps {n, retry_at}, retry after retry_s·2^(n−1), give up after retry_max; gaveUp(); Node retry sim.
- Night +2: original generative LED content is now rendered on the Sphere (strip_night); bloom adds no visible halo at preview
  scale, only a black-level veil. Web +1: retry/backoff and preset-driven LED/bloom in the viewer, none of it run in a browser.
  Code −1: README not updated for any loop 13 feature. Geo and day unchanged (day previews within 1 LSB of best).

| # | item | pts | effort | ratio |
|---|---|---|---|---|
| 4 | No OSM buildings, so no scale or context (BLOCKED: NEEDS-YOU) | 12 | L | 3.0 |
| 5 | 16 of 21 landmarks not modelled (14 resort towers BLOCKED on OSM; welcome sign; Fremont canopy); lattice replica solid; no sphinx | 4 | M | 2.0 |
| 46 | Bloom reads as a uniform veil, not halos: night_high_aerial dark ground mean 12.4 → 16.7 LSB across the whole frame (diff is a flat lift with faint road halos), no visible halo on the STRAT pod in night_street (rows 60–120 change < 0.1 LSB); Blender Glare Bloom (size 0.6) and UnrealBloomPass (radius 0.45, threshold 0.9) not matched numerically | 2 | S | 2.0 |
| 23 | Carpet remainder: night pavement wash reads as solid bars (night_high_aerial); day roads blue-grey bands (day_aerial, strip_south); far carpet at grazing angle is a smeared brown wash with streak aliasing (strip_night x 0–640, y≈110–145) | 2 | S | 2.0 |
| 8 | Road alignment not built (BLOCKED on OSM) | 4 | M | 2.0 |
| 6 | Hotspots remainder: no panos (P6); never run in a browser; markers not occlusion-tested; fly-to is a jump | 6 | L | 1.5 |
| 2 | Neon/light remainder: no neon tubes or bulb chasers, no traffic light trails (trails need OSM roads, BLOCKED under #8); LED content on one landmark only | 5 | L | 1.25 |
| 7 | Streaming remainder: no LOD1/LOD2 tiles or crossfade; never run in a browser; tour on 9 tiles never unloads; settle bound tiles+1 steps | 5 | L | 1.25 |
| 49 | Code: README has nothing on loop 13 (LED function, data/led.json, bloom, retry_s/retry_max, strip_night); run_eval led_bloom_check hard-codes the Sphere centre (+50 m) and test radius (35 m) instead of reading the profile; geo/build_tiles.py manifest line now carries an inline landmarks comprehension (~300 chars) | 1 | S | 1.0 |
| 1 | Viewer controls never run in a browser; no tour scrub/progress | 2 | M | 1.0 |
| 9 | Day horizon: flat white band, neutral grey haze (west_skyline y≈165–185, day_aerial y≈40–55) | 2 | M | 1.0 |
| 26 | Near-field lot dots render as flat white slabs (night_street x≈0–110, 520–580, y≈335–345; strip_night foreground y≈280–360) | 1 | S | 1.0 |
| 10 | lightFor hard-codes sun ×0.75 and elevation clamp; hemi colours constant | 1 | S | 1.0 |
| 47 | LED look: two low-frequency sine bands (k 3 and 5) in soft pastel teal/pink read as a striped ball (strip_night x≈300–395, y≈152–228), with no LED pixel pitch, no brightness hierarchy or sharp motion; no other LED surfaces | 1 | M | 0.5 |
| 48 | HARNESS/untested: loop 13 viewer path never run in a browser (onBeforeCompile LED injection, uLedTime drift, EffectComposer half-float target + OutputPass AgX, retry in main.js); glsl_led_check is compile + string match only (no numeric GLSL run); parity_led feeds Position straight into LV_LED, so apply_led's UV map + 1−V flip and geo's v/height_m normalisation are untested; G3 draw calls ignore the ~10 bloom passes; day check is preset values only, not images | 1 | M | 0.5 |
| 3 | Window lights remainder: only 2 facade parts carry them (STRAT pod, pyramid; OSM buildings blocked under #4); one occupancy for every part (no per-building variation); viewer runtime and lv_facade_aa output unverified (no browser); pod bays narrow on the smaller rings (one u span per part) | 1 | M | 0.5 |
| 11 | HARNESS: GLSL parity is compile + string match only (no numeric run of lv_facade or lv_facade_aa: box filter, cell-mean fade and its continuity untested); the glslang wrapper is hand-built GLSL 450 (uniforms lifted into a block), not the program three.js builds; the injection is pulled from main.js by a brittle regex, and its pass test now accepts either lv_facade( or lv_facade_aa( (eval/glsl_facade_check.mjs line 28) | 1 | M | 0.5 |
| 12 | Flat PBR factors; no material variation | 1 | L | 0.25 |
| 44 | Retry remainder: settle and metrics.wantedMissing drop every failed tile, including ones still waiting to retry (web/main.js line 488), so settle stops waiting at the first failure, not after retry_max as data/streaming.json says; a tile that gave up never retries even if wanted much later; untested in a browser | 0 | S | 0.0 |
| 41 | Panorama slot latent bugs (unreachable until P6 fills config.json panos): exitPano (web/main.js) leaves controls.target 1 m in front of the camera, so after Exit the orbit pivots on the camera; the pano MeshBasicMaterial keeps toneMapped true, so an already tone-mapped Cycles equirect gets AgX twice (and now goes through the bloom composer at night); zoom and pan stay enabled inside the 400 m pano sphere | 0 | S | 0.0 |
| 42 | HARNESS: G4 brand scan covers web/, blender/, geo/ and data/signage but not data/hotspots.json blurbs or the built manifest, which are display text; eval/hotspot_check.mjs is projection math on landmark axis points (no silhouette width, no occlusion) and string-match wiring (no DOM or click run) | 0 | S | 0.0 |
| 43 | Code: smooth vs flat facade u chosen by a hard-coded `segs > 8` (geo/landmarks.py) instead of a landmarks.json/facade.json flag; in-function import of geo.hotspots in geo/build_tiles.py | 0 | S | 0.0 |
| 40 | Pyramid faces fixed (180 m whole bays) but unseen at night in any render (strip_night frames the Sphere; pyramid out of frame); planar_face_u reuses the widest ring for every row and cap | 0 | S | 0.0 |
| 45 | HARNESS: stream_check ground truth is corner projection within load_m (circular); fov 50 hard-coded in the sim; latency model ignores parse/compile hitches; probe tourTiles never asserted | 0 | S | 0.0 |
