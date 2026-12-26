# Loop 49 (P7 hill-climb 3: colour in shop windows and glass; the work of loop 48, repaired)

Teacher objective: the goods in the lit shop windows are grey blocks; at street level the shops are what one looks at.
Acceptance: goods have colours, the same item the same colour in the viewer, in numpy and in Cycles (parity tests); far away the mean light is unchanged.

Also back from loop 48, which was undone: pavements round the corners (now also along the through side of T junctions, with a gutter one can see), overlapping ground tiles, `geo/tower_tops.py`.

Student:
- `lv_dye` in `web/facade.glsl`, its mirror in `blender/facade_nodes.py` and `eval/facade_ref.py`; `data/facade.json goods_colors`; `eval/glsl_runtime.py` case `dye`.
- `blender/props.py paint_material`: at night lane marks and zebra stripes catch the street light in Cycles too (they were dark bars).
- `data/lighting.json` golden: a shade darker, less blue in the zenith, thinner haze: empty lots read as sand and not as snow, the valley stays clear to the mountains.
- `web/zones.js lv_vault`: window glass beside the covered street mirrors the canopy's moving light bands, found by following the ray to the vault.
- `geo/props.py clear_cars`: the laser survey caught the traffic of that day as parked cars; 24,000 of 85,000 stood in a lane where our traffic drives, across a street, or inside another car. They are gone, and the props test now looks for parked cars in traffic lanes.
- `geo/pavement.py noses, crossings`: medians end in a round kerb, the inside of a junction is plain asphalt, no trees stand in its middle.
