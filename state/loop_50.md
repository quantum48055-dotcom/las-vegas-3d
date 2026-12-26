# Loop 50 (release)

Teacher objective: a release anybody can open, with the small faults the last evaluator saw at street junctions put right and films that show the city as it is now.
Acceptance: full evaluation passes from a clean build; both films and all stills come from this build; the two zip files open and run; README and notes say what is true.

Student:
- `geo/roads.py`: lane marks end at the stop line, none runs through a crosswalk. `geo/ground.py clear_lamps`: street lamps stand on the pavement, not on the asphalt of a junction.
- `geo/pavement.py`: the ground rises to the back of a pavement; before, Cycles looked under it and showed a bright strip the viewer did not have.
- `geo/props.py clear_cars`: a car parked at an angle keeps clear of the lane too.
- `web/main.js`: the shade under a car stays with the car when the sun is low (it slid up to four metres away); the glow threshold looks at the brightest channel and takes only
  what is above it, as Blender's glare does: tail lamps now light the back of a car red.
- Films and stills rendered again with the evening light of loop 49.
- Tried and left out: a second, sharper reflection for the low fountain jets on the lake (no closer to Cycles).
