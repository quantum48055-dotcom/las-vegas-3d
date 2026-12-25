# Loop 19 (P2, landmarks)

Teacher objective: landmarks should read as themselves by day and night, and every fly-to view should actually show its landmark.
Acceptance: all 7 landmark heights within 3 %, hotspot_check pass, every fly-to view sees its landmark past the real buildings, G1 to G4 pass.

Student:
- `geo/landmark_parts.py` (new): open lattice tower, Fremont canopy barrel vault (axis from the lidar roof strip, LED underside), 1959 welcome sign shape (no lettering).
- LED rim on the observation wheel, floodlit STRAT shaft, red beacons; `glow_*` materials scaled by the preset's `landmark_glow`.
- `geo/hotspots.py`: fly-to views search the nearest azimuth and camera height with a clear line of sight past lidar buildings; the canopy view stands under the vault.
- Fixes: all-black towers in the viewer (facade meshes now found by material name), Blender facade style lookup off by half a step.

Visual IP check (G4): canopy and wheel light patterns are original generative colour bands; the sign carries no text or logo.
