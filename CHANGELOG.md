# Changelog

One line per loop of the 50-loop run: what it brought and the score out of 100. The score rounds down; an undone loop shows the score that stayed.

![Score per loop](state/score_curve.png)

| Loop | Score | | What |
|---|---|---|---|
| 1 | 11 | kept | repo layout, bootstrap, state, eval harness |
| 2 | 13 | kept | research brief, verified landmarks, AOI tile grid, cached DEM inputs |
| 3 | 17 | kept | walking skeleton: STRAT tile + 3 DEM terrain tiles -> GLB -> viewer + Blender previews; riders #9 COLOR_0, #10 sun |
| 4 | 23 | kept | far DEM terrain ring + mountain skyline (ring_30m.tif, 500 m grid, zipper seam); riders #18 skyline harness, #11 moon |
| 5 | 26 | kept | shared distance haze (FogExp2 math) in Blender + three.js, below-horizon haze, DEM summit nodes; riders #15 mask skyline harness, west_skyline check camera |
| 6 | 31 | kept | procedural city carpet (urban extent, section-line street grid, built blocks, lot + street lights) in Blender + three.js with parity; rider #9 horizon fade |
| 7 | 32 | kept | city carpet polish: discrete streetlamps, jittered lot lights, per-block lit density, thinner roads; rider #24 parity on urban edge |
| 8 | 36 | kept | viewer controls: time-of-day slider (preset blend), tour playback (closed Catmull-Rom from splines.json), camera presets + orbit; rider #10 hemi per preset |
| 9 | 37 | kept | landmark massing: Sphere (truncated sphere), observation wheel (rim, spokes, 28 cabins, A-frame), lattice tower replica (square silhouette), pyramid; strip_south check camera; visibility check per framed landmark |
| 10 | 39 | kept | occupancy window lights on facade parts (Cycles + three.js) from per-preset window_occupancy/window_emission; 2-D window hash; byte-exact seeds; facade GLSL compile check |
| 11 | 43 | kept | hotspot cards for the 5 built landmarks (markers, places list, card, fly-to view, pano slot); riders #36 pod u span per part, #37 fwidth-filtered viewer windows |
| 12 | 46 | kept | tile streaming by view and distance (frustum + near/load/unload hysteresis, in-flight cap, LRU, tour lookahead) from data/streaming.json; rider #40 pyramid planar face u |
| 13 | 48 | kept | original generative LED content on the Sphere shell (one function: GLSL, Blender node group, numpy; parity) + bloom in both renderers (UnrealBloomPass, compositor Glare Bloom) + strip_night check camera; rider #44 failed-tile retry with backoff |
| 14 | 51 | kept | viewer runs in a real browser: live G2, runtime GLSL parity, one tone path + exposure, bloom halos |
| 15 | 64 | kept | real buildings for the hero corridor from USGS 3DEP lidar (133 tiles, 10.2k roof levels), meshopt tiles |
| 16 | 68 | kept | real streets, lots, lawns, water and streetlight pools baked from lidar surface codes |
| 17 | 71 | kept | context ring (42.8k buildings) + always-loaded far city with dithered LOD crossfade |
| 18 | 72 | kept | facade styles: walls, glass and window grids per building type in both renderers |
| 19 | 75 | kept | Landmarks: open lattice tower, canopy vault with LED underside, 1959 sign shape, wheel LED rim, floodlit shaft; fly-to views with clear sight lines |
| 20 | 77 | kept | Lidar trees, streetlights and rooftop units as instanced props in both renderers |
| 21 | 78 | kept | Daylight: one sky, environment light, sun shadows and grade for both renderers; image match check |
| 22 | 79 | kept | The real Las Vegas valley (45 x 41 km lidar at 20 m) and mountain rock on the far terrain; window sparkle at distance; measured start load |
| 23 | 81 | kept | Real road lines on the lidar asphalt, lane paint, 85k parked cars where the lidar saw them |
| 24 | 83 | kept | Moving traffic with light streaks on the real lanes; light thrown by canopy, sphere and sign in the viewer |
| 25 | 88 | kept | Checkpoint: guided night flyover (27 km, scrub), smooth fly-to, new control panel, 14 browser click tests; window lights identical pane by pane |
| 26 | 89 | kept | Neon ribbons (tubes, chasing bulbs, colour waves) and wall washes on the towers, one pattern in three renderers |
| 27 | 90 | kept | Rooms behind the windows: bars, brightness, curtains, one pattern in three renderers; folding panel |
| 28 | 90 | undone | Kerbs, pavements, parking bays, ground grain, one lamp list |
| 29 | 90 | kept | Roof relief from lidar, pavements and roofs in the ground mesh, parking bays, grain; tile data 5 MB smaller |
| 30 | 91 | kept | Water show on the resort lake: 146 jets, original layout and choreography, one height function in three places |
| 31 | 91 | kept | Lit shopfronts on the ground floors, one function in three renderers; whole canopy ribs |
| 32 | 92 | kept | People on the pavements and under the canopy; rooftop plant from the lidar relief |
| 33 | 92 | kept | Lake mirrors the show and the skyline, longer car light streaks |
| 34 | 92 | kept | Daytime street camera, leafy trees, window reveals |
| 35 | 92 | undone | Halve the download: deflated tiles and packed props |
| 36 | 92 | kept | Look-ahead streaming, adaptive resolution, packed tiles |
| 37 | 92 | kept | Phone tier under 600k triangles |
| 38 | 92 | kept | Loading screen, links, keys, camera above ground |
| 39 | 94 | kept | Five Cycles 360 degree panoramas in the viewer; red arterials at night |
| 40 | 94 | kept | Sky openness map: streets between towers no longer lit like open desert in the viewer |
| 41 | 94 | kept | Goods in lit shop windows; water-show jets that swing and open into plumes |
| 42 | 95 | kept | Zebra crossings, true tower tops, worn road concrete; tests for the error screen, zoom keys and reduced motion |
| 43 | 96 | kept | Street light on walls, shop shelves, soil or grass, laser detail on the ground, floors for two panoramas |
| 44 | 95 | kept | Awnings on the shopfronts, lamp light on lane paint and cars, softer bloom, far car lights a pixel wide |
| 45 | 96 | kept | Canopy and welcome sign panoramas on paving, daylight shop camera, light round corners, stronger ground detail |
| 46 | 96 | kept | Night flyover and valley pull-back films, six stills, L4 notebook, sun shade that follows the camera, roof units on their roofs, Red Rock panorama |
| 47 | 96 | kept | Blender's own colour curve in the viewer, light retuned to it, calmer lake, evening shade over the far towers |
| 48 | 96 | undone | Pavements round street corners, no gaps between ground tiles, towers checked against raw laser data |
| 49 | 97 | kept | Coloured shop goods, canopy mirrored in glass, junctions with round kerbs and medians, no parked cars in driving lanes |
| 50 | 97 | kept | Release: junction paint and lamps, glow as in Blender, films and stills of the final city, bundles |

## WebGPU version (after loop 50, `webgpu/`)

The viewer redrawn on WebGPU: wall, window, screen and neon patterns in WGSL, trees, people and cars picked and moved by compute shaders, own lake mirror, glow and colour chain. Blender bakes the light of streets and walls and the reflections of glass towers for midday, golden hour and night; the browser adds sun, windows and movement. Opens by double click on Windows. Mean colour difference to Blender over twelve cameras (`eval/webgpu_compare.py`): 6.4 of 255, loop 50 viewer 6.9; closer in nine of twelve views, slightly further off in shops_day, strip_south and west_skyline.
