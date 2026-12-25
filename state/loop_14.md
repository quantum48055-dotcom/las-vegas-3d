# Loop 14 — the viewer in a real browser: live G2, runtime GLSL parity, matched tone path, halos instead of a veil (#46, #48, #11)

## Teacher
Inputs: STATE.json (loop 14, last_kept 48), loops 11–13 KEEP, PENALTIES.md. New access: Google's official Chrome for Testing
bucket is reachable (Playwright's own CDN still is not), so the viewer can finally run. Harness first: every later web loop
depends on it.

**Objective:** G2 runs the real viewer in headless Chrome, GLSL is checked numerically at run time, and what the browser
shows wrong at first sight (bloom veil, day frame bypassing the AgX output, exposure ignored) is fixed.

## Acceptance checks
1. `scripts/bootstrap.sh` installs a working headless Chrome; `eval/run_eval.py` G2 reports mode "live" with zero console errors.
2. `eval/glsl_runtime.py`: facade, carpet, LED shaders executed in WebGL2 vs numpy: mismatch ≤ 2 % per output, LED ≤ 1/255.
3. Every frame (day and night) passes the same composer → AgX → sRGB output; exposure (stops) used by both renderers.
4. Night viewer: dark-ground 20th percentile ≤ Blender's, visible halos on bright sources; no full-frame veil.
5. Eval finishes in ≤ 2 min with independent checks in parallel; determinism builds into a scratch folder.

## Student
- eval/browser.cjs, eval/probe.js (UI-free viewer shots of all cameras + viewer_ui.png), eval/glsl_runtime.{cjs,py},
  web/shader_params.js (one parameter mapping for viewer and test), run_eval parallel, bootstrap Chrome for Testing.
- web/main.js: composer always on (half float, 4x MSAA), toneMappingExposure from preset exposure, renderer.info over the
  whole frame; data/lighting.json bloom viewer_scale/radius/threshold, night exposure 0 (Blender never applied the old 1.0);
  facade AA fades to its cell mean later (0.5–1.0 of a bay).
- geo/lidar_fetch.py lands here as groundwork for loop 15 (USGS 3DEP point cloud → 1 m raster cache).

## Evaluator / Decide
Separate evaluator subagent. Score 51 (geo 7, day 8, night 9, web 14, code 13), gates pass, acceptance 1–5 pass. KEEP: 51 > 48.
