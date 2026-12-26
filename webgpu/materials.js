// Surfaces of the city as WebGPU node materials. One material per kind serves every tile, so the browser builds a handful of shaders instead of one per tile;
// only the ground has a material per tile, for its own pictures. A tile that is fading in uses a dithered twin of its material.
import * as THREE from 'three/webgpu';
import { Fn, uniform, attribute, varying, wgsl, wgslFn, texture, float, int, vec2, vec3, vec4, mix, max, step, smoothstep, fract, floor, dot, distance, exp, pow, fwidth, screenCoordinate, positionWorld, positionLocal, positionView, positionGeometry, cameraPosition,
  fog as hazeOver, densityFogFactor, materialColor, materialEmissive, materialRoughness, materialMetalness, cameraProjectionMatrix, cameraViewMatrix, normalize } from 'three/tsl';
import { facadeWGSL, wallWGSL, PANES_WGSL, ledWGSL, neonWGSL } from './facade.js';
import { cellNode, farLight, groundLight, lit, mirrored, sky, skyAt, volumeLight } from './light.js';

export const shine = { occ: uniform(0), windows: uniform(0), wash: uniform(0), led: uniform(0), neon: uniform(0), ground: uniform(0), landmark: uniform(0), time: uniform(0) };
export const fog = { color: uniform(new THREE.Vector3()), density: uniform(0) };


const dither = () => fract(float(52.9829189).mul(fract(dot(floor(screenCoordinate.xy).add(0.5), vec2(0.06711056, 0.00583715)))));
const flat = (n, name) => varying(n, name).setInterpolation('flat', 'either');
const own = () => uniform(1).onObjectUpdate(({ object }) => (object.userData.fade ? object.userData.fade.value : 1));  // how far this tile has faded in

const GRAIN = wgslFn(`
fn gr_grain(p: vec2f, d: f32) -> f32 {  // sand, stones and asphalt aggregate finer than the ground picture, near the camera only
  var g = 0.0;
  if (d < 420.0) { g += (gr_n(p * 0.45) - 0.5) * 0.19 * (1.0 - smoothstep(150.0, 420.0, d)); }
  if (d < 110.0) { g += (gr_n(p * 2.3) - 0.5) * 0.15 * (1.0 - smoothstep(35.0, 110.0, d)); }
  if (d < 28.0) { g += (gr_n(p * 11.0) - 0.5) * 0.15 * (1.0 - smoothstep(8.0, 28.0, d)); }
  return 1.0 + g;
}`, [wgslFn(`fn gr_n(p: vec2f) -> f32 { let i = floor(p); var f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(gr_h(i), gr_h(i + vec2f(1.0, 0.0)), f.x), mix(gr_h(i + vec2f(0.0, 1.0)), gr_h(i + vec2f(1.0, 1.0)), f.x), f.y); }`,
[wgslFn('fn gr_h(p: vec2f) -> f32 { var q = fract(p.xyx * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }')])]);

let F = null;
export function initMaterials(manifest) {
  const base = wgsl(facadeWGSL(manifest.facade, manifest.neon.washes, manifest.neon.wash_height_m));
  F = { fp: manifest.facade, wall: wgslFn(wallWGSL(manifest.facade), [base]), panes: wgslFn(PANES_WGSL, [base]), led: wgslFn(ledWGSL(manifest.led)), neon: wgslFn(neonWGSL(manifest.neon)), made: new Map() };
}

// The far city drops out where a detailed tile has faded in; a tile still fading in drops the other part of the pixels.
function cut(m, state, grid) {
  if (state === 'far') {
    const c = floor(vec2(positionWorld.x, positionWorld.z.negate()).div(500)).sub(vec2(grid.i0, grid.j0));
    const inside = c.x.greaterThanEqual(0).and(c.y.greaterThanEqual(0)).and(c.x.lessThan(grid.ni)).and(c.y.lessThan(grid.nj));
    m.maskNode = Fn(() => { const f = cellNode().load(c.clamp(vec2(0), vec2(grid.ni - 1, grid.nj - 1)).toIVec2()).r; return dither().greaterThanEqual(f.mul(inside.select(1, 0))); })();
  } else if (state === 'fading') m.maskNode = dither().lessThan(own());
}

