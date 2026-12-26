# Loop 44 (P6: night flyover film)

Teacher objective: no film yet; the spec wants a Cycles night flyover of the Strip.
Acceptance: `blender/cinematic.py` renders a clip along the viewer's own tour, resumable by frame, traffic, LED surfaces and water show moving; the CPU preview plays for 10 s; every frame is whole, no two neighbours are equal, no jumps (`eval/film_check.py`).

Student:
- `data/cinematic.json`, `blender/cinematic.py`, `eval/film_check.py`; `blender/props.py add_props` takes a path of cameras.
