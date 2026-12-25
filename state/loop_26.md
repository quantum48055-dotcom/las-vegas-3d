# Loop 26 (P4, neon)

Teacher objective: the Strip at night needs its own light: neon on the towers and coloured light on their walls, original and data-driven, the same in both renderers.
Acceptance: one pattern function in GLSL, Cycles nodes and numpy (mismatch <= 1 %); about two thirds of the resort towers lit, deterministic; night frames clip <= 0.5 %; G4 clean (plain light only); match holds.

Student:
- `geo/neon.py`: ribbons along roof edges and tower corners, per building one of three programs (steady tube, chasing bulbs, slow colour wave) and nine colours.
- `web/neon.glsl`, `blender/neon_nodes.py`, `eval/neon_ref.py`, tested in both parity checks.
- Wall washes: eight tints, brightest at the base, index in COLOR_0.a.
- Night grade: deeper sky, more contrast, dimmer far valley with single lights.
