# Loop 42 (P6: streets and true tower tops)

Teacher objective: largest open deductions are tower heights / road alignment (1), bare sand (1) and the street_day camera (0.5 + 0.25): no crossing, pale patch at the feet, wrong lamps.
Acceptance: every published tower within 3 % of its height as built; crossings at the measured junctions, none on pavements or overlapping; street_day match under 12; tests for the error screen, zoom keys and reduced motion.

Student:
- `geo/buildings.py crown_of`: the top roof level keeps its lidar height and gets a set-back crown up to the published height.
- `eval/run_eval.py`: `height_check` measures the built tops, `road_check` the shipped road lines (moved onto the asphalt), points under trees and roofs left out and counted.
- `geo/roads.py crossings`: zebra bars and stop lines at the first free place before a junction; `geo/props.py weed_rows`: shrubs on bare ground.
- `geo/ground.py road_wear`: bright concrete inside the measured roadway is grey with wear.
- `web/props.js`: lamps keep their colour under the car's paint; `geo/prop_shapes.py`: the dark under a car.
- `eval/ui_check.cjs`: + / - keys, reduced motion, error screen with a second try. Panel hides during a panorama, short place names.
