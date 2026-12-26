# The WebGPU version

The same city as `web/`, drawn with WebGPU in the browser, with the slow part of the light made beforehand in Blender (Cycles).
`web/` stays as it was: loop 50, WebGL, works without this folder.

## Open it on Windows

Unzip `las-vegas-3d-webgpu.zip`, double-click `index.html`, use Chrome or Edge. No server, no installation, no internet. `package/START HERE.txt` goes into the zip.
The line at the top names what draws the city. There is no WebGL fallback: without WebGPU the page says so and stops.

## Who does what

| Blender makes, once | the browser draws, every picture |
|---|---|
| light on streets, lots and roofs: two metre grid, 500 m sheets, for midday, golden hour and night (`blender/bake_light.py`) | the direct sun and its shadows |
| light in the air for walls, trees, cars and people: every 25 m, 12 heights, 6 directions, same three times (`bake_light.py`) | window lights, neon, screens, shop windows, wall grain |
| what glass towers mirror: 64 all-round pictures at the glass fronts, same three times (`blender/bake_mirrors.py`) | moving cars, people, trees, water show, the lake's mirror |
| the five 360 degree panoramas (`blender/panos.py`, from loop 50) | haze, glow, colour curve, edge smoothing |

The time slider blends the three baked times. The baked light covers the Strip and Downtown corridor; the rest of the valley uses the sky-openness map of loop 50.

## Files

| file | what it does |
|---|---|
| `main.js` | page, camera, tour, loading, one frame |
| `materials.js`, `facade.js` | walls, glass, ground, screens, neon (WGSL; same patterns as Blender, checked by `eval/webgpu_parity.py`) |
| `light.js` | reads Blender's light and reflections |
| `props.js`, `traffic.js` | trees, people, parked and moving cars: compute shaders pick and move them, indirect draws show them |
| `water.js`, `shadows.js`, `post.js`, `pano.js` | lake and jets, sun shadow, glow and colour, panoramas |
| `machine.js`, `detail.json` | graphics chip name, detail levels, speed test |
| `files.js`, `build.mjs` | the double-click version: data files as small scripts |

## Detail levels

`detail.json` holds Light, Balanced and High. Chips that share the computer's memory (Intel Iris Xe) start on Balanced, separate cards on High; the menu or `?detail=light` changes it.
Inside a level the resolution follows the frame time. "Speed test" writes frames a second for five views and the flyover.

## Make it again

```bash
python -m geo.build_tiles                          # the city, 4 to 6 minutes
bash scripts/webgpu.sh out                         # page and zip from the light in webgpu/light/
bash scripts/webgpu.sh out light OPTIX /path/to/blender   # bakes Blender's light first (Colab L4 or an RTX card)
```

Needs the tools of the main README plus `npm --prefix "$HOME/.lv3d_tools" install three@0.187.0 esbuild meshoptimizer`. Finished bake parts in `build/light` and `build/mirrors` are kept and skipped.

## Tests

```bash
python3 eval/webgpu_parity.py <chrome>                                   # window, screen and neon patterns: WebGPU against the Python reference
LV_WEBGPU=1 LV_WEB=<built folder> node eval/ui_check.cjs <chrome> <out>  # clicks, keys, tour, panoramas, phone size, error page
```
