# Loop 35 (P5: half the download)

Teacher objective: the start view loads 11.6 MB and the whole city 43.6 MB; meshopt streams still compress by half when deflated, prop records too.
Acceptance: start load <= 7 MB measured in the browser; whole city <= 25 MB; byte-identical rebuild; no console errors; Blender reads the same prop files.

Student:
- `geo/pack.py`: tiles ship as `.glb.z` (deflated), props as `.props.z` (columns, byte planes, x as differences, colour variation derived from the position).
- The viewer inflates with the browser's DecompressionStream (`unpack` in `web/main.js`), so no server setting is needed.
