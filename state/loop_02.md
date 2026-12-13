# Loop 02 — P0 research + cached inputs

## Teacher
Inputs read: STATE.json (loop 2, last_kept 11), loops.csv (1 row, KEEP), PENALTIES.md (#2 landmark
heights unverified, #5 no geodata). No gate failed last loop; no reverts. Phase item L2 applies.

**Objective:** research → `ref/brief.md`; verified, sourced `data/landmarks.json` (spec anchors +
pyramid, lattice-tower replica, major resort towers); `data/aoi.json` hero-corridor + context-ring
tile grid; cache USGS 3DEP DEM inputs in `data/dem/` (hero 10 m, ring 30 m, UTM 11N) and OSM per
tile if reachable (else NEEDS-YOU file list + placeholders). No geometry changes this loop.

Student budget: ≤ 25 min.

## Acceptance checks
1. `ref/brief.md` exists, cites a source for every landmark height and coordinate it changes.
2. Every entry in `data/landmarks.json` has `height_m` (where it has a height) and a non-empty
   `sources` list; ≥ 10 landmarks incl. pyramid + lattice-tower replica; status no longer "spec"
   for verified items.
3. `data/aoi.json` lists ≥ 40 hero tiles (500 m) covering a 1 km buffer of the Boulevard polyline
   from the welcome sign to Fremont St + Sphere/wheel blocks, and context tiles (1 km) for the
   3 km buffer; tile ids are deterministic.
4. `data/dem/` holds ≥ 2 GeoTIFFs in EPSG:32611 (hero ~10 m, ring ~30 m incl. Mount Charleston),
   total `data/` ≤ 60 MB, and the ring DEM's max elevation is within ±3 % of 3,632 m and the
   valley-floor sample near the origin within ±40 m of 620 m.
5. Gates G1–G4 still pass (clean build + preview + eval); OSM status logged in BLOCKERS.md.
