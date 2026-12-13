# Loop 09 — landmark massing: Sphere, observation wheel, lattice tower replica, pyramid (#5)

## Teacher
Inputs: STATE.json (loop 9, last_kept 36, hint: OSM absent; #23 carpet remainder S, #3 window lights M,
#5 landmark massing M), loops.csv (loops 6–8 KEEP, no gate failures, no reverts), PENALTIES.md.
OSM extracts still absent (no data/osm/raw/*.osm.json.gz on main, nothing in /mnt/project-files/uploads/).
#3 window lights only has one facade to light today (the STRAT pod), so the Teacher takes #5 first: the four
procedural landmarks (P2 items that need no OSM footprint) give the corridor scale and give P4 more facades
to light. Resort towers stay blocked on OSM footprints; the canopy needs the OSM Fremont centreline.

**Objective:** model the Sphere, the observation wheel, the lattice tower replica and the pyramid at
architectural-massing fidelity, data-driven from data/landmarks.json (profiles + a wheel spec), emitted in the
hero tiles that hold them, and checked by a new `strip_south` check camera.

## Acceptance checks
1. Every built landmark's measured top above its DEM base (from the shipped GLBs) is within ±3 % of
   landmarks.json height_m; 5 landmarks built (was 1).
2. Each new tile ≤ 2 MB; G3 budget holds (initial ≤ 12 MB, draw calls, tris).
3. Outward-facing geometry: new primitives (box beams, cabins, rim torus, square lathe) have outward face
   normals (≥ 99 % of non-degenerate triangles).
4. Blender preview of `strip_south` shows all four new landmarks (preview_checks visibility, contrast ≥ 6 at
   ≥ 2 of 3 heights); scored cameras unchanged; G1–G4 pass.

## Student
- geo/landmarks.py: lathe gains `segments` / `rotation_deg` (square sections, flat-shaded at ≤ 8 segments);
  new wheel_meshes (rim torus, hub, 56 cable spokes, 28 cabins, one-sided A-frame) + box_between, uv_sphere,
  merge_parts, wheel_frame. Box winding fixed to outward during the loop.
- data/landmarks.json: profiles for sphere (truncated sphere), pyramid (square, sides axis-aligned),
  lattice_tower_replica (four-sided tapering silhouette with two decks); wheel spec for high_roller;
  materials led_shell, lattice_bronze, wheel_white. Every estimate is marked in profile_note.
- data/aoi.json: + hero tiles h_1_0, h_0_-1, h_0_-2, h_-1_-6.
- data/cameras.json: + `strip_south` check camera (radius_m 6000); blender/preview.py passes radius_m.
- eval/run_eval.py preview_checks: a landmark is required visible only in cameras whose frame and tile
  radius contain it; every built landmark must be seen in at least one checked frame (`unseen_landmarks`).

## Evaluator / Decide
Separate evaluator subagent (artifacts + rubric only). Score 37 (geo 7, day 9, night 4, web 4, code 13), gates
G1–G4 pass (G2 static). Acceptance 1 ✓, 2 ✓, 3 ✓, 4 ✓ (weak: visibility ring falls inside large landmarks, #33).
Day/night/web unchanged: no scored camera or tour frames the new landmarks yet. After scoring: pyramid on a dark
glass material (#32), cameras.json `check_landmarks` flag replaces the hard-coded camera id (#34 part), README
section on landmark specs (#28 part); eval re-run green, not re-scored. KEEP: gates pass, 37 > 36.
