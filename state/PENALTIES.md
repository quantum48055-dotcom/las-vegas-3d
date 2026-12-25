# PENALTIES — Loop 14 evaluation

Score **51/100** (geo 7, day 8, night 9, web 14, code 13). Gates G1–G4 pass, G2 **live** for the first time (headless Chrome,
0 console errors). Separate evaluator subagent. Acceptance 1–5 ✓ (4 narrowly).

| # | item | pts | effort |
|---|---|---|---|
| 4 | No buildings: no city, scale or context (OSM blocked; USGS 3DEP lidar massing is the route from loop 15) | 12 | L |
| 6 | No panos; markers not occlusion-tested; fly-to is a jump; no tour scrub; clicks/slider/tour button untested in the browser | 6 | L |
| 2 | No neon tubes or bulb chasers, no traffic trails; LED content on one landmark only | 5 | L |
| 5 | 16 of 21 landmarks not modelled; lattice replica solid; tower and wheel have no night lighting | 4 | M |
| 8 | Road alignment not built | 4 | M |
| 7 | No LOD1/LOD2 or crossfade; tour never unloads; retry-settle issue | 4 | L |
| 50 | Viewer day look ≠ Blender: flat grey sky, no sun shadows, black glass/metal (no environment map), browner ground | 2 | S |
| 51 | Facade AA fades to a uniform beige mean at grazing angle/distance (STRAT pod shroud, pyramid slab at night) | 2 | S |
| 23 | Carpet has no AA (roads dash, lots jag at distance); flat blue-grey road bands by day; solid bars at night | 2 | S |
| 46 | Halos only on random lamp pixels (sampling-driven), none on Sphere/pod/lots; Blender faint lift | 2 | S |
| 9 | Day horizon flat white band, neutral haze; lightFor hard-codes, constant hemi colours | 2 | M |
| 49 | README lacks loop 14; G2 asserts only the ring tile in tourTiles; no image-level viewer-vs-Blender parity check | 2 | S |
| 47 | Sphere reads as a pastel striped ball; near-field lot dots are flat slabs | 1 | M |
| 12 | Flat PBR factors, no material variation; one occupancy for every facade | 1 | L |
