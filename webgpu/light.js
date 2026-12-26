// Light of the hybrid version: Blender (blender/bake_light.py, blender/bake_mirrors.py) has worked out how sky, sunlit walls, neon, screens and lit
// windows light every street and wall for midday, golden hour and night; the shaders look it up here and blend the two nearest states with the time slider.
// The direct sun and its shadows stay live. Outside the baked corridor the maths of the first viewer (openness map, light zones) takes over.
import * as THREE from 'three/webgpu';
import { wgsl, wgslFn, texture, texture3D, sampler, uniform, uniformArray, positionWorld, normalWorld, cameraPosition, vec3, vec4, float, mix, max, reflect } from 'three/tsl';
import { imageData, imageTexture } from './files.js';

const ZONES = 3, P = 252;  // P: picture elements of one brick or ground sheet side
export const sky = {
  zenith: uniform(new THREE.Vector3()), horizon: uniform(new THREE.Vector3()), glowColor: uniform(new THREE.Vector3()), sunDir: uniform(new THREE.Vector3(0, 1, 0)),
  glow: uniform(0), falloff: uniform(5), disc: uniform(0), cube: uniformArray(Array.from({ length: 6 }, () => new THREE.Vector3()), 'vec3'),
};
export const baked = { mixA: uniform(new THREE.Vector4(1, 0, 0, 0)), mixB: uniform(new THREE.Vector4(0, 0, 0, 0)), on: uniform(1) };  // (weight, state, peak of the volume, peak of the ground)
const open = { rect: uniform(new THREE.Vector4()), street: uniform(new THREE.Vector4()), light: uniform(new THREE.Vector4()), bounce: uniform(1) };
const zoneA = uniformArray(Array.from({ length: ZONES }, () => new THREE.Vector4(0, -1e6, 0, 1)), 'vec4'), zoneB = uniformArray(Array.from({ length: ZONES }, () => new THREE.Vector4(0, -1e6, 0, 0)), 'vec4');
const zoneC = uniformArray(Array.from({ length: ZONES }, () => new THREE.Vector4()), 'vec4');

export const SKY = wgsl(`
fn lv_sky(d: vec3f, zenith: vec3f, horizon: vec3f, glowColor: vec3f, sunDir: vec3f, glow: f32, falloff: f32) -> vec3f {
  let s = max(dot(d, sunDir), 0.0);
  return mix(zenith, horizon, pow(1.0 - max(d.y, 0.0), falloff)) + glowColor * glow * (0.25 * pow(s, 6.0) + pow(s, 48.0)) * smoothstep(-0.05, 0.05, d.y);
}`);
export const skyColor = wgslFn('fn lv_skyc(d: vec3f, zenith: vec3f, horizon: vec3f, glowColor: vec3f, sunDir: vec3f, glow: f32, falloff: f32) -> vec3f { return lv_sky(d, zenith, horizon, glowColor, sunDir, glow, falloff); }', [SKY]);
export const skyAt = (d) => skyColor(d, sky.zenith, sky.horizon, sky.glowColor, sky.sunDir, sky.glow, sky.falloff);

// The same sky on the CPU: what an open surface facing each of six directions gets from it (an ambient cube), for places without baked light.
export function setSkyCube(p, light, bounce) {
  const n = 24, axes = [[-1, 0, 0], [1, 0, 0], [0, -1, 0], [0, 1, 0], [0, 0, -1], [0, 0, 1]], sum = axes.map(() => [0, 0, 0]), smooth = (x, a, b) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
  for (let i = 0; i < n; i += 1) for (let k = 0; k < 2 * n; k += 1) {
    const y = -1 + 2 * (i + 0.5) / n, r = Math.sqrt(1 - y * y), a = Math.PI * (k + 0.5) / n, d = [r * Math.cos(a), y, r * Math.sin(a)];
    const f = Math.pow(1 - Math.max(y, 0), p.sky_falloff), s = Math.max(0, d[0] * light.dir[0] + d[1] * light.dir[1] + d[2] * light.dir[2]);
    const g = p.sun_glow * (0.25 * s ** 6 + s ** 48) * smooth(y, -0.05, 0.05), up = smooth(y, -0.08, 0.02);
    for (let c = 0; c < 3; c += 1) {
      const L = up * (p.sky_zenith[c] * (1 - f) + p.haze_color[c] * f + light.color[c] * g) + (1 - up) * bounce[c];
      for (let q = 0; q < 6; q += 1) sum[q][c] += L * Math.max(0, d[0] * axes[q][0] + d[1] * axes[q][1] + d[2] * axes[q][2]) * 4 / (2 * n * n);
    }
  }
  sum.forEach((v, q) => sky.cube.array[q].set(...v));
}

