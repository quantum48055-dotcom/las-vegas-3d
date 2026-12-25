# Loop 27 (P4, rooms behind the windows)

Teacher objective: lit windows read as rooms, not as blank cards: bars, different brightness, curtains; the same pane by pane in both renderers.
Acceptance: window / lit / cool parity <= 2 % counting brightness (difference > 0.02) in GLSL and Cycles nodes; far towers keep the same mean; the control panel can be folded away.

Student:
- `lv_level`, `lv_frame` in `web/facade.glsl`, mirrored in `blender/facade_nodes.py` and `eval/facade_ref.py`: mullions and a transom per style (`mull`), room brightness 0.4 to 1.7, curtains in 40 % of the rooms. Room numbers are linear in the cell, so 32-bit floats agree everywhere.
- Control panel folds; six labelled views; both covered by `eval/ui_check.cjs`.
