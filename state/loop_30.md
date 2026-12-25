# Loop 30 (P4: fountain jets with original choreography)

Teacher objective: a water show on the resort lake, original layout and movements, the same in the viewer and in Cycles.
Acceptance: the height function agrees between JavaScript and Python over a whole cycle (<= 1e-9); one draw call; new check camera `lake_night` within the match limit of 12; hotspot card frames the show.

Student:
- `data/fountain.json` (two rings, two curves, 146 jets, four movements), `geo/fountain.py`, `web/fountain.js` + `web/fountain_height.js`, `blender/fountain.py`; `fountain_check` in `eval/run_eval.py`.
- Hotspot "Lake fountain" (a place without a landmark mesh), camera button "Lake show".
- Streetlight heads near the camera have a dark housing; only the underside glows.
