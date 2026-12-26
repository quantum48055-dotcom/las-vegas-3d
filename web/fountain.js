// Water show on the lake (loop 30): one camera-facing ribbon per jet, a single draw call. Heights are a pure function of time,
// web/fountain_height.js; blender/fountain.py draws the same jets at one moment.
import * as THREE from 'three';
import { jetHeight, jetLean } from './fountain_height.js';

const STEPS = 8;  // pieces of a leaning jet

export function newFountain(cfg, scene) {
  const n = cfg.jets.length, g = new THREE.InstancedBufferGeometry();
  const rows = Array.from({ length: STEPS + 1 }, (_, k) => [-1, k / STEPS, 0, 1, k / STEPS, 0]).flat();
  g.setAttribute('position', new THREE.Float32BufferAttribute(rows, 3));
  g.setIndex(Array.from({ length: STEPS }, (_, k) => [0, 1, 3, 0, 3, 2].map((v) => v + 2 * k)).flat());
  g.setAttribute('aJet', new THREE.InstancedBufferAttribute(new Float32Array(cfg.jets.flatMap((j) => [j[0], j[1], j[2], j[7]])), 4));
  const h = new THREE.InstancedBufferAttribute(new Float32Array(n), 1).setUsage(THREE.DynamicDrawUsage);
  g.setAttribute('aHeight', h);
  const mid = cfg.jets.slice(0, cfg.jets.filter((j) => j[3] === 0).length).reduce((a, j, _, l) => [a[0] + j[0] / l.length, a[1] + j[2] / l.length], [0, 0]);
  const out = cfg.jets.map((j) => { const x = j[0] - mid[0], z = j[2] - mid[1], d = Math.hypot(x, z) || 1; return [x / d, z / d]; });
  const lean = new THREE.InstancedBufferAttribute(new Float32Array(n * 2), 2).setUsage(THREE.DynamicDrawUsage);
  g.setAttribute('aLean', lean);
  g.instanceCount = n;
  const material = new THREE.ShaderMaterial({
    uniforms: { uTime: { value: 0 }, uLight: { value: new THREE.Color() }, uSun: { value: new THREE.Color() } },
    transparent: true, depthWrite: false, side: THREE.DoubleSide, fog: false,
    vertexShader: `#include <common>
#include <logdepthbuf_pars_vertex>
attribute vec4 aJet; attribute float aHeight; attribute vec2 aLean; varying vec2 vP; varying float vSeed; varying float vH;
void main() {
  vec3 to = cameraPosition - aJet.xyz; to.y = 0.0;
  float d = length(to);
  vec3 side = normalize(vec3(to.z, 0.0, -to.x) + vec3(1e-6, 0.0, 0.0));
  float y = position.y, wide = max(aJet.w * (0.3 + 0.5 * y + 1.3 * y * y), d * 0.0006);  // a tight nozzle opens into a plume
  vec3 p = aJet.xyz + side * position.x * wide + vec3(aLean.x * y * y, y * (1.0 - 0.12 * y), aLean.y * y * y) * aHeight;
  vP = position.xy; vSeed = aJet.x * 0.37 + aJet.z * 0.11; vH = aHeight;
  vec4 mvPosition = viewMatrix * vec4(p, 1.0);
  gl_Position = projectionMatrix * mvPosition;
  #include <logdepthbuf_vertex>
}`,
    fragmentShader: `#include <common>
#include <logdepthbuf_pars_fragment>
uniform float uTime; uniform vec3 uLight; uniform vec3 uSun; varying vec2 vP; varying float vSeed; varying float vH;
float n1(float x) { float i = floor(x), f = fract(x); return mix(fract(sin(i * 91.7 + vSeed) * 4375.5), fract(sin((i + 1.0) * 91.7 + vSeed) * 4375.5), f * f * (3.0 - 2.0 * f)); }
void main() {
  #include <logdepthbuf_fragment>
  float across = 1.0 - vP.x * vP.x, y = vP.y;
  float body = across * across * (1.0 - smoothstep(0.55, 1.0, y)) * (0.35 + 0.65 * (1.0 - y));
  float drops = 0.35 + 0.65 * n1(y * vH * 0.7 - uTime * 9.0 + vP.x * 2.5) * (0.7 + 0.6 * n1(vP.x * 4.0 + y * vH * 0.25 - uTime * 3.0));
  float a = clamp(body * drops, 0.0, 0.85);
  vec3 col = uSun + uLight * (0.25 + 0.75 * exp(-2.2 * y));
  gl_FragColor = vec4(col, a);
}`,
  });
  const mesh = new THREE.Mesh(g, material);
  mesh.frustumCulled = false;
  mesh.renderOrder = 4;
  mesh.name = 'fountain';
  scene.add(mesh);
  return { cfg, mesh, h, lean, out, mid: new THREE.Vector3(cfg.jets[0][0], cfg.jets[0][1], cfg.jets[0][2]) };
}

// light: preset landmark_glow (night) ; sun: how much daylight (0..1) falls on the water.
export function updateFountain(f, t, camera, light, sun) {
  if (!f) return;
  f.mesh.visible = f.mid.distanceTo(camera.position) < f.cfg.far_m;
  if (!f.mesh.visible) return;
  f.cfg.jets.forEach((j, i) => { f.h.array[i] = j[6] * jetHeight(f.cfg.jets, i, t, f.cfg); });
  f.cfg.jets.forEach((j, i) => { const k = jetLean(f.cfg.jets, i, t, f.cfg); f.lean.array.set([f.out[i][0] * k, f.out[i][1] * k], i * 2); });
  f.h.needsUpdate = true;
  f.lean.needsUpdate = true;
  const u = f.mesh.material.uniforms;
  u.uTime.value = t;
  u.uLight.value.setRGB(...f.cfg.color).multiplyScalar(f.cfg.glow * light);
  u.uSun.value.setRGB(1, 1, 1).multiplyScalar(f.cfg.day * sun);
}
