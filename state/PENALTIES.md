# PENALTIES — Loop 5 evaluation

Score **26/100** (geo 6, day 8, night 0, web 0, code 12). Gates G1–G4 pass. G2 is still provisional (static check, no Chromium). The G4 visual check passes.

Acceptance: 1 ✓, 2 ✓, 3 ✗, 4 ✓, 5 ✓.
- Check 3 fails because the below-horizon strip is still visible at day_aerial (595–640, 44–52), even though its numeric mask criteria pass.

Ranked by points lost ÷ effort (S=1, M=2, L=4).

## Loop 5 changes

**Removed: loop-4 #7, the skyline remainder (2 pts).**
- The peak and the west view are fixed:
  - Ring max y is 3007.0 m, which is the DEM maximum and 5 m from 3012.
  - 39 summit nodes sit on the bilinear DEM within 0.002 m, and 0 triangles are folded.
  - west_skyline renders the Spring Mountains, with the skyline at the projected summit (320, 162).
- The strip part is not fixed. It moves to the new #9.

**Replaced: loop-4 #8, no haze (4 pts).**
- FogExp2-equivalent haze now exists in both renderers. The ridge is now 31 % of the way toward the sky colour, against 6–10 % before.
- What's left (horizon band, neutral haze, the strip) is the new #9, worth 3 together with the strip.

**Replaced: loop-4 #15, the skyline harness.**
- It is now mask-based and catches a flat horizon and sky holes.
- New holes are listed in #15 below.
- New harness holes for haze_check and haze_parity are in #16.

**Updated: #10 data-driven gaps.**
- The hardcoded day background is gone. Haze, zenith and the background now come from lighting.json.

| # | item | pts | effort | ratio |
|---|---|---|---|---|
| 1 | Viewer has no tour playback, time-of-day or camera controls | 8 | M | 4.0 |
| 2 | No neon/LED, light trails or bloom | 14 | L | 3.5 |
| 3 | Window occupancy lighting not wired | 6 | M | 3.0 |
| 4 | No OSM buildings, so no scale or context (BLOCKED: NEEDS-YOU) | 12 | L | 3.0 |
| 5 | 20 of 21 landmarks not modelled | 5 | M | 2.5 |
| 6 | No hotspots or panos | 9 | L | 2.25 |
| 7 | No streaming/LOD | 8 | L | 2.0 |
| 8 | Road alignment not built (BLOCKED on OSM) | 4 | M | 2.0 |
| 9 | Day horizon remainder: below-horizon strip, flat white horizon band, neutral grey haze | 3 | M | 1.5 |
| 10 | Data-driven gaps in main.js (sun ×0.75, elevation clamp, hemisphere light on at night) | 1 | S | 1.0 |
| 11 | HARNESS: GLSL parity is a string match only | 2 | M | 1.0 |
| 12 | Flat PBR factors; no material variation | 2 | L | 0.5 |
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

## 1. Viewer has no tour playback, time-of-day or camera controls
- Points lost: 8 · Effort: M
- What's wrong:
  - manifest.tour (strat_orbit, 4 points, closed) ships but is unused.
  - main.js renders one fixed camera with no OrbitControls.
  - Loop 5 added only FogExp2 and a gradient sky dome.
- Fix:
  - Add a closed CatmullRomCurve3 flyover over manifest.tour.points, with play/pause, and OrbitControls while the tour is paused.
  - Add a time-of-day slider that interpolates day → golden → night. It should cover sun/moon direction, colour, intensity, haze_color/haze_density, sky_zenith, exposure and hemisphere intensity.
  - Expose window.__setTime(t) and window.__tour(t) for probe.js.
  - Add a tour point that reuses the west_skyline view.

## 2. No neon/LED, light trails or bloom
- Points lost: 14 · Effort: L
- What's wrong:
  - In night_street the sky (21,29,46) is identical to best. The pod (300–338, 72–118) is unlit glass.
  - night_high_aerial has mean luma 12.8 and max 33.
- Fix: P4. After #3:
  - Add original generative neon/LED content, e.g. a procedural chaser on the pod ring.
  - Add OSM-road light trails once roads exist.
  - Add bloom (three.js UnrealBloom + Blender compositor Glare), with a clip-fraction check.

## 3. Window occupancy lighting not wired
- Points lost: 6 · Effort: M
- What's wrong:
  - The pod primitive has COLOR_0 seeds and metre UVs.
  - blender/facade_nodes.py builds LV_Facade, but no material uses it.
  - main.js never loads facade.glsl.
- Fix:
  - Blender: insert LV_Facade → Emission on primitives with COLOR_0.g > 0. Insert it before the LV_haze mix, so the haze stays on top.
  - three.js: inject facade.glsl with onBeforeCompile.
  - Add a night check: lit-pixel fraction inside the projected pod box > 0.

