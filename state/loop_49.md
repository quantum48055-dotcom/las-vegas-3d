# Loop 49 (P7 hill-climb 3: colour in the shop windows and in the glass)

Teacher objective: the goods in the lit shop windows are grey blocks; at street level the shops are what one looks at.
Acceptance: goods have colours, the same item the same colour in the viewer, in numpy and in Cycles (parity tests); far away the mean light is unchanged.

Student:
- `lv_dye` in `web/facade.glsl`, its mirror in `blender/facade_nodes.py` and `eval/facade_ref.py`; `data/facade.json goods_colors`; `eval/glsl_runtime.py` case `dye`.
- `blender/props.py paint_material`: at night lane marks and zebra stripes catch the street light in Cycles too (they were dark bars).
- `data/lighting.json` golden: a shade darker, less blue in the zenith, thinner haze: empty lots read as sand and not as snow, the valley stays clear to the mountains.
- `web/zones.js lv_vault`: window glass beside the covered street mirrors the canopy's moving light bands, found by following the ray to the vault.
