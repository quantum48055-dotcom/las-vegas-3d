# Loop 44 (P4: the street at night and by day)

Teacher objective: many quarter points sit on the street: flat shopfronts, floating crossing bars in Cycles, dark lane paint and too much bloom in the viewer, car lights thinner than a pixel from high up, pale palms.
Acceptance: awnings identical in GLSL, Cycles and numpy; sign_night match better than before (8.89); night_high_aerial shows continuous red arterials; crossing bars throw no shade.

Student:
- `lv_awning`: cloth over 7 of 10 shopfronts, one colour per four bays, plain or striped, shade below (GLSL, Cycles nodes, numpy; runtime test).
- `web/zones.js`: lane paint, car roofs and people catch the lamps' light from above; bloom fitted to the Cycles frames (`viewer_scale` 0.17 to 0.09).
- `web/traffic.js`: far car lights never thinner than the pixels can carry, the light spread over the width.
- `blender/props.py`: paint casts no shadow; `geo/prop_shapes.py`: fronds shade each other in the viewer.
