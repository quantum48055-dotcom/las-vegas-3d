// The resort lake (WebGPU version): towers, neon, mountains and the water show mirrored live in a small second picture, broken up by ripples over dark water;
// and the water show itself, one camera-facing ribbon per jet. Same looks and the same clock as web/lake.js, web/fountain.js and blender/fountain.py.
import * as THREE from 'three/webgpu';
import { texture, sampler, uniform, attribute, varying, wgslFn, positionWorld, positionGeometry, cameraPosition, cameraViewMatrix, cameraProjectionMatrix, vec2, vec3, vec4, float, length, max, normalize, fwidth } from 'three/tsl';
import { jetHeight, jetLean } from '../web/fountain_height.js';
import { LAYER } from './props.js';

const RIPPLES = wgslFn(`
fn wa_lake(w: vec3f, eye: vec3f, px: f32, clip: vec4f, pic: texture_2d<f32>, smp: sampler, t: f32, water: vec3f, ripple: f32) -> vec4f {
  let v = eye - w; let up = v.y / length(v); let q = w.xz;
  let seen = 1.0 - smoothstep(vec3f(0.25), vec3f(0.9), px * vec3f(0.7, 1.9, 5.0));
  let a = seen.x * wa_n(q * 0.7 + t * 0.5) + 0.6 * seen.y * wa_n(q * 1.9 - t * 0.8) + 0.4 * seen.z * wa_n(q * 5.0 + t * 1.3);
  let reach = ripple * (0.4 + 1.1 * dot(1.0 - seen, vec3f(0.5, 0.3, 0.2))) * (1.0 + wa_n(vec2f(q.x * 0.35, q.y * 0.09) + t * 0.2));
  let uv = clip.xy / clip.w * vec2f(0.5, -0.5) + 0.5 + vec2f(0.35, -1.0) * a * ripple;
  var r = vec3f(0.0); var sum = 0.0; let lod = max(0.0, log2(reach * 0.7 * f32(textureDimensions(pic).y)));
  for (var k = -4; k <= 4; k++) { let z = f32(k) * 0.7; let g = exp(-0.5 * z * z); r += textureSampleLevel(pic, smp, uv + vec2f(0.0, z * reach), lod).rgb * g; sum += g; }
  let f = 0.02 + 0.98 * pow(1.0 - clamp(up, 0.0, 1.0), 5.0);
  return vec4f(water + r / sum * clamp(f * 0.95, 0.0, 1.0), 1.0);
}`, [wgslFn(`fn wa_n(p: vec2f) -> f32 { let i = floor(p); var f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(wa_h(i), wa_h(i + vec2f(1.0, 0.0)), f.x), mix(wa_h(i + vec2f(0.0, 1.0)), wa_h(i + vec2f(1.0, 1.0)), f.x), f.y) - 0.5; }`,
[wgslFn('fn wa_h(p: vec2f) -> f32 { var q = fract(p.xyx * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }')])]);

