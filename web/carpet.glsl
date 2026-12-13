// City carpet (P1, loop 6). Mirror of blender/carpet_nodes.py and eval/carpet_ref.py; parameters from
// data/carpet.json (manifest.carpet) arrive as CP_* #defines that web/main.js prepends, hash constants
// from data/facade.json as CP_HASH_*. e/n = world east/north metres, h = scene y (elevation - datum).
float cp_hash(vec2 cell, float seed) {
  float q = fract(cell.x * CP_HASH_KU + cell.y * CP_HASH_KV + seed);
  return fract(q * (q + CP_HASH_K2));
}
// 1 where x lies within w/2 of a multiple of p (GLSL step(edge, x) is x >= edge, so 1 - step = d < w/2).
float cp_line(float x, float p, float w) {
  float d = abs(fract(x / p + 0.5) - 0.5) * p;
  return 1.0 - step(w * 0.5, d);
}
// Streetlamps (loop 7): lamp_m squares centred inset in from both road edges, every spacing m along the road.
float cp_lamp(float across, float along, float p, float w, float spacing) {
  float d = abs(fract(across / p + 0.5) - 0.5) * p;
  float edge = 1.0 - step(CP_LAMP_M * 0.5, abs(d - (w * 0.5 - CP_LAMP_INSET_M)));
  return edge * cp_line(along, spacing, CP_LAMP_M);
}
struct Carpet { float urban; float arterial; float road; float built; float tone; float lot; float lamp; };
Carpet lv_carpet(float e, float n, float h) {
  Carpet c;
  float de = e - CP_CENTRE_E, dn = n - CP_CENTRE_N;
  float r = sqrt(de * de + dn * dn);
  float ur = clamp((CP_RADIUS_ZERO_M - r) / (CP_RADIUS_ZERO_M - CP_RADIUS_FULL_M), 0.0, 1.0);
  float uh = clamp((CP_HEIGHT_ZERO_M - h) / (CP_HEIGHT_ZERO_M - CP_HEIGHT_FULL_M), 0.0, 1.0);
  c.urban = ur * uh;
  float art = max(cp_line(e, CP_ARTERIAL_PERIOD_M, CP_ARTERIAL_WIDTH_M), cp_line(n, CP_ARTERIAL_PERIOD_M, CP_ARTERIAL_WIDTH_M));
  float col = max(cp_line(e, CP_COLLECTOR_PERIOD_M, CP_COLLECTOR_WIDTH_M), cp_line(n, CP_COLLECTOR_PERIOD_M, CP_COLLECTOR_WIDTH_M));
  c.arterial = art * (1.0 - step(c.urban, CP_ARTERIAL_MIN_URBAN));   // urban > min
  col *= 1.0 - step(c.urban, CP_COLLECTOR_MIN_URBAN);
  c.road = max(c.arterial, col);
  vec2 blk = floor(vec2(e, n) / CP_BLOCK_M);
  c.built = (1.0 - step(c.urban * CP_BUILT_SCALE, cp_hash(blk, CP_SEED_BLOCK))) * (1.0 - c.road);  // hash < urban*scale
  c.tone = cp_hash(blk, CP_SEED_TONE);
  vec2 lot = floor(vec2(e, n) / CP_LOT_M);
  float span = (CP_LOT_M - CP_LOT_DOT_M) * CP_LOT_JITTER;
  vec2 ctr = CP_LOT_M * 0.5 + (vec2(cp_hash(lot, CP_SEED_JX), cp_hash(lot, CP_SEED_JY)) - 0.5) * span;
  vec2 dl = abs((vec2(e, n) - lot * CP_LOT_M) - ctr);
  float dot_ = (1.0 - step(CP_LOT_DOT_M * 0.5, dl.x)) * (1.0 - step(CP_LOT_DOT_M * 0.5, dl.y));
  float frac = CP_LOT_LIT_FRAC * ((1.0 - CP_LOT_DENSITY_VAR) + 2.0 * CP_LOT_DENSITY_VAR * c.tone);
  c.lot = c.built * dot_ * (1.0 - step(frac, cp_hash(lot, CP_SEED_LOT)));
  float la = max(cp_lamp(e, n, CP_ARTERIAL_PERIOD_M, CP_ARTERIAL_WIDTH_M, CP_ARTERIAL_LAMP_SPACING_M),
                 cp_lamp(n, e, CP_ARTERIAL_PERIOD_M, CP_ARTERIAL_WIDTH_M, CP_ARTERIAL_LAMP_SPACING_M));
  float lc = max(cp_lamp(e, n, CP_COLLECTOR_PERIOD_M, CP_COLLECTOR_WIDTH_M, CP_COLLECTOR_LAMP_SPACING_M),
                 cp_lamp(n, e, CP_COLLECTOR_PERIOD_M, CP_COLLECTOR_WIDTH_M, CP_COLLECTOR_LAMP_SPACING_M));
  la *= 1.0 - step(c.urban, CP_ARTERIAL_MIN_URBAN);
  lc *= (1.0 - step(c.urban, CP_COLLECTOR_MIN_URBAN)) * (1.0 - c.arterial);
  c.lamp = max(la, lc);
  return c;
}
vec3 lv_carpet_albedo(Carpet c) {
  vec3 roof = mix(CP_ROOF_A, CP_ROOF_B, c.tone);
  return mix(mix(CP_DESERT_COLOR, roof, c.built), CP_ASPHALT, c.road);
}
vec3 lv_carpet_glow(Carpet c, float scale) {
  float street = c.road * CP_COLLECTOR_WASH + c.arterial * (CP_ARTERIAL_WASH - CP_COLLECTOR_WASH) + c.lamp * CP_LAMP_STRENGTH;
  return (CP_STREET_LIGHT * street + CP_LOT_LIGHT * (c.lot * CP_LOT_STRENGTH)) * scale;
}
