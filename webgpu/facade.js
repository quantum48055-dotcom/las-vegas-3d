// The facade, LED and neon functions as WGSL (WebGPU version): the same maths as web/facade.glsl, web/led.glsl and web/neon.glsl, checked against
// the numpy references by eval/webgpu_parity.py. What never changes at run time (data/facade.json, led.json, neon.json) is written into the shader as constants.
const f = (v) => { const s = String(Number(v)); return /[.e]/.test(s) ? s : `${s}.0`; };
const vec = (a) => `vec${a.length}f(${a.map(f).join(', ')})`;
const list = (type, rows) => `array<${type}, ${rows.length}>(${rows.join(', ')})`;

export function facadeWGSL(fp, washes, washH) {
  return `
const F_BAY = ${f(fp.bay_w_m)}; const F_FLOOR = ${f(fp.floor_h_m)}; const F_WINW = ${f(fp.window_w_m)}; const F_WINH = ${f(fp.window_h_m)}; const F_SILL = ${f(fp.sill_m)};
const F_KU = ${f(fp.hash_ku)}; const F_KS = ${f(fp.hash_seed)}; const F_K2 = ${f(fp.hash_k2)}; const F_COOL = ${f(fp.cool_share)};
const F_OPENW = ${f(fp.open_w)}; const F_OPENH = ${f(fp.open_h)}; const F_OPENS = ${f(fp.open_sill)};
const F_ROOM = ${vec([fp.level_min, fp.level_span, fp.curtain_share, fp.curtain_part])}; const F_ROOM2 = ${vec([fp.curtain_dim, fp.frame_m, fp.transom])};
const F_SHOP = ${vec([fp.shop_occ, fp.shop_level, fp.shop_mull, fp.goods_low])}; const F_GOODS = ${vec([fp.goods_top, fp.goods_columns, fp.goods_rows])}; const F_GOODS2 = ${vec(fp.goods_item)};
const F_AWN = ${vec(fp.awning)}; const F_RELIEF = ${vec([fp.reveal_m, fp.reveal_shade, fp.ledge_m, fp.ledge_shade])};
const F_WARM = ${vec(fp.window_warm)}; const F_COOLC = ${vec(fp.window_cool)}; const F_CELL = vec2f(F_BAY, F_FLOOR);
const F_WALLS = ${list('vec3f', fp.styles.map((s) => vec(s.wall)))};
const F_GLASS = ${list('vec3f', fp.styles.map((s) => vec(s.glass)))};
const F_PAR = ${list('vec4f', fp.styles.map((s) => vec([s.open, s.blank, s.mull, s.occ])))};
const F_SHARE = ${list('f32', fp.styles.map((s) => f(s.shop)))};
const F_AWNCOL = ${list('vec3f', fp.awning_colors.map(vec))};
const F_DYE = ${list('vec3f', fp.goods_colors.map(vec))};
const F_WASH = ${list('vec3f', washes.map(vec))};
const F_WASHH = ${f(washH)};

fn lv_hash(cell: vec2f, seed: f32) -> f32 {
  let pc = cell + seed * F_KS; let a = fract(pc.x * F_KU); let b = fract(pc.y * F_KU);
  let d = a * (b + F_K2) + b * (a + F_K2) + a * (a + F_K2);
  return fract((a + b + 2.0 * d) * (a + d));
}
fn lv_q(cell: vec2f, seed: f32) -> vec2f { return fract((cell + seed * F_KS) * F_KU); }
fn lv_window(open: f32) -> vec3f {
  return vec3f(F_WINW + (F_OPENW * F_BAY - F_WINW) * open, F_WINH + (F_OPENH * F_FLOOR - F_WINH) * open, F_SILL + (F_OPENS * F_FLOOR - F_SILL) * open);
}
fn lv_level(q: vec2f, x: f32) -> f32 {
  let r1 = fract(q.x * 7.31 + q.y * 5.17); let r2 = fract(q.x * 3.73 + q.y * 9.13);
  let drawn = step(r2, F_ROOM.z) * step(0.5 - F_ROOM.w, abs(x - 0.5));
  return (F_ROOM.x + F_ROOM.y * r1) * mix(1.0, F_ROOM2.x, drawn);
}
fn lv_frame(p: vec2f, w: vec3f, mull: f32, fw: vec2f) -> f32 {
  let q = p.x * mull; var keep = 1.0;
  if (mull >= 0.5) { keep *= clamp((abs(q - floor(q + 0.5)) * w.x / mull - F_ROOM2.y) / fw.x + 0.5, 0.0, 1.0); }
  if (mull >= 1.5) { keep *= clamp((abs(p.y - F_ROOM2.z) * w.y - F_ROOM2.y) / fw.y + 0.5, 0.0, 1.0); }
  return keep;
}
fn lv_shop(cell: vec2f, q: vec2f, share: f32) -> f32 { return step(abs(cell.y), 0.5) * step(fract(q.x * 5.31 + q.y * 8.77) + 1e-4, share); }
fn lv_awning(uvm: vec2f, seed: f32, share: f32, fy: f32) -> vec3f {
  let cell = floor(uvm / F_CELL); let q = lv_q(cell, seed);
  let y = fract(uvm.y / F_FLOOR) * F_FLOOR; let hue = fract(floor(cell.x / 4.0) * 0.382 + seed * 37.13);
  let on = lv_shop(cell, q, share) * step(fract(q.x * 2.71 + q.y * 7.97), F_AWN.x);
  let cloth = clamp((min(y + 0.5 * fy, F_AWN.z) - max(y - 0.5 * fy, F_AWN.y)) / fy, 0.0, 1.0);
  return vec3f(on * cloth, hue, step(fract(hue * 5.3), 0.5) * step(fract(uvm.x / (2.0 * F_AWN.w)), 0.5));
}
fn lv_item(q: vec2f, p: vec2f) -> vec3f {  // (item, shelf, its number 0..1) of a shop window
  let g = floor(p * F_GOODS.yz); let fr = fract(p * F_GOODS.yz);
  let r = fract(fract(q.x * 6.17 + q.y * 4.43) + g.x * 0.618 + g.y * 0.377);
  return vec3f(step(abs(fr.x - 0.5), F_GOODS2.y) * step(fr.y, F_GOODS2.z + F_GOODS2.w * r), step(fr.y, F_GOODS2.x), r);
}
fn lv_goods(q: vec2f, p: vec2f) -> f32 {
  let i = lv_item(q, p);
  let k = mix(mix(1.0, mix(F_SHOP.w, 1.0, fract(i.z * 7.31)), i.x), F_SHOP.w, i.y);
  return mix(1.0, k, step(p.y, F_GOODS.x));
}
fn lv_dye(uvm: vec2f, seed: f32, share: f32) -> vec2f {  // colour of the goods: (goods 0 / 1, colour number 0..1)
  let cell = floor(uvm / F_CELL); let q = lv_q(cell, seed); let local = fract(uvm / F_CELL) * F_CELL; let w = lv_window(1.0);
  let p = vec2f((local.x - (F_BAY - w.x) * 0.5) / w.x, (local.y - w.z) / w.y); let i = lv_item(q, p);
  return vec2f(i.x * step(F_GOODS2.x, fract(p.y * F_GOODS.z)) * step(p.y, F_GOODS.x) * step(0.0, p.y) * lv_shop(cell, q, share), fract(i.z * 11.3));
}
fn lv_facade(uvm: vec2f, seed: f32, occupancy: f32, style: vec4f) -> vec3f {  // unfiltered: the function Blender and numpy hold, for the parity test
  let cell = floor(uvm / F_CELL); let q = lv_q(cell, seed); let shop = lv_shop(cell, q, style.w);
  let st = mix(style.xyz, vec3f(1.0, 0.0, F_SHOP.z), shop); let occ = mix(occupancy, F_SHOP.x * step(1e-5, occupancy), shop);
  let local = fract(uvm / F_CELL) * F_CELL; let w = lv_window(st.x); let gap = (F_BAY - w.x) * 0.5;
  let inside = step(gap, local.x) * step(local.x, F_BAY - gap) * step(w.z, local.y) * step(local.y, w.z + w.y);
  let p = vec2f((local.x - gap) / w.x, (local.y - w.z) / w.y); let h = lv_hash(cell, seed);
  let win = inside * step(st.y, fract(h * 17.0)) * step(0.5, lv_frame(p, w, st.z, vec2f(1e-5))) * (1.0 - step(0.5, lv_awning(uvm, seed, style.w, 1e-4).x));
  let lit = win * step(h, occ) * lv_level(q, p.x) * mix(1.0, F_SHOP.y * lv_goods(q, p), shop);
  return vec3f(win, lit, lit * step(h, occ * F_COOL));
}
fn lv_box(x: f32, a: f32, b: f32, w: f32) -> f32 { return clamp((min(x + 0.5 * w, b) - max(x - 0.5 * w, a)) / w, 0.0, 1.0); }
fn lv_block(uvm: vec2f, seed: f32, occ: f32, k: f32) -> vec2f {
  let size = exp2(k); let h = lv_hash(floor(uvm / (F_CELL * size)), seed + 0.0371 * k); let a = 1.0 / size;
  return vec2f(mix(occ, step(h, occ), a), mix(occ * F_COOL, step(h, occ * F_COOL), a));
}
// Filtered over the pixel: near, single windows with their rooms; under about two pixels a bay, blocks of windows; the mean stays exact.
fn lv_facade_aa(uvm: vec2f, fwIn: vec2f, seed: f32, occupancy: f32, style: vec4f) -> vec3f {
  let fw = max(fwIn, vec2f(1e-4)); let cell = floor(uvm / F_CELL); let q = lv_q(cell, seed); let shop = lv_shop(cell, q, style.w);
  let st = mix(style.xyz, vec3f(1.0, 0.0, F_SHOP.z), shop); let occ = mix(occupancy, F_SHOP.x * step(1e-5, occupancy), shop);
  let w = lv_window(st.x); let gap = (F_BAY - w.x) * 0.5; let foot = max(fw.x / F_BAY, fw.y / F_FLOOR);
  let mean_goods = 1.0 - F_GOODS.x * (1.0 - F_SHOP.w) * (F_GOODS2.x + F_GOODS2.y * (F_GOODS2.z + 0.5 * F_GOODS2.w - F_GOODS2.x));
  var near = vec3f(0.0); var far = vec3f(0.0); let t = smoothstep(0.4, 0.8, foot);
  if (t < 1.0) {
    let local = fract(uvm / F_CELL) * F_CELL; let h = lv_hash(cell, seed); let p = vec2f((local.x - gap) / w.x, (local.y - w.z) / w.y);
    var win = lv_box(local.x, gap, F_BAY - gap, fw.x) * lv_box(local.y, w.z, w.z + w.y, fw.y) * step(st.y, fract(h * 17.0));
    win *= lv_frame(p, w, st.z, fw) * (1.0 - lv_awning(uvm, seed, style.w, fw.y).x);
    let shine = mix(1.0, F_SHOP.y * mix(lv_goods(q, p), mean_goods, smoothstep(0.08, 0.3, max(fw.x, fw.y))), shop);
    near = win * vec3f(1.0, vec2f(step(h, occ), step(h, occ * F_COOL)) * lv_level(q, p.x) * shine);
  }
  if (t > 0.0) {
    let bars = (1.0 - step(0.5, st.z) * 2.0 * F_ROOM2.y * st.z / w.x) * (1.0 - step(1.5, st.z) * 2.0 * F_ROOM2.y / w.y);
    let share = (w.x / F_BAY) * (w.y / F_FLOOR) * (1.0 - st.y) * bars * (1.0 - shop * F_AWN.x * max(0.0, w.z + w.y - F_AWN.y) / w.y);
    let level = (F_ROOM.x + 0.5 * F_ROOM.y) * (1.0 - F_ROOM.z * 2.0 * F_ROOM.w * (1.0 - F_ROOM2.x));
    let lod = log2(max(foot / 0.6, 1.0)); let k = floor(lod);
    far = vec3f(share, share * level * mix(1.0, F_SHOP.y * mean_goods, shop) * mix(lv_block(uvm, seed, occ, k), lv_block(uvm, seed, occ, k + 1.0), lod - k));
  }
  return mix(near, far, t);
}
fn lv_relief(uvm: vec2f, seed: f32, style: vec4f) -> f32 {
  let cell = floor(uvm / F_CELL); let local = fract(uvm / F_CELL) * F_CELL;
  let under = step(0.5, lv_awning(vec2f(uvm.x, uvm.y + 0.5 * (F_AWN.z - F_AWN.y)), seed, style.w, 1e-4).x);
  if (lv_awning(uvm, seed, style.w, 1e-4).x > 0.5) { return 1.0; }
  let w = lv_window(mix(style.x, 1.0, lv_shop(cell, lv_q(cell, seed), style.w)));
  let top = w.z + w.y; let inU = step(abs(local.x - F_BAY * 0.5), w.x * 0.5);
  let reveal = inU * step(top - F_RELIEF.x, local.y) * step(local.y, top); let joint = step(local.y, F_RELIEF.z);
  return mix(1.0, F_RELIEF.y, max(reveal, under)) * mix(1.0, F_RELIEF.w, joint * (1.0 - max(reveal, under)));
}
`;
}

