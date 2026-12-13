# PENALTIES — Loop 2 evaluation

Score **13/100** (geo 2, day 0, night 0, web 0, code 11). Gates G1–G4 pass; G2 is still provisional (static check, no Chromium).

Ranked by points lost ÷ effort (S=1, M=2, L=4). Loop 2 changes: DEMs are cached and checked (Mount Charleston within 0.14 %), landmark heights are verified with sources, and the 133 + 92 tile grid exists. OSM is blocked (NEEDS-YOU in `ref/osm_fetch.md`). Geometry and previews are unchanged from loop 1. The HARNESS items cost 0 points today, but they let regressions through.

| # | item | pts | effort | ratio |
|---|---|---|---|---|
| 1 | Viewer has no tour playback or time-of-day control | 8 | M | 4.0 |
| 2 | Landmark heights verified but not modelled or measured | 7 | M | 3.5 |
| 3 | No night content | 14 | L | 3.5 |
| 4 | Window occupancy lighting not wired | 6 | M | 3.0 |
| 5 | DEM cached but no terrain tile or mountain skyline | 5 | M | 2.5 |
| 6 | Day look absent | 5 | M | 2.5 |
| 7 | No OSM buildings (BLOCKED: NEEDS-YOU) | 10 | L | 2.5 |
| 8 | No hotspots or panos | 9 | L | 2.25 |
| 9 | COLOR_0 seed blackens base colour in both renderers | 2 | S | 2.0 |
| 10 | Sun azimuth convention differs between renderers | 2 | S | 2.0 |
| 11 | No streaming/LOD | 8 | L | 2.0 |
| 12 | Road alignment not built (BLOCKED on OSM) | 3 | M | 1.5 |
| 13 | Data-driven gaps in main.js / rig_day | 1 | S | 1.0 |
| 14 | README/state drift (partly fixed) | 1 | S | 1.0 |
| 15 | HARNESS: GLSL parity is a string match only | 1 | M | 0.5 |
| 16 | HARNESS: geo auto-score credits the skyline for DEM files alone | 0 | S | 0.0 |
| 17 | HARNESS: no preview content/regression check | 0 | S | 0.0 |
| 18 | HARNESS: Blender parity skips the glTF attribute path | 0 | S | 0.0 |
| 19 | HARNESS: G2/G3 are static estimates (no Chromium) | 0 | S | 0.0 |
| 20 | HARNESS: Blender API differences guarded by try/except | 0 | S | 0.0 |

## 1. Viewer has no tour playback or time-of-day control: manifest.tour (splines.json) is shipped but unused, and the lighting.json presets are applied only per fixed camera
- Points lost: 8 · Effort: M
- Fix: In main.js, add a CatmullRomCurve3 flyover driven by manifest.tour with play/pause, plus a time-of-day slider that blends the day, golden and night presets (sun dir/colour/intensity, background, exposure). Expose __setTime for the probe.

## 2. Landmark heights verified but not modelled or measured (landmark_err_pct = null, 7 geo pts)
- Points lost: 7 · Effort: M
- Now unblocked: data/landmarks.json has 21 sourced entries with height_m and lat/lon. This needs no OSM.
- Fix: Emit massing primitives per `kind` (observation_tower shaft+pod+mast, led_sphere, wheel ring, pyramid, lattice_tower, canopy vault, resort_tower box) at the published lat/lon into their h_i_j tiles. Base y comes from the hero DEM sample minus datum_m. Write the measured top-Y above base per landmark into the manifest, and compute landmark_err_pct in run_eval (target <= 3 %). Snap resort towers to OSM footprints later.