## 4. No OSM buildings, so no scale or context (BLOCKED: NEEDS-YOU)
- Points lost: 12 (geo coverage 10 + day scale 2) · Effort: L
- Fix: NEEDS-YOU.
  - Fetch the two Overpass extracts in ref/osm_fetch.md into data/osm/raw/.
  - Then split per tile, extrude with the height cascade, and apply the landmark overrides.
  - Do not retry OSM hosts.

## 5. 20 of 21 landmarks not modelled
- Points lost: 5 · Effort: M
- Fix: Add massing for each landmark:
  - led_sphere: 157 × 112 m truncated sphere
  - wheel: 158.5 m torus, hub, spokes and 28 cabins
  - pyramid: 106.7 m
  - lattice_tower
  - canopy: 419 × 27 × 27 m vault
  - resort towers
  - welcome sign
- Emit each into the tile its anchor falls in, and add those hero tiles to aoi.json. The ring hole follows automatically.

## 6. No hotspots or panos
- Points lost: 9 · Effort: L (hotspot part S)
- Fix:
  - Hotspot cards from the landmarks.json plain-text labels, with a raycast or CSS2D label and fly-to.
  - The equirect pano swap from config.panos comes in P6.

## 7. No streaming/LOD
- Points lost: 8 · Effort: L
- Fix: P5. Order loads by distance and frustum, add LRU unload and an LOD0–2 crossfade, and have probe.js record hitch frames. The ring and the sky dome stay resident.

## 8. Road alignment not built (BLOCKED on OSM)
- Points lost: 4 · Effort: M
- Fix: After #4:
  - Build OSM roads with widths by class and bridges by layer.
  - Add a centreline-offset metric.

## 9. Day horizon remainder: below-horizon strip, flat white horizon band, neutral grey haze
- Points lost: 3 (day: strip 1 + horizon band 1 + haze tone/extent 1) · Effort: M
- What's wrong:
  - **Strip.**
    - In day_aerial the camera horizon is at row 43.5. Sky still shows at (595–640, 44–52), e.g. (170,178,188) at (620,48), against (165,177,193) in best.
    - It shows past the ring's NE edge, where the mask skyline dips to rows 47–53.
    - Cause: `below_horizon_world` maps Generated z from −0.026 to 0, which blends over ~1.5° (~12 px). Rows 44–51 therefore stay mostly sky.
  - **Band.** Rows 20–43 are a flat near-white (208–213, 212–215, 213–216), the same as best. The hazed ridge (173,170,167) now has low contrast against it.
  - **Haze tone.** haze_color (0.62, 0.64, 0.66) is neutral grey, not warm desert dust. The haze is visible only within ~40 rows of the skyline.
- Fix:
  - Make the world fully haze_color for z ≤ 0: From Min ≈ −0.003, or blend only above the horizon from 0 to +0.02.
  - Add a far apron/skirt along the ring's outer and NE nodata boundary, dropped 200 m.
  - Warm haze_color slightly, e.g. (0.70, 0.64, 0.58). Raise the Nishita air density a little, or lower the sky strength near the horizon, so the band and ridge separate.
  - Check: no pixel between the camera horizon row and the mask skyline may be bluer than haze_color (B−R ≤ 5).

## 10. Data-driven gaps in main.js
- Points lost: 1 · Effort: S
- Fixed this loop: the hardcoded day background. Haze, zenith and the background now come from lighting.json.
- Still open:
  - `sun.intensity = p.sun_strength * 0.75` (L61)
  - `Math.max(p.sun_elevation, 5)` (L63)
  - `HemisphereLight(0xbfd4ff, 0x6b5a45, 0.6)` (L19) stays on at night, at 12× the 0.05 moon.
- Fix: Add per-preset sun_scale, hemi_sky/hemi_ground/hemi_intensity to lighting.json (night hemi ≈ 0.02), and mirror the hemisphere intensity as the Blender world strength.

## 11. HARNESS: GLSL parity is a string match only
- Points lost: 2 · Effort: M
- Fix: Execute the GLSL off-browser (headless-gl, or a GLSL→numpy port from one expression spec), and compare per pixel with eval/facade_ref.py.

## 12. Flat PBR factors; no material variation
- Points lost: 2 · Effort: L
- What's wrong:
  - The shaft reads blue-white (day_aerial 310–330, 125–225).
  - The ground is a uniform (163,152,141).
  - The mountains have no rock/soil or slope shading.
- Fix:
  - P3 material factory.
  - A slope/elevation colour ramp on the ring (alluvial tan → rock grey-brown above ~1,500 m).
  - Match Blender AgX to three.js AgX.

## 13. Eval rewrites the tracked state/previews/latest
- Points lost: 0 · Effort: S
- What's wrong: Every eval rewrites the tracked PNGs, and they are not bit-identical across runs. Since loop 5 it also writes 4 mask PNGs (~1.4 MB).
- Fix: Render to state/previews/tmp (gitignored), and copy to latest/ only at LOG.