function make(kind, state, src, grid, reach) {
  const m = new THREE.MeshStandardNodeMaterial({ side: src.side });
  m.color.copy(src.color); m.emissive.copy(src.emissive);
  Object.assign(m, { roughness: src.roughness, metalness: src.metalness, map: src.map, emissiveMap: src.emissiveMap, name: src.name });
  const E = (o) => (reach === 'baked' ? volumeLight(o) : farLight(o && o.wall));
  let glow = vec3(0);
  if (kind === 'wall') {
    const uvm = varying(attribute('uv', 'vec2').mul(0.1), 'vWallUV'), c = attribute('color', 'vec4');
    const seed = flat(floor(pow(max(c.x, 0), 1 / 2.4).mul(1.055).sub(0.055).mul(255).add(0.5)).div(255), 'vWallSeed'), tag = flat(vec3(step(0.001, c.y), c.z.mul(255).add(0.5).floor(), c.w.mul(255).add(0.5).floor()), 'vWallTag');
    const r = F.wall(uvm, fwidth(uvm), seed, tag.x, tag.y.add(0.25), tag.z.add(0.25), shine.occ, shine.windows, shine.wash), col = r.element(0).rgb, pane = r.element(0).a;
    const rough = mix(float(F.fp.wall_rough), float(F.fp.glass_rough), pane), metal = pane.mul(F.fp.glass_metal);
    const e = E({ wall: mix(float(1), mix(float(0.55), float(1), smoothstep(0, 75, uvm.y)), tag.x) });
    m.colorNode = col; m.roughnessNode = rough; m.metalnessNode = metal;
    glow = lit(col, metal, rough, e, mix(e, mirrored(e, float(F.fp.glass_rough)), pane)).add(r.element(1).rgb);
  } else if (kind === 'panes') {
    const uvm = varying(attribute('uv', 'vec2').mul(0.1), 'vWallUV'), c = attribute('color', 'vec4');
    const seed = flat(floor(pow(max(c.x, 0), 1 / 2.4).mul(1.055).sub(0.055).mul(255).add(0.5)).div(255), 'vWallSeed');
    glow = lit(materialColor, materialMetalness, materialRoughness, E({})).add(F.panes(uvm, fwidth(uvm), seed, flat(step(0.001, c.y), 'vWallOn'), shine.occ, shine.windows).rgb);
  } else if (kind === 'led') {
    glow = lit(materialColor, materialMetalness, materialRoughness, E({})).add(F.led(attribute('uv', 'vec2').x, attribute('uv', 'vec2').y, shine.time).mul(shine.led));
  } else if (kind === 'neon') {
    const c = flat(attribute('color', 'vec4'), 'vNeonCol');
    glow = lit(materialColor, float(0), materialRoughness, E({})).add(F.neon(varying(attribute('uv', 'vec2').mul(0.1), 'vNeonUV'), c.rgb, c.a, shine.time).mul(shine.neon));
  } else if (kind === 'ground') {
    const col = materialColor.mul(GRAIN(positionWorld.xz, distance(positionWorld, cameraPosition)));
    m.colorNode = col;
    glow = lit(col, float(0), materialRoughness, groundLight()).add(materialEmissive.mul(shine.ground));
  } else {
    glow = lit(materialColor, materialMetalness, materialRoughness, E({})).add(materialEmissive.mul(kind === 'glow' ? shine.landmark : kind === 'farground' ? shine.ground : float(1)));
  }
  m.emissiveNode = glow;
  cut(m, state, grid);
  return m;
}

const kindOf = (o, ledNames) => {
  const n = o.material.name, c = o.geometry.attributes.color;
  if (n === 'neon') return 'neon';
  if (/building$/.test(n)) return 'wall';
  if (/^lidar_ground/.test(n)) return 'ground';
  if (/^far_ground/.test(n)) return 'farground';
  if (n.startsWith('glow_')) return 'glow';
  if (ledNames.has(n)) return 'led';
  if (c && o.geometry.attributes.uv && c.itemSize >= 2 && c.count > 0 && c.getY(0) > 0.001) return 'panes';
  return 'plain';
};

// The two materials of a mesh: while its tile fades in, and afterwards (no dither, so hidden walls are skipped before any shading).
export function surfaces(o, tileKind, ledNames, grid) {
  const kind = kindOf(o, ledNames), src = o.material, single = Boolean(src.map || src.emissiveMap);
  const reach = tileKind === 'hero' ? 'baked' : 'plain', states = tileKind === 'far' ? ['far', 'far'] : tileKind === 'ring' ? ['solid', 'solid'] : ['fading', 'solid'];
  return states.map((state) => {
    const key = [kind, state, reach, src.name.replace(/_[hc]_-?\d+_-?\d+$/, ''), src.color.getHexString(), src.emissive.getHexString(), src.roughness, src.metalness, src.side].join('|');
    let m = F.made.get(key);
    if (!m) { m = make(kind, state, src, grid, reach); F.made.set(key, m); }
    if (!single) return m;
    const t = m.clone();  // same nodes, same shader; its own pictures
    Object.assign(t, { map: src.map, emissiveMap: src.emissiveMap, colorNode: m.colorNode, emissiveNode: m.emissiveNode, maskNode: m.maskNode });
    return t;
  });
}

// Haze: the same 1 - exp(-(density z)^2) as Blender's, on everything but the sky and the lights that carry their own.
export function setHaze(scene) { scene.fogNode = hazeOver(fog.color, densityFogFactor(fog.density)); }

export function newSky() {
  const m = new THREE.NodeMaterial(), d = normalize(varying(positionLocal, 'vSky'));
  Object.assign(m, { side: THREE.BackSide, depthWrite: false, fog: false, name: 'sky' });
  const c = mix(sky.horizon, skyAt(d), smoothstep(-0.006, 0, d.y)).add(sky.glowColor.mul(sky.disc).mul(smoothstep(0.99993, 0.99997, dot(d, sky.sunDir))));
  m.fragmentNode = vec4(c, 1);
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(180000, 48, 24), m);
  Object.assign(mesh, { frustumCulled: false, renderOrder: 10, name: 'sky' });  // last of the solid things: only pixels nothing covers
  return mesh;
}
