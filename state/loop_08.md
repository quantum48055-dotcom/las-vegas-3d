# Loop 08 — viewer controls: time of day, tour playback, camera presets (#1)

## Teacher
Inputs: STATE.json (loop 8, last_kept 32, hint: OSM absent; carpet follow-up #23, LOD scaffolding or runways;
#1 viewer tour/time-of-day is the top ratio but P5), loops.csv (loops 5–7 KEEP, no gate failures, no reverts),
PENALTIES.md (#1 8 pts, ratio 4.0). OSM extracts still absent (no data/osm/raw/*.osm.json.gz on main, no
/mnt/project-files/uploads/), so the remaining P1 items (roads, buildings, water, parks, runways, LOD over real
tiles) stay blocked. The Teacher pulls the top-ratio penalty forward instead of polishing the placeholder
carpet again: it is web-only, independent of OSM, and every later phase (P4 night, P5 tour, P6 panos) needs it.

**Objective:** the viewer gets controls driven by shared data: a time-of-day slider that blends the
lighting presets (stops in data/lighting.json `time_of_day`), a tour play/pause that flies a closed
Catmull-Rom spline from data/splines.json (look-at + duration in data), camera preset buttons for the
3 scored cameras, and free orbit/pan/zoom (three.js OrbitControls, same pinned three). Pure blend/spline
math lives in web/tod.js (no three import) so Node tests it. Rider #10 (part): hemisphere light strength
comes from each preset (`hemi_strength`) instead of a constant that stays on at night.

## Acceptance checks
1. `node eval/viewer_controls_check.mjs`: blendPresets returns every preset exactly at its stop (max abs
   err ≤ 1e-9 over all numeric keys) and is continuous (largest change between t and t+0.001 ≤ 0.02 in
   every channel, normalised by the channel's range).
2. Tour spline: passes through every control point (≤ 1e-6 m), u = 0 and u = 1 coincide (closed), path
   stays within ±5 % of the control-point altitude band, and samples are evenly spaced enough to play
   smoothly (max/min step length ratio ≤ 3 over 400 samples).
3. Wiring: index.html has the slider, play button and one button per scored camera; main.js imports
   OrbitControls from the pinned three addons, exposes window.__setTime / window.__tourAt, still exposes
   __setCamera; `node --check` passes for main.js and tod.js; sun/haze/carpet string links in run_eval stay green.
4. G1–G4 pass (G2 static), preview cameras unchanged (Blender untouched apart from none), score ≥ 32.

## Student
- web/tod.js (new, pure functions): todSegment, blendPair, blendPresets, blendLight, tourPoint (uniform
  Catmull-Rom, closed or open), presetT.
- web/main.js: OrbitControls; applyTime(t) replaces the hard switch in applyPreset (lightFor per preset: sun if up,
  else moon; blended key light, haze, sky, carpet emission, hemi_strength); setCamera keeps its contract and
  jumps the slider to its preset; tour playback in the animation loop; window.__setTime / __tourAt.
- web/index.html: control panel (slider + label, Play tour, camera buttons, key hints).
- data: lighting.json time_of_day stops + hemi_strength; splines.json tour look_at / duration_s / time_of_day.
- eval: viewer_controls_check.mjs + run_eval `viewer_controls`; G3 shell counts tod.js, carpet.glsl, OrbitControls.
- Blender untouched; previews equal best within 1 LSB.

## Evaluator / Decide
Separate evaluator subagent (artifacts + rubric only). Score 36 (geo 6, day 9, night 4, web 4, code 13), gates
G1–G4 pass (G2 static). Acceptance 1 ✓, 2 ✓ (weak: knots by construction, flat y), 3 ✓ (string match), 4 ✓.
Bugs found: maxPolarAngle clamp popped night_street/west_skyline on the first frame (#29); __tourAt re-aimed by
controls.update(), keys dead on slider focus (#31). Fixed after scoring, not re-scored. KEEP: gates pass, 36 > 32.
