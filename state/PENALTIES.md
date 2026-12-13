# PENALTIES — Loop 3 evaluation

Score **17/100** (geo 3, day 3, night 0, web 0, code 11). Gates G1–G4 pass. G2 is still provisional (static check, no Chromium). G4 visual check passes.

Ranked by points lost ÷ effort (S=1, M=2, L=4).

Loop 3 changes:
- The walking skeleton exists: 4 hero DEM tiles plus the observation-tower massing, in the GLB, the manifest and all 3 previews.
- **Removed:** loop-2 #9 COLOR_0 (fixed: day ground is (163,152,141), R−B 22).
- **Removed:** loop-2 #10 sun azimuth (fixed: the pod-top shadow lands on the independently projected pixel (264,211) in day_aerial).
- **Replaced:** loop-2 #17 (no preview check) by #15 below.

New items: #2 now includes the below-horizon void, #11 now includes the night moon mismatch, and #15–#17 are new harness holes found by mutation tests.

| # | item | pts | effort | ratio |
|---|---|---|---|---|
| 1 | Viewer has no tour playback, time-of-day or camera controls | 8 | M | 4.0 |
| 2 | No mountain skyline; the day plate floats over a below-horizon void | 7 | M | 3.5 |
| 3 | No neon/LED, light trails or bloom | 14 | L | 3.5 |
| 4 | Window occupancy lighting not wired (pod has seeds, no material uses LV_Facade) | 6 | M | 3.0 |
| 5 | No OSM buildings, so no scale or context (BLOCKED: NEEDS-YOU) | 12 | L | 3.0 |
| 6 | 20 of 21 landmarks not modelled | 5 | M | 2.5 |
| 7 | No hotspots or panos | 9 | L | 2.25 |
| 8 | Day haze / aerial perspective absent; horizon band blown white | 4 | M | 2.0 |
| 9 | No streaming/LOD | 8 | L | 2.0 |
| 10 | Road alignment not built (BLOCKED on OSM) | 4 | M | 2.0 |
| 11 | Data-driven gaps in main.js; rig_night moon hardcoded and on the old convention | 1 | S | 1.0 |
| 12 | README/state drift (mostly fixed) | 1 | S | 1.0 |
| 13 | HARNESS: GLSL parity is a string match only | 2 | M | 1.0 |
| 14 | Flat PBR factors; no material variation | 2 | L | 0.5 |
| 15 | HARNESS: preview_checks pass vacuously when the manifest has no landmarks | 0 | S | 0.0 |
| 16 | HARNESS: landmark_err_pct is self-referential and auto-credits 7 pts for 1/21 landmarks | 0 | S | 0.0 |
| 17 | HARNESS: sun_parity links to the renderers by string match; night moon unchecked | 0 | S | 0.0 |
| 18 | HARNESS: geo auto-score credits the skyline for DEM files alone | 0 | S | 0.0 |
| 19 | HARNESS: Blender parity skips the glTF attribute path | 0 | S | 0.0 |
| 20 | HARNESS: G2/G3 are static estimates (no Chromium) | 0 | S | 0.0 |
| 21 | HARNESS: Blender API differences guarded by try/except | 0 | S | 0.0 |

## 1. Viewer has no tour playback, time-of-day or camera controls
- Points lost: 8 · Effort: M
- What's wrong: manifest.tour (strat_orbit, 4 points, closed) ships but is unused. main.js renders one fixed camera with no OrbitControls, and the lighting presets are applied only per fixed camera.
- Fix: In main.js, add a CatmullRomCurve3 (closed) flyover over manifest.tour.points with play/pause, plus OrbitControls when the tour is paused. Add a time-of-day slider that interpolates the day → golden → night presets (sun dir via sunVector, colour, intensity, background, exposure). Expose window.__setTime(t) and window.__tour(t) for probe.js.

## 2. No mountain skyline; the day plate floats over a below-horizon void
- Points lost: 7 (geo skyline 3 + day 4) · Effort: M
- What's wrong: In day_aerial, the band y 48–170 (full width, above the plate) is the dark navy (~20,35,60) below-horizon half of the sky texture, so the 1 km plate's hard edges float over a void. ring_30m.tif is never read, and the horizon at y≈47 is a flat line. The hero terrain over this 1 km² has <2 m relief, so it adds nothing visible.
- Fix:
  - Add a far "ring" tile to geo/: the ring DEM decimated to 300–500 m (y = elev − 620), with a hole or a skirt where hero/context tiles exist. Load it in both renderers, Blender regardless of the 3 km radius.
  - Until the context tiles exist, extend the ground with a large low-res DEM carpet (e.g. 10 km at 100 m) so no camera sees below the horizon.
  - Record the ring in the manifest (kind "ring"), and add a preview check that the day_aerial rows just under the horizon are not sky-coloured.

