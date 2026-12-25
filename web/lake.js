// The resort lake as a mirror (loop 33): a planar reflection of towers, neon, sky and the water show, broken up by ripples, over dark
// water. Drawn only near the lake; trees, cars and people stay out of the mirror to keep the second pass small.
import * as THREE from 'three';
import { Reflector } from 'three/addons/objects/Reflector.js';

const shader = {
  name: 'lake',
  uniforms: { color: { value: null }, tDiffuse: { value: null }, textureMatrix: { value: null }, uTime: { value: 0 }, uLit: { value: new THREE.Color() }, uRipple: { value: 0.016 } },
  vertexShader: `#include <common>
#include <logdepthbuf_pars_vertex>
uniform mat4 textureMatrix; varying vec4 vMirror; varying vec3 vWorld;
void main() {
  vMirror = textureMatrix * vec4(position, 1.0);
  vWorld = (modelMatrix * vec4(position, 1.0)).xyz;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  #include <logdepthbuf_vertex>
}`,
  fragmentShader: `#include <common>
#include <logdepthbuf_pars_fragment>
uniform vec3 color; uniform sampler2D tDiffuse; uniform float uTime; uniform vec3 uLit; uniform float uRipple; varying vec4 vMirror; varying vec3 vWorld;
float h(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float n(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + vec2(1, 1)), f.x), f.y) - 0.5; }
void main() {
  #include <logdepthbuf_fragment>
  vec3 v = cameraPosition - vWorld;
  float d = length(v), up = v.y / d;
  vec2 q = vWorld.xz;
  float w = n(q * 0.7 + uTime * 0.5) + 0.6 * n(q * 1.9 - uTime * 0.8) + 0.4 * n(q * 5.0 + uTime * 1.3) * (1.0 - smoothstep(60.0, 200.0, d));
  vec2 uv = vMirror.xy / vMirror.w + vec2(0.35, 1.0) * w * uRipple;  // ripples smear a reflection mostly towards the eye
  vec3 r = vec3(0.0);
  for (int k = -3; k <= 3; k++) r += texture2D(tDiffuse, uv + vec2(0.0, uRipple * 0.45 * float(k))).rgb * (0.25 - 0.0357 * abs(float(k)));
  r /= 1.3216;
  float f = 0.02 + 0.98 * pow(1.0 - clamp(up, 0.0, 1.0), 5.0);
  gl_FragColor = vec4(color * uLit + r * clamp(f * 1.15, 0.0, 1.0), 1.0);
}`,
};

export function newLake(cfg, scene, hidden, widthPx) {
  const shape = new THREE.Shape(cfg.lake.map(([e, n]) => new THREE.Vector2(e, n)));
  const m = new Reflector(new THREE.ShapeGeometry(shape), { textureWidth: widthPx, textureHeight: Math.round(widthPx * 0.5625), color: new THREE.Color(...cfg.water), shader, multisample: 0 });
  m.rotation.x = -Math.PI / 2;  // shape x, y = east, north
  m.position.y = cfg.lake_y;
  m.name = 'lake';
  const mirror = m.onBeforeRender;
  m.onBeforeRender = (...a) => {
    const off = hidden().filter((o) => o && o.visible);
    off.forEach((o) => { o.visible = false; });
    mirror.apply(m, a);
    off.forEach((o) => { o.visible = true; });
  };
  scene.add(m);
  return { m, mid: new THREE.Vector3(cfg.jets[0][0], cfg.lake_y, cfg.jets[0][2]), far: cfg.mirror_m };
}

// lit: how bright the light on the water is (linear, times the water colour).
export function updateLake(l, t, camera, lit) {
  if (!l) return;
  l.m.visible = l.mid.distanceTo(camera.position) < l.far;
  l.m.material.uniforms.uTime.value = t;
  l.m.material.uniforms.uLit.value.setScalar(lit);
}
