# Loop 46 (P6: films, stills and the L4 notebook)

Teacher objective: the spec wants a Cycles night flyover, a second clip, hero stills, and a Colab L4 notebook for the final renders.
Acceptance: `eval/film_check.py` passes: a 10 s night flyover along the viewer's own tour and an 8 s pull-back to the whole valley, every frame there and whole, no two neighbours equal, no jumps; six stills at 1920 x 1080, none dark, none burnt out; traffic, neon, Sphere and water show move. `scripts/finals.sh` runs from start to end in its tiny setting; the notebook resumes after a disconnect.

Student:
- `data/cinematic.json`, `blender/cinematic.py` (clips, stills; resumable by frame), `eval/film_check.py`; `set_led_time`, `set_neon_time`. CPU previews in `state/films/`.
- `scripts/finals.sh`, `colab/render_l4.ipynb`; short README, `CHANGELOG.md`, `ref/notes.md`.
- `web/sky.js`: shadow bias in metres, so cars, people and eaves throw their shade; Red Rock panorama with rock to stand on.
NEEDS-YOU: run the notebook on an L4 (nobody else can start it).
