# Loop 34 (P3/P4 rider: the street by day)

Teacher objective: at eye level by day trees are solid lumps and walls are flat; there was no daytime street camera to judge it.
Acceptance: new check camera `street_day` matches within 12; relief parity 0 mismatch between GLSL and numpy; draw calls <= 250, triangles <= 2.5 M at that camera.

Student:
- Leaves: crowns break into clumps and gaps by two noise scales, in `web/props.js` and `blender/props.py`.
- `lv_relief` (GLSL, Cycles nodes, numpy): shadow of the window reveal, a joint at every floor.
- The lake's mirror leaves out tiles further than 900 m from the lake.
