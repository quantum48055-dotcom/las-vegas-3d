# Loop 45 (P6: panoramas with a floor, shops by day)

Teacher objective: three panoramas still have empty near fields; no picture shows the shopfronts in daylight; a side wall under the canopy is black in the viewer.
Acceptance: the canopy and welcome sign panoramas stand on paving; a daylight shop camera shows awnings, kerb and pavement alike in both renderers; the canopy's side walls are lit in the viewer; yards are no longer painted as road.

Student:
- Panoramas canopy and welcome sign rendered again (`blender/footing.py`). Red Rock ran out of memory and follows.
- Camera `shops_day`, checked in both renderers.
- `web/zones.js`: a big light source close by reaches round corners.
- `geo/ground.py`: stronger laser detail (0.45 to 0.75), no road wear on yards.
- `blender/cinematic.py`, `data/cinematic.json`, `eval/film_check.py`: ready for the films of loop 46.
