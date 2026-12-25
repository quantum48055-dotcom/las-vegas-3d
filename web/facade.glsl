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

// Viewer-only filtered variant (loop 11, #37): same cells, hash and lit decision as lv_facade, but the window
// box is integrated over the pixel footprint (fwidth) instead of hard step() edges, and when a bay or floor
// shrinks toward ~1 px the result fades to its cell mean (window share, occupancy, cool share) so distant
// facades do not alias or shimmer. Cycles needs no filter (it supersamples), so parity stays on lv_facade.
float lv_box(float x, float a, float b, float w) {
  // fraction of [x - w/2, x + w/2] inside [a, b]
  return clamp((min(x + 0.5 * w, b) - max(x - 0.5 * w, a)) / w, 0.0, 1.0);
}

vec3 lv_facade_aa(vec2 uvm, float seed, float occupancy) {
  vec2 cellSize = vec2(uBayW, uFloorH);
  vec2 fw = max(fwidth(uvm), vec2(1e-4));
  vec2 local = fract(uvm / cellSize) * cellSize;
  float halfGap = (uBayW - uWinW) * 0.5;
  float win = lv_box(local.x, halfGap, uBayW - halfGap, fw.x) * lv_box(local.y, uSill, uSill + uWinH, fw.y);
  float h = lv_hash(floor(uvm / cellSize), seed);
  vec3 near = win * vec3(1.0, step(h, occupancy), step(h, occupancy * uCoolShare));
  float share = (uWinW / uBayW) * (uWinH / uFloorH);
  vec3 mean = vec3(share, share * occupancy, share * occupancy * uCoolShare);
  float f = smoothstep(0.5, 1.0, max(fw.x / uBayW, fw.y / uFloorH));
  return mix(near, mean, f);
}
