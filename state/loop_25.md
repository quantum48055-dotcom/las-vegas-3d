# Loop 25 (checkpoint; viewer controls and tour)

Teacher re-plan (scores: geo 24/25, day 13/15, night 16/20, web 17/25, code 13/15): the web part has the most to win, then night.
- 25 to 26: tour, fly-to, click tests, performance numbers. 27 to 31: night (neon edges and bulbs, roofs and streets, skyline glow). 32 to 34: facades and street detail.
- 35 to 41: web speed (start load, LOD, phone budget). 42 to 46: Cycles 360 panoramas, stills and flyover, linked to the hotspots. 47 to 49 hill-climb, 50 release.

Teacher objective for this loop: guided night flyover, smooth fly-to, and proof by real clicks.
Acceptance: `eval/ui_check.cjs` passes (marker, card, fly-to glides and arrives, slider, tour play / pause / scrub, keys, orbit, places, phone layout, crossfade in between); tour stays clear of buildings and streams with under 5 % pop.

Student: `geo/tour.py`, `web/tod.js tourView / flightView`, new control panel, markers fade behind buildings, `eval/ui_check.cjs`.
Found on the way: lit windows differed between the renderers for about half of all panes, because 16-bit quantisation moved the hash seed. The hash now uses the seed's byte value; panes match one to one.
