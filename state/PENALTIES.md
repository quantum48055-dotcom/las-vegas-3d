# PENALTIES — Loop 1 evaluation

Score **11/100** (geo 0, day 0, night 0, web 0, code 11). Gates G1–G4 pass; G2 is provisional (static check, no Chromium).

Ranked by points lost ÷ effort (S=1, M=2, L=4). The HARNESS items cost 0 points today, but they let regressions through.

| # | item | pts | effort | ratio |
|---|---|---|---|---|
| 1 | Viewer has no tour playback or time-of-day control | 8 | M | 4.0 |
| 2 | Landmark heights not modelled or measured | 7 | M | 3.5 |
| 3 | No night content | 14 | L | 3.5 |
| 4 | Window occupancy lighting not wired | 6 | M | 3.0 |
| 5 | No geodata | 5 | M | 2.5 |
| 6 | Day look absent | 5 | M | 2.5 |
| 7 | No OSM buildings | 10 | L | 2.5 |
| 8 | No hotspots or panos | 9 | L | 2.25 |
| 9 | COLOR_0 seed convention blackens base colour in BOTH renderers. The ground's COLOR_0 = | 2 | S | 2.0 |
| 10 | Sun azimuth convention differs between renderers for the same preset | 2 | S | 2.0 |
| 11 | No streaming/LOD | 8 | L | 2.0 |
| 12 | Road alignment not built | 3 | M | 1.5 |
| 13 | Data-driven gaps | 1 | S | 1.0 |
| 14 | README/state drift | 1 | S | 1.0 |
| 15 | HARNESS | 1 | M | 0.5 |
| 16 | HARNESS | 0 | S | 0.0 |
| 17 | HARNESS | 0 | S | 0.0 |
| 18 | HARNESS | 0 | S | 0.0 |
| 19 | HARNESS | 0 | S | 0.0 |

## 1. Viewer has no tour playback or time-of-day control: manifest.tour (splines.json) is shipped but unused, and the lighting.json presets are applied only per fixed camera
- Points lost: 8 · Effort: M
- Fix: In main.js, add a CatmullRomCurve3 flyover driven by manifest.tour with play/pause, plus a time-of-day slider that blends the day, golden and night presets (sun dir/colour/intensity, background, exposure). Expose __setTime for the probe.

## 2. Landmark heights not modelled or measured (landmark_err_pct = null, 7 geo pts)
- Points lost: 7 · Effort: M
- Fix: Emit massing primitives from data/landmarks.json (tower shaft+pod, sphere, wheel ring, canopy vault) into their tiles, write measured top-Y per landmark into the manifest, and compute landmark_err_pct in run_eval (target <= 3%). Verify heights first (Loop 2).

## 3. No night content: night_street.png bottom half and night_high_aerial.png centre quad are pure black. No windows, neon, LED, trails or bloom
- Points lost: 14 · Effort: L
- Fix: P4 work: start with occupancy-driven window emission through the existing LV_Facade group (see next item). Then add original neon/LED generative content, OSM-road light trails, and bloom/glare that does not blow out.

## 4. Window occupancy lighting not wired: LV_Facade exists but no material uses it, in Blender or in three.js (facade.glsl is never loaded by main.js)
- Points lost: 6 · Effort: M
- Fix: Build a facade material: Blender reads UVMap + COLOR_0.r and feeds LV_Facade into emission. In three.js, inject facade.glsl via onBeforeCompile with manifest.facade uniforms. Add an extruded test block to the fixture so both previews show windows.

## 5. No geodata: 0 OSM files, 0 DEM files, no terrain or mountain skyline (geo auto score 0/25)
- Points lost: 5 · Effort: M
- Fix: Loop 2 per plan: cache gzip OSM per tile and USGS 3DEP DEMs (10 m hero, 30 m ring) in data/ (<= 60 MB). Log NEEDS-YOU with exact files if blocked. Add a DEM terrain tile so dem_files > 0 and the skyline is visible from day_aerial.

## 6. Day look absent: day_aerial.png sky is dark navy (top pixel ~ (80,105,134)), with no desert light, no haze toward mountains and no scale cues
- Points lost: 5 · Effort: M
- Fix: Tune the sky (sky_type, turbidity and air/dust from lighting.json, strength ~1), add volumetric or mist-pass haze using preset.haze, and match three.js exposure/AgX to the Blender preview.

## 7. No OSM buildings: hero coverage is null (10 geo pts)
- Points lost: 10 · Effort: L
- Fix: P1: extrude OSM footprints per 500 m hero tile with the height cascade (height -> levels x 3.5 -> heuristic). Write buildings and coverage_pct (area-weighted vs OSM) to the manifest.

