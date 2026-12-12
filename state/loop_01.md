# Loop 01 — P0 Foundation

**Objective:** create the repo layout, `scripts/bootstrap.sh`, state files and the evaluation harness, so that
clean clone → bootstrap → build → eval runs green.

## Acceptance checks
1. `bash scripts/bootstrap.sh` finishes in < 5 min and writes `state/versions.json` (Blender, geo stack, gltf-transform recorded).
2. `python3 -m geo.build_tiles` builds the fixture tile into `web/tiles/` + `manifest.json`; a second run rebuilds 0 tiles (content-hash cache).
3. `python3 blender/preview.py` renders the 3 fixed cameras at 640×360 with no traceback.
4. `python3 eval/run_eval.py --loop 1` exits 0 and writes `state/metrics.json` with G1–G4, facade parity, determinism and auto sub-scores.
5. A fresh clone of main passes checks 1–4.

## Notes
- Layout files that belong to later phases (terrain, roads, buildings, panos, cinematic …) are created in their phase, not as empty stubs.
- Tiles are a single placeholder `fixture_origin` ground quad (harness fixture); real tiles start Loop 2–3.
