# Loop 20 (P2, city detail)

Teacher objective: streets and roofs should stop reading as bare boxes on bare ground. Put the real trees, streetlights and rooftop units in, in both renderers.
Acceptance: every lidar tree in a built tile becomes an instance standing on the DEM; same prototypes and positions in the viewer and Cycles; G3 holds (<= 12 MB start, <= 250 draw calls, <= 2.5 M triangles); deterministic files.

Student: `geo/prop_shapes.py` (6 prototypes, near and simple), `geo/props.py` (12-byte records), `web/props.js` (one InstancedMesh per type and detail level), `blender/props.py`, `lamp_emission` per preset, props check in the evaluation, rounder roadside sign with rim bulbs and blank discs.
