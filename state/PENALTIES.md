# PENALTIES — Loop 7 evaluation

Score **32/100** (geo 6, day 9, night 4, web 0, code 13). Gates G1–G4 pass (G2 static; G4 visual: no logos,
brand signage, typography or show content in any of the four previews). Acceptance 1–5 ✓ (3 and 4 with caveats
below). Best was 31 → KEEP.

## Loop 7 changes
- City carpet polish in all three mirrors (data/carpet.json, eval/carpet_ref.py, blender/carpet_nodes.py,
  web/carpet.glsl): roads 36/22 → 28/14 m, warmer asphalt albedo, night = dim pavement wash + discrete 6 m
  streetlamps every 45/60 m, lot dots jittered inside their lot, lit-lot density varying per block.
- Parity: road/built/lot_lit/lamp/arterial mismatch 0.0 in both patches (core urban 0.66–1.0, edge 0.075–0.519),
  urban max abs err 0.0. GLSL compiles via glslang with the main.js defines; the broken copy fails.
- Verified: night_high_aerial mean luma 30.2 (best 36.1), max 232, 0 % > 250; lot jitter std 6.36 m in x and y
  (uniform over 22 m → 6.35 expected); lamp coverage along an arterial lamp row 13.3 % in the ref (6/45).
- Night 3 → 4: night_high_aerial no longer reads as a dot lattice (lots scattered, dark blocks where density is
  low, lamp dashes visible along the arterials). Still no neon/LED, windows, trails or bloom.
- Day unchanged at 9: day_aerial differs from best only on the road bands, which are ~15 % thinner (row 300:
  cols 41–69 vs 39–71) and slightly less blue, but still render blue-grey (95,104,113) at (450,250) and still
  cross the hero corridor at the tower base (330,205).
- #23 partly fixed, re-scoped below (wash too bright, day roads still blue bands). #24 fixed (edge patch added).
- New #25 (harness): acceptance-3/4 metrics are not in the eval; parity grid is 2 m/px with nudged origins.
- New #26 (night, 1 pt): near-field lot dots render as flat white slabs; the slab in night_street grew.
- New #27 (code/look, 0 pts): the carpet hash is linear in the lot index, so jitter and lit state are
  periodic and correlated.
- New #28 (docs, 0 pts): README never mentions the city carpet.
- Reconciled the loop-6 table, which over-counted day and code: day 6 lost = #4 2 + #9 2 + #12 1 + #23 1;
  night 16 = #2 8 + #3 6 + #23 1 + #26 1; code 2 = #10 1 + #11 1; geo 19 = #4 10 + #5 5 + #8 4;
  web 25 = #1 8 + #6 9 + #7 8.
- IDs are now stable across loops (no renumbering); the table is sorted by ratio.

| # | item | pts | effort | ratio |
|---|---|---|---|---|
| 1 | Viewer has no tour playback, time-of-day or camera controls | 8 | M | 4.0 |
| 3 | Window occupancy lighting not wired | 6 | M | 3.0 |
| 4 | No OSM buildings, so no scale or context (BLOCKED: NEEDS-YOU) | 12 | L | 3.0 |
| 5 | 20 of 21 landmarks not modelled | 5 | M | 2.5 |
| 6 | No hotspots or panos | 9 | L | 2.25 |
| 23 | Carpet remainder: night pavement wash reads as solid bars; day roads still blue-grey bands across the Strip | 2 | S | 2.0 |
| 2 | No neon/LED, light trails or bloom | 8 | L | 2.0 |
| 7 | No streaming/LOD | 8 | L | 2.0 |
| 8 | Road alignment not built (BLOCKED on OSM) | 4 | M | 2.0 |
| 26 | Near-field lot dots render as flat white slabs (night_street) | 1 | S | 1.0 |
| 10 | Data-driven gaps in main.js (sun ×0.75, elevation clamp, hemisphere light on at night) | 1 | S | 1.0 |
| 9 | Day horizon remainder: flat white horizon band, neutral grey haze | 2 | M | 1.0 |
| 11 | HARNESS: GLSL parity is compile + string match only (no numeric run) | 1 | M | 0.5 |
| 12 | Flat PBR factors; no material variation | 1 | L | 0.25 |
| 27 | Carpet hash linear in lot index: periodic, correlated jitter/lit | 0 | S | 0.0 |
| 25 | HARNESS: acceptance metrics (lot jitter, lamp coverage, luma) not in eval; parity at 2 m/px | 0 | S | 0.0 |
| 28 | README does not document the city carpet | 0 | S | 0.0 |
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

Ties at 2.0 are ordered by effort (S first). With OSM still blocked, #23 (S), #3 (M) and #5 (M) are the
cheapest real gains, and #1 remains the top-ratio item.

