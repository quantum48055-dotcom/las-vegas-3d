# Loop 47 (P7 hill-climb 1: one colour curve for both renderers)

Teacher objective: the viewer has looked paler by day and bluer by night than Cycles since loop 14. Find the cause instead of tuning lights around it.
Cause: three.js' AgX is an approximation: against Blender's own AgX it lifts dark and middle tones by up to 14 of 255.
Acceptance: `eval/tone_check.py` passes (mean difference at most 0.5 of 255); the mean picture difference of the 12 cameras falls by a quarter; sky light by day needs no correction factor any more.

Student:
- `blender/tone_fit.py` (fit), `web/tone.js` (curve in the viewer), `eval/tone_check.py` (test, in `run_eval.py`).
- `data/lighting.json`: `env_gain` 1.0 in every preset (it had hidden the wrong curve), street light and bloom set again.
- `web/zones.js`: high walls see a wider stretch of the lit city; level window panes no longer mirror the canopy's vault.
- `web/props.js`: a car's light pools shine back on its tail and nose. `web/main.js`: grain as strong as Cycles'.
- `web/lake.js`: ripples finer than a pixel stretch the reflection instead of sparkling.
- Budget: the evening's wider shadow map went to 2.54 million triangles; far lamps, bushes and people (`thin` in `data/props.json`) no longer enter it: 2.47 million.
