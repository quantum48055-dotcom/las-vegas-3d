# Loop 12 — tile streaming by view and distance (#7) + rider #40 pyramid planar face u

## Teacher
Inputs: STATE.json (loop 12, last_kept 43, hint: #7 streaming + rider #40), loops.csv (loops 9–11 KEEP, no gate
failures, no reverts), PENALTIES.md (#4 OSM buildings 12 pts still BLOCKED: no data/osm/raw/*.osm.json.gz on main,
nothing in /mnt/project-files/uploads/; #7 streaming 8 pts is the top unblocked web item). P5 item pulled forward
(P1 blocked on OSM). LOD crossfade stays out of scope (no LOD1/LOD2 tiles exist yet to fade between).

**Objective:** stream tiles by view and distance instead of loading every tile up front: data/streaming.json →
manifest.streaming; per-tile world bbox in the manifest; web/stream.js (pure functions: box distance, conservative
frustum test, wanted set, step with hysteresis, in-flight cap and LRU eviction) shared by main.js and a Node test.
Rider (S): #40 pyramid flat faces get planar u per face (u along the face's own base edge, whole bays), so window
columns stay vertical instead of fanning to the apex.

## Acceptance checks
1. eval/stream_check.mjs (web/stream.js in Node, ground truth by web/hotspots.js projectPoint, an independent
   code path): for every camera in cameras.json and every hotspot fly-to view, each hero tile with a box corner in
   frame and within load_m is in the start set; ring always loaded.
2. Tour simulation (60 s at 30 fps, update every update_s, load latency from tile bytes, max_inflight): every tile
   the tour sees gets loaded; visible-but-not-resident tile frames (pop-in) ≤ 5 % of visible tile frames.
3. LRU stress (max_resident 2): evictable resident count never exceeds max(cap, wanted); evictions happen; no
   reload within 1 s of an unload (no thrash); identical results on a second run (deterministic).
4. #40: every pyramid face's base edge spans a whole number of bays and u is constant along vertical lines
   in each face (apex vertex u = face start + half its span), checked in eval/run_eval.py from the built GLB.
5. G1–G4 pass; G3 initial load now counts only the start camera's tile set (from stream_check) and drops;
   day_aerial/west_skyline previews within 2 LSB mean of best; node --check on every web/*.js.

## Student
- data/streaming.json, per-tile bbox (geo/build_tiles.py tile_stats), web/stream.js, main.js streaming + settleTiles + window.__stream,
  probe.js tour settle, eval/stream_check.mjs, run_eval stream_check + G3 start set + flat_facade_check, README.
- #40: geo/landmarks.py planar_face_u for flat facade parts.

## Evaluator / Decide
Separate evaluator subagent (artifacts + rubric only). Score 46 (geo 7, day 9, night 7, web 10, code 13), gates G1–G4 pass
(G2 static). Acceptance 1–5 ✓. KEEP: 46 > 43. Code commit c8a2203. New #44 (settle by count, failed tiles never retry; settle
part fixed after scoring, not re-scored), #45 (stream_check harness limits).
