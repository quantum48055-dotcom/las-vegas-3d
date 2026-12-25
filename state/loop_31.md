# Loop 31 (P4: street-level light)

Teacher objective: streets at night are dark at eye level; ground floors of resorts, offices and shops need lit shopfronts, the same cell by cell in GLSL, Cycles nodes and numpy; the canopy's ribs must read as whole arcs.
Acceptance: facade parity <= 2 % with shops on in both parity tests; no clipped highlights over 2 %; canopy ribs unbroken in `canopy_night`.

Student:
- `lv_shop` in `web/facade.glsl`, mirrored in `blender/facade_nodes.py` and `eval/facade_ref.py`: a share of the ground-floor cells (`shop` per style in `data/facade.json`) becomes wide, bright, mostly lit panes.
- Canopy ribs moved inside the light surface (`geo/landmark_parts.py`).