// Which brick a place has, its share of baked light (1 inside, fading over the last 60 m before a cell without), and the place inside the brick.
const LOOK = (grid, levels) => `
const L_GRID = vec4f(${grid.i0}.0, ${grid.j0}.0, ${grid.ni}.0, ${grid.nj}.0);
fn lv_brick(en: vec2f, cells: texture_2d<f32>) -> vec4f {  // (brick number or -1, weight, place in the cell 0..1)
  let c = floor(en / 500.0); let k = c - L_GRID.xy; let q = en / 500.0 - c;
  if (k.x < 0.0 || k.y < 0.0 || k.x >= L_GRID.z || k.y >= L_GRID.w) { return vec4f(-1.0, 0.0, q); }
  let t = textureLoad(cells, vec2i(k), 0) * 255.0;
  if (t.g < 0.5) { return vec4f(-1.0, 0.0, q); }
  let m = u32(t.b + 0.5); let e = 0.12; var w = 1.0;  // bits: open towards west, east, south, north
  if ((m & 1u) != 0u) { w *= smoothstep(0.0, e, q.x); } if ((m & 2u) != 0u) { w *= smoothstep(0.0, e, 1.0 - q.x); }
  if ((m & 4u) != 0u) { w *= smoothstep(0.0, e, q.y); } if ((m & 8u) != 0u) { w *= smoothstep(0.0, e, 1.0 - q.y); }
  return vec4f(t.g - 1.0, w, q);
}
fn lv_layer(h: f32) -> f32 {  // height above the ground -> number of the light layer, fitted to data (geo/pack_light.py)
  let x = log2(max(h, 0.0) + ${levels.c}); return clamp(${levels.poly.map((v, i) => `(${v})${' * x'.repeat(i)}`).join(' + ')}, 0.0, ${levels.n - 1}.0);
}
fn lv_unpack(v: vec3f, peak: f32) -> vec3f { return v * v * v * peak; }
fn lv_face(vol: texture_3d<f32>, smp: sampler, xy: vec2f, z: f32, face: f32, w: vec4f) -> vec3f {
  return w.x * lv_unpack(textureSampleLevel(vol, smp, vec3f(xy, (w.y * 72.0 + face * 12.0 + z + 0.5) / 216.0), 0.0).rgb, w.z);
}
fn lv_volume(vol: texture_3d<f32>, smp: sampler, floors: texture_2d<f32>, fsmp: sampler, b: vec4f, y: f32, n: vec3f, a: vec4f, c: vec4f) -> vec3f {
  let brick = b.x; let at = b.zw * 20.0 + 0.5;
  let gy = textureSampleLevel(floors, fsmp, vec2f(at.x / 21.0, (brick * 21.0 + at.y) / f32(textureDimensions(floors).y)), 0.0).r;
  let xy = (vec2f(brick % 12.0, floor(brick / 12.0)) * 21.0 + at) / 252.0; let z = lv_layer(y - gy); let n2 = n * n;
  let f = vec3f(select(0.0, 1.0, n.x > 0.0), select(2.0, 3.0, n.y > 0.0), select(4.0, 5.0, n.z > 0.0));
  var sum = n2.x * lv_face(vol, smp, xy, z, f.x, a) + n2.y * lv_face(vol, smp, xy, z, f.y, a) + n2.z * lv_face(vol, smp, xy, z, f.z, a);
  if (c.x > 0.0) { sum += n2.x * lv_face(vol, smp, xy, z, f.x, c) + n2.y * lv_face(vol, smp, xy, z, f.y, c) + n2.z * lv_face(vol, smp, xy, z, f.z, c); }
  return sum;
}
`;

