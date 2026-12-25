# Loop 22 (P3, the valley)

Teacher objective: the city must not end in a line. Replace the made-up street grid of the far terrain by the real valley, and keep window sparkle on far towers.
Acceptance: the ring shows the real built-up area and mountain rock in both renderers from the same images; no broken road dashes near the horizon; strip_night and golden_strip far towers keep separate lights (match <= 12); start load <= 12 MB measured in the browser.

Student:
- `geo/lidar_valley.py`: 45 x 41 km of 3DEP lidar at 20 m from the coarse octree levels (6,103 nodes) into `data/lidar/valley.webp`.
- `geo/valley.py`: valley albedo and night glow, mountain colours from slope, height bands and washes. The procedural carpet (6 files, two shaders, a parity test) is gone.
- `web/facade.glsl`: windows smaller than a pixel become blocks with the spread a path tracer would show; the mean stays exact.
- G3 now measures every file the browser fetched until the start view stood (text gzipped), instead of an estimate.
