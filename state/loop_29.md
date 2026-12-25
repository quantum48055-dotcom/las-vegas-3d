# Loop 29 (P4 rider: street edges and roofs, light enough)

Teacher objective: bring back the street edges of loop 28 within the web budget, and give roofs the relief the lidar measured (top day penalty: plain boxes with pale flat roofs).
Acceptance: draw calls <= 221 (loop 27), start load <= 11.5 MB, props check passes, viewer and Cycles still match by day.

Student:
- Roofs and pavements are part of the ground mesh and its texture: no draw call of their own.
- `geo/lidar_features.py`: roof cells of the surface codes store the height above the roof's own level (plant rooms, ducts, parapets, skylights); `geo/ground.py roof_albedo` paints them.
- The ground's texture coordinate is no longer shipped (5 MB); the viewer computes it from the position (`groundUV`).
- From loop 28: kerbs, pavements, bay lines beside parked cars, ground grain, one lamp list for all tiles.
- Tried and held back: colours from the USGS aerial photo. The spec names OSM and 3DEP as the only sources, so that waits for the user.
