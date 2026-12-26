// Facade function. Mirror of blender/facade_nodes.py and eval/facade_ref.py; parameters from data/facade.json
// (delivered to the viewer inside tiles/manifest.json -> facade). eval/glsl_runtime.py runs it in a real browser.
uniform float uBayW;      // bay_w_m
uniform float uFloorH;    // floor_h_m
uniform float uWinW;      // window_w_m
uniform float uWinH;      // window_h_m
uniform float uSill;      // sill_m
uniform float uHashKu;    // hash_ku
uniform float uHashSeed;  // hash_seed
uniform float uHashK2;    // hash_k2
uniform float uCoolShare; // cool_share
uniform float uOpenW;     // open_w: window share of the bay at open = 1
uniform float uOpenH;     // open_h
uniform float uOpenSill;  // open_sill

// 2-D sine-free hash (loop 10) so GPU, Cycles and numpy agree (data/facade.json _hash):
// a = fract(pu*k), b = fract(pv*k); d = a*(b+k2) + b*(a+k2) + a*(a+k2); h = fract((a+b+2d)*(a+d)).
float lv_hash(vec2 cell, float seed) {
  vec2 pc = cell + seed * uHashSeed;
  float a = fract(pc.x * uHashKu);
  float b = fract(pc.y * uHashKu);
  float d = a * (b + uHashK2) + b * (a + uHashK2) + a * (a + uHashK2);
  return fract((a + b + 2.0 * d) * (a + d));
}

// Window rectangle of a style (loop 18): (width, height, sill) between the base window (open 0) and nearly the whole cell (1).
vec3 lv_window(float open) {
  return vec3(uWinW + (uOpenW * uBayW - uWinW) * open, uWinH + (uOpenH * uFloorH - uWinH) * open, uSill + (uOpenSill * uFloorH - uSill) * open);
}

uniform vec4 uRoom;      // level_min, level_span, curtain_share, curtain_part
uniform vec3 uRoom2;     // curtain_dim, frame_m, transom

// Brightness of the room behind pane coordinate x (0..1) of a cell (loop 27): steady numbers linear in the cell, equal in every renderer.
float lv_level(vec2 cell, float seed, float x) {
  vec2 q = fract((cell + seed * uHashSeed) * uHashKu);
  float r1 = fract(q.x * 7.31 + q.y * 5.17), r2 = fract(q.x * 3.73 + q.y * 9.13);
  float drawn = step(r2, uRoom.z) * step(0.5 - uRoom.w, abs(x - 0.5));
  return (uRoom.x + uRoom.y * r1) * mix(1.0, uRoom2.x, drawn);
}

// Share of a point not covered by window bars; f = filter width in metres (tiny = hard edge).
float lv_frame(vec2 p, vec3 w, float mull, vec2 f) {
  float q = p.x * mull, keep = 1.0;
  if (mull >= 0.5) keep *= clamp((abs(q - floor(q + 0.5)) * w.x / mull - uRoom2.y) / f.x + 0.5, 0.0, 1.0);
  if (mull >= 1.5) keep *= clamp((abs(p.y - uRoom2.z) * w.y - uRoom2.y) / f.y + 0.5, 0.0, 1.0);
  return keep;
}

uniform vec4 uShop;      // shop_occ, shop_level, shop_mull, goods_low
uniform vec4 uGoods2;    // shelf thickness, half width of an item, its least height and the span above it, all in parts of a compartment
uniform vec3 uGoods;     // goods_top (share of the pane's height), columns, rows per pane height

// Shopfronts (loop 31): 1 where a street-level cell is a shop. st.w = share of the ground-floor cells that are shops.
float lv_shop(vec2 cell, float seed, float share) {
  vec2 q = fract((cell + seed * uHashSeed) * uHashKu);
  return step(abs(cell.y), 0.5) * step(fract(q.x * 5.31 + q.y * 8.77) + 1e-4, share);
}

uniform vec4 uAwning;    // share of the shops with an awning, its lower and upper edge above the floor (m), width of a stripe (m)

// Awnings over shopfronts (loop 45). (1 where the cloth is, colour number 0..1 of the shop, 1 on its light stripes); fy = filter width.
vec3 lv_awning(vec2 uvm, float seed, float share, float fy) {
  vec2 cellSize = vec2(uBayW, uFloorH), cell = floor(uvm / cellSize), q = fract((cell + seed * uHashSeed) * uHashKu);
  float y = fract(uvm.y / uFloorH) * uFloorH, hue = fract(floor(cell.x / 4.0) * 0.382 + seed * 37.13);
  float on = lv_shop(cell, seed, share) * step(fract(q.x * 2.71 + q.y * 7.97), uAwning.x);
  float cloth = clamp((min(y + 0.5 * fy, uAwning.z) - max(y - 0.5 * fy, uAwning.y)) / fy, 0.0, 1.0);
  return vec3(on * cloth, hue, step(fract(hue * 5.3), 0.5) * step(fract(uvm.x / (2.0 * uAwning.w)), 0.5));
}

