# PENALTIES — Loop 28 evaluation

Loop 28: gate G3 failed (271 draw calls, 12.13 MB start load), REVERT. Last kept: loop 27, 90 (geo 24, day 13, night 18, web 22, code 13)

| # | item | pts | effort |
|---|---|---|---|
| 1 | Pavements cost a draw call per tile: merge them into the ground mesh | 5 | S |
| 2 | Start load over 12 MB: shrink props (bay lines) and textures | 5 | S |
| 3 | README does not cover loops 26-27 | 1 | S |
| 4 | No 360 panos | 2 | L |
| 5 | Lamp glare blows out on the road; straight seam between light tiles | 0.5 | S |
| 6 | match fails: canopy_night 12.6 | 1 | M |
| 7 | Plain boxes with pale flat roofs, little relief by day | 1 | M |
| 8 | Large empty lots smooth; no kerbs, pavements, stall lines | 1 | M |
| 9 | No real-GPU frame time; stress run 12 thrash events, 2.59 % pop | 1 | M |
| 10 | Median height error 4.6 %; 88.9 % of road length on asphalt | 1 | M |
| 11 | Neon weaker in the viewer at strip_night; no long light trails | 0.5 | M |
| 12 | Distant towers uniform white speckle | 0.5 | M |
| 13 | canopy_night: bare walls and floor, no shopfronts, broken ribs | 0.5 | M |
