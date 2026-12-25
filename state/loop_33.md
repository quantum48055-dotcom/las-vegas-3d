# Loop 33 (P4: water and light trails)

Teacher objective: the lake is black at night and cars draw only short smears; mirror the towers and the show in the water, and let far traffic draw long trails.
Acceptance: `lake_night` match <= 9 with reflections in both renderers; draw calls <= 250 with the second pass; ui check sees the water show move; far streaks longer in both renderers.

Student:
- `web/lake.js`: planar reflection (towers, neon, sky, jets) with ripples and Fresnel over dark water, only within 1.1 km; `blender/fountain.py add_lake`: rippled glossy water. Shore line from the lidar (`geo/fountain.py lake_outline`).
- Light streaks grow with distance (`stretch`, `max_len` in `data/traffic.json`), dimmed so that the light stays the same.
- `eval/ui_check.cjs`: the jets change height while the page runs.
- UI check: the fly-to test waited at most 18 s, too short when other jobs share the machine (one failed run, 0.8 frames/s); it now waits until the flight ends (75 s at most), the arrival test itself is unchanged.