// The first viewer's light for places without baked data: sky through the gaps (geo/openness.py), the lit street from below, big luminous objects.
const OLD = wgsl(`
fn lv_open(map: texture_2d<f32>, smp: sampler, w: vec3f, rect: vec4f, part: f32, bounce: f32, weight: f32) -> f32 {
  var q = vec2f(w.x - rect.x, rect.y + w.z) / rect.zw;
  if (q.x < 0.0 || q.y < 0.0 || q.x > 1.0 || q.y > 1.0) { return 1.0; }
  q.x = min(q.x * part, part - 0.0004);
  return mix(1.0, mix(bounce, 1.0, textureSampleLevel(map, smp, q, 0.0).r), weight);
}
fn lv_street(map: texture_2d<f32>, smp: sampler, w: vec3f, up: f32, lit: f32, rect: vec4f, st: vec4f, light: vec4f) -> vec3f {
  var q = vec2f(w.x - rect.x, rect.y + w.z) / rect.zw;
  if (q.x < 0.002 || q.y < 0.002 || q.x > 0.998 || q.y > 0.998) { return vec3f(0.0); }
  q = vec2f(mix(st.x, 1.0, q.x), q.y * 0.5);
  let h = w.y - (st.z + st.w * textureSampleLevel(map, smp, q + vec2f(0.0, 0.5), 0.0).r);
  let lod = clamp(log2(max(h, 1.0) / 6.0), 0.0, 5.0); let g = textureSampleLevel(map, smp, q, lod).r * (1.0 + 0.083 * lod);
  return light.rgb * (g * g * st.y * ((0.5 - 0.5 * up) / (1.0 + pow(max(h, 0.0) / light.w, 2.0)) + lit * max(up, 0.0) * exp(-max(h, 0.0) * 0.4)));
}
fn lv_zone(p: vec3f, n: vec3f, A: vec4f, B: vec4f, C: vec4f) -> vec3f {
  let ab = B.xyz - A.xyz; let r2 = A.w * A.w; let v = A.xyz + ab * clamp(dot(p - A.xyz, ab) / max(dot(ab, ab), 1e-3), 0.0, 1.0) - p;
  let d2 = max(dot(v, v), 1e-3); var near = min(1.0, r2 / d2);
  if (dot(ab, ab) > 16.0 * r2) { near = sqrt(near); }
  let wrap = 0.2 + 0.35 * min(1.0, sqrt(r2 / d2));
  return C.rgb * near * clamp(dot(n, v) / sqrt(d2) * (1.0 - wrap) + wrap, 0.0, 1.0);
}`);

const MIRROR = `
fn lv_mirror(pics: texture_2d_array<f32>, smp: sampler, near: texture_2d<f32>, place: texture_2d<f32>, p: vec3f, n: vec3f, r: vec3f, a: vec4f, c: vec4f, lod: f32, box: vec4f) -> vec4f {  // rgb, how much a picture knows about this place
  let f = p + n * 35.0; let g = vec2f(f.x - box.x, -f.z - box.y) / box.zw;  // the picture taken in front of the wall, not behind it
  if (g.x < 0.0 || g.y < 0.0 || g.x >= 1.0 || g.y >= 1.0) { return vec4f(0.0); }
  let t = textureLoad(near, vec2i(g * vec2f(textureDimensions(near))), 0) * 255.0;
  if (t.a < 0.5) { return vec4f(0.0); }
  var sum = vec3f(0.0);
  for (var k = 0; k < 2; k++) {
    let id = i32(select(t.g, t.r, k == 0) + 0.5); let share = select(1.0 - t.b / 255.0, t.b / 255.0, k == 0);
    if (share < 0.02) { continue; }
    let at = textureLoad(place, vec2i(id, 0), 0); let o = p - at.xyz; let R = max(at.w, length(o) * 1.05);  // what the picture shows stands on a sphere of this radius around it
    let b = dot(o, r); let d = normalize(o + r * (sqrt(max(b * b - dot(o, o) + R * R, 0.0)) - b));
    let uv = vec2f(0.25 - atan2(d.x, d.z) / 6.2831853, acos(clamp(d.y, -1.0, 1.0)) / 3.14159265);
    let few = i32(textureNumLayers(pics)) / 3;
    let q = textureSampleLevel(pics, smp, vec2f(fract(uv.x), uv.y), id + few * i32(a.y), lod).rgb; var L = a.x * q * q * q * a.z;
    if (c.x > 0.0) { let q2 = textureSampleLevel(pics, smp, vec2f(fract(uv.x), uv.y), id + few * i32(c.y), lod).rgb; L += c.x * q2 * q2 * q2 * c.z; }
    sum += share * L;
  }
  return vec4f(sum, t.a / 255.0);
}`;