// What stands in a shop window (loops 41, 43): shelves with items of their own height and brightness up to goods_top, the lit back wall behind. p in the pane 0..1.
float lv_goods(vec2 cell, float seed, vec2 p) {
  vec2 q = fract((cell + seed * uHashSeed) * uHashKu), g = floor(p * uGoods.yz), f = fract(p * uGoods.yz);
  float r = fract(fract(q.x * 6.17 + q.y * 4.43) + g.x * 0.618 + g.y * 0.377);
  float item = step(abs(f.x - 0.5), uGoods2.y) * step(f.y, uGoods2.z + uGoods2.w * r), shelf = step(f.y, uGoods2.x);
  float k = mix(mix(1.0, mix(uShop.w, 1.0, fract(r * 7.31)), item), uShop.w, shelf);
  return mix(1.0, k, step(p.y, uGoods.x));
}

// Colour of the goods (loop 49): (goods 0 / 1, colour number 0..1), the same items as lv_goods.
vec2 lv_dye(vec2 uvm, float seed, float share) {
  vec2 cellSize = vec2(uBayW, uFloorH), cell = floor(uvm / cellSize), local = fract(uvm / cellSize) * cellSize;
  vec3 w = lv_window(1.0);
  vec2 p = vec2((local.x - (uBayW - w.x) * 0.5) / w.x, (local.y - w.z) / w.y);
  vec2 q = fract((cell + seed * uHashSeed) * uHashKu), g = floor(p * uGoods.yz), f = fract(p * uGoods.yz);
  float r = fract(fract(q.x * 6.17 + q.y * 4.43) + g.x * 0.618 + g.y * 0.377);
  float item = step(abs(f.x - 0.5), uGoods2.y) * step(f.y, uGoods2.z + uGoods2.w * r) * step(uGoods2.x, f.y) * step(p.y, uGoods.x) * step(0.0, p.y);
  return vec2(item * lv_shop(cell, seed, share), fract(r * 11.3));
}

// uvm: facade UV in shader metres (TEXCOORD_0); seed: byte / 255; st = (open, blank, mull, shop share). Returns (window, lit level, cool level).
vec3 lv_facade(vec2 uvm, float seed, float occupancy, vec4 st) {
  vec2 cellSize = vec2(uBayW, uFloorH), cell = floor(uvm / cellSize);
  float shop = lv_shop(cell, seed, st.w);
  st.xyz = mix(st.xyz, vec3(1.0, 0.0, uShop.z), shop);
  occupancy = mix(occupancy, uShop.x * step(1e-5, occupancy), shop);
  vec2 local = fract(uvm / cellSize) * cellSize;
  vec3 w = lv_window(st.x);
  float halfGap = (uBayW - w.x) * 0.5;
  float inU = step(halfGap, local.x) * step(local.x, uBayW - halfGap);
  float inV = step(w.z, local.y) * step(local.y, w.z + w.y);
  vec2 p = vec2((local.x - halfGap) / w.x, (local.y - w.z) / w.y);
  float h = lv_hash(cell, seed);
  float win = inU * inV * step(st.y, fract(h * 17.0)) * step(0.5, lv_frame(p, w, st.z, vec2(1e-5))) * (1.0 - step(0.5, lv_awning(uvm, seed, st.w, 1e-4).x));
  float lit = win * step(h, occupancy) * lv_level(cell, seed, p.x) * mix(1.0, uShop.y * lv_goods(cell, seed, p), shop);
  float cool = lit * step(h, occupancy * uCoolShare);
  return vec3(win, lit, cool);
}

uniform vec4 uRelief;    // reveal_m, reveal_shade, ledge_m, ledge_shade

// Painted relief of a wall (loop 34): the shadow of the reveal along the top of every window, a dark joint at every floor.
float lv_relief(vec2 uvm, float seed, vec4 st) {
  vec2 cellSize = vec2(uBayW, uFloorH), local = fract(uvm / cellSize) * cellSize;
  float under = step(0.5, lv_awning(vec2(uvm.x, uvm.y + 0.5 * (uAwning.z - uAwning.y)), seed, st.w, 1e-4).x);  // the shade it throws
  if (lv_awning(uvm, seed, st.w, 1e-4).x > 0.5) return 1.0;
  st.x = mix(st.x, 1.0, lv_shop(floor(uvm / cellSize), seed, st.w));
  vec3 w = lv_window(st.x);
  float top = w.z + w.y, inU = step(abs(local.x - uBayW * 0.5), w.x * 0.5);
  float reveal = inU * step(top - uRelief.x, local.y) * step(local.y, top), joint = step(local.y, uRelief.z);
  return mix(1.0, uRelief.y, max(reveal, under)) * mix(1.0, uRelief.w, joint * (1.0 - max(reveal, under)));
}

