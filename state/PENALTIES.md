# PENALTIES — Loop 4 evaluation

Score **23/100** (geo 5, day 6, night 0, web 0, code 12). Gates G1–G4 pass. G2 is still provisional (static check, no Chromium). G4 visual check passes. Acceptance: 1 ✓, 2 ✗ (ring max y 2937.9 m, 74 m short of 3012, allowance 60), 3 ✓, 4 ✓, 5 ✓.

Ranked by points lost ÷ effort (S=1, M=2, L=4).

Loop 4 changes:
- The far DEM ring (ring_far, 500 m grid, 1.50 MB) lands in both renderers. Its seam to the hero tiles is watertight: 400 shared edge vertices, Δy 0.0 m.
- **Replaced:** loop-3 #2, the skyline plus below-horizon void, worth 7. The void is gone and the terrain skyline shows (31–48 px). It is replaced by #7 below, the skyline remainder worth 2: peak undershoot, no west view, and a blue strip at the right edge.
- **Removed:** the moon part of loop-3 #11. LV_moon and the main.js night light agree to 0.0° (bpy readback + node vm), and both read lighting.json. The rest of #11 stays.
- **Updated:** loop-3 #12 README drift. dem_ring_km and the sun.py claim are fixed. Only the tracked-previews hygiene is left (now #14, 0 pts).
- **Replaced:** loop-3 #18. The harness no longer credits the skyline for DEM files alone. It now needs the ring tile plus a ground band. But its skyline-variation test passes on a flat horizon (new #15).
- #17 (sun_parity string link) now covers the moon too. Mutation tests show the same hole.

| # | item | pts | effort | ratio |
|---|---|---|---|---|
| 1 | Viewer has no tour playback, time-of-day or camera controls | 8 | M | 4.0 |
| 2 | No neon/LED, light trails or bloom | 14 | L | 3.5 |
| 3 | Window occupancy lighting not wired (pod has seeds, no material uses LV_Facade) | 6 | M | 3.0 |
| 4 | No OSM buildings, so no scale or context (BLOCKED: NEEDS-YOU) | 12 | L | 3.0 |
| 5 | 20 of 21 landmarks not modelled | 5 | M | 2.5 |
| 6 | No hotspots or panos | 9 | L | 2.25 |
| 7 | Skyline remainder: peak undershoot, no west view, below-horizon strip | 2 | S | 2.0 |
| 8 | No haze or aerial perspective (mountains same colour as foreground); horizon band blown white | 4 | M | 2.0 |
| 9 | No streaming/LOD | 8 | L | 2.0 |
| 10 | Road alignment not built (BLOCKED on OSM) | 4 | M | 2.0 |
| 11 | Data-driven gaps in main.js (day background, sun ×0.75, hemisphere light on at night) | 1 | S | 1.0 |
| 12 | HARNESS: GLSL parity is a string match only | 2 | M | 1.0 |
| 13 | Flat PBR factors; no material variation | 2 | L | 0.5 |
| 14 | Eval rewrites the tracked state/previews/latest | 0 | S | 0.0 |
| 15 | HARNESS: skyline_check passes on a flat horizon and ignores voids below y 170 | 0 | S | 0.0 |
| 16 | HARNESS: preview_checks pass vacuously when the manifest has no landmarks | 0 | S | 0.0 |
| 17 | HARNESS: landmark_err_pct is self-referential and auto-credits 7 pts for 1/21 landmarks | 0 | S | 0.0 |
| 18 | HARNESS: sun_parity links to the renderers by string match (sun and moon) | 0 | S | 0.0 |
| 19 | HARNESS: Blender parity skips the glTF attribute path | 0 | S | 0.0 |
| 20 | HARNESS: G2/G3 are static estimates (no Chromium) | 0 | S | 0.0 |
| 21 | HARNESS: Blender API differences guarded by try/except | 0 | S | 0.0 |

## 1. Viewer has no tour playback, time-of-day or camera controls
- Points lost: 8 · Effort: M
- What's wrong:
  - manifest.tour (strat_orbit, 4 points, closed) ships but is unused.
  - main.js renders one fixed camera with no OrbitControls.
  - The lighting presets are applied only per fixed camera.
  - Loop 4 only added logarithmicDepthBuffer and the moon preset.
