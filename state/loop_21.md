# Loop 21 (P3, daylight)

Teacher objective: a warm desert day and a golden hour that look the same in both renderers.
Acceptance: day ground pixel warm (R - B >= 10); viewer and Cycles frames differ by <= 12 / 255 (mean, 20 px blocks) for every camera; real sun shadows in the viewer; G1 to G4 pass.

Student:
- One sky function (`web/sky.js`, `blender/sky.py`): zenith to haze gradient plus sun glow, replacing the unrelated sky texture and gradient.
- Viewer ambient light and reflections from that sky (PMREM); its lower half carries the light the ground throws back. The hemisphere light is gone, sun strength is the same number in both.
- Sun shadow map that follows the view (4096 px, redrawn only when needed).
- Shared grade (contrast, saturation) before AgX in both renderers.
- Three more check cameras: golden hour on the Strip, under the canopy, at the roadside sign. New image match check.