const DFG = wgslFn(`
fn lv_dfg(f0: vec3f, rough: f32, nv: f32) -> vec3f {
  let r = rough * vec4f(-1.0, -0.0275, -0.572, 0.022) + vec4f(1.0, 0.0425, 1.04, -0.04); let a = min(r.x * r.x, exp2(-9.28 * nv)) * r.x + r.y;
  return f0 * (-1.04 * a + r.z) + vec3f(1.04 * a + r.w);
}`);

let fns = null, nodes = null;

// info: manifest.light (geo/pack_light.py); grid + bytes: the 500 m cell table shared with the LOD fade (web/lod.js): R fade, G brick + 1, B open sides.
export async function loadLight(manifest, info, grid, bytes) {
  const have = new Map(info.cells.map(([i, j], k) => [`${i}_${j}`, k]));
  for (let j = 0; j < grid.nj; j += 1) for (let i = 0; i < grid.ni; i += 1) {
    const at = (a, b) => have.has(`${i + grid.i0 + a}_${j + grid.j0 + b}`), o = (j * grid.ni + i) * 4;
    if (!at(0, 0)) continue;
    bytes[o + 1] = have.get(`${i + grid.i0}_${j + grid.j0}`) + 1;
    bytes[o + 2] = (at(-1, 0) ? 0 : 1) | (at(1, 0) ? 0 : 2) | (at(0, -1) ? 0 : 4) | (at(0, 1) ? 0 : 8);
  }
  const cells = new THREE.DataTexture(bytes, grid.ni, grid.nj);
  cells.needsUpdate = true;
  const linear = { minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter };
  const [openMap, floorsRaw, vols, sheets] = await Promise.all([imageTexture(manifest.openness.url, true), imageData(info.floors.url),
    Promise.all(info.states.map((s) => imageData(s.volume.url))), Promise.all(info.states.map((s) => imageData(s.ground.url)))]);
  // Ground heights under the volume: two picture channels hold 16 bits.
  const fl = new Uint16Array(floorsRaw.width * floorsRaw.height);
  for (let k = 0; k < fl.length; k += 1) fl[k] = THREE.DataUtils.toHalfFloat(info.floors.low_m + (floorsRaw.data[k * 4] * 256 + floorsRaw.data[k * 4 + 1]) * info.floors.step_m);
  const floors = Object.assign(new THREE.DataTexture(fl, floorsRaw.width, floorsRaw.height, THREE.RedFormat, THREE.HalfFloatType), linear, { needsUpdate: true });
  // 72 slices (6 directions x 12 heights) of 252 x 252 per state, laid out 9 to a row in the picture.
  const vol = new Uint8Array(P * P * 216 * 4);
  vols.forEach((im, s) => { for (let z = 0; z < 72; z += 1) for (let y = 0; y < P; y += 1) {
    const from = ((Math.floor(z / 9) * P + y) * im.width + (z % 9) * P) * 4;
    vol.set(im.data.subarray(from, from + P * 4), ((s * 72 + z) * P * P + y * P) * 4);
  } });
  const volume = Object.assign(new THREE.Data3DTexture(vol, P, P, 216), linear, { needsUpdate: true });
  const n = info.cells.length, across = info.ground_across;
  const ground = sheets.map((im) => {
    const a = new Uint8Array(P * P * n * 4);
    for (let k = 0; k < n; k += 1) for (let y = 0; y < P; y += 1) {
      const from = ((Math.floor(k / across) * P + y) * im.width + (k % across) * P) * 4;
      a.set(im.data.subarray(from, from + P * 4), (k * P + y) * P * 4);
    }
    return Object.assign(new THREE.DataArrayTexture(a, P, P, n), linear, { needsUpdate: true });
  });
  open.rect.value.set(manifest.openness.west, manifest.openness.north, manifest.openness.width_m, manifest.openness.depth_m);
  open.street.value.set(manifest.openness.sky_part, manifest.openness.street.peak, manifest.openness.street.low_m, manifest.openness.street.span_m);
  open.bounce.value = manifest.lighting.openness.bounce;
  const look = wgsl(LOOK(grid, info.levels));
  fns = {
    brick: wgslFn('fn lv_brick_at(en: vec2f, cells: texture_2d<f32>) -> vec4f { return lv_brick(en, cells); }', [look]),
    volume: wgslFn('fn lv_volume_at(vol: texture_3d<f32>, smp: sampler, floors: texture_2d<f32>, fsmp: sampler, b: vec4f, y: f32, n: vec3f, a: vec4f, c: vec4f) -> vec3f { if (b.x < 0.0) { return vec3f(0.0); } return lv_volume(vol, smp, floors, fsmp, b, y, n, a, c); }', [look]),
    ground: wgslFn(`fn lv_ground_at(b: vec4f, g0: texture_2d_array<f32>, g1: texture_2d_array<f32>, g2: texture_2d_array<f32>, smp: sampler, a: vec4f, c: vec4f) -> vec3f {
      if (b.x < 0.0) { return vec3f(0.0); }
      let uv = (b.zw * 250.0 + 1.0) / 252.0; let k = i32(b.x + 0.5); let w = vec3f(0.0); var sum = vec3f(0.0);
      for (var s = 0; s < 2; s++) { let m = select(c, a, s == 0); if (m.x <= 0.0) { continue; }
        var v: vec3f;
        if (m.y < 0.5) { v = textureSampleLevel(g0, smp, uv, k, 0.0).rgb; } else if (m.y < 1.5) { v = textureSampleLevel(g1, smp, uv, k, 0.0).rgb; } else { v = textureSampleLevel(g2, smp, uv, k, 0.0).rgb; }
        sum += m.x * v * v * v * m.w; }
      return sum; }`, []),
    old: wgslFn(`fn lv_old_light(have: f32, w: vec3f, n: vec3f, map: texture_2d<f32>, smp: sampler, rect: vec4f, st: vec4f, light: vec4f, bounce: f32, wall: f32, lit: f32, cube: vec3f, A0: vec4f, B0: vec4f, C0: vec4f, A1: vec4f, B1: vec4f, C1: vec4f, A2: vec4f, B2: vec4f, C2: vec4f) -> vec3f {
      if (have > 0.999) { return vec3f(0.0); }  // Blender's light covers this place
      var e = cube * lv_open(map, smp, w, rect, st.x, bounce, smoothstep(0.35, 0.8, abs(n.y))) * wall;
      if (light.r > 0.0) { e += lv_street(map, smp, w, n.y, lit, rect, st, light); }
      if (C0.r > 0.0) { e += lv_zone(w, n, A0, B0, C0); } if (C1.r > 0.0) { e += lv_zone(w, n, A1, B1, C1); } if (C2.r > 0.0) { e += lv_zone(w, n, A2, B2, C2); }
      return e; }`, [OLD]),
    // Lamplight on whatever stands or lies on a street: the street's own pools are part of its picture, so Blender's light does not hold them.
    lamps: wgslFn(`fn lv_lamps(w: vec3f, up: f32, lit: f32, map: texture_2d<f32>, smp: sampler, rect: vec4f, st: vec4f, light: vec4f) -> vec3f {
      if (light.r <= 0.0 || up <= 0.0) { return vec3f(0.0); }
      var q = vec2f(w.x - rect.x, rect.y + w.z) / rect.zw;
      if (q.x < 0.002 || q.y < 0.002 || q.x > 0.998 || q.y > 0.998) { return vec3f(0.0); }
      q = vec2f(mix(st.x, 1.0, q.x), q.y * 0.5);
      let h = max(w.y - (st.z + st.w * textureSampleLevel(map, smp, q + vec2f(0.0, 0.5), 0.0).r), 0.0); let g = textureSampleLevel(map, smp, q, clamp(log2(max(h, 1.0) / 6.0), 0.0, 5.0)).r;
      return light.rgb * (g * g * st.y * lit * up * exp(-h * 0.4)); }`),
    // Under the lit canopy the light changes faster than the 25 m grid can hold: there the tube of light from the first viewer stands in for it.
    vault: wgslFn(`fn lv_vault(p: vec3f, A: vec4f, B: vec4f, C: vec4f) -> f32 {
      if (C.w <= 0.0) { return 1.0; }
      let ab = B.xyz - A.xyz; let v = p - A.xyz - ab * clamp(dot(p - A.xyz, ab) / dot(ab, ab), 0.0, 1.0);
      return 1.0 - C.w * (1.0 - smoothstep(A.w * 1.4, A.w * 1.9, length(v))); }`),
  };
  nodes = { cells: texture(cells), vol: texture3D(volume), floors: texture(floors), ground: ground.map((t) => texture(t)), open: texture(openMap) };
  if (info.mirrors) await loadMirrors(info.mirrors);
  return { cells, states: info.states };
}

