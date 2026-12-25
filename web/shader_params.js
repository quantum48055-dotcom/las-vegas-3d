// Shared shader parameter mapping (loop 14): data/*.json keys -> GLSL uniforms / #defines. Used by web/main.js and by the
// runtime GLSL parity page (eval/glsl_runtime.mjs), so the parity test feeds the shaders exactly what the viewer feeds them.
export function carpetDefines(cp, fp) {
  const f = (v) => (Number.isInteger(v) ? v.toFixed(1) : String(v));
  const out = [];
  for (const [k, v] of Object.entries(cp)) {
    if (k.startsWith('_')) continue;
    const K = 'CP_' + k.toUpperCase();
    if (k === 'centre_en') { out.push(`#define CP_CENTRE_E ${f(v[0])}`, `#define CP_CENTRE_N ${f(v[1])}`); }
    else if (Array.isArray(v)) out.push(`#define ${K} vec3(${v.map(f).join(', ')})`);
    else out.push(`#define ${K} ${f(v)}`);
  }
  out.push(`#define CP_HASH_KU ${f(fp.hash_ku)}`, `#define CP_HASH_KV ${f(fp.hash_kv)}`, `#define CP_HASH_K2 ${f(fp.hash_k2)}`);
  return out.join('\n') + '\n';
}

export const FACADE_UNIFORMS = { bay_w_m: 'uBayW', floor_h_m: 'uFloorH', window_w_m: 'uWinW', window_h_m: 'uWinH', sill_m: 'uSill',
  hash_ku: 'uHashKu', hash_seed: 'uHashSeed', hash_k2: 'uHashK2', cool_share: 'uCoolShare',
  open_w: 'uOpenW', open_h: 'uOpenH', open_sill: 'uOpenSill' };

export const LED_UNIFORMS = { k1: 'uLedK1', q1: 'uLedQ1', w1: 'uLedW1', k2: 'uLedK2', q2: 'uLedQ2', w2: 'uLedW2', p2: 'uLedP2', base: 'uLedBase' };
