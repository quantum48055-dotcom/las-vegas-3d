# Blockers

Format: loop · what · alternative tried · fallback in use · what would clear it.

- L1 · Official Blender download (download.blender.org) blocked by the network policy · none needed beyond pip · **pip `bpy` 5.3.1** (headless Cycles CPU works, glTF importer bundled) · allow download.blender.org in the environment's network settings if a binary is wanted.
- L1 · Playwright Chromium download blocked (install + retry both failed; no system Chromium) · retried `npx playwright install chromium` · **G2 static check** (tiles exist + parse + glTF validator, main.js syntax, import-map pin matches local three 0.187.0); viewer screenshots and runtime GLSL parity pending · allow the Playwright browser download host in the environment's network settings.
- L1 · cdn.jsdelivr.net not reachable from this machine · local npm copy of three 0.187.0 · `eval/probe.js` routes CDN URLs to the local copy; end users still load from the CDN · nothing needed.
- L1 · Git tag push refused by the git proxy (remote hangs up) · not retried · **kept loops recorded as commit SHAs in STATE.json kept_commits**; loop-NN branches stay local and are merged into main before push · nothing needed.
- L2 · OpenStreetMap downloads blocked by the network policy: overpass-api.de, Geofabrik (download + internal), api.openstreetmap.org, planet.openstreetmap.org all refused (HTTP 403 at the proxy) · alternative tried: Overpass mirror overpass.kumi.systems, also refused · **placeholders**: Boulevard corridor polyline approximated by hand (data/aoi.json corridor.status = approx), no buildings/roads yet · **NEEDS-YOU**: fetch the two Overpass extracts listed in `ref/osm_fetch.md` into `data/osm/raw/`, or allow the Overpass host in the environment's network settings. Do not retry OSM hosts next loop.
- L2 · USGS 3DEP works (prd-tnm.s3.amazonaws.com, HTTP range reads of the COGs). tnmaccess.nationalmap.gov API refused, not needed. DEMs cached: data/dem/hero_10m.tif, ring_30m.tif (geo/dem_fetch.py).
- L2 · Wikipedia/Wikidata direct HTTP refused; research done through the web search/fetch tool instead.
- L3 · GitHub Release creation refused for this session type (HTTP 403 on POST /releases) · no alternative on GitHub · **web bundle zip handed to the user as a project file** (las-vegas-3d-web-loop03.zip); rebuild locally with `python3 -m geo.build_tiles` · the user can create the release themselves, or put the zip in DRIVE_DIR.
- L3 · Playwright Chromium still blocked (not retried beyond bootstrap) · G2 static; no viewer screenshots this checkpoint.
