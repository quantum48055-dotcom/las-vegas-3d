# Loop 13 — original generative LED content on the Sphere shell + bloom (#2), rider #44 failed-tile retry

## Teacher
Inputs: STATE.json (loop 13, last_kept 46, hint: #2 neon/LED + bloom, #5, riders #44 #23), loops.csv (loops 10–12 KEEP,
no gate failures, no reverts), PENALTIES.md (#4 OSM buildings 12 pts still BLOCKED: no data/osm/raw/*.osm.json.gz on
main, no /mnt/project-files/uploads/; #2 night neon/LED + bloom 8 pts is the top unblocked item). P4 item pulled
forward (P1 blocked on OSM). Light trails and neon tubes stay out of scope (no OSM roads or facades to hang them on).

**Objective:** the Sphere's LED shell shows original generative content in both renderers from one function
(data/led.json → web/led.glsl, blender/led_nodes.py LV_LED node group, eval/led_ref.py numpy reference), driven per
lighting preset (led_emission), animated in the viewer only; plus bloom in both renderers from lighting presets
(three.js UnrealBloomPass before AgX output; Blender compositor Glare "Bloom"), off by day. New night check camera
`strip_night` frames the Sphere. Rider (S): #44 failed tiles retry with doubling backoff up to retry_max.

## Acceptance checks
1. LED parity: LV_LED node group rendered on a UV plane vs eval/led_ref.py, max abs error ≤ 1/255 per channel;
   web/led.glsl compiles with glslang and main.js injects lv_led.
2. strip_night preview: Sphere shell pixels (projected footprint) mean luminance ≥ 3× the surrounding night ground,
   at least 2 distinct hues across the shell (hue spread ≥ 60°); no text or brand content (G4 visual).
3. Bloom: night previews gain a halo (glare pass present, mean luminance up) with clipped pixels (all channels ≥ 254)
   ≤ 0.5 %; day previews (day_aerial, west_skyline, strip_south) within 1 LSB mean of best.
4. #44: stream_check retry sim: a tile that fails retries after retry_s, then 2×, 4×…, stops after retry_max failures,
   loads once the host recovers; deterministic on a second run.
5. G1–G4 pass; initial load and draw calls do not grow by more than 2 %.

## Student
- data/led.json, eval/led_ref.py, web/led.glsl, blender/led_nodes.py (LV_LED + apply_led in both rigs), geo/landmarks.py LED uv
  (angle fraction, height fraction), manifest.led + led_materials; blender/bloom.py (Glare Bloom, CPU compositor: the default GPU
  device aborts headless without EGL), web/main.js EffectComposer + UnrealBloomPass + OutputPass and LED material injection;
  lighting presets led_emission / bloom_strength + bloom block; check camera strip_night.
- #44: web/stream.js markFailed with retry_at backoff, gaveUp; data/streaming.json retry_s / retry_max; stream_check retry sim.
- Checks: eval/parity_led.py, eval/glsl_led_check.mjs, run_eval led_bloom_check.

## Evaluator / Decide
Separate evaluator subagent (artifacts + rubric only). Score 48 (geo 7, day 9, night 9, web 11, code 12), gates G1–G4 pass
(G2 static). Acceptance 1–5 pass. KEEP: 48 > 46. README section added after scoring (#49), not re-scored. New #46 bloom reads as a
veil (no halo), #47 LED pattern soft pastel stripes, #48 viewer code never run in a browser.