export function newLake(cfg, scene, px) {
  const g = new THREE.ShapeGeometry(new THREE.Shape(cfg.lake.map(([e, n]) => new THREE.Vector2(e, n)))), m = new THREE.NodeMaterial();
  const target = new THREE.RenderTarget(px, Math.round(px * 0.5625), { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
  const camera = new THREE.PerspectiveCamera(), clip = uniform(new THREE.Matrix4()), t = uniform(0), light = uniform(0), pic = texture(target.texture);
  camera.layers.set(LAYER.mirror);
  camera.matrixAutoUpdate = false;
  m.fragmentNode = RIPPLES(positionWorld, cameraPosition, length(fwidth(positionWorld.xz)), clip.mul(vec4(positionWorld, 1)), pic, sampler(pic), t, vec3(...cfg.water).mul(light), float(0.016));
  m.name = 'lake';
  const mesh = new THREE.Mesh(g, m);
  mesh.rotation.x = -Math.PI / 2;
  mesh.position.y = cfg.lake_y;
  mesh.name = 'lake';
  mesh.layers.set(LAYER.main);
  g.computeBoundingSphere();
  scene.add(mesh);
  return { mesh, target, camera, clip, t, light, mid: new THREE.Vector3(cfg.jets[0][0], cfg.lake_y, cfg.jets[0][2]), far: cfg.mirror_m, y: cfg.lake_y };
}

// The mirrored city: the camera as seen from under the water. What it shows are the objects on the mirror layer: walls, neon, screens, mountains, sky, the jets.
const flip = new THREE.Matrix4(), back = new THREE.Matrix4().makeScale(1, -1, 1);
export function updateLake(l, time, light, camera, renderer, scene) {
  if (!l) return false;
  l.mesh.visible = l.mid.distanceTo(camera.position) < l.far;
  l.t.value = time;
  l.light.value = light;
  if (!l.mesh.visible) return false;
  const c = l.camera;
  Object.assign(c, { fov: camera.fov, aspect: camera.aspect, near: camera.near, far: camera.far });
  c.updateProjectionMatrix();
  flip.makeScale(1, -1, 1).setPosition(0, 2 * l.y, 0);
  c.matrix.multiplyMatrices(flip, camera.matrixWorld).multiply(back);  // flipped twice: a proper view again, upside down pictures avoided by the y flip in the lookup
  c.matrix.decompose(c.position, c.quaternion, c.scale);
  c.updateMatrixWorld(true);
  const old = renderer.getRenderTarget();
  renderer.setRenderTarget(l.target);
  renderer.render(scene, c);
  renderer.setRenderTarget(old);
  l.clip.value.multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse);
  return true;
}

const STEPS = 8;
export function newFountain(cfg, scene) {
  const n = cfg.jets.length, g = new THREE.InstancedBufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(Array.from({ length: STEPS + 1 }, (_, k) => [-1, k / STEPS, 0, 1, k / STEPS, 0]).flat(), 3));
  g.setIndex(Array.from({ length: STEPS }, (_, k) => [0, 1, 3, 0, 3, 2].map((v) => v + 2 * k)).flat());
  g.setAttribute('aJet', new THREE.InstancedBufferAttribute(new Float32Array(cfg.jets.flatMap((j) => [j[0], j[1], j[2], j[7]])), 4));
  const move = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4).setUsage(THREE.DynamicDrawUsage);  // height, lean x, lean z
  g.setAttribute('aMove', move);
  g.instanceCount = n;
  const first = cfg.jets.filter((j) => j[3] === 0), mid = [0, 2].map((q) => first.reduce((s, j) => s + j[q] / first.length, 0));
  const out = cfg.jets.map((j) => { const x = j[0] - mid[0], z = j[2] - mid[1], d = Math.hypot(x, z) || 1; return [x / d, z / d]; });
  const t = uniform(0), light = uniform(new THREE.Vector3()), sun = uniform(0), m = new THREE.NodeMaterial();
  Object.assign(m, { transparent: true, depthWrite: false, side: THREE.DoubleSide, fog: false, name: 'fountain' });
  const jet = attribute('aJet', 'vec4'), mv = attribute('aMove', 'vec4'), p = positionGeometry, y = p.y, to = cameraPosition.sub(jet.xyz).mul(vec3(1, 0, 1)), d = length(to);
  const side = normalize(vec3(to.z.add(1e-6), 0, to.x.negate())), wide = max(jet.w.mul(y.mul(0.5).add(0.3).add(y.mul(y).mul(1.3))), d.mul(0.0006));
  const w = jet.xyz.add(side.mul(p.x).mul(wide)).add(vec3(mv.y.mul(y).mul(y), y.mul(float(1).sub(y.mul(0.12))), mv.z.mul(y).mul(y)).mul(mv.x));
  m.vertexNode = cameraProjectionMatrix.mul(cameraViewMatrix).mul(vec4(w, 1));
  m.fragmentNode = DROPS(varying(p.xy, 'vJet'), varying(jet.x.mul(0.37).add(jet.z.mul(0.11)), 'vJetS'), varying(mv.x, 'vJetH'), t, light, sun);
  const mesh = new THREE.Mesh(g, m);
  Object.assign(mesh, { frustumCulled: false, renderOrder: 4, name: 'fountain' });
  mesh.layers.set(LAYER.main);
  mesh.layers.enable(LAYER.mirror);
  scene.add(mesh);
  return { cfg, mesh, move, out, t, light, sun, mid: new THREE.Vector3(cfg.jets[0][0], cfg.jets[0][1], cfg.jets[0][2]) };
}

const DROPS = wgslFn(`
fn wa_drops(p: vec2f, seed: f32, h: f32, t: f32, light: vec3f, sun: f32) -> vec4f {
  let across = 1.0 - p.x * p.x; let y = p.y;
  let body = across * across * (1.0 - smoothstep(0.55, 1.0, y)) * (0.35 + 0.65 * (1.0 - y));
  let drops = 0.35 + 0.65 * wa_1(y * h * 0.7 - t * 9.0 + p.x * 2.5, seed) * (0.7 + 0.6 * wa_1(p.x * 4.0 + y * h * 0.25 - t * 3.0, seed));
  return vec4f(vec3f(sun) + light * (0.25 + 0.75 * exp(-2.2 * y)), clamp(body * drops, 0.0, 0.85));
}`, [wgslFn('fn wa_1(x: f32, seed: f32) -> f32 { let i = floor(x); let f = fract(x); return mix(fract(sin(i * 91.7 + seed) * 4375.5), fract(sin((i + 1.0) * 91.7 + seed) * 4375.5), f * f * (3.0 - 2.0 * f)); }')]);

export function updateFountain(f, time, camera, light, sun) {
  if (!f) return;
  f.mesh.visible = f.mid.distanceTo(camera.position) < f.cfg.far_m;
  if (!f.mesh.visible) return;
  f.cfg.jets.forEach((j, i) => { const k = jetLean(f.cfg.jets, i, time, f.cfg); f.move.array.set([j[6] * jetHeight(f.cfg.jets, i, time, f.cfg), f.out[i][0] * k, f.out[i][1] * k, 0], i * 4); });
  f.move.needsUpdate = true;
  f.t.value = time;
  f.light.value.set(...f.cfg.color).multiplyScalar(f.cfg.glow * light);
  f.sun.value = f.cfg.day * sun;
}