## 8. No hotspots or panos (config.panos empty)
- Points lost: 9 · Effort: L
- Fix: P5/P6: hotspot cards from landmarks.json plain-text labels, plus the equirect pano swap from config.panos.

## 9. COLOR_0 seed convention blackens base colour in BOTH renderers. The ground's COLOR_0 = (0,0,0,1) is multiplied in: Blender importer Mix MULTIPLY node, and three.js GLTFLoader sets vertexColors = true. desert_ground (0.62,0.52,0.40) renders neutral grey (171,169,168) at day_aerial.png centre (specular only) and would be black in the viewer
- Points lost: 2 · Effort: S
- Fix: Keep the seed in COLOR_0 (spec) but stop treating it as albedo. In main.js, after load, set material.vertexColors = false (the facade shader reads the attribute itself). In blender/assemble.py, after import, relink Base Color to the material's base colour, bypassing the Mix/Attribute nodes. Or write COLOR_0 = (1,1,1,1) on non-facade primitives. Add an eval check that the day ground pixel's hue matches the material.

## 10. Sun azimuth convention differs between renderers for the same preset: Blender rig_day puts the sun at az 20 deg (NNE, impossible at 36 N), three.js at 160 deg (SSE)
- Points lost: 2 · Effort: S
- Fix: In rig_day, set the sun's rotation_euler Z to radians(180 - azimuth). Check Sky texture sun_rotation against the same convention. Add an eval unit check that the Blender sun's to-sun vector equals main.js sunVector() for every preset.

## 11. No streaming/LOD: viewer loads every tile with Promise.all at start
- Points lost: 8 · Effort: L
- Fix: P5: distance/frustum-ordered loading from manifest centres with LRU unload, and LOD0-2 crossfade. Have probe.js record hitch frames (>50 ms) along the tour.

## 12. Road alignment not built (3 geo pts)
- Points lost: 3 · Effort: M
- Fix: P1: OSM roads with widths by class and bridges by layer. Add an eval metric for mean centreline offset vs OSM.

## 13. Data-driven gaps: main.js hardcodes the day background (0.55,0.68,0.85), sun x0.75, night sun 0.05 and hemisphere light. rig_day hardcodes bg strength 0.6 and ignores sky_turbidity, haze and exposure. 'golden' is unused
- Points lost: 1 · Effort: S
- Fix: Move these into lighting.json (sky colour/strength, ambient, exposure) and read them in both renderers.

## 14. README/state drift: README cites state/loops.csv and PENALTIES.md, which are missing. Tracked previews and state/versions.json (absolute tools_dir) are rewritten by every eval run, which leaves clean clones dirty
- Points lost: 1 · Effort: S
- Fix: Create loops.csv with a header and PENALTIES.md. Write eval/preview outputs to an untracked dir and copy them into state/previews/latest only at LOG. Store tools_dir relative or omit it.

## 15. HARNESS: GLSL parity is a string match only. A mutation test (window top = uWinH instead of uSill+uWinH, and inverted occupancy step) still passed parity
- Points lost: 1 · Effort: M
- Fix: Execute the GLSL off-browser, e.g. the npm 'gl' (headless-gl) package or a tiny GLSL->numpy port generated from one expression spec. Render the facade quad and compare per pixel with eval/facade_ref.py, like the Blender side.

## 16. HARNESS: no preview content/regression check. Black or empty frames pass G1, and 'compare with previews/best' (EVERY LOOP step 4) is not implemented
- Points lost: 0 · Effort: S
- Fix: Per camera: record mean luminance, non-sky pixel fraction and hue of known materials. Fail on all-black or unchanged frames. Compute SSIM/delta vs previews/best and put it in metrics.json.

## 17. HARNESS: Blender parity feeds Geometry Position, not the glTF TEXCOORD_0/COLOR_0 path, so it cannot catch attribute plumbing bugs (it missed the COLOR_0 albedo issue)
- Points lost: 0 · Effort: S
- Fix: Run the parity on an imported fixture GLB facade quad, using UVMap + Color attributes, instead of a hand-built plane.

## 18. HARNESS: G2/G3 are static estimates. With no Chromium there is no runtime console check, no renderer.info counts, no tour streaming and no GLSL compile, so G2 would pass a viewer that renders black
- Points lost: 0 · Effort: S
- Fix: NEEDS-YOU: allow the Playwright browser download host. Meanwhile, at minimum, compile facade.glsl with glslangValidator if available, and run main.js under jsdom + headless-gl.

## 19. HARNESS: Blender API differences guarded by try/except rather than bpy.app.version. bootstrap pins a Blender 5.0.0 URL while targets are 5.2/5.3
- Points lost: 0 · Effort: S
- Fix: Add explicit bpy.app.version branches (sky_type names, view_transform) and point bootstrap at a 5.3 build URL.