## 3. No neon/LED, light trails or bloom
- Points lost: 14 · Effort: L
- What's wrong: night_street is a black silhouette on a navy sky, with one 1–2 px glint at (337,100). night_high_aerial is a moonlit dark plate.
- Fix: P4. After #4, add original generative neon/LED content (e.g. a procedural chaser on the pod ring), OSM-road light trails once roads exist, and bloom (three.js UnrealBloom + Blender compositor Glare) with a clip-fraction check so it doesn't blow out.

## 4. Window occupancy lighting not wired
- Points lost: 6 · Effort: M
- What's wrong: The pod primitive already carries COLOR_0 = (seed, 1/255, 0, 1) and metre UVs. But blender/facade_nodes.py builds LV_Facade and no material uses it, and main.js never loads facade.glsl. The night_street pod (300–338, 72–118) is unlit.
- Fix:
  - Blender: after import, for materials on primitives with COLOR_0.g > 0, insert LV_Facade (UVMap + Color attribute) → Emission, with strength from lighting.night.
  - three.js: onBeforeCompile injects facade.glsl with manifest.facade uniforms and occupancy keyed to time-of-day.
  - Add a night preview check: lit-pixel fraction inside the projected pod box > 0.

## 5. No OSM buildings, so no scale or context (BLOCKED: NEEDS-YOU)
- Points lost: 12 (geo coverage 10 + day scale 2) · Effort: L
- Fix: NEEDS-YOU. Fetch the two Overpass extracts in ref/osm_fetch.md into data/osm/raw/. Then split them per tile and extrude with the height cascade (height → levels×3.5 → heuristic) and the landmark overrides. Do not retry OSM hosts.

## 6. 20 of 21 landmarks not modelled
- Points lost: 5 · Effort: M
- What's wrong: Only strat_tower has a "profile". landmark_err_pct = 0 covers 1/21 (see #16).
- Fix: Add massing for the kinds the lathe can't do:
  - led_sphere: UV sphere, 157 m wide / 112 m tall, truncated at the base
  - wheel: torus ring 158.5 m in diameter, plus hub, spokes and 28 cabin boxes
  - pyramid: 4-sided at 106.7 m
  - lattice_tower: tapered frame
  - canopy: barrel vault 419 × 27 × 27 m
  - resort towers: boxes or Y-plans
  - welcome sign
  Emit each into the tile its anchor falls in. Assign by footprint, or allow overhang (strat_tower already pokes 14.6 m into h_3_6). Add the needed tiles to aoi.json tiles.

## 7. No hotspots or panos
- Points lost: 9 · Effort: L (hotspot part S)
- Fix: Hotspot cards from the landmarks.json plain-text labels and lat/lon (manifest.landmarks already has base_y and height), with a raycast or CSS2D label and fly-to. The equirect pano swap from config.panos follows in P6.

## 8. Day haze / aerial perspective absent; horizon band blown white
- Points lost: 4 (haze 3 + horizon 1) · Effort: M
- What's wrong: day_aerial y 30–47 is a near-white band with a hard edge, the depth range has no haze, and the lighting.json haze (0.15) and turbidity (3.0) are unused in both renderers.
- Fix: Blender: Nishita air/dust density from turbidity, plus a volume scatter or Mist pass composited with preset.haze. three.js: FogExp2 coloured from the sky near the horizon. Do this with #2 so the haze has mountains to act on.

## 9. No streaming/LOD
- Points lost: 8 · Effort: L
- Fix: P5. Order loads by distance/frustum from the manifest centres, add LRU unload and LOD0–2 crossfade, and have probe.js record hitch frames.

## 10. Road alignment not built (BLOCKED on OSM)
- Points lost: 4 · Effort: M
- Fix: After #5's data lands, build OSM roads with widths by class and bridges by layer. Add a centreline-offset metric, and replace the hand-made corridor polyline (aoi.json corridor.status = approx).

## 11. Data-driven gaps in main.js; rig_night moon hardcoded and on the old convention
- Points lost: 1 · Effort: S
- What's wrong:
  - main.js hardcodes the day background (0.55,0.68,0.85), sun ×0.75, night intensity 0.05 and the hemisphere light.
  - rig_night hardcodes the moon at (el 35, az 120) and its colour via common.sun_direction. That function lacks the 180−az term, so the moon is actually at compass az 60 (ENE).
  - main.js puts its night light at az 250, el clamped to 5. The two renderers light the night from opposite sides.
