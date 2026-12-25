# Loop 16 — real ground: streets, lots, lawns, water and streetlights from lidar surface codes (#8, #10)

## Teacher
Inputs: loop 15 KEEP 64. Top buildable penalty: the procedural street grid does not match the real streets (4) and the flat ground carpet (2).
The lidar surface codes from loop 15 hold the real street layout at 1 m.

**Objective:** every hero tile's ground shows the real surface by day and light pools under streetlights on the real roads by night, in
both renderers, from one bake.

## Acceptance checks
1. All 133 hero tiles carry an albedo and a glow texture; tile ≤ 2 MB, initial load ≤ 12 MB, G2 live with no errors.
2. The Boulevard, I-15 ramps, golf course and the fountain lake are recognisable in strip_south / day_aerial in both renderers.
3. Night: lamps follow the streets; clipped pixels ≤ 0.5 %.
4. Bake is deterministic; provenance in ASSETS.md; G4 scan accepts only the two baked image families.

## Evaluator / Decide
Separate evaluator subagent: 68 (geo 21, day 10, night 10, web 14, code 13). Acceptance 1–4 pass. preview_checks ground_warm fails (Blender day light too blue) → loop 21. KEEP: 68 > 64.