Resolved this loop: #24 (carpet parity now has an urban-edge patch, urban 0.075–0.519, all mismatches 0.0).

## 1. Viewer has no tour playback, time-of-day or camera controls
- Points lost: 8 (web) · Effort: M
- What's wrong:
  - manifest.tour (strat_orbit, 4 points, closed) ships but is unused.
  - main.js renders one fixed camera with no OrbitControls.
  - Loop 7 changed only web/carpet.glsl; no viewer controls were added.
- Fix:
  - Add a closed CatmullRomCurve3 flyover over manifest.tour.points, with play/pause, and OrbitControls while the tour is paused.
  - Add a time-of-day slider that interpolates day → golden → night. It should cover sun/moon direction, colour, intensity, haze_color/haze_density, sky_zenith, exposure, hemisphere intensity and uCarpetEmission.
  - Expose window.__setTime(t) and window.__tour(t) for probe.js.
  - Add a tour point that reuses the west_skyline view.

## 3. Window occupancy lighting not wired
- Points lost: 6 (night) · Effort: M
- What's wrong:
  - The pod primitive has COLOR_0 seeds and metre UVs.
  - blender/facade_nodes.py builds LV_Facade, but no material uses it.
  - main.js never loads facade.glsl.
  - night_street pod (300–340, 72–118) max 59, mean 25.3: unlit glass (best: max 72).
- Fix:
  - Blender: insert LV_Facade → Emission on primitives with COLOR_0.g > 0. Insert it before the LV_haze mix, so the haze stays on top.
  - three.js: inject facade.glsl with onBeforeCompile (same pattern as the carpet).
  - Add a night check: lit-pixel fraction inside the projected pod box > 0.

## 4. No OSM buildings, so no scale or context (BLOCKED: NEEDS-YOU)
- Points lost: 12 (geo coverage 10 + day scale 2) · Effort: L
- Fix: NEEDS-YOU.
  - Fetch the two Overpass extracts in ref/osm_fetch.md into data/osm/raw/.
  - Then split per tile, extrude with the height cascade, and apply the landmark overrides.
  - Do not retry OSM hosts.

## 5. 20 of 21 landmarks not modelled
- Points lost: 5 (geo) · Effort: M
- Fix: Add massing for each landmark:
  - led_sphere: 157 × 112 m truncated sphere
  - wheel: 158.5 m torus, hub, spokes and 28 cabins
  - pyramid: 106.7 m
  - lattice_tower
  - canopy: 419 × 27 × 27 m vault
  - resort towers
  - welcome sign
- Emit each into the tile its anchor falls in, and add those hero tiles to aoi.json. The ring hole follows automatically.
- This does not need OSM and is the cheapest geo gain while #4 is blocked.

## 2. No neon/LED, light trails or bloom
- Points lost: 8 (night) · Effort: L
- What's wrong:
  - The only night light is the carpet. In night_street the sky (21,29,46) is unchanged and nothing on the tower is lit.
  - night_high_aerial: mean luma 30.2, max 232, no glow halo around any lamp or lot dot (lamp pixels step from ~10 to 146–185 within one pixel, e.g. column 352 rows 250–300).
- Fix: P4. After #3:
  - Add original generative neon/LED content, e.g. a procedural chaser on the pod ring.
  - Add OSM-road light trails once roads exist.
  - Add bloom (three.js UnrealBloom + Blender compositor Glare), with a clip-fraction check (keep < 0.5 % > 250).

## 23. Carpet remainder: night pavement wash reads as solid bars; day roads still blue-grey bands across the Strip
- Points lost: 2 (night 1 + day 1) · Effort: S
- Done in loop 7: thinner roads, discrete lamps, jittered lots, per-block density, warmer asphalt albedo.
- What's wrong:
  - **Night wash.** The arterial pavement wash renders at luma ~90 against ~10 for the unlit ground (night_high_aerial: column 352 rows 250–300 alternate 90 / 146–185; row 184 cols 63–68 at 82–91). Lamps are only ~1.6–2× the wash, so from altitude every arterial still reads as a continuous orange bar with brighter beads, not as a row of lamp pools.
  - **Day colour.** The asphalt albedo is warm (0.085, 0.08, 0.074), but the roads still render blue-grey: (95,104,113) at day_aerial (450,250) and (96,105,115) at (330,205), B−R ≈ 18 (best 29). The sky fill dominates the dark albedo.
  - **Hero corridor.** The arterial still runs through the tower base (day_aerial ~300–360, 190–215), where the Strip and its real roads belong.
- Fix:
  - Lower arterial_wash to ≈ 0.05 and collector_wash to ≈ 0.02, or make the wash a falloff around each lamp (distance to the nearest lamp centre along the road) rather than a constant band. Target: wash luma ≤ 3× ground and lamp/wash ≥ 4 in night_high_aerial.
  - Day: raise the asphalt albedo a little and warm it further (e.g. 0.12, 0.105, 0.09), so the rendered road is neutral-to-warm (B−R ≤ 5).
  - Once OSM roads exist: fade the carpet inside hero tiles.
  - Add both targets as preview checks.