// Everything a wall pixel needs in one call: column 0 = colour + share of glass, column 1 = light it gives off (windows, washed walls).
export const WALL_WGSL = `
fn lv_wall(uvm: vec2f, fw: vec2f, seed: f32, wall: f32, style: f32, washNo: f32, occ: f32, glow: f32, wash: f32) -> mat4x4f {
  let s = i32(style); let par = F_PAR[s]; let st = vec4f(par.xyz, F_SHARE[s]); let fine = max(fw.x, fw.y);
  let on = step(0.5, wall); let base = F_WALLS[s];
  if (on < 0.5) { return mat4x4f(vec4f(base, 0.0), vec4f(0.0), vec4f(0.0), vec4f(0.0)); }
  let win = lv_facade_aa(uvm, fw, seed, occ * par.w, st);
  var col = mix(base, F_GLASS[s], win.x); var tint = vec3f(1.0);
  if (fine < 0.3) {
    col *= mix(1.0, lv_relief(uvm, seed, st), 1.0 - smoothstep(0.05, 0.25, fine));
    let dye = lv_dye(uvm, seed, st.w);
    tint = mix(vec3f(1.0), F_DYE[i32(dye.y * ${'${DYES}'}.0)], dye.x * (1.0 - smoothstep(0.08, 0.3, fine)));
  }
  let aw = lv_awning(uvm, seed, st.w, max(fw.y, 1e-4));
  col = mix(col, mix(F_AWNCOL[i32(aw.y * ${'${AWNS}'}.0)], F_AWNCOL[0], aw.z), aw.x);
  let light = glow * ((win.y - win.z) * F_WARM + win.z * F_COOLC) * tint + wash * F_WASH[i32(washNo)] * base * (1.0 - win.x) * exp(-max(uvm.y, 0.0) / F_WASHH);
  return mat4x4f(vec4f(col, win.x), vec4f(light, 0.0), vec4f(0.0), vec4f(0.0));
}`;
export const wallWGSL = (fp) => WALL_WGSL.replace('${DYES}', fp.goods_colors.length).replace('${AWNS}', fp.awning_colors.length);

