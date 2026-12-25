# Loop 24 (P3/P4, traffic and thrown light)

Teacher objective: the night needs movement and light that lands on things: traffic with light trails on the real roads, and big LED objects lighting their surroundings in the viewer.
Acceptance: cars drive on the real lanes, right-hand traffic, through junctions; the same cars at t = 0 in Cycles; canopy_night match <= 12; G3 holds with traffic loaded after the start view.

Student:
- `geo/roads.py chains()` joins segments through junctions, `geo/traffic.py` splits them into 2,800 lanes (3,000 km); `web/traffic.js` places cars by a pure function of time and draws beam and tail-light streaks (additive, one draw call) plus bodies near the camera; `blender/traffic.py` is the same moment in Cycles.
- `web/zones.js`: luminous capsules (canopy, sphere, sign) light every surface by form factor.
