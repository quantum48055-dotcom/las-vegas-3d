# Loop 11 — hotspot cards for the 5 built landmarks (#6, first half) + riders #36, #37

## Teacher
Inputs: STATE.json (loop 11, last_kept 39, hint: #6 hotspot cards first half + S fixes #36, #37), loops.csv
(loops 8–10 KEEP, no gate failures, no reverts), PENALTIES.md (#4 OSM buildings 12 pts still BLOCKED: no
data/osm/raw/*.osm.json.gz on main, nothing in /mnt/project-files/uploads/; #6 hotspots/panos 9 pts is the top
unblocked item). P5 item pulled forward (P1 blocked on OSM); panos stay P6, so this loop builds the cards, the
fly-to views and the pano slot only.

**Objective:** hotspot cards in the viewer for the 5 built landmarks (STRAT, Sphere, wheel, lattice tower replica,
pyramid): data/hotspots.json (view framing + original one-line blurb) → manifest.hotspots (label from
landmarks.json, anchor over the measured top, fly-to camera) → clickable markers, a hotspot list, a card with
facts and a "Fly here" view, and a pano slot wired to config.json panos (empty until P6).
Riders (S): #36 pod window shear (one reference perimeter per smooth facade part, whole bays) and #37 viewer
window edges filtered with fwidth, fading to the mean when a bay is under ~2 px.

## Acceptance checks
1. manifest.hotspots has exactly the 5 built landmarks, labels equal landmarks.json, each anchor 0–30 m above the
   landmark's measured top; eval/hotspot_check.mjs (web/hotspots.js run in Node) projects each landmark (base and
   top) through its own fly-to camera: both inside the 640×360 frame with ≥ 5 % margin, landmark ≥ 25 % of frame
   height, camera above ground.
2. Viewer wiring: markers, list, card, fly-to and pano slot wired in main.js / index.html; node --check passes on
   every web/*.js; G4 automated scan clean (no brand terms in web/ source, labels only via the manifest).
3. #36: every ring of the STRAT pod facade part spans the same u length, a whole number of bays; night_street pod
   region (x 295–345, y 65–125) still shows ≥ 15 warm window blobs, no new clipping.
4. #37: facade.glsl gains lv_facade_aa (fwidth box filter + fade to mean); compiles through glslang with the
   injection main.js uses, broken copy fails; Blender numeric parity of lv_facade unchanged (mismatch ≤ 1 %).
5. G1–G4 pass; G3 within budget; day previews within 2 LSB mean of best.
