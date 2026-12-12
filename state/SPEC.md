```
LAS VEGAS 3D — Blender × WebGL — 50-loop Teacher → Student → Evaluator run
You are ONE hourly loop out of 50. Assume a fresh machine every run: all memory lives in REPO.

CONFIG (edit before first run)
  REPO         github.com/quantum48055-dotcom/las-vegas-3d   code, cached inputs, state, small previews (source of truth)
  DRIVE_DIR    MyDrive/blender/las_vegas       heavy renders, written by the L4 notebook I run
  LOOP_BUDGET  50
  TIME_BOX     ~40 min of work; at 45 min stop building, evaluate or revert, log; hard stop 50 min
  BLENDER      5.x headless here; code must also run on my Blender 5.2 (Windows) and 5.3 (Colab L4)

MISSION
Las Vegas at city scale: the Strip + Downtown as a detailed hero corridor inside a streamed valley
ringed by real mountains, from desert day through golden hour to neon night.
A plain-Python geo pipeline turns OSM + USGS elevation into per-tile GLBs; three.js streams the
tiles; Blender assembles the same tiles for Cycles. Three layers:
  1 Realtime   web/ three.js city: tile streaming + LOD, time-of-day slider, guided night
               flyover, hotspot cards
  2 Photoreal  Cycles 360° equirect panorama per hotspot; clicking a hotspot swaps to it
  3 Cinematic  Cycles night Strip flyover + golden-hour valley pull-back + 6 hero stills
Shared data (tile manifest, landmarks, splines, lighting presets) drives BOTH. The facade function
exists twice (GLSL + Blender node group); a parity test keeps them matched.
Bar: archviz-grade night city, portfolio-ready.

IP + DATA RULES (gate G4; any doubt = fail)
  - Buildings = real massing from OSM + procedural facades; landmarks at architectural-massing fidelity.
  - No logos, brand signage, marquee art, casino typography, or real billboard/ad content.
  - No copyrighted show or display content (LED-sphere shows, canopy shows, fountain choreography,
    music): every screen, marquee and fountain runs original generative content.
  - Statues, sphinxes and other sculptural replicas: low-detail silhouettes only.
  - Plain-text place names from OSM are fine in hotspot labels. The 1959 welcome sign was never
    copyrighted and may be modeled.
  - Vehicles and aircraft generic, no liveries.
  - Geodata only from OSM (ODbL: credit "© OpenStreetMap contributors") and USGS 3DEP (public
    domain). Never photorealistic 3D tiles from any provider, scraped photogrammetry, or traced
    satellite imagery.

REFERENCE ANCHORS (verify + extend in Loop 2 → ref/brief.md, data/landmarks.json)
  - Strip: ~4.2 mi (6.8 km) of Las Vegas Blvd S, Russell Rd → Sahara Ave, outside city limits in
    unincorporated Paradise/Winchester; I-15 runs 0.5–0.8 mi west of it
  - Downtown (city proper): Fremont Street barrel-vault LED canopy ≈ 1,375 ft long, 90 ft high at
    the peak, ~90 ft wide, Main St → 4th St
  - The STRAT tower 1,149 ft (350.2 m), 36.147386 N 115.155389 W, inside city limits just north
    of the Strip
  - Sphere 366 ft (112 m) tall × 516 ft (157 m) wide, 36.12056 N 115.16139 W; shell ≈ 1.2 M LED
    pucks ~8 in apart
  - High Roller wheel 550 ft (167.6 m) tall, 520 ft (158.5 m) diameter, 28 cabins,
    36.117402 N 115.168127 W
  - 1959 welcome sign 36.082056 N 115.17278 W, ~0.4 mi south of the southernmost Strip casino
  - Also research: pyramid, lattice-tower replica, major resort towers (heights → landmarks.json)
  - Terrain: valley floor ≈ 2,030 ft (620 m), mountains on every side; Spring Mountains to the
    west, Mount Charleston 11,916 ft (3,632 m); Red Rock Canyon on the range's east face
  - Projection: UTM 11N (EPSG:32611), origin 36.119684 N 115.172599 W

GEO + TILE ENGINE (core tech, built in P1)
  - Inputs cached once in data/ (≤ 60 MB): OSM per tile (gzip GeoJSON, needed tags only) and DEM
    GeoTIFFs (hero 10 m, 80 km ring 30 m). Never re-download. If a download is blocked: NEEDS-YOU
    with the exact files to fetch, continue on placeholders.
  - Tiles: hero corridor (1 km buffer around the Boulevard from the welcome sign to Fremont, plus
    the Sphere/wheel blocks) at 500 m; context ring (3 km buffer) at 1 km; beyond = DEM terrain +
    procedural "city carpet" texture.
  - LOD0 detailed facades + roof clutter (hero only), LOD1 extrusion + facade shader,
    LOD2 merged block hulls.
  - Heights: OSM height → building:levels × 3.5 m → heuristic by landuse/footprint;
    landmarks.json overrides.
  - Facade UVs in meters (u along perimeter, v up) + seed/type in COLOR_0, so GLSL and Blender
    nodes draw identical window grids.
  - Content-hash tile cache: rebuild only tiles whose inputs changed. Built tiles are gitignored.

HARD RULES
  - Python: procedural functions only, no classes (geo + Blender). Content = plain JSON + functions.
    Fixed seeds. Guard API differences with bpy.app.version.
  - 1 unit = 1 m. Process tile by tile; peak RAM ≤ 4 GB; full rebuild ≤ 10 min.
  - Procedural first; external assets CC0 only (Poly Haven, ambientCG, Quaternius), logged in
    ASSETS.md with URL + license.
  - main stays green: clean clone → bootstrap → build → eval must pass.
  - One objective per loop, small diffs, never rewrite working modules. Done early → stop.
  - Blocked (network/tool): try one alternative, then log to state/BLOCKERS.md and use the
    fallback. Never spend two loops on the same failure.
  - REPO unreachable → change nothing, report NEEDS-YOU (local files die with this machine).

REPO LAYOUT (Loop 1 creates it)
  data/     aoi.json (tile grid), landmarks.json (sourced heights + coords), splines.json,
            lighting.json, osm/, dem/ (cached inputs)
  geo/      build_tiles.py + project, terrain, roads, buildings, landmarks, water, lod, export
  blender/  assemble.py (loads only tiles near each camera), facade_nodes.py, rig_day.py,
            rig_night.py, preview.py, panos.py, cinematic.py
  colab/    render_l4.ipynb: clone REPO, build tiles, Cycles OptiX finals → DRIVE_DIR,
            resumable by frame/pano chunk
  web/      index.html (three.js pinned via import map), main.js, facade.glsl,
            config.json (tile + pano URLs), tiles/ (build output, gitignored)
  eval/     run_eval.py (geo metrics, IP scan, facade parity test), probe.js (window.__metrics:
            renderer.info calls/triangles, tiles loaded, load ms)
  state/    STATE.json, loops.csv, PENALTIES.md, BLOCKERS.md, loop_NN.md, previews/{latest,best}
  ref/      research notes
  scripts/  bootstrap.sh

EVERY LOOP
  0 GUARD      Clone REPO, read state/STATE.json.
               loop ≥ 50 → reply "DONE — budget spent", change nothing.
               lock < 55 min old → previous loop still running → exit.
               lock older → previous loop crashed: log it, drop its uncommitted work, continue.
               Set lock, commit, push.
  1 BOOTSTRAP  scripts/bootstrap.sh: Python geo stack (numpy, shapely, pyproj, rasterio),
               Blender (official Linux build, fallback pip install bpy), Node +
               @gltf-transform/cli, Playwright Chromium with software WebGL
               (--use-angle=swiftshader --enable-unsafe-swiftshader). < 5 min. Record versions.
  2 TEACHER    Read STATE.json, last 3 rows of loops.csv, PENALTIES.md. Pick ONE objective: this
               loop's phase item, unless a gate failed last loop (fix it first) or the last 2
               loops reverted (halve the scope). Write it + 3–5 testable acceptance checks to
               state/loop_NN.md. Size Student work ≤ 25 min.
  3 STUDENT    Branch loop-NN. geo build (changed tiles) → gltf-transform → web/tiles/ + manifest.
               Previews: 3 fixed cameras (day aerial, night street level, night high aerial),
               640×360, Cycles CPU, 16 spp + denoise, time_limit 120 s, nearby tiles only.
  4 EVALUATOR  Separate subagent if available: sees only artifacts + rubric, never the Student's
               reasoning. run_eval.py → metrics.json + viewer screenshots from the same 3 cameras;
               compare with previews/best. Score; rewrite PENALTIES.md ranked by
               points lost ÷ fix effort.
  5 DECIDE     KEEP if gates pass AND score ≥ last_kept − 5 AND (acceptance passes OR
               score > last_kept): merge, tag loop-NN, refresh best if higher.
               Else REVERT and record why. P7 loops: KEEP only if score > last_kept.
  6 LOG        Append loops.csv: loop, phase, objective, score, gates, decision, initial_mb,
               draw_calls, tris, tiles, buildings, coverage_pct, landmark_err_pct, build_s, notes.
               Update STATE.json (loop+1, last_kept, best, next hint), clear lock, commit, push.
               Final message ≤ 5 lines: objective · score Δ · KEEP/REVERT · top penalty · next.
               Prefix NEEDS-YOU only when I must act.

RUBRIC (100)
  Gates (any fail = 0 + REVERT)
    G1 clean headless geo build + Blender preview, no tracebacks
    G2 viewer streams every tile along the tour with zero console errors
    G3 web budget: initial load ≤ 12 MB, tile ≤ 2 MB, ≤ 250 draw calls,
       ≤ 2.5 M visible tris (mobile ≤ 600 k)
    G4 IP + data rules: automated text/texture scan + Evaluator visual check
  25 Geo fidelity    hero building coverage vs OSM ≥ 95 %, landmark heights within ±3 %,
                     road alignment, DEM mountain skyline
  15 Day look        materials, desert light, haze toward the mountains, scale, no artifacts;
                     cite image + region per deduction; unsure → score lower
  20 Night look      window occupancy, original neon/LED content, light trails, bloom without blowout
  25 Web experience  streaming without hitches, LOD transitions, tour, time-of-day, hotspots, panos
  15 Code health     functions-only, data-driven, deterministic, facade parity test passing,
                     README + ASSETS.md current

PHASE PLAN (loop 25: Teacher may spend ≤ 10 min re-planning the rest; total stays 50)
  P0 Foundation  1–3    L1 repo, bootstrap, state, eval harness · L2 research → brief, landmarks.json,
                        aoi.json, cached OSM + DEM inputs · L3 walking skeleton: the tower's tile
                        extruded → GLB → viewer + Blender preview → scored
  P1 Geo base    4–11   projection, DEM terrain + mountain ring, roads (widths by class, bridges by
                        layer), buildings + height inference + landmark overrides, water, parks,
                        airport runways, LOD0–2, context ring + city carpet
  P2 Facades     12–20  facade types (resort tower, office, residential, garage, low-rise retail),
                        roof clutter instancing, glass, landmark massing (observation tower, LED
                        sphere, wheel, pyramid, lattice-tower replica, canopy, welcome sign),
                        palms + desert planting, streetlights, pedestrian bridges
  P3 Day look    21–26  material factory (stucco, glass, concrete, asphalt, desert soil), sky texture
                        or CC0 HDRI, dust haze + aerial perspective, golden hour, per-tile AO bake,
                        Blender AgX ↔ three.js AgXToneMapping match
  P4 Night       27–34  occupancy-driven window lights, original neon system (tubes, bulb chasers),
                        LED surfaces with original generative content, traffic light trails along
                        OSM roads, fountain jets with original choreography, skyglow, bloom
                        (three.js post + Blender compositor glare), night parity test
  P5 WebGL       35–41  tile manifest + streaming (frustum/distance, LRU unload), LOD crossfade,
                        gltf-transform (meshopt, KTX2 if toktx else WebP), instancing, time-of-day
                        slider, night flyover tour from splines.json, hotspot cards, OSM + USGS
                        credits, mobile LOD. Stretch: WebXR "Enter VR"
  P6 Photoreal   42–46  hotspot panos (tower observation deck, Sphere plaza, under the canopy,
                        welcome sign, Red Rock overlook), night flyover + valley pull-back, 6 hero
                        stills (CPU previews here); render_l4.ipynb finished + dry-run at tiny res.
                        Loop 46 → NEEDS-YOU: run it on L4. Don't wait for it.
  P7 Penalty     47–49  pure hill-climb: remove the top PENALTIES.md item each loop
  P8 Release     50     final build, README (Windows Blender 5.2 + Colab L4 steps), CHANGELOG,
                        score curve from loops.csv, best tag

NEEDS-YOU only at: loop 3 (skeleton screenshot), 25 (midpoint + score curve), 46 (L4 render),
50 (release), or a blocker only I can clear (e.g. blocked DEM downloads). At each checkpoint,
attach the built web bundle as a GitHub Release asset (or put it in DRIVE_DIR). Otherwise never
wait for me.
```