async function loadMirrors(m) {
  const pics = await Promise.all(m.urls.map((u) => imageData(u)));
  const [w, h] = m.size, n = m.places.length, across = m.across, a = new Uint8Array(w * h * n * 3 * 4);
  pics.forEach((im, s) => { for (let k = 0; k < n; k += 1) for (let y = 0; y < h; y += 1) {
    const from = ((Math.floor(k / across) * h + y) * im.width + (k % across) * w) * 4;
    a.set(im.data.subarray(from, from + w * 4), ((s * n + k) * h + y) * w * 4);
  } });
  const tex = Object.assign(new THREE.DataArrayTexture(a, w, h, n * 3), { minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, wrapS: THREE.RepeatWrapping, generateMipmaps: true, needsUpdate: true });
  const near = new THREE.DataTexture(Uint8Array.from(atob(m.near), (c) => c.charCodeAt(0)), m.near_size[0], m.near_size[1]);
  near.needsUpdate = true;
  const place = new THREE.DataTexture(new Float32Array(m.places.flatMap((p) => p)), n, 1, THREE.RGBAFormat, THREE.FloatType);
  place.needsUpdate = true;
  nodes.mirror = { pics: texture(tex), near: texture(near), place: texture(place), box: uniform(new THREE.Vector4(...m.box)), a: uniform(new THREE.Vector4()), b: uniform(new THREE.Vector4()), peaks: m.peaks };
  fns.mirror = wgslFn(MIRROR);
}

