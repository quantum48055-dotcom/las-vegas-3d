# Las Vegas 3D — Blender × WebGL

The Strip + Downtown as a detailed hero corridor inside a streamed valley ringed by real mountains,
built by a 50-loop Teacher → Student → Evaluator run. The run spec is `state/SPEC.md`; run state is
`state/STATE.json` + `state/loops.csv`.

Geodata: USGS 3DEP elevation and lidar (public domain); © OpenStreetMap contributors (ODbL) for place references. See `ASSETS.md`.

## Quick start (Linux / Colab)

```bash
bash scripts/bootstrap.sh           # geo stack, Blender (binary or pip bpy), gltf-transform, Playwright
python3 -m geo.dem_fetch            # one-off: cache USGS 3DEP DEMs in data/dem/ (skips existing)
python3 -m geo.aoi_grid             # data/aoi.json corridor -> hero/context grid_tiles
python3 -m geo.build_tiles          # data/ -> web/tiles/*.glb + manifest.json (content-hash cache)
python3 blender/preview.py          # 3 fixed preview cameras + west_skyline check camera, each with a <id>_mask.png geometry alpha -> state/previews/latest (pip bpy)
python3 eval/run_eval.py --loop N   # gates G1-G4, parity, determinism -> state/metrics.json
python3 -m http.server -d web 8000  # open http://localhost:8000
```

With a Blender binary (Windows 5.2, Colab L4 5.3): `blender -b -P blender/preview.py -- <outdir>`.

## Real city from lidar (loops 15–16)

Buildings, streets, water, lawns and trees come from the USGS 3DEP lidar flown over Las Vegas in April 2023 (public domain):

```bash
python3 -m geo.lidar_fetch                 # one-off, ~8 min: point cloud (AWS open data) -> build/lidar/aoi_1m.npz (not committed)
python3 -m geo.lidar_features --surface    # one-off, ~4 min: -> data/lidar/ (committed, 26 MB): roof levels, surface codes, trees
```

- `geo/buildings.py` extrudes the roof levels (whole window bays per wall; 14 resort towers take their published heights).
- `geo/ground.py` bakes each tile's albedo (asphalt, lane paint, concrete, soil, lawn, water) and night glow (streetlights placed
  along the real roads) from the surface codes; colours and spacing in `data/ground.json`.
- `geo/optimize.mjs` compresses tiles with meshopt for the viewer; Blender loads the raw GLBs from `build/raw/`.

## Far city, facade styles, landmarks, props (loops 17 to 20)

- `geo/farcity.py`: always-loaded far layer (four bands), dithered crossfade to the detailed tiles in `web/lod.js`.
- `data/facade.json` styles (wall, glass, window grid, occupancy) assigned per building by `geo/buildings.py`; the same table drives GLSL, Cycles nodes and the numpy reference.
- `geo/landmark_parts.py`: open lattice tower, canopy vault, roadside sign shape (no lettering).
- `geo/props.py` + `geo/prop_shapes.py`: every lidar tree, streetlights along the real roads and rooftop units, as 12-byte instances (packed in `<tile>.props.z`). `web/props.js` draws them instanced; `blender/props.py` bakes the same prototypes.

## Light and the valley (loops 21 and 22)

- One sky function (`web/sky.js`, `blender/sky.py`), one sun strength and one grade from `data/lighting.json`; the viewer adds a PMREM environment and a sun shadow map that follows the view.
- `geo/lidar_valley.py` + `geo/valley.py`: the whole Las Vegas valley at 20 m from public-domain lidar, plus mountain colours from the DEM, as the texture of the far terrain.
- `match` in the evaluation compares viewer and Cycles frames camera by camera.

## Streets (loop 23)

`geo/roads_fetch.py` (USGS National Map centrelines) and `geo/roads.py` (moved onto the lidar asphalt, width measured, lane paint), `geo/lidar_cars.py` (parked cars the lidar saw). All of it ships as props.

## Loading and frame time (loop 36)

`web/stream.js` loads tiles for the tour's next 6 seconds; `web/quality.js` lowers the drawing resolution when frames take over 24 ms and raises it again when there is room (`data/quality.json`, checked by `eval/quality_check.mjs`).

## Panoramas (loop 39)

