// Shared shader parameter mapping (loop 14): data/*.json keys -> GLSL uniforms. Used by web/main.js and by the
// runtime GLSL parity page (eval/glsl_runtime.mjs), so the parity test feeds the shaders exactly what the viewer feeds them.
export const FACADE_UNIFORMS = { bay_w_m: 'uBayW', floor_h_m: 'uFloorH', window_w_m: 'uWinW', window_h_m: 'uWinH', sill_m: 'uSill',
  hash_ku: 'uHashKu', hash_seed: 'uHashSeed', hash_k2: 'uHashK2', cool_share: 'uCoolShare',
  open_w: 'uOpenW', open_h: 'uOpenH', open_sill: 'uOpenSill' };

// The rooms behind the windows (loop 27): data/facade.json -> the packed uniforms of web/facade.glsl.
export const roomUniforms = (f) => ({ uRoom: [f.level_min, f.level_span, f.curtain_share, f.curtain_part], uRoom2: [f.curtain_dim, f.frame_m, f.transom], uShop: [f.shop_occ, f.shop_level, f.shop_mull, f.goods_low], uGoods: [f.goods_top, f.goods_columns, f.goods_rows], uGoods2: f.goods_item, uAwning: f.awning, uRelief: [f.reveal_m, f.reveal_shade, f.ledge_m, f.ledge_shade] });

// data/neon.json -> the two vec4 uniforms of web/neon.glsl (loop 26).
export const neonUniforms = (n) => ({ uNeonBulb: [n.bulb_every_m, n.bulb_r_m, n.ribbon_m, n.chase_low], uNeonMove: [n.chase_m, n.chase_speed, n.wave_m, n.wave_speed] });

export const LED_UNIFORMS = { k1: 'uLedK1', q1: 'uLedQ1', w1: 'uLedW1', k2: 'uLedK2', q2: 'uLedQ2', w2: 'uLedW2', p2: 'uLedP2', base: 'uLedBase' };
