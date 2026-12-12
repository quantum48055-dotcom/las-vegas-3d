// Window-grid facade function. Mirror of blender/facade_nodes.py; parameters from data/facade.json
// (delivered to the viewer inside tiles/manifest.json -> facade). Parity is checked by eval/run_eval.py.
uniform float uBayW;      // bay_w_m
uniform float uFloorH;    // floor_h_m
uniform float uWinW;      // window_w_m
uniform float uWinH;      // window_h_m
uniform float uSill;      // sill_m
uniform float uHashKu;    // hash_ku
uniform float uHashKv;    // hash_kv
uniform float uHashK2;    // hash_k2

// Sine-free hash so GPU, Cycles and numpy agree: p = fract(cu*ku + cv*kv + seed); h = fract(p*(p+k2)).
float lv_hash(vec2 cell, float seed) {
  float q = fract(cell.x * uHashKu + cell.y * uHashKv + seed);
  return fract(q * (q + uHashK2));
}

// uvm: facade UV in metres (TEXCOORD_0); seed: COLOR_0.r. Returns (window, lit).
vec2 lv_facade(vec2 uvm, float seed, float occupancy) {
  vec2 cellSize = vec2(uBayW, uFloorH);
  vec2 local = fract(uvm / cellSize) * cellSize;
  float halfGap = (uBayW - uWinW) * 0.5;
  float inU = step(halfGap, local.x) * step(local.x, uBayW - halfGap);
  float inV = step(uSill, local.y) * step(local.y, uSill + uWinH);
  float win = inU * inV;
  vec2 cell = floor(uvm / cellSize);
  float lit = win * step(lv_hash(cell, seed), occupancy);
  return vec2(win, lit);
}