`python3 blender/panos.py` renders `data/panos.json` to `web/panos/*.webp` (4096 x 2048, Cycles); finished ones are skipped. "Panorama" on a place's card glides there and fades the picture in (`web/pano.js`). The Red Rock overlook gets its own finer rocks (`blender/overlook.py`).

## Links, keys and access (loop 38)

"Copy link" puts the camera, time of day and open place into the address (`web/link.js`); `#view=strip_night`, `#place=sphere` and `#tour=0.4` work too. On the picture, arrow keys turn the view and + / - zoom. Screen readers hear the place that opened; with reduced motion switched on, views cut instead of gliding.

## Crossings, wear and tower tops (loop 42)

`geo/roads.py crossings` paints zebra crossings and stop lines before the junctions, `geo/ground.py road_wear` greys bright concrete inside the measured roadway, `geo/buildings.py crown_of` lifts the top of each published tower to its real height.

## Street light on walls, soil or grass, floors for the panoramas (loop 43)

`geo/openness.py` also writes the light lying on the streets, and `web/zones.js lv_street` lets walls, trees and cars above it catch it. `python3 -m geo.lawns` (one-off) tells grass from pale soil by the trees around it; `geo/ground.py` keeps tyre tracks and bay lines from the laser. `blender/footing.py` paves the ground and rails the tower deck in the panoramas.

## Awnings and lamp light (loop 44)

`lv_awning` (`web/facade.glsl`, `blender/facade_nodes.py`, `eval/facade_ref.py`; `data/facade.json awning`) hangs coloured cloth over most shopfronts. Props marked `LV_LIT` in `web/zones.js` catch the streetlights from above.

## Films and stills (loops 45 and 46)

`python3 blender/cinematic.py --clips all --stills all --quality previews` renders `data/cinematic.json`: a night flyover along the viewer's own tour, a pull-back to the whole valley, six stills. Frames are kept, so a stopped run carries on; `eval/film_check.py` checks them.

## Phones (loop 37)

A touch screen up to 820 px wide gets the phone tier of `data/quality.json`: under 600 000 triangles and 150 draw calls at every camera, about 4.4 MB at the start. `?tier=phone` or `?tier=desktop` in the address overrides it.

## Web packing (loop 35)

Tiles ship deflated (`<id>.glb.z`, `<id>.props.z`, `geo/pack.py`); the viewer inflates them with the browser's DecompressionStream, so any static host works without settings. Whole city about 23 MB, start view under 7 MB.

## Traffic, tour and controls (loops 24 and 25)

- `geo/traffic.py`, `web/traffic.js`, `blender/traffic.py`: cars on every real lane, a pure function of time in both renderers. `web/zones.js`: light thrown by the canopy, the sphere and the sign.
- `data/splines.json` keys, `geo/tour.py`: a 27 km night flyover, constant speed, lifted clear of every building. Viewer: play, pause, scrub, smooth fly-to, places fade behind buildings.
- `eval/ui_check.cjs`: clicks, keys, drags, tour, phone layout and the LOD crossfade tested in headless Chrome.

## Night and street detail (loops 26 to 31)

- Neon (`data/neon.json`, `geo/neon.py`, `web/neon.glsl`, `blender/neon_nodes.py`): roof-line and corner tubes, chasing bulbs, colour waves and washed walls on the resort towers; original colours and programmes.
- Rooms (`web/facade.glsl` `lv_level`, `lv_frame`): window bars, brightness per room, curtains, lit shopfronts on the ground floor (`lv_shop`, loop 31); the same pane by pane in GLSL, Cycles nodes and numpy.
- `geo/pavement.py`: kerbs and pavements along the measured streets; bay lines beside the real parked cars; ground grain near the camera.
- Water show (`data/fountain.json`, `geo/fountain.py`, `web/fountain.js`, `blender/fountain.py`): 146 jets on the resort lake, original layout and choreography, a pure function of time.
- Viewer: the control panel folds, seven labelled views.

## Roofs, pavements, people, water (loops 29 to 34)

The lidar's 1 m heights give every roof its relief (plant rooms, ducts, parapets) in the ground texture; roofs and pavements are part of the ground mesh, and the viewer computes their texture coordinates. `geo/props.py` places rooftop plant where that relief shows it and people on the pavements and under the canopy. `web/lake.js` mirrors towers, neon and the water show in the lake near the camera; Cycles traces rippled water. Tree crowns break into leaves and gaps by the same noise in both renderers; `lv_relief` paints window reveals and floor joints (loop 34).

