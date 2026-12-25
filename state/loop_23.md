# Loop 23 (P3, streets)

Teacher objective: streets that read as streets: real road lines, lane paint, the cars that stood there.
Acceptance: independent road alignment number (National Map centrelines against the lidar asphalt); lane paint and cars lie on the terrain mesh within 12 cm; same instances in both renderers; G3 holds.

Student:
- `geo/roads_fetch.py`: 11,033 USGS National Map road segments (public domain, Census TIGER). `geo/roads.py` shifts them onto the lidar asphalt and measures their width: 88.9 % of 1,238 km lie within 3 m of asphalt before the shift, median offset 1.0 m.
- Lane paint from those lines: dashes, edge lines, double yellow on undivided roads, none in junctions (196k instances).
- `geo/lidar_cars.py`: 85,079 parked cars where the lidar saw car-sized blobs on asphalt, with headings; plain body shape, no make.
- Flat props use the height of the shipped terrain mesh.
