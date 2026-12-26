# Loop 45 (P6: films and stills)

Teacher objective: no film yet; the spec wants a Cycles night flyover, a second clip and hero stills.
Acceptance: `eval/film_check.py` passes: a 10 s night flyover along the viewer's own tour and an 8 s pull-back to the whole valley, every frame there and whole, no two neighbours equal, no jumps; six stills at 1920 x 1080, none dark, none burnt out. Traffic, neon, Sphere and water show move.

Student:
- `data/cinematic.json`, `blender/cinematic.py` (clips, stills; resumable by frame), `eval/film_check.py`; `set_led_time`, `set_neon_time`; `blender/props.py add_props` takes a path of cameras.