- Fix: Add moon_elevation/moon_azimuth/moon_color, the background and the hemisphere light to lighting.json. Use sun.sun_lamp_euler in rig_night, and delete common.sun_direction.

## 12. README/state drift (mostly fixed)
- Points lost: 1 · Effort: S
- Fixed this loop: the README layout row and the clean tree.
- Still open:
  - blender/preview.py writes the tracked state/previews/latest/*.png on every eval.
  - aoi.json grid.dem_ring_km = 80, but ring_30m covers ~90 × 72 km.
  - The README says sun.py is the one convention, but rig_night bypasses it.
- Fix: Render to state/previews/tmp and copy to latest/ at LOG. Fix dem_ring_km. Fold #11.

## 13. HARNESS: GLSL parity is a string match only
- Points lost: 2 · Effort: M
- Fix: Execute the GLSL off-browser (headless-gl, or a GLSL→numpy port from one expression spec), and compare per pixel with eval/facade_ref.py.

## 14. Flat PBR factors; no material variation
- Points lost: 2 · Effort: L
- What's wrong: In day_aerial the shaft reads blue-white from sky fill (310–330, 140–225), and the plate is one uniform beige.
- Fix: P3 material factory (stucco, concrete, glass, desert soil with procedural variation). Match Blender AgX to three.js AgX exposure.

## 15. HARNESS: preview_checks pass vacuously when the manifest has no landmarks
- Points lost: 0 · Effort: S
- Mutation test (temp copy): with manifest.landmarks = [] the check returns pass=true even on all-black frames. The real cases fail correctly: loop-2 best images, black frames, flat sky frames, a desaturated day ground, and a doubled height. A halved height still passes, and the ground test is one pixel with R−B ≥ 10.
- Fix:
  - Iterate the expected list (landmarks.json entries with a profile), and fail when one is missing from the manifest or not visible.
  - Sample a 5×5 ground patch.
  - Add per-camera mean luminance plus a delta vs previews/best.
  - Optionally check the shadow tip: in day_aerial the pod-top shadow projects to (264,211).

## 16. HARNESS: landmark_err_pct is self-referential and auto-credits 7 pts for 1/21 landmarks
- Points lost: 0 · Effort: S
- What's wrong: The profile's top row is hard-coded to height_m (350.2), and the metric measures the GLB top against that same height_m. It can only catch export bugs (scale/offset through gltf-transform), not wrong heights, and it is a max over the modelled landmarks only. The evaluator credited 2/7, not the auto 7.
- Fix: auto credit = 7 × (modelled / landmarks with height_m) × accuracy term. Also report the anchor-to-mesh-centroid offset (m), and the base-on-DEM residual per landmark.

## 17. HARNESS: sun_parity links to the renderers by string match; night moon unchecked
- Points lost: 0 · Effort: S
- The math part is real: monkeypatching the old (el,0,az) Euler gives 65.2° → fail.
- These all PASSED in mutation tests:
  - rig_day ignoring the Euler, with the string kept in a comment
  - swapped (az, el) arguments
  - Sky sun_rotation = 180−az
  - main.js applying az+180
- Night is skipped (elev ≤ 0), and the moon is mismatched today (#11).
- Fix:
  - In the bpy session, call apply_day_rig/apply_night_rig and read back LV_sun/LV_moon.rotation_euler and sky.sun_rotation.
  - Evaluate main.js sunVector/applyPreset in node vm with a THREE stub, reading the actual light position per preset.
  - Compare both for every preset including the moon. Add the shadow-tip check from #15.

## 18. HARNESS: geo auto-score credits the skyline for DEM files alone
- Points lost: 0 · Effort: S
- Fix: Credit the skyline only when the manifest has a ring/terrain-beyond tile and the day preview shows a non-sky band under the horizon. Hero terrain alone was worth 1/4 this loop.

## 19. HARNESS: Blender parity feeds Geometry Position, not the glTF TEXCOORD_0/COLOR_0 path
- Points lost: 0 · Effort: S
- Fix: Run the parity on the imported strat_tower__pod primitive (UVMap + Color attributes) now that a real facade primitive exists.

## 20. HARNESS: G2/G3 are static estimates. With no Chromium there is no runtime console check, no renderer.info and no GLSL compile
- Points lost: 0 · Effort: S
- Fix: NEEDS-YOU: allow the Playwright browser host. Meanwhile, compile facade.glsl with glslangValidator if available, and run main.js under jsdom + headless-gl.

## 21. HARNESS: Blender API differences guarded by try/except rather than bpy.app.version
- Points lost: 0 · Effort: S
- Fix: Use explicit bpy.app.version branches (rig_day._sky_node, preview.setup_render), and point bootstrap at a 5.3 build URL.
