# External assets

Only CC0 assets (Poly Haven, ambientCG, Quaternius) are allowed; each is listed here with URL + license.

| file | source URL | license |
|---|---|---|
| _(none yet: everything is procedural)_ | | |

## Data sources

- OpenStreetMap — © OpenStreetMap contributors, ODbL 1.0 (https://www.openstreetmap.org/copyright)
- USGS 3D Elevation Program (3DEP) — public domain. Cached in `data/dem/`: `hero_10m.tif` (1/3 arc-second, tile n37w116) and `ring_30m.tif` (1 arc-second, tiles n36w115, n36w116, n37w115, n37w116), from https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/ via `geo/dem_fetch.py`, reprojected to EPSG:32611.
- USGS National Map transportation (`TRAN_Nevada_State_Shape.zip`, from Census TIGER), public domain: `data/roads.json.gz`, moved onto the lidar as `data/road_lines.json.gz`.

## Derived from public-domain data (not external assets)

- `data/lidar/buildings.json.gz`, `data/lidar/trees.json.gz`, `data/lidar/cars.json.gz`, `data/lidar/stats.json.gz`, `data/lidar/tower_tops.json` (`geo/tower_tops.py`) and `data/lidar/surface/` (ground surface codes, lossless WebP), `data/lidar/bare_soil.webp` (bright ground that is soil, not grass, `geo/lawns.py`), `data/lidar/valley.webp` (20 m statistics of the whole valley, `geo/lidar_valley.py`):
  computed by `geo/lidar_fetch.py` + `geo/lidar_features.py` from the USGS 3DEP lidar project NV_ClarkCo_2_B22 (flown April 2023, public
  domain), read from the USGS 3DEP point-cloud bucket on AWS Open Data. No imagery is involved.
- Ground textures inside the tiles (`lidar_albedo_*`, `lidar_glow_*`): baked at build time by `geo/ground.py` from those surface codes, and for the far terrain by `geo/valley.py` from `valley.webp` and the DEM.
- `web/panos/strat_deck.webp`, `sphere_plaza.webp`, `canopy.webp`, `welcome_sign.webp`, `red_rock.webp`: Cycles renders of this scene (`blender/panos.py`); `web/tiles/openness.webp`: computed from the lidar buildings (`geo/openness.py`).
- `webgpu/light/*.webp`: light and reflections of this scene from Cycles (`blender/bake_light.py`, `blender/bake_mirrors.py`), packed by `geo/pack_light.py` and `geo/pack_mirrors.py`.
- The packaged WebGPU page contains three.js 0.187.0 and the meshoptimizer decoder (both MIT, texts in its `licences` folder).
- `state/score_curve.png`: drawn by `scripts/score_curve.py` from `state/loops.csv`.
- `state/films/`: `night_flyover.mp4`, `valley_pullback.mp4`, `01_strip_at_night.jpg`, `02_lake_show.jpg`, `03_tower_golden_hour.jpg`, `04_canopy.jpg`, `05_boulevard_by_day.jpg`, `06_valley_from_the_west.jpg`: Cycles renders of this scene (`blender/cinematic.py`).
