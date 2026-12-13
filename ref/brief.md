# Las Vegas 3D — research brief (Loop 2)

Every height and coordinate in `data/landmarks.json` carries its source. Values below were checked
on 2026-12-13 through the web search/fetch tool (direct Wikipedia access is blocked here).

## Corridor and city facts

- **The Strip**: Las Vegas Blvd S from Russell Rd to Sahara Ave, ~4.2 mi (6.8 km), in unincorporated
  Paradise/Winchester (spec anchor; consistent with the corridor built here, 11.0 km including the
  run south to the 1959 sign and north to Fremont St). I-15 parallels it 0.5–0.8 mi west (spec).
- **Downtown**: Fremont Street canopy ≈ 1,375 ft (419 m) long, 90 ft (27 m) at the peak, Main St →
  4th St ([Fremont Street Experience](https://en.wikipedia.org/wiki/Fremont_Street_Experience)). Width
  ~90 ft is the spec's value (not stated in that source). Content on the canopy must be original.
- **Projection**: UTM 11N (EPSG:32611), origin 36.119684 N 115.172599 W (spec). Scene y =
  elevation − 620 m.

## Landmarks (verified)

| id | height | coords | source | note |
|---|---|---|---|---|
| The tower (STRAT) | 350.2 m / 1,149 ft | 36.147386, −115.155389 | [tallest list](https://en.wikipedia.org/wiki/List_of_tallest_buildings_in_Las_Vegas) | matches spec |
| LED sphere | 112 m tall, 157 m wide | 36.12111, −115.16194 | [Sphere](https://en.wikipedia.org/wiki/Sphere_(venue)) | spec point is ~80 m SE; 1.23 M pucks, 8 in (20 cm) apart |
| Wheel | 167.6 m, Ø 158.5 m, 28 cabins | 36.117402, −115.168127 | [High Roller](https://en.wikipedia.org/wiki/High_Roller_(Ferris_wheel)) | matches spec |
| 1959 sign | 7.6 m / 25 ft | 36.082056, −115.17278 | [sign](https://en.wikipedia.org/wiki/Las_Vegas_sign) | median of the Boulevard; designer intended public domain |
| Pyramid | 106.7 m / 350 ft | 36.0956, −115.1758 | [CTBUH](https://www.skyscrapercenter.com/building/luxor-pyramid/13708), [Wikipedia](https://en.wikipedia.org/wiki/Luxor_Las_Vegas) | Wikipedia says 357 ft (109 m); 2.1 % apart, CTBUH used. Sphinx 32 m → silhouette only |
| Lattice-tower replica | 165 m / 540 ft | 36.112467, −115.172286 | tallest list | half scale |
| 14 resort towers | 146–224 m | per list | tallest list | tallest: 224 m (2023); full table in landmarks.json |

Resort-tower points are the list's markers: snap each to the OSM footprint that contains or is
nearest the point, then override that footprint's height. Labels are plain-text place names for
hotspot cards only; nothing renders brand signage.

## Terrain (measured from cached USGS 3DEP)

| sample | DEM elevation |
|---|---|
| origin (Strip, Flamingo) | 640.8 m |
| the tower | 620.8 m |
| 1959 sign | 663.0 m |
| Fremont St | 614.0 m |
| Mount Charleston summit (36.2716, −115.6956) | 3,626.8 m (published 3,632 m, −0.15 %) |

The valley floor is not flat: the Strip rises ~45 m from Fremont St to the sign. The 620 m datum is
kept (it equals the tower's base), so the southern Strip sits at y ≈ +20…+45 m. Ring DEM range
318–3,627 m (Lake Mead side to the Spring Mountains peak). Red Rock Canyon lies on the range's east
face ~25 km west of the Strip, inside the ring DEM.

## Cached inputs

| file | grid | size | covers |
|---|---|---|---|
| `data/dem/hero_10m.tif` | 1022 × 1684 @ 10 m, EPSG:32611 | 0.6 MB | hero corridor + 3 km context ring |
| `data/dem/ring_30m.tif` | 3043 × 2458 @ 30 m, EPSG:32611 | 5.7 MB | −115.76…−114.76, 35.80…36.45 incl. Mount Charleston |

Both are quantised to 0.25 m. ~4 % of cells are nodata, in the corners left by reprojecting the
lat/lon box to UTM; terrain code must mask nodata.

**OSM**: blocked from this machine. Exact files to fetch: `ref/osm_fetch.md`. Until then the
corridor polyline in `data/aoi.json` is a hand approximation (status `approx`).

## Tile grid

`geo/aoi_grid.py` → `data/aoi.json grid_tiles`: 133 hero tiles (500 m) over 25.0 km², 92 context
tiles (1 km, non-hero quadrants listed) over the 92.9 km² 3 km buffer. Beyond that: ring DEM terrain
+ procedural city carpet.
