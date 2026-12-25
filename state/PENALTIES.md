# PENALTIES — Loop 16 evaluation

Score **68/100** (geo 21, day 10, night 10, web 14, code 13). Gates G1–G4 pass (G2 live). Separate evaluator subagent.

| # | item | pts | effort |
|---|---|---|---|
| 1 | No panos; hotspot occlusion, smooth fly-to, tour scrub, in-browser click tests missing | 6 | L |
| 2 | No LOD1/LOD2 or crossfade; tour never unloads | 4 | L |
| 3 | No neon tubes, chasers or light trails; LED on Sphere only | 4 | L |
| 4 | Viewer strip_night: distant facades collapse to beige slabs, unlike Blender; same on STRAT pod shroud | 3 | S |
| 5 | Day buildings flat white/grey: no windows, glass, roof detail, material variation | 3 | M |
| 6 | Landmarks mostly generic blocks; wheel, lattice tower, STRAT shaft unlit at night | 3 | M |
| 7 | Hard corridor edge: checkerboard and dashed roads by day, lamp dots vs soft pools at night | 2 | L |
| 8 | Viewer day differs from Blender: grey sky, near-black shaded faces, browner ground; Blender ground too cool | 2 | S |
| 9 | preview_checks fails (ground_warm: Blender day light too blue); no image-level viewer-vs-Blender parity check | 2 | S |
| 10 | Night pools read as blurry blobs; street level lacks visible lamps and road detail; oversized windows | 1 | M |
| 11 | Coverage check circular (lidar vs lidar); median height error 4.6 % | 1 | M |
| 12 | Frame time/hitches unmeasured; 9.65 MB initial load; thrash events in stress run | 1 | M |
