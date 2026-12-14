# PENALTIES — Loop 12 evaluation

Score **46/100** (geo 7, day 9, night 7, web 10, code 13). Gates G1–G4 pass (G1 9 tiles, 5 previews, no errors; G2 static,
node --check ok on every web/*.js; G3 initial 4.61 MB (start camera's streamed set; 5.495 MB if every tile loaded), max tile
1.59 MB, 24 draw calls, 103 k tris; G4 automated clean, visual check of all 5 previews: no logos, brand signage, typography or
show content). Separate evaluator subagent. Acceptance 1–5 ✓:
- 1: all 10 views (5 cameras + 5 fly-to views) have no visible tile missing from the start set; ring always wanted.
- 2: tour sim loads every tile it sees (7 of 7), pop-in 0.82 % of 8811 visible tile frames, thrash 0.
- 3: LRU stress (max_resident 2): 20 loads, 17 unloads, 0 cap violations, 0 thrash, deterministic.
- 4: pyramid__glass 4 faces × 180 m whole bays, max vertical u gradient 1e-6 (old code: 0.746, fails).
- 5: initial 5.48 → 4.61 MB; all previews within 1 LSB of best.
Last kept 43 → score is above it.

## Loop 12 changes
- #7 streaming: data/streaming.json → manifest.streaming; tiles carry a world bbox; web/stream.js (pure: box distance,
  conservative frustum test, wanted set, hysteresis, in-flight cap, LRU eviction, tour lookahead); main.js streams every
  update_s and waits only for the start set; probe.js plays the tour with settle; eval/stream_check.mjs (ground truth via
  hotspots.js projectPoint). G3 now counts the start set.
- #40 fixed in geometry: geo/landmarks.py planar_face_u (u along each face's base edge, whole bays); run_eval flat_facade_check.
- After scoring (not re-scored): #44 settle and the G2 probe condition now go by wanted ids, not counts. Failed tiles still never retry.
- Web +3: real, data-driven streaming with a Node simulation, but never run in a browser, no LOD crossfade, and with 9 tiles
  the tour unloads nothing. Night +0: the pyramid fix shows only in the viewer; no scored preview frames it at night.

| # | item | pts | effort | ratio |
|---|---|---|---|---|
| 4 | No OSM buildings, so no scale or context (BLOCKED: NEEDS-YOU) | 12 | L | 3.0 |
| 2 | No neon/LED, light trails or bloom | 8 | L | 2.0 |
| 5 | 16 of 21 landmarks not modelled (14 resort towers BLOCKED on OSM; welcome sign; Fremont canopy); lattice replica solid; no sphinx | 4 | M | 2.0 |
| 8 | Road alignment not built (BLOCKED on OSM) | 4 | M | 2.0 |
| 23 | Carpet remainder: night pavement wash reads as solid bars (night_high_aerial); day roads blue-grey bands (day_aerial, strip_south) | 2 | S | 2.0 |
| 44 | Failed tiles never retry (markFailed permanent); settle-by-count part fixed after scoring (settle + G2 by wanted ids), untested in a browser | 1 | S | 1.0 |
| 6 | Hotspots remainder: no panos (P6); never run in a browser; markers not occlusion-tested; fly-to is a jump | 6 | L | 1.5 |
| 7 | Streaming remainder: no LOD1/LOD2 tiles or crossfade; never run in a browser; tour on 9 tiles never unloads; settle bound tiles+1 steps | 5 | L | 1.25 |
| 1 | Viewer controls never run in a browser; no tour scrub/progress | 2 | M | 1.0 |
| 9 | Day horizon: flat white band, neutral grey haze (west_skyline y≈165–185, day_aerial y≈40–55) | 2 | M | 1.0 |
| 26 | Near-field lot dots render as flat white slabs (night_street x≈0–110, 520–580, y≈335–345) | 1 | S | 1.0 |
| 10 | lightFor hard-codes sun ×0.75 and elevation clamp; hemi colours constant | 1 | S | 1.0 |
| 3 | Window lights remainder: only 2 facade parts carry them (STRAT pod, pyramid; OSM buildings blocked under #4); one occupancy for every part (no per-building variation); viewer runtime and lv_facade_aa output unverified (no browser); pod bays narrow on the smaller rings (one u span per part) | 1 | M | 0.5 |
| 11 | HARNESS: GLSL parity is compile + string match only (no numeric run of lv_facade or lv_facade_aa: box filter, cell-mean fade and its continuity untested); the glslang wrapper is hand-built GLSL 450 (uniforms lifted into a block), not the program three.js builds; the injection is pulled from main.js by a brittle regex, and its pass test now accepts either lv_facade( or lv_facade_aa( (eval/glsl_facade_check.mjs line 28) | 1 | M | 0.5 |
| 12 | Flat PBR factors; no material variation | 1 | L | 0.25 |
| 41 | Panorama slot latent bugs (unreachable until P6 fills config.json panos): exitPano (web/main.js line 308) leaves controls.target 1 m in front of the camera (set at line 302), so after Exit the orbit pivots on the camera; the pano MeshBasicMaterial (line 297) keeps toneMapped true, so an already tone-mapped Cycles equirect gets AgX twice; zoom and pan stay enabled inside the 400 m pano sphere, so dolly moves the eye off its centre | 0 | S | 0.0 |
| 42 | HARNESS: G4 brand scan covers web/, blender/, geo/ and data/signage but not data/hotspots.json blurbs or the built manifest, which are display text; eval/hotspot_check.mjs is projection math on landmark axis points (no silhouette width, no occlusion) and string-match wiring (no DOM or click run) | 0 | S | 0.0 |
| 43 | Code: smooth vs flat facade u chosen by a hard-coded `segs > 8` (geo/landmarks.py line 120) instead of a landmarks.json/facade.json flag; in-function import of geo.hotspots in geo/build_tiles.py line 157 | 0 | S | 0.0 |
| 40 | Pyramid faces fixed (180 m whole bays) but unseen in any render; planar_face_u reuses the widest ring for every row and cap | 0 | S | 0.0 |
| 45 | HARNESS: stream_check ground truth is corner projection within load_m (circular); fov 50 hard-coded in the sim; latency model ignores parse/compile hitches; probe tourTiles never asserted | 0 | S | 0.0 |
