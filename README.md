# Las Vegas 3D

The Strip and Downtown Las Vegas as a 3D city you can fly through in a browser, and the same city in Blender for films and stills.
Buildings, streets, trees and parked cars come from public-domain lidar, inside a valley ringed by its real mountains.
Signs, light shows and water shows are original designs; no logos, no operator content.

## Open it

The bundle `las-vegas-3d-web.zip` holds the finished page (a clone of this repository does not: build it first, below). Unpack it; any static web server shows it:

```bash
python -m http.server -d web 8000     # in the unpacked folder or the repository, then open http://localhost:8000 in Chrome, Edge, Firefox or Safari
```

- Seven views, a time-of-day slider, a night flyover with play, pause and scrub, a places list with five 360 degree panoramas.
- Drag to turn, scroll or pinch to zoom, arrow keys and + / - on the picture, T starts the flyover, 1 to 7 pick a view, Esc leaves a panorama.
- "Copy link" keeps the view, the time and the open place in the address. A phone gets a lighter city by itself (`?tier=phone` forces it).
- The page loads three.js from a public CDN (`web/index.html` pins the version), so it needs the internet once.

## The WebGPU version

`webgpu/` draws the same city with WebGPU and light that Blender made beforehand; it opens on Windows by double click, without a server. See `webgpu/README.md`.

## Build it again (Windows, Linux, macOS)

Python 3.11 or newer and Node 20 or newer. In the repository folder (on Linux `bash scripts/bootstrap.sh` does the first two lines):

```bash
python -m pip install numpy scipy shapely pyproj rasterio laspy[lazrs] pillow
npm --prefix "$HOME/.lv3d_tools" install @gltf-transform/cli@4       # Windows: --prefix "%USERPROFILE%\.lv3d_tools"
python -m geo.build_tiles             # data/ -> web/tiles/ and build/raw/, 4 to 6 minutes; same input, same bytes
```

All inputs are in `data/` (heights, lidar features, roads), so no download is needed. `geo/lidar_fetch.py`, `geo/dem_fetch.py` and
`geo/roads_fetch.py` are the one-off scripts that made them. `bash scripts/bundle.sh <folder>` packs the page and the source into two zip files.

## Render in Blender

Works with Blender 5.2 or newer. Build once first (the step above), then on **Windows**:

```bat
"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b -P blender\preview.py -- previews
"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b -P blender\cinematic.py -- --stills all --quality finals --device OPTIX --out finals\cinematic
```

`--device` takes OPTIX, CUDA, HIP, ONEAPI, METAL or CPU. Everything in one go, on Linux or in Git Bash:
`bash scripts/finals.sh finals finals OPTIX /path/to/blender` (`tiny` in place of the second `finals` is a rehearsal of a few minutes).

## Render on a Colab L4

1. Put `las-vegas-3d-source.zip` into `My Drive/blender/las_vegas/`, or add a `GH_TOKEN` secret so that the notebook can clone the repository.
2. Open `colab/render_l4.ipynb` in Colab, choose the **L4 GPU** runtime, Run all.
3. Panoramas (4096 x 2048), six stills (3840 x 2160) and two films (1920 x 1080, 24 pictures a second) land in that Drive folder.
   Finished pictures are kept, so after a disconnect Run all goes on where it stopped.
4. Copy `finals/panos/*.webp` over `web/panos/` and the viewer shows them.

## Folders

| folder | what is in it |
|---|---|
| `data/` | every number and every input: places, landmarks, lighting, facades, neon, water show, cameras, films; heights and lidar features |
| `geo/` | the build: buildings, ground, roads, props, landmarks, tiles |
| `web/` | the viewer and the built city |
| `webgpu/` | the WebGPU viewer and Blender's light for it |
| `blender/` | the same city in Cycles: previews, panoramas, films |
| `colab/`, `scripts/` | the L4 notebook, set-up and final renders |
| `eval/` | the tests: `python eval/run_eval.py --loop N` (budgets, parity of both renderers, a real browser, phone, links, keys) |
| `ref/` | research brief, how each part works (`ref/notes.md`) |
| `state/` | the 50-loop run: spec, score per loop, open faults, notes, previews |

## Credits

USGS 3D Elevation Program (lidar and elevation) and USGS The National Map (road centrelines), public domain. Place references: © OpenStreetMap contributors.
See `ASSETS.md`. Not affiliated with any resort, venue or city shown.