const east = () => vec3(positionWorld.x, positionWorld.z.negate(), 0).xy;
export const cellNode = () => nodes.cells;
let brickNode = null;
const brick = () => { brickNode = brickNode || fns.brick(east(), nodes.cells); return brickNode; };

const skyCube = (n) => { const c = sky.cube, q = n.mul(n); return q.x.mul(n.x.greaterThan(0).select(c.element(1), c.element(0))).add(q.y.mul(n.y.greaterThan(0).select(c.element(3), c.element(2)))).add(q.z.mul(n.z.greaterThan(0).select(c.element(5), c.element(4)))); };

function oldLight(have, n, wall, lit) {
  const zones = [0, 1, 2].flatMap((k) => [zoneA.element(k), zoneB.element(k), zoneC.element(k)]);
  return fns.old(have, positionWorld, n, nodes.open, sampler(nodes.open), open.rect, open.street, open.light, open.bounce, wall, float(lit), skyCube(n), ...zones);
}
const lamps = (n, lit) => fns.lamps(positionWorld, n.y, float(lit), nodes.open, sampler(nodes.open), open.rect, open.street, open.light);
const vault = () => fns.vault(positionWorld, zoneA.element(2), zoneB.element(2), zoneC.element(2));

// Light arriving on a surface of colour 1, sun excluded: walls, trees, cars, people. at: place (a car takes one for its whole body), n: direction it faces.
export function volumeLight({ n = normalWorld, push = 7, wall = float(1), lit = 0, y = positionWorld.y } = {}) {
  const b = fns.brick(east().add(vec3(n.x, n.z.negate(), 0).xy.mul(push)), nodes.cells);
  const v = fns.volume(nodes.vol, sampler(nodes.vol), nodes.floors, sampler(nodes.floors), b, y, n, baked.mixA, baked.mixB);
  const w = b.y.mul(baked.on).mul(vault());
  return mix(oldLight(w, n, wall, lit), lit ? v.add(lamps(n, lit)) : v, w);
}

