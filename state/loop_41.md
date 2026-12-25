# Loop 41 (P4: shop windows and the water show)

Teacher objective: shop windows are flat bright panels; the jets are identical straight columns.
Acceptance: rows of goods in lit shop windows in both renderers with zero facade mismatches; jets swing and open into plumes, viewer = Blender to 1e-9; both visible in night_street / canopy_night and lake_night.

Student:
- `lv_goods` in `web/facade.glsl`, `blender/facade_nodes.py`, `eval/facade_ref.py`; `data/facade.json goods_*`.
- `lean` per group in `data/fountain.json`, `jetLean` / `lean()` in both renderers, plume shape and broken-up water.