- Fix:
  - In main.js, add a closed CatmullRomCurve3 flyover over manifest.tour.points, with play/pause, and OrbitControls while the tour is paused.
  - Add a time-of-day slider that interpolates the day → golden → night presets: sun/moon dir via sunVector, colour, intensity, background, exposure and hemisphere intensity.
  - Expose window.__setTime(t) and window.__tour(t) for probe.js.
  - Add one tour point looking west from the tower, so the Spring Mountains show (see #7).

## 2. No neon/LED, light trails or bloom
- Points lost: 14 · Effort: L
- What's wrong:
  - night_street is a dark silhouette on a navy sky. Its only highlight is a 1–2 px glint at (329,94), and the new ring ridge adds a dark band at y 305–325.
  - night_high_aerial is moonlit near-black terrain: mean luma 12.7, max 34 on the pod.
- Fix: P4. After #3:
  - Add original generative neon/LED content, e.g. a procedural chaser on the pod ring.
  - Add OSM-road light trails once roads exist.
  - Add bloom (three.js UnrealBloom + Blender compositor Glare), with a clip-fraction check so it doesn't blow out.

## 3. Window occupancy lighting not wired
- Points lost: 6 · Effort: M
- What's wrong:
  - The pod primitive already carries COLOR_0 = (seed, 1/255, 0, 1) and metre UVs.
  - blender/facade_nodes.py builds LV_Facade, but no material uses it.
  - main.js never loads facade.glsl.
  - The night_street pod (300–338, 72–118) is unlit.
- Fix:
  - Blender: after import, for materials on primitives with COLOR_0.g > 0, insert LV_Facade (UVMap + Color attribute) → Emission, with strength from lighting.night.
  - three.js: onBeforeCompile injects facade.glsl with manifest.facade uniforms, and occupancy keyed to time-of-day.
  - Add a night preview check: lit-pixel fraction inside the projected pod box > 0.

## 4. No OSM buildings, so no scale or context (BLOCKED: NEEDS-YOU)
- Points lost: 12 (geo coverage 10 + day scale 2) · Effort: L
- What's wrong: day_aerial is a lone tower on an empty plain that runs to the horizon.
- Fix: NEEDS-YOU.
  - Fetch the two Overpass extracts in ref/osm_fetch.md into data/osm/raw/.
  - Then split them per tile, and extrude with the height cascade (height → levels×3.5 → heuristic) and the landmark overrides.
  - Do not retry OSM hosts.

## 5. 20 of 21 landmarks not modelled
- Points lost: 5 · Effort: M
- What's wrong: Only strat_tower has a "profile". landmark_err_pct = 0 covers 1/21 (see #17).
- Fix: Add massing for the kinds the lathe can't do:
  - led_sphere: UV sphere, 157 m wide / 112 m tall, truncated at the base
  - wheel: torus ring 158.5 m in diameter, plus hub, spokes and 28 cabin boxes
  - pyramid: 4-sided at 106.7 m
  - lattice_tower: tapered frame
  - canopy: barrel vault 419 × 27 × 27 m
  - resort towers: boxes or Y-plans
  - welcome sign

  Emit each into the tile its anchor falls in. Assign by footprint, or allow overhang (strat_tower already pokes 14.6 m into h_3_6). Add the needed hero tiles to aoi.json. The ring hole follows them automatically.

## 6. No hotspots or panos
- Points lost: 9 · Effort: L (hotspot part S)
- Fix:
  - Hotspot cards from the landmarks.json plain-text labels and lat/lon (manifest.landmarks already has base_y and height), with a raycast or CSS2D label and fly-to.
  - The equirect pano swap from config.panos follows in P6.

## 7. Skyline remainder: peak undershoot, no west view, below-horizon strip
- Points lost: 2 (geo skyline 1 + day artifact 1) · Effort: S
- What's wrong:
  - **Peak undershoot (acceptance 2 failed).** The ring max y is 2937.9 m at the node (−47500, 16000). The DEM summit, 3627 m at local (−47321, 16109), is ~210 m from the nearest 500 m node, so the ring tops out 74.1 m below 3012, outside the 60 m allowance. Nothing preserves the peak.
  - **No west view.** day_aerial faces NE (camera (730,−2342) → target (1490,−3102)). No preview or tour point shows the Spring Mountains / Mount Charleston to the west, which is the skyline the rubric means.
  - **Below-horizon strip.** In day_aerial (580–640, 46–52), a blue strip of the sky's lower half (e.g. (165,177,193) at (620,48)) shows past the ring's NE edge and its UTM nodata wedge.
- Fix:
  - Peak-preserving vertices: find DEM local maxima with prominence > 150 m (scipy.ndimage.maximum_filter on ring_30m, or just the top-N summits) in solid cells. Insert each as a fan vertex at its exact DEM height, the same way the zipper does it. Keep every grid node on the bilinear sample, so acceptance 1 still holds. Alternatively, use a 250 m sub-grid west of e = −30 km if the budget allows (ring is 1.50 MB now; meshopt in P5 will shrink it).
  - Add a far apron: a flat ring at the mean edge height plus a skirt dropping 200 m along the ring's outer boundary, and/or set the Blender world and three.js background below the horizon to a ground haze colour. Then no camera sees the lower sky.
  - Add a check camera "west_skyline" (e.g. from the tower pod, looking at az 290 with a 30° fov) to cameras.json. Have preview_checks compare its skyline row against the projected Mount Charleston summit.

## 8. No haze or aerial perspective; horizon band blown white
- Points lost: 4 (haze 3 + horizon 1) · Effort: M
- What's wrong:
  - The far ridge in day_aerial (0–640, 31–48) is (166,155,145), identical to the foreground at y 300 (164,155,147). So 30+ km of distance has no depth cue, and the skyline barely reads.
  - The sky band y 20–37 is a flat near-white strip ((210–213, 214–216, 214–217)) with a hard edge on the ridge.
  - The lighting.json haze (0.15 day) and turbidity (3.0) are unused in both renderers.
- Fix:
  - Blender: set the Nishita air/dust density from turbidity, and add a volume scatter or a Mist pass (start ~2 km, depth ~40 km) composited toward the horizon sky colour with preset.haze.
  - three.js: add FogExp2 (density ≈ haze / 25 km) coloured from the sky near the horizon, plus a gradient sky (a Sky shader or hemisphere gradient) instead of the flat background.
  - Add a check that the mean colour of the day_aerial ridge rows moves ≥ 15 % toward the sky colour, relative to the foreground.

## 9. No streaming/LOD
- Points lost: 8 · Effort: L
- Fix: P5. Order loads by distance and frustum from the manifest centres, add LRU unload and an LOD0–2 crossfade, and have probe.js record hitch frames. The ring stays always-resident.

## 10. Road alignment not built (BLOCKED on OSM)
- Points lost: 4 · Effort: M
- Fix: After #4's data lands:
  - Build OSM roads with widths by class and bridges by layer.
  - Add a centreline-offset metric.
  - Replace the hand-made corridor polyline (aoi.json corridor.status = approx).

## 11. Data-driven gaps in main.js
- Points lost: 1 · Effort: S
- Fixed this loop: the moon (elevation, azimuth, colour, strength) now comes from lighting.json in rig_night and main.js, and common.sun_direction is deleted.
- Still open:
  - main.js hardcodes the day background (0.55,0.68,0.85), sun ×0.75, and the sun elevation clamp at 5°.
  - Its `HemisphereLight(0xbfd4ff, 0x6b5a45, 0.6)` stays on at night. That is 12× the 0.05 moon, so the viewer's night will be far brighter than the Blender night preview.
- Fix: Add background_color, sun_scale, hemi_sky/hemi_ground/hemi_intensity per preset to lighting.json. Apply them in applyPreset (night hemi ≈ 0.02), and mirror the hemisphere intensity as the Blender world strength.

## 12. HARNESS: GLSL parity is a string match only
- Points lost: 2 · Effort: M
- Fix: Execute the GLSL off-browser (headless-gl, or a GLSL→numpy port from one expression spec), and compare per pixel with eval/facade_ref.py.

## 13. Flat PBR factors; no material variation
- Points lost: 2 · Effort: L
- What's wrong: In day_aerial the shaft reads blue-white from sky fill (310–330, 125–225). The ground, now 50+ km of it, is one uniform beige, and the mountains have no rock/soil or slope shading difference.
- Fix:
  - P3 material factory: stucco, concrete, glass, and desert soil with procedural variation.
  - For the ring, add a slope/elevation colour ramp (alluvial fan tan → rock grey-brown above ~1,500 m).
  - Match Blender AgX to three.js AgX exposure.

## 14. Eval rewrites the tracked state/previews/latest
- Points lost: 0 · Effort: S
- What's wrong: blender/preview.py writes the tracked state/previews/latest/*.png and preview.json on every eval. The renders are not bit-identical: a rerun in /tmp/lv4 gave different PNG md5s. So every eval dirties the tree.
- Fix: Render to state/previews/tmp (gitignored), and copy to latest/ only at LOG.

## 15. HARNESS: skyline_check passes on a flat horizon and ignores voids below y 170
- Points lost: 0 · Effort: S
- Mutation tests on a temp ROOT (/tmp/skymut).
  - These correctly fail: the loop-3 best image, black, flat grey, flat sky-blue, and the real image with no ring tile in the manifest.
  - These PASS:
    - the real sky gradient over perfectly flat ground at y 40, or at y 47 (no mountains)
    - the loop-3 best with only rows 60–170 repainted ground
    - the real image with the navy void pasted below y 170
- Cause:
  - The sky mask is B−R > 3, and the near-horizon sky is neutral (B−R 0–3). So the "first non-sky row" lands in the sky gradient at rows 27–33, giving 6 px on any image with this sky. The real terrain skyline is at rows 31–48 (luminance < 185).
  - The band is rows 60–170, not the 47–170 that the acceptance names.
- Fix:
  - Classify ground by distance to the sampled ground colour (or luminance < sky_min − margin), not by B−R.
  - Take the skyline as the first ground row per column. Require its range ≥ 5 px **and** that a flat-horizon synthetic built from the same sky fails (self-test).
  - Check the whole region from the horizon to the image bottom for below-horizon sky, not just rows 60–170.
  - Add the west_skyline camera check from #7.

## 16. HARNESS: preview_checks pass vacuously when the manifest has no landmarks
- Points lost: 0 · Effort: S
- Unchanged from loop 3: with manifest.landmarks = [], the check returns pass=true even on all-black frames. A halved height also still passes, and the ground test is one pixel with R−B ≥ 10.
- Fix:
  - Iterate the expected list (landmarks.json entries with a profile), and fail when one is missing from the manifest or not visible.
  - Sample a 5×5 ground patch.
  - Add per-camera mean luminance plus a delta vs previews/best.
  - Check the shadow tip: in day_aerial the pod-top shadow projects to (264,211).

## 17. HARNESS: landmark_err_pct is self-referential and auto-credits 7 pts for 1/21 landmarks
- Points lost: 0 · Effort: S
- What's wrong: The profile's top row is hard-coded to height_m (350.2), and the metric measures the GLB top against that same height_m. It can only catch export bugs, and it is a max over the modelled landmarks only. The evaluator credited 2/7, not the auto 7.
- Fix: Make the auto credit 7 × (modelled / landmarks with height_m) × an accuracy term. Report the anchor-to-centroid offset and the base-on-DEM residual per landmark.

## 18. HARNESS: sun_parity links to the renderers by string match (sun and moon)
- Points lost: 0 · Effort: S
- The math part is real, and the moon now goes through it.
- These PASSED in mutation tests:
  - Loop 3 found the same hole for the sun: rig_day ignoring the Euler, swapped args, Sky 180−az, and main.js az+180 all passed.
  - Loop 4 (/tmp/sunmut):
    - main.js night light `.multiplyScalar(-10000)`, i.e. the moon from the opposite side
    - rig_night adding π to rotation_euler[2] after the correct call
- The renderers agree today. Verified by runtime readback: bpy apply_night_rig → (0.7094, 0.5736, 0.4096), and the node-vm applyPreset('night') → the same.
- Fix: Make that readback the check:
  - In the bpy session, call apply_day_rig/apply_night_rig and read back LV_sun/LV_moon matrix_world and sky.sun_rotation.
  - Evaluate main.js applyPreset in node vm with a THREE stub (the stub in /tmp/evalchk/moon.mjs works), reading the actual light position per preset.
  - Compare both for every preset.

## 19. HARNESS: Blender parity feeds Geometry Position, not the glTF TEXCOORD_0/COLOR_0 path
- Points lost: 0 · Effort: S
- Fix: Run the parity on the imported strat_tower__pod primitive (UVMap + Color attributes).

## 20. HARNESS: G2/G3 are static estimates. With no Chromium there is no runtime console check, no renderer.info and no GLSL compile
- Points lost: 0 · Effort: S
- Fix: NEEDS-YOU: allow the Playwright browser host. Meanwhile, compile facade.glsl with glslangValidator if it is available, and run main.js under jsdom + headless-gl.

## 21. HARNESS: Blender API differences guarded by try/except rather than bpy.app.version
- Points lost: 0 · Effort: S
- Fix: Use explicit bpy.app.version branches (rig_day._sky_node, preview.setup_render), and point bootstrap at a 5.3 build URL.