## 3. No night content: night_street.png bottom half (1,1,3) and night_high_aerial.png centre quad (0,0,1) are black. No windows, neon, LED, trails or bloom
- Points lost: 14 · Effort: L
- Fix: P4 work. Start with occupancy-driven window emission through LV_Facade (#4), then add original neon/LED generative content, OSM-road light trails, and bloom that does not blow out.

## 4. Window occupancy lighting not wired: LV_Facade exists but no material uses it, in Blender or in three.js (facade.glsl is never loaded by main.js)
- Points lost: 6 · Effort: M
- Fix: Blender reads UVMap + COLOR_0.r and feeds LV_Facade into emission. In three.js, inject facade.glsl via onBeforeCompile with manifest.facade uniforms. Landmark resort-tower boxes (#2) give both previews facades to light.

## 5. DEM cached but no terrain tile or mountain skyline: hero_10m.tif and ring_30m.tif are valid (EPSG:32611, no nodata inside the 3 km buffer) but no build step reads them. day_aerial.png still shows one flat quad
- Points lost: 5 (geo skyline 3 + day haze/scale it enables 2) · Effort: M
- Fix: In geo/, add a terrain step. Make the hero DEM a heightfield per h_/c_ tile (masked nodata, y = elev − 620), and the ring DEM a decimated 300–500 m skyline mesh (Spring Mountains / Charleston) as one far tile. Add a day camera that frames the west skyline, and record terrain tiles in the manifest.

## 6. Day look absent: day_aerial.png sky top is dark navy (87,112,141), the ground centre is neutral grey (172,170,169) instead of desert tan, with no haze toward mountains and no scale cues
- Points lost: 5 · Effort: M
- Fix: Tune the sky from lighting.json (sky_type, turbidity, strength ~1), add haze using preset.haze, and match three.js exposure/AgX to Blender. This depends on #9 for the ground colour and on #5 for the mountains.

## 7. No OSM buildings: hero coverage is null (10 geo pts). BLOCKED: every OSM host returns 403 at the proxy
- Points lost: 10 · Effort: L
- Fix: NEEDS-YOU. Fetch the two Overpass extracts in ref/osm_fetch.md into data/osm/raw/. Then split them per tile and extrude with the height cascade (height → levels×3.5 → heuristic) and the landmark overrides. Until then, do not retry OSM hosts. Work on #1–#6.

## 8. No hotspots or panos (config.panos empty)
- Points lost: 9 · Effort: L
- Fix: Hotspot cards can now come straight from the landmarks.json plain-text labels and lat/lon (part of the work is S). The equirect pano swap from config.panos follows in P6.

## 9. COLOR_0 seed convention blackens base colour in BOTH renderers (still open)
- Points lost: 2 · Effort: S
- The ground's COLOR_0 = (0,0,0,1) is multiplied in by Blender's importer (Mix MULTIPLY) and by three.js vertexColors. day_aerial.png centre is grey (172,170,169), specular only.
- Fix: In main.js, set material.vertexColors = false after load. In blender/assemble.py, relink Base Color past the Mix/Attribute nodes, or write COLOR_0 = (1,1,1,1) on non-facade primitives. Add an eval hue check on the day ground pixel.

## 10. Sun azimuth convention differs between renderers (still open): Blender rig_day puts the sun at az 20° (NNE), three.js at 160° (SSE)
- Points lost: 2 · Effort: S
- Fix: In rig_day, set rotation_euler Z = radians(180 − azimuth), and check Sky sun_rotation. Add an eval check that the Blender to-sun vector equals main.js sunVector() for every preset.

## 11. No streaming/LOD: the viewer loads every tile with Promise.all at start
- Points lost: 8 · Effort: L
- Fix: P5. Order loading by distance/frustum from manifest centres (the aoi.json grid_tiles ids/centres are ready), add LRU unload and LOD0–2 crossfade, and have probe.js record hitch frames.

## 12. Road alignment not built (3 geo pts). BLOCKED on OSM
- Points lost: 3 · Effort: M
- Fix: After #7's data lands, build OSM roads with widths by class and bridges by layer. Add a centreline-offset metric. Also replace the hand-made corridor polyline (aoi.json corridor.status = approx) and re-run geo.aoi_grid.

## 13. Data-driven gaps: main.js hardcodes the day background, sun ×0.75, night sun 0.05 and the hemisphere light. rig_day hardcodes bg strength 0.6 and ignores turbidity/haze/exposure
- Points lost: 1 · Effort: S
- Fix: Move these into lighting.json and read them in both renderers.

## 14. README/state drift (partly fixed: loops.csv and PENALTIES.md now exist)
- Points lost: 1 · Effort: S
- Still open: blender/preview.py writes the tracked state/previews/latest/*.png + preview.json on every eval. This loop they differ from HEAD only by render timings and ≤1-LSB noise, which leaves the tree dirty. The README layout row for geo/ omits dem_fetch.py and aoi_grid.py. aoi.json grid.dem_ring_km = 80, but ring_30m covers ~91 × 74 km.
- Fix: Render to state/previews/tmp and copy to latest/ only at LOG. Update the README geo row. Make dem_ring_km match or drop it.

## 15. HARNESS: GLSL parity is a string match only. A 2-bug mutation passed in loop 1
- Points lost: 1 · Effort: M
- Fix: Execute the GLSL off-browser (headless-gl, or a GLSL→numpy port from one expression spec), and compare per pixel with eval/facade_ref.py.

## 16. HARNESS: geo auto-score gives the 4 skyline points when dem_files > 0, though no terrain is built or visible
- Points lost: 0 · Effort: S
- Fix: In auto_scores, credit the skyline only when the manifest has a terrain/ring tile, and ideally when a day preview shows a non-sky horizon band. Evaluator scored geo 2 (not 4) for this reason.

## 17. HARNESS: no preview content/regression check. Black or empty frames pass G1
- Points lost: 0 · Effort: S
- Fix: Per camera, record mean luminance, non-sky fraction and known-material hue, plus a delta vs previews/best, in metrics.json. This loop's manual delta vs best: mean |Δ| ≤ 0.03 (identical).

## 18. HARNESS: Blender parity feeds Geometry Position, not the glTF TEXCOORD_0/COLOR_0 path
- Points lost: 0 · Effort: S
- Fix: Run the parity on an imported fixture GLB facade quad using the UVMap + Color attributes.

## 19. HARNESS: G2/G3 are static estimates. With no Chromium there is no runtime console check, no renderer.info and no GLSL compile
- Points lost: 0 · Effort: S
- Fix: NEEDS-YOU: allow the Playwright browser host. Meanwhile, compile facade.glsl with glslangValidator if available, and run main.js under jsdom + headless-gl.

## 20. HARNESS: Blender API differences guarded by try/except rather than bpy.app.version
- Points lost: 0 · Effort: S
- Fix: Add explicit bpy.app.version branches, and point bootstrap at a 5.3 build URL.
