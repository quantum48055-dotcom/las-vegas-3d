# OSM inputs to fetch (NEEDS-YOU while OSM hosts are blocked from the build machine)

The loop machine cannot reach Overpass, Geofabrik or the OSM API (Loop 2, see state/BLOCKERS.md).
Fetch these two files once from any normal computer and commit them; the pipeline never re-downloads.

| file (commit to this repo path) | bbox S, W, N, E (WGS84) | covers |
|---|---|---|
| `data/osm/raw/lv_south.osm.json.gz` | 36.050, -115.215, 36.125, -115.105 | welcome sign → Flamingo Rd, airport runways, Sphere + wheel blocks |
| `data/osm/raw/lv_north.osm.json.gz` | 36.125, -115.215, 36.200, -115.105 | Flamingo Rd → Sahara Ave, the tower, Downtown + Fremont St |

Together they cover the hero corridor (1 km buffer) and the 3 km context ring in `data/aoi.json`.
Expected size: a few MB each gzipped (keeps `data/` ≤ 60 MB).

## How (about 2 minutes each)

1. Open https://overpass-turbo.eu, paste the query below, set the bbox line to the file's values.
2. Run, then Export → "raw OSM data" (JSON). Gzip it: `gzip -9 export.json` and rename as above.
   Or with curl from a normal network:
   `curl -s --data-urlencode data@query.overpassql https://overpass-api.de/api/interpreter | gzip -9 > lv_south.osm.json.gz`
3. Commit the `.gz` files to `data/osm/raw/` on `main` (GitHub web upload works: each file < 25 MB).

```
[out:json][timeout:180][bbox:36.050,-115.215,36.125,-115.105];
(
  way["building"]; relation["building"];
  way["building:part"];
  way["highway"];
  way["landuse"]; way["leisure"]; relation["landuse"];
  way["natural"~"water|scrub|sand|bare_rock"]; relation["natural"="water"];
  way["water"]; way["waterway"];
  way["aeroway"];
  way["railway"];
  way["man_made"~"tower|bridge"]; way["bridge"];
  way["amenity"="parking"];
);
out body geom;
```

(Use `36.125,-115.215,36.200,-115.105` in the bbox line for the north file.)

A later loop splits these into per-tile `data/osm/<tile>.geojson.gz` with only the needed tags.
Licence: © OpenStreetMap contributors, ODbL. No other source is used.