// Viewer-only filtered variant (loop 11, #37): same cells, hash and lit decision as lv_facade, but the window
// box is integrated over the pixel footprint (fwidth) instead of hard step() edges, and when a bay or floor
// shrinks toward ~1 px the result fades to its cell mean (window share, occupancy, cool share) so distant
// facades do not alias or shimmer. Cycles needs no filter (it supersamples), so parity stays on lv_facade.
float lv_box(float x, float a, float b, float w) {
  // fraction of [x - w/2, x + w/2] inside [a, b]
  return clamp((min(x + 0.5 * w, b) - max(x - 0.5 * w, a)) / w, 0.0, 1.0);
}

// (lit, cool) share of a block of 2^k x 2^k cells.
vec2 lv_block(vec2 uvm, float seed, float occupancy, float k) {
  float size = exp2(k), h = lv_hash(floor(uvm / (vec2(uBayW, uFloorH) * size)), seed + 0.0371 * k), a = 1.0 / size;
  return vec2(mix(occupancy, step(h, occupancy), a), mix(occupancy * uCoolShare, step(h, occupancy * uCoolShare), a));
}

vec3 lv_facade_aa(vec2 uvm, float seed, float occupancy, vec4 st) {
  vec2 cellSize = vec2(uBayW, uFloorH);
  float shop = lv_shop(floor(uvm / cellSize), seed, st.w), shine = mix(1.0, uShop.y, shop);
  st.xyz = mix(st.xyz, vec3(1.0, 0.0, uShop.z), shop);
  occupancy = mix(occupancy, uShop.x * step(1e-5, occupancy), shop);
  vec2 fw = max(fwidth(uvm), vec2(1e-4));
  vec2 local = fract(uvm / cellSize) * cellSize;
  vec3 w = lv_window(st.x);
  float halfGap = (uBayW - w.x) * 0.5;
  float h = lv_hash(floor(uvm / cellSize), seed);
  float win = lv_box(local.x, halfGap, uBayW - halfGap, fw.x) * lv_box(local.y, w.z, w.z + w.y, fw.y) * step(st.y, fract(h * 17.0));
  vec2 p = vec2((local.x - halfGap) / w.x, (local.y - w.z) / w.y);
  win *= lv_frame(p, w, st.z, fw) * (1.0 - lv_awning(uvm, seed, st.w, fw.y).x);
  float goodsMean = 1.0 - uGoods.x * (1.0 - uShop.w) * (uGoods2.x + uGoods2.y * (uGoods2.z + 0.5 * uGoods2.w - uGoods2.x));  // shelf + half of 2 x half width x mean height
  shine *= mix(1.0, mix(lv_goods(floor(uvm / cellSize), seed, p), goodsMean, smoothstep(0.08, 0.3, max(fw.x, fw.y))), shop);
  vec3 near = win * vec3(1.0, vec2(step(h, occupancy), step(h, occupancy * uCoolShare)) * lv_level(floor(uvm / cellSize), seed, p.x) * shine);
  float bars = (1.0 - step(0.5, st.z) * 2.0 * uRoom2.y * st.z / w.x) * (1.0 - step(1.5, st.z) * 2.0 * uRoom2.y / w.y);
  float share = (w.x / uBayW) * (w.y / uFloorH) * (1.0 - st.y) * bars * (1.0 - shop * uAwning.x * max(0.0, w.z + w.y - uAwning.y) / w.y);
  float level = (uRoom.x + 0.5 * uRoom.y) * (1.0 - uRoom.z * 2.0 * uRoom.w * (1.0 - uRoom2.x));  // average room
  vec3 mean = vec3(share, share * occupancy, share * occupancy * uCoolShare);
  // Windows under a pixel (loop 22): blocks of 2^k cells stand in for them. A block that averages n windows keeps the spread such an
  // average has, 1 / sqrt(n), so far towers sparkle as in a path tracer instead of turning into flat slabs. The mean stays exact.
  float foot = max(fw.x / uBayW, fw.y / uFloorH), lod = log2(max(foot / 0.6, 1.0)), k = floor(lod);
  vec2 lit = mix(lv_block(uvm, seed, occupancy, k), lv_block(uvm, seed, occupancy, k + 1.0), lod - k);
  mean.yz = share * level * mix(1.0, uShop.y * goodsMean, shop) * lit;
  float f = smoothstep(0.4, 0.8, foot);
  return mix(near, mean, f);
}