// Landmark parts with windows but no style: windows on whatever colour the part has.
export const PANES_WGSL = `
fn lv_panes(uvm: vec2f, fw: vec2f, seed: f32, wall: f32, occ: f32, glow: f32) -> vec4f {
  if (wall < 0.5) { return vec4f(0.0); }
  let win = lv_facade_aa(uvm, fw, seed, occ, vec4f(0.0));
  return vec4f(glow * ((win.y - win.z) * F_WARM + win.z * F_COOLC), win.x);
}`;

export const ledWGSL = (p) => `
fn lv_led(a: f32, z: f32, t: f32) -> vec3f {
  let s1 = 0.5 + 0.5 * sin(6.283185307 * (${f(p.k1)} * a + ${f(p.q1)} * z) + ${f(p.w1)} * t);
  let s2 = 0.5 + 0.5 * sin(6.283185307 * (${f(p.k2)} * a - ${f(p.q2)} * z) + ${f(p.w2)} * t + ${f(p.p2)});
  return mix(${vec(p.color_a)}, ${vec(p.color_b)}, s1) * (${f(p.base)} + (1.0 - ${f(p.base)}) * s2 * s2);
}`;

export const neonWGSL = (n) => `
fn lv_neon(q: vec2f, col: vec3f, prog: f32, t: f32) -> vec3f {
  let d = vec2f((fract(q.x / ${f(n.bulb_every_m)}) - 0.5) * ${f(n.bulb_every_m)}, (q.y - 0.5) * ${f(n.ribbon_m)});
  let bulb = step(length(d), ${f(n.bulb_r_m)}) * mix(${f(n.chase_low)}, 1.0, step(fract(q.x / ${f(n.chase_m)} - t * ${f(n.chase_speed)}), 0.5)) * 1.8;
  let w = 0.5 + 0.5 * sin(6.2831853 * (q.x / ${f(n.wave_m)}) - t * ${f(n.wave_speed)});
  return select(select(mix(col, col.gbr, w), col * bulb, prog < 0.75), col, prog < 0.25);
}`;