// The same for streets, lots and roofs, from the ground sheets (2 m).
export function groundLight(n = normalWorld, lit = 0) {
  const b = brick(), g = nodes.ground, w = b.y.mul(baked.on);
  const flat = fns.ground(b, g[0], g[1], g[2], sampler(g[0]), baked.mixA, baked.mixB), up = n.y.clamp(0, 1).mul(1.4).min(1);
  const v = mix(vec3(flat.dot(vec3(0.2126, 0.7152, 0.0722))).mul(vec3(0.27, 0.262, 0.25)), flat, up);  // a kerb's side sees half the sky and half the road
  return mix(oldLight(w, n, float(1), lit), lit ? v.add(lamps(n, lit)) : v, w);
}
export const farLight = (wall = float(1)) => oldLight(float(0), normalWorld, wall, 0);

// Light a surface throws back: matt part + mirrored part. E: light arriving (above); shine: what a glass pane mirrors, or null for matt things.
export function lit(color, metal, rough, E, shine = null) {
  const view = cameraPosition.sub(positionWorld).normalize(), nv = max(normalWorld.dot(view), 0.0), f0 = mix(vec3(0.04), color, metal);
  return color.mul(float(1).sub(metal)).mul(E).add(DFG(f0, rough, nv).mul(shine || E));
}

// What a pane mirrors: the pictures Blender took from the streets (blender/bake_mirrors.py) where there are some, the sky and a hint of the blocks opposite elsewhere.
export function mirrored(E, rough) {
  const view = cameraPosition.sub(positionWorld).normalize(), r = reflect(view.negate(), normalWorld);
  const plain = mix(E, skyAt(r), r.y.smoothstep(-0.02, 0.12));
  if (!nodes.mirror) return plain;
  const M = nodes.mirror, m = fns.mirror(M.pics, sampler(M.pics), M.near, M.place, positionWorld, normalWorld, r, M.a, M.b, rough.mul(9.0), M.box);
  return mix(plain, m.rgb, m.a.mul(baked.on));
}

// Weights of the baked states for the slider: a, b = the two presets it stands between (web/tod.js todSegment), w = how far towards b.
export function setBaked(seg, info) {
  const at = (id) => info.states.findIndex((s) => s.id === id), a = at(seg.a), b = at(seg.b), wb = a === b ? 0 : seg.w;
  const put = (u, w, k) => u.value.set(w, k, info.states[k].volume.peak, info.states[k].ground.peak);
  put(baked.mixA, 1 - wb, a);
  put(baked.mixB, wb, b);
  const M = nodes && nodes.mirror;
  if (M) { M.a.value.set(1 - wb, a, M.peaks[a], 0); M.b.value.set(wb, b, M.peaks[b], 0); }
}

export function setStreetLight(cfg, glow) { open.light.value.set(cfg.color[0] * glow, cfg.color[1] * glow, cfg.color[2] * glow, cfg.fade_m); }

export function setZones(zones, led, glow) {
  zones.slice(0, ZONES).forEach((z, i) => {
    const k = z.kind === 'led' ? led : glow;
    zoneA.array[i].set(...z.a, z.r); zoneB.array[i].set(...z.b, 0); zoneC.array[i].set(z.color[0] * k, z.color[1] * k, z.color[2] * k, z.id === 'fremont_canopy' ? Math.min(1, k * 2) : 0);
  });
}
