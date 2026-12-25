# Loop 28 (P4 rider: street edges)

Teacher objective: streets need edges and parking lots need bays; bare lots need grain.
Acceptance: pavements on the hero streets, open at junctions, never on a road or through a building; bay lines beside the real parked cars; lamp light continuous across tile borders; G3 holds.

Student:
- `geo/pavement.py`: raised strips (2 m wide, 15 cm kerb) from the measured road lines, lit by the tile's lamp texture.
- Bay lines next to every parked car that has a neighbour (`geo/props.py stall_rows`).
- One lamp list for the whole city (`geo/ground.py cell_lamps`): the light pools no longer jump at tile borders.
- Ground grain near the camera in both renderers.
