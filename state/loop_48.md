# Loop 48 (P7 hill-climb 2: corners, seams, towers measured twice)

Teacher objective: streets end without a kerb at every junction; rows of tiny lights glint along ground tile seams; the tower heights are only compared with themselves.
Acceptance: pavement and kerb run round the corners in street_day; no dotted seams in golden_strip; the tops of the published towers in the raw laser data, taken before any building was made, lie at most 3 % (middle tower) from the built ones; budgets hold.

Student:
- `geo/pavement.py corners`: curved pavement from strip to strip at each junction.
- `geo/terrain.py overlap`: ground tiles overlap by 20 cm.
- `geo/tower_tops.py` -> `data/lidar/tower_tops.json`; `height_check` reports the difference per tower.