## Evaluation in a real browser (loop 14)

`scripts/bootstrap.sh` installs a headless Chrome. `eval/probe.js` flies the tour and screenshots every camera, `eval/glsl_runtime.py` runs
the viewer's shaders and compares them with the numpy references the Blender node groups are tested against.

## Conventions

- 1 unit = 1 m. Local frame = UTM 11N (EPSG:32611) minus the origin in `data/aoi.json`.
- glTF / three.js axes: x = east, y = up, z = −north. Blender's glTF importer maps these to x east, y north, z up.
- Scene y = elevation − `datum_m` (620 m valley floor).
- Haze: `data/lighting.json` presets carry `haze_density`, `haze_color` (linear) and `sky_zenith`; factor `1 - exp(-(density * view_z)^2)` in both renderers (main.js `THREE.FogExp2` + gradient sky dome; Blender `blender/haze.py`), checked by `eval/run_eval.py` haze_parity.
- Tile kinds: `hero` (500 m, DEM 10 m + landmarks), `ring` (far terrain + mountain skyline, always loaded by both renderers), `placeholder`.
- Streaming (loop 12): the viewer loads tiles by view and distance with `web/stream.js` (pure; `eval/stream_check.mjs` runs it in Node): near_m any direction, load_m inside the frustum (+margin_deg), unload past unload_m, max_inflight loads, LRU eviction past max_resident, tour lookahead_s; all in `data/streaming.json` → `manifest.streaming`; tiles carry a world `bbox`. The ring tile always stays.
- Flat facade parts (segments ≤ 8, the pyramid) use planar u per face along the face's base edge in whole bays (`geo/landmarks.py planar_face_u`), so window columns stay vertical.
- Sun azimuth = compass degrees clockwise from north, elevation above horizon; `blender/sun.py` holds the one
  convention (Blender lamp Euler, Sky Texture rotation, three.js `sunVector()`), checked by `eval/run_eval.py`.
- Camera `fov_deg` is vertical in both renderers.
- Python is functions only (no classes); content is plain JSON in `data/`; fixed seeds.
- Facade: `TEXCOORD_0` = facade UV in metres, `COLOR_0.r` = seed (never albedo: both renderers drop the vertex-colour multiply on import). The window function lives in
  `web/facade.glsl` and `blender/facade_nodes.py`, both parameterised by `data/facade.json`;
  `eval/parity_blender.py` checks the Blender node group pixel-for-pixel against `eval/facade_ref.py`.
- Window lights (loop 10): every facade part (`COLOR_0.g` = facade_type / 255 > 0) emits from its lit windows in
  both renderers (`apply_windows` in `blender/facade_nodes.py`, `applyFacade` in `web/main.js`). Occupancy and
  strength are per lighting preset (`window_occupancy`, `window_emission` in `data/lighting.json`, blended by the
  time-of-day slider); a lit window is cool white when its hash h < occupancy × `cool_share`, else warm. The seed
  is snapped to a byte-exact value because Blender imports `COLOR_0` as an sRGB byte colour, and Blender's UV V is
  1 − v. Checks: per-pixel parity (window, lit, cool), occupancy share, neighbour independence of the 2-D hash, and
  a glslang compile of the lines main.js injects (`eval/glsl_facade_check.mjs`).

## Layout

