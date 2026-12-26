# Loop 43 (P4 / P6: street light, shelves, ground truth, panoramas with a floor)

Teacher objective: open deductions by weight: bare sand and pale roofs (1), empty near fields of the panoramas (0.5 + 0.25), coarse shop goods, dark walls at night, jagged small lights.
Acceptance: zero facade mismatches with the new shelves; night_street walls nearer to Cycles; lots show the ground the lidar measured; two panoramas (tower deck, Sphere plaza) rendered again with deck and paving, the other three follow in loop 44 (each takes up to half an hour).

Student:
- `lv_goods`: shelves with items of their own height (GLSL, Cycles nodes, numpy).
- `geo/openness.py street_light`, `web/zones.js lv_street`: the lit street lights walls, trees and cars above it.
- `geo/lawns.py`: grass or pale soil, by the trees around it (4.2 of 6.7 km2 of "lawn" was desert soil); `geo/ground.py`: tyre tracks, patches and bay lines from the laser's fine detail; darker roofs mixed in.
- `blender/footing.py`: paving, tower deck with railing; `blender/overlook.py`: flat rock to stand on.
- FXAA on the finished picture in the viewer.
