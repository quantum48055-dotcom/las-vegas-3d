// Window-grid facade function. Mirror of blender/facade_nodes.py; parameters from data/facade.json
// (delivered to the viewer inside tiles/manifest.json -> facade). Parity is checked by eval/run_eval.py.
uniform float uBayW;      // bay_w_m
uniform float uFloorH;    // floor_h_m
uniform float uWinW;      // window_w_m
uniform float uWinH;      // window_h_m
uniform float uSill;      // sill_m
uniform float uHashKu;    // hash_ku
uniform float uHashSeed;  // hash_seed
uniform float uHashK2;    // hash_k2
uniform float uCoolShare; // cool_share

// 2-D sine-free hash (loop 10) so GPU, Cycles and numpy agree (data/facade.json _hash):
// a = fract(pu*k), b = fract(pv*k); d = a*(b+k2) + b*(a+k2) + a*(a+k2); h = fract((a+b+2d)*(a+d)).
float lv_hash(vec2 cell, float seed) {
  vec2 pc = cell + seed * uHashSeed;
  float a = fract(pc.x * uHashKu);
  float b = fract(pc.y * uHashKu);
  float d = a * (b + uHashK2) + b * (a + uHashK2) + a * (a + uHashK2);
  return fract((a + b + 2.0 * d) * (a + d));
}

// uvm: facade UV in metres (TEXCOORD_0); seed: COLOR_0.r. Returns (window, lit, cool).
vec3 lv_facade(vec2 uvm, float seed, float occupancy) {
  vec2 cellSize = vec2(uBayW, uFloorH);
  vec2 local = fract(uvm / cellSize) * cellSize;
  float halfGap = (uBayW - uWinW) * 0.5;
  float inU = step(halfGap, local.x) * step(local.x, uBayW - halfGap);
  float inV = step(uSill, local.y) * step(local.y, uSill + uWinH);
  float win = inU * inV;
  vec2 cell = floor(uvm / cellSize);
  float h = lv_hash(cell, seed);
  float lit = win * step(h, occupancy);
  float cool = lit * step(h, occupancy * uCoolShare);
  return vec3(win, lit, cool);
}