| dir | contents |
|---|---|
| `data/` | aoi, landmarks, splines, lighting, cameras, facade JSON; cached `osm/`, `dem/` inputs |
| `geo/` | `build_tiles.py`, `project.py`, `export.py` (GLB writer), `dem_fetch.py` (USGS 3DEP cache), `aoi_grid.py` (hero/context tile grid), `terrain.py` (DEM patches, bilinear, crack-free; far `ring` tile from the 30 m ring DEM on a 500 m grid, holed under finer tiles with a zipper seam; DEM summits (block maxima, prominence > 150 m) pull their nearest grid node onto the peak so Mount Charleston keeps its height), `landmarks.py` (profiled landmark massing); roads/buildings/... arrive in P1 |
| `ref/` | research brief (`brief.md`), OSM fetch instructions (`osm_fetch.md`) |
| `blender/` | `preview.py`, `assemble.py`, `facade_nodes.py`, `rig_day.py`, `rig_night.py`, `sun.py` (sun convention, bpy-free), `haze.py` (distance haze = three.js FogExp2 math on Camera Data View Z Depth, mixed onto every material; below-horizon world = haze colour); panos/cinematic in P6 |
| `colab/` | `render_l4.ipynb` (skeleton; finished in P6) |
| `web/` | three.js viewer (import map pins three 0.187.0), `tod.js` (time-of-day blend + tour spline, pure), `stream.js` (tile streaming, pure), `facade.glsl`, `sky.js`, `props.js`, `config.json`, `tiles/` (build output). Controls: time-of-day slider (stops in data/lighting.json), Play tour (data/splines.json), camera buttons / keys 1–3, T toggles the tour, drag to orbit |
| `eval/` | `run_eval.py`, `probe.js` (Playwright + SwiftShader), parity test |
| `state/` | spec, STATE, loops.csv, PENALTIES, BLOCKERS, per-loop notes, previews |

## Landmarks (geo/landmarks.py, data/landmarks.json)
- `profile` rows `[h_m, radius_m, lobe, part]` are lathed; optional `segments` + `rotation_deg` give square sections
  (pyramid, lattice tower replica silhouette; radius = corner distance, flat-shaded at <= 8 segments).
- `wheel` spec (observation wheel): rim torus, hub, cable spokes, spherical cabins, one-sided A-frame; `diameter_m`
  is the outer diameter to the cabins. Estimates are marked in each landmark's `profile_note`.
- Smooth facade parts (> 8 segments, e.g. the STRAT pod) use one u span per part (loop 11, #36): the largest
  ring's perimeter snapped to whole bays, so window columns stay vertical where the radius changes.
- Check camera `strip_south` (data/cameras.json, `check_landmarks: true`, `radius_m` widens its tile radius) frames the
  Sphere, wheel, lattice tower replica and pyramid; every built landmark must be visible in some checked camera.

## Hotspots (loop 11; geo/hotspots.py, data/hotspots.json, web/hotspots.js)
- One hotspot per built landmark: label from `data/landmarks.json`, original one-line blurb + framing in
  `data/hotspots.json`; `geo/build_tiles.py` writes `manifest.hotspots` (anchor above the measured top, fly-to view
  sized so the landmark fills `fill` of the frame, pano key).
- Viewer: orange markers (projected each frame with `web/hotspots.js projectPoint`), a Places list, a card with
  facts, Fly here and Panorama (enabled when `web/config.json panos[key]` names an equirect image; P6 renders them).
  Esc closes the card. While the tour plays the nearest marker within `tour.highlight_m` lights up.
  Hooks: `window.__hotspots.{ids, open, flyTo, showPano, close, screen}`.
- `eval/hotspot_check.mjs` checks labels, anchors and that each fly-to view frames its landmark at 640x360.
- Window edges in the viewer use `lv_facade_aa` (web/facade.glsl): fwidth box filter, fading to the cell mean
  below ~2 px per bay (#37). Cycles keeps `lv_facade` (parity-tested).

## LED content + bloom (loop 13)
- LED parts (`landmarks.json` parts with `led: true`, now the Sphere shell) carry `TEXCOORD_0` = (angle fraction 0..1,
  height fraction 0..1). One original generative function (abstract drifting colour bands, `data/led.json`) lives in
  `web/led.glsl` (animated by time), `blender/led_nodes.py` (LV_LED node group, t = 0) and `eval/led_ref.py`;
  `eval/parity_led.py` checks Blender against numpy, `eval/glsl_led_check.mjs` compiles the GLSL. Emission per preset:
  `led_emission` in `data/lighting.json`.
- Bloom on the linear image before AgX: three.js `UnrealBloomPass` + `OutputPass` (web/main.js `draw()`), Blender
  compositor Glare "Bloom" on the CPU compositor (`blender/bloom.py`). Strength per preset (`bloom_strength`, 0 by day),
  threshold/radius/size in `data/lighting.json` `bloom`.
- Check camera `strip_night` (night) frames the Sphere for the LED and bloom checks (`eval/run_eval.py led_bloom_check`).
- Streaming (#44): a failed tile retries after `retry_s`, then doubling, up to `retry_max` failures (`data/streaming.json`).
