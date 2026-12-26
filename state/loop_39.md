# Loop 39 (P6: photoreal places)

Teacher objective: the largest open deduction is the missing 360 degree pictures; the far arterials lack their red light in the viewer.
Acceptance: five Cycles panoramas (tower top, Sphere plaza, under the canopy, welcome sign, Red Rock overlook) open from their places in the browser with the right direction, and close again to the earlier view; the red arterials of night_high_aerial show in the viewer.

Student:
- `blender/panos.py`, `data/panos.json`: 4096 x 2048 Cycles pictures, resumable; haze by straight distance; visitors on the plazas.
- `blender/overlook.py`: the rocks at Red Rock from the real 30 m terrain plus sandstone beds, crags and shrubs from noise; `data/lighting.json` preset "morning" for it.
- `web/pano.js`, `showPano`: the camera glides to the spot while the picture loads, then the picture fades in over the live city; wheel = lens, drag looks around; the city is not drawn meanwhile.
- `web/traffic.js`: edge samples of the light streaks came out negative and ate the red; clamped.
