# Loop 28 (P4 rider: street edges)

Teacher objective: streets need edges and parking lots need bays; bare lots need grain.
Acceptance: pavements on the hero streets, open at junctions, never on a road or through a building; bay lines beside the real parked cars; lamp light continuous across tile borders; G3 holds.

Student:
- `geo/pavement.py`: raised strips (2 m wide, 15 cm kerb) from the measured road lines, lit by the tile's lamp texture.
- Bay lines next to every parked car that has a neighbour (`geo/props.py stall_rows`).
- One lamp list for the whole city (`geo/ground.py cell_lamps`): the light pools no longer jump at tile borders.
- Ground grain near the camera in both renderers.

Decision: REVERT. Gate G3 failed in the live test: 271 draw calls (limit 250) and 12.13 MB start load (limit 12). The pavements were a mesh and a draw call of their own in every hero tile. First run of the evaluation was also void (timeouts from another job on the machine). Loop 29 brings the street edges back inside the ground mesh.
