# Loop 29 (P4 rider: real colours)

Teacher objective: ground, roofs, valley and mountains in their real colours instead of class colours; pale flat roofs and smooth lots were the top day penalties.
Acceptance: every surface cell has a photo cell; photo and lidar aligned within 2 m; draw calls no higher than loop 28; start load <= 12 MB; day match <= 12.

Student:
- Source: the public-domain orthophoto inside the USGS US Topo sheets (`geo/ortho_fetch.py`), 1.5 m, from the same USGS bucket as the lidar. City cells in `data/ortho/<i>_<j>.webp`, the whole terrain ring at 20 m in `data/ortho/ring.webp`.
- `geo/ground.py photo_albedo`: cars leave the asphalt, cast shadows are refilled, roof edges cleaned, tall roofs take one colour (the photo shows them shifted).
- Roofs and pavements join the ground mesh and its texture: one draw call less per tile.
- Where USGS publishes no sheet (north of the city) the old lidar colours stay.