## 14. Viewer colour space of haze/sky differs from Blender (runtime-unverified)
- Points lost: 0 now · Effort: S
- What's wrong:
  - three 0.187 applies `fog_fragment` after `tonemapping_fragment` and `colorspace_fragment` (meshphysical.glsl.js L228–230). The linear haze_color is therefore mixed into display-space output.
  - The sky-dome ShaderMaterial has no `colorspace_fragment`, so it writes linear values straight to the canvas.
  - The haze factor matches Blender, but the colour does not. The viewer horizon would be ~158 grey, against ~210 in Blender.
- Fix: Convert haze_color/sky_zenith to sRGB for the fog and dome uniforms (or add `#include <tonemapping_fragment>` and `#include <colorspace_fragment>` to the dome). Verify with the first Chromium screenshot.

## 15. HARNESS: skyline_check misses voids above a dipping skyline, tiny bumps pass, tautological self-test
- Points lost: 0 · Effort: S
- Mutation tests on a temp ROOT (/tmp/lv5e).
  - These correctly fail: a flat mask at y 44, a sky hole below the skyline, and a west mask flat at the geometric horizon.
  - These PASS:
    - **S3:** a flat horizon plus a 5 px bump 3 columns wide
    - **S4:** terrain cut away above y 70 across 200 columns, i.e. a void under the horizon but above the geometry. This is exactly how the real strip escapes.
    - **S5:** a west mask flat at the summit row plus a 10 px bump at the left edge
  - The flat self-test cannot fail to fail, because range is 0 by construction.
  - The west summit test is satisfied by construction, because the camera targets the summit.
- Fix:
  - Compute the camera horizon row from cameras.json, and count sky pixels between the horizon row and the mask skyline. Expect 0 once #9 is fixed.
  - Measure relief as a robust spread (p90−p10 over columns ≥ 5 px), not max−min.
  - Pick the west target independently of the summit, e.g. az 291°, and project the summit into it.

## 16. HARNESS: haze checks
- Points lost: 0 · Effort: S
- **haze_parity**
  - These correctly fail: main.js with no FogExp2 at all, and haze.py POWER 2 → 1.
  - These PASS:
    - **P1:** main.js `new THREE.Fog(` instead of FogExp2. The L44 comment still contains "FogExp2", and the JS link is a substring test.
    - **P3:** FogExp2 density ×10
    - **P5:** haze.py fed "View Distance" instead of "View Z Depth". It passes with max_abs_diff 0.0, because the interpreter returns NaN and `max()` drops NaN.
    - **P6:** the Mix shader inputs swapped (near = haze)
    - **P7:** the emission colour ignores haze_color
- **haze_check**
  - These correctly fail: the ridge recoloured to the foreground, and the loop-4 best image.
  - These PASS:
    - **H3:** ridge painted the sky colour, so the mountains vanish (t 0.99)
    - **H4:** only the 6 ridge rows tinted 20 % with no depth gradient
  - It runs on day_aerial only. Dropping `apply_haze` from rig_night would go unnoticed.
- Fix:
  - Evaluate main.js `applyHaze` in node vm with a THREE stub, and read `scene.fog.constructor.name`, `.density` and `.color`.
  - Treat a NaN in any value as a failure.
  - Also assert that the Mix inputs are wired [1] = surface, [2] = Emission(haze_color).
  - In haze_check, require t ≤ 0.85 and a monotone colour shift over 3 depth bands.
  - Run haze_check on west_skyline too, and add a night variant.

## 17. HARNESS: preview_checks pass vacuously when the manifest has no landmarks
- Points lost: 0 · Effort: S
- Fix:
  - Iterate the expected landmarks.json entries that have a profile.
  - Sample a 5×5 ground patch.
  - Add per-camera luminance deltas against previews/best.

## 18. HARNESS: landmark_err_pct is self-referential and auto-credits 7 pts for 1/21 landmarks
- Points lost: 0 · Effort: S
- Fix: Make the auto credit 7 × (modelled / landmarks with height_m) × an accuracy term. Report the anchor offset and the base-on-DEM residual per landmark.

## 19. HARNESS: sun_parity links to the renderers by string match (sun and moon)
- Points lost: 0 · Effort: S
- Fix: Use a runtime readback as the check: bpy `apply_day_rig`/`apply_night_rig` matrix_world compared with node-vm `applyPreset` light positions, for every preset.

## 20. HARNESS: Blender parity feeds Geometry Position, not the glTF TEXCOORD_0/COLOR_0 path
- Points lost: 0 · Effort: S
- Fix: Run the parity on the imported strat_tower__pod primitive (UVMap + Color attributes).

## 21. HARNESS: G2/G3 are static estimates (no Chromium, no renderer.info, no GLSL compile)
- Points lost: 0 · Effort: S
- Fix: NEEDS-YOU: allow the Playwright browser host. Meanwhile, compile the shaders with glslangValidator if it is available.

## 22. HARNESS: Blender API differences guarded by try/except/hasattr rather than bpy.app.version
- Points lost: 0 · Effort: S
- Fix: Use explicit bpy.app.version branches. The new `rig_day._sky_density` is half-way there: it branches on version but still probes with hasattr.
