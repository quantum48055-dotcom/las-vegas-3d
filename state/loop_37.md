# Loop 37 (P5: phones)

Teacher objective: a phone gets the same 2.4 M triangles as a desktop.
Acceptance: in a touch-screen Chrome (390 x 780 at 2x) the viewer picks the phone tier by itself; every camera <= 600 000 triangles and <= 150 draw calls; start load <= 6 MB; no errors.

Student:
- `data/quality.json tiers`: nearer tile and prop distances, 2x edges, smaller shadow map and lake mirror, at most 1.5x resolution; `web/quality.js tierOf / tierManifest`; `?tier=phone|desktop` overrides.
- `eval/phone_check.cjs` measures it in the browser and saves three pictures.
- The panel starts folded on a phone, so the city fills the screen.
