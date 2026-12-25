# Loop 32 (P4/P2 rider: life on the street, real rooftop plant)

Teacher objective: streets and the canopy are empty of people, and rooftop units stand at random points although the lidar shows the real ones.
Acceptance: props check passes (nothing off the ground, inside a building or off a roof); start load <= 12 MB, draw calls <= 250; canopy_night match improves.

Student:
- `geo/props.py people_rows`: standing figures on the pavements, dense along the Boulevard, and 420 under the canopy; prototype in `geo/prop_shapes.py person`.
- `geo/props.py roof_rows`: rooftop plant from the relief in the lidar surface codes (position, size, heading, height) instead of random points.
- `web/zones.js`: a long light source fades with the distance, not its square, as in Cycles.