## 6. No hotspots or panos
- Points lost: 9 (web) · Effort: L (hotspot part S)
- Fix:
  - Hotspot cards from the landmarks.json plain-text labels, with a raycast or CSS2D label and fly-to.
  - The equirect pano swap from config.panos comes in P6.

## 7. No streaming/LOD
- Points lost: 8 (web) · Effort: L
- Fix: P5. Order loads by distance and frustum, add LRU unload and an LOD0–2 crossfade, and have probe.js record hitch frames. The ring and the sky dome stay resident.

## 8. Road alignment not built (BLOCKED on OSM)
- Points lost: 4 (geo) · Effort: M
- Fix: After #4:
  - Build OSM roads with widths by class and bridges by layer.
  - Add a centreline-offset metric.

## 26. Near-field lot dots render as flat white slabs
- Points lost: 1 (night) · Effort: S
- What's wrong:
  - In night_street a lot dot next to the camera fills (0–115, 336–347) as a hard-edged near-white sheet: 434 pixels above luma 180, up to 212 (best: 58 pixels). A second one sits at ~(515–580, 332–336).
  - Every lit lot is the same 8 m square with the same colour and strength, so at street level they read as white panels lying on the desert, not as lights.
- Fix:
  - Give each lit lot a hashed strength (e.g. 0.4–1.0) and colour temperature (sodium amber ↔ LED white).
  - Make the dot a soft radial falloff (smoothstep on distance to the jittered centre) instead of a box. Keep the ref, the node group and the GLSL identical; the parity test can threshold the falloff at 0.5.
  - Optional: fade lot dots out within ~150 m of the camera.

## 10. Data-driven gaps in main.js
- Points lost: 1 (code) · Effort: S
- Still open:
  - `sun.intensity = p.sun_strength * 0.75`
  - `Math.max(p.sun_elevation, 5)`
  - `HemisphereLight(0xbfd4ff, 0x6b5a45, 0.6)` stays on at night, at 12× the 0.05 moon.
- Fix: Add per-preset sun_scale, hemi_sky/hemi_ground/hemi_intensity to lighting.json (night hemi ≈ 0.02), and mirror the hemisphere intensity as the Blender world strength.

## 9. Day horizon remainder: flat white horizon band, neutral grey haze
- Points lost: 2 (day) · Effort: M
- What's wrong (unchanged from loop 6; day_aerial sky identical to best):
  - **Band.** Rows 20–43 are a flat near-white (208–213, 212–215, 213–216). The hazed ridge (~170,167,164) has low contrast against it.
  - **Haze tone.** haze_color (0.62, 0.64, 0.66) is neutral grey, not warm desert dust. The haze is visible only within ~40 rows of the skyline.
- Fix:
  - Warm haze_color slightly, e.g. (0.70, 0.64, 0.58). Raise the Nishita air density a little, or lower the sky strength near the horizon, so the band and ridge separate.
  - Add a far apron/skirt along the ring's outer and NE nodata boundary, dropped 200 m.
  - Check: no pixel between the camera horizon row and the mask skyline may be bluer than haze_color (B−R ≤ 5).

## 11. HARNESS: GLSL parity is compile + string match only
- Points lost: 1 (code) · Effort: M
- What's wrong: carpet.glsl and facade.glsl now compile via glslang, but nothing executes them; numeric parity covers only numpy ↔ Blender.
- Fix: Execute the GLSL off-browser (headless-gl, or SPIR-V → a CPU interpreter, or a GLSL→numpy port from one expression spec), and compare per pixel with eval/carpet_ref.py and eval/facade_ref.py.

## 12. Flat PBR factors; no material variation
- Points lost: 1 (day) · Effort: L
- What's wrong:
  - The shaft reads blue-white (day_aerial 310–330, 125–225).
  - The mountains have no rock/soil or slope shading.
- Fix:
  - P3 material factory.
  - A slope/elevation colour ramp on the ring (alluvial tan → rock grey-brown above ~1,500 m).
  - Match Blender AgX to three.js AgX.

