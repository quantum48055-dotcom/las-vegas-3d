# Loop 18 — facade styles: walls, glass and window grids per building type, both renderers (#4 day buildings, #3 beige slabs)

## Teacher
Inputs: loop 17 KEEP 71. Buildings read as flat white massing by day (3) and as beige slabs at night in the viewer (3).

**Objective:** one data-driven style table (data/facade.json styles: wall, glass, window size, bay × floor, blank share, occupancy) drives
every building in three.js and Cycles through the same facade function.

## Acceptance checks
1. Window / lit / cool parity stays ≤ 2 % for a styled facade (open 0.7, blank 0.35): Blender nodes vs numpy, and GLSL at run time vs numpy.
2. Touching roof levels of one building share a style; the 14 published towers use the style data/landmarks.json names.
3. Day views show distinct materials and window grids in both renderers; night viewer towers no longer collapse to one flat tone.
4. No window noise inside a wall (flat seed varying); gates pass; budget holds.

## Student
geo/buildings.py (assign_styles, UVs scaled to the style's real cells), web/facade.glsl + main.js applyFacade, blender/facade_nodes.py (style ramps),
eval/facade_ref.py, parity on a styled case; the glslang facade proxy is retired (the browser runs the shader now); ground bake 2x faster.

## Evaluator / Decide
Separate evaluator subagent: 72 (geo 22, day 11, night 10, web 16, code 13). It caught a real style mismatch between the renderers (Blender colour ramp table steps), fixed at the start of loop 19. KEEP: 72 > 71.
