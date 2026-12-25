# Loop 40 (P3: ambient light)

Teacher objective: day and dusk are paler in the viewer than in Cycles, worst at street level (street_day 13.2, limit 12): the viewer lights every surface with the whole sky.
Acceptance: street_day match under 12, no camera worse than before by more than 0.3, start load up by less than 0.5 MB.

Student:
- `geo/openness.py`: share of the sky that ground and roofs see between the lidar buildings (6 m raster, 16 directions, 300 m reach) -> `web/tiles/openness.webp`; `web/zones.js lv_open` scales the sky light on ground, roofs and props.
- `data/lighting.json env_gain` of day and golden fitted against the Cycles frames.