## 27. Carpet hash is linear in the lot index: periodic, correlated jitter and lit state
- Points lost: 0 now (faint column streaks in night_high_aerial's lower half) · Effort: S
- What's wrong:
  - The shared hash is `q = fract(u·0.1031 + v·0.11369 + seed); h = fract(q·(q + 33.33))`. jx, jy and the lit test differ only by seed, so all three are functions of one scalar per lot.
  - Measured over 600 × 600 lots: autocorrelation of jx along east is −0.43 at lag 1 and **+0.61 at lag 10** (≈ 300 m, since 10 × 0.1031 ≈ 1.03); along north +0.41 at lag 8. Mutual information jx↔jy 0.20 nats, jx↔lit 0.21 nats (independent ≈ 0.001).
- Fix: Use a two-stage sine-free hash that mixes u and v non-linearly, e.g. `p = fract(vec3(u, v, u) · K3 + seed); p += dot(p, p.yzx + 33.33); h = fract((p.x + p.y)·p.z)`. Keep it float32-identical in numpy, Cycles Math nodes and GLSL. Add a harness check: |autocorr| < 0.15 for lags 1–20 and MI < 0.02.

## 25. HARNESS: acceptance metrics not in the eval; coarse parity grid
- Points lost: 0 · Effort: S
- What's wrong:
  - Lot-dot jitter std, lamp coverage along a lamp row, and night_high_aerial luma / clip fraction were measured ad hoc for loop 7. Nothing in eval/ checks them, so a regression back to a grid or a solid bar would pass.
  - Carpet parity samples at 0.5 px/m (2 m pixels) against 6 m lamps and 8 m dots, and the patch origins are nudged off whole metres. Sub-2 m divergence between mirrors is invisible.
  - Parity covers the group outputs only, not the emission/albedo mix in apply_carpet_to_material.
- Fix:
  - Add these to run_eval.py as carpet_checks: jitter std > 3 m, lamp coverage 10–40 %, night luma ≥ 25 and < 0.5 % > 250, plus #23's wash/lamp ratio.
  - Add a 4 px/m parity patch around one arterial crossing.
  - Render one patch through apply_carpet_to_material (night emission) and compare against a numpy composite.

## 28. README does not document the city carpet
- Points lost: 0 now (risks 1 code pt) · Effort: S
- What's wrong: `grep -i carpet README.md` finds nothing. data/carpet.json's _note is the only description of the keys added in loops 6–7.
- Fix: Add a short README section: the three mirrors, the parity test, the carpet.json keys by group (grid, blocks, lots, lamps, colours), and the lighting.json carpet_emission link.

## 13. Eval rewrites the tracked state/previews/latest
- Points lost: 0 · Effort: S
- What's wrong: Every eval rewrites the tracked PNGs, and they are not bit-identical across runs. It also writes 4 mask PNGs (~1.4 MB). Loop 7's working tree again shows all of them modified.
- Fix: Render to state/previews/tmp (gitignored), and copy to latest/ only at LOG.

## 14. Viewer colour space of haze/sky differs from Blender (runtime-unverified)
- Points lost: 0 now · Effort: S
- What's wrong:
  - three 0.187 applies `fog_fragment` after `tonemapping_fragment` and `colorspace_fragment`. The linear haze_color is therefore mixed into display-space output.
  - The sky-dome ShaderMaterial has no `colorspace_fragment`, so it writes linear values straight to the canvas.
  - The viewer horizon would be ~158 grey, against ~210 in Blender. The carpet's linear albedo/emission goes through the standard path and is fine.
- Fix: Convert haze_color/sky_zenith to sRGB for the fog and dome uniforms (or add `#include <tonemapping_fragment>` and `#include <colorspace_fragment>` to the dome). Verify with the first Chromium screenshot.

## 15–22. Harness items carried from loop 6 (unchanged, 0 pts each)
- 15: skyline_check misses voids above a dipping skyline, tiny bumps pass (S3/S4/S5 mutations), and the flat self-test is tautological. Fix: horizon row from cameras.json, p90−p10 relief, independent west target.
- 16: haze_parity JS link is a substring test (THREE.Fog passes), FogExp2 density ×10 passes, NaN is swallowed by max(), Mix input order is unchecked; haze_check has no upper bound and runs on day_aerial only. Fix: node-vm readback, NaN = fail, t ≤ 0.85 with a 3-band monotone check, night + west variants.
- 17: preview_checks pass vacuously with no landmarks. Fix: iterate landmarks.json entries with a profile; per-camera luminance deltas vs best.
- 18: landmark_err_pct is self-referential and auto-credits 7 pts for 1/21 landmarks (auto geo 11 vs judged 6). Fix: 7 × modelled/total × accuracy; report anchor offset and base-on-DEM residual.
- 19: sun_parity links by string match. Fix: runtime readback of bpy rigs vs node-vm applyPreset for every preset.
- 20: facade parity feeds Geometry Position, not the glTF TEXCOORD_0/COLOR_0 path. Fix: run it on the imported pod primitive.
- 21: G2/G3 are static estimates (no Chromium, no renderer.info). NEEDS-YOU: allow the Playwright browser host.
- 22: Blender API differences guarded by try/except/hasattr instead of explicit bpy.app.version branches.
