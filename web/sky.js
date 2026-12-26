// Sky, ambient light and sun shadows (loop 21). lv_sky() is the one sky of both renderers (blender/sky.py builds the same math as world
// nodes): haze colour at the horizon, zenith colour above, a soft glow around the sun, haze below the horizon. The viewer also turns it
// into an environment map (PMREM), so ambient light and glass reflections match Cycles' world light; the lower half of that map carries
// the light the ground throws back, which Cycles gets from its own bounces.
import * as THREE from 'three';

export const SKY_GLSL = `
uniform vec3 uZenith; uniform vec3 uHorizon; uniform vec3 uGlowColor; uniform vec3 uSunDir; uniform float uGlow; uniform float uFalloff;
vec3 lv_sky(vec3 d) {
  float up = max(d.y, 0.0);
  vec3 col = mix(uZenith, uHorizon, pow(1.0 - up, uFalloff));
  float s = max(dot(d, uSunDir), 0.0);
  return col + uGlowColor * uGlow * (0.25 * pow(s, 6.0) + pow(s, 48.0)) * smoothstep(-0.05, 0.05, d.y);
}`;

export const skyUniforms = {
  uZenith: { value: new THREE.Color() }, uHorizon: { value: new THREE.Color() }, uGlowColor: { value: new THREE.Color() },
  uSunDir: { value: new THREE.Vector3(0, 1, 0) }, uGlow: { value: 0 }, uFalloff: { value: 5 },
  uBounce: { value: new THREE.Color() }, uDisc: { value: 0 },
};

function domeMaterial(body) {
  return new THREE.ShaderMaterial({
    uniforms: skyUniforms, side: THREE.BackSide, depthWrite: false, fog: false,
    vertexShader: 'varying vec3 vDir; void main(){ vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: `varying vec3 vDir;\n${SKY_GLSL}\nuniform vec3 uBounce; uniform float uDisc;\nvoid main(){ vec3 d = normalize(vDir);\n${body}\n}`,
  });
}

// Visible dome: haze colour below the horizon (a smooth step over ~0.35 deg, as blender/haze.py) and the sun's disc.
export function newSkyDome() {
  const dome = new THREE.Mesh(new THREE.SphereGeometry(180000, 48, 24), domeMaterial(
    'vec3 c = mix(uHorizon, lv_sky(d), smoothstep(-0.006, 0.0, d.y)); c += uGlowColor * uDisc * smoothstep(0.99993, 0.99997, dot(d, uSunDir)); gl_FragColor = vec4(c, 1.0);'));
  dome.renderOrder = -1;
  dome.frustumCulled = false;
  return dome;
}

export function newEnvironment(renderer) {
  const scene = new THREE.Scene();
  scene.add(new THREE.Mesh(new THREE.SphereGeometry(100, 32, 16), domeMaterial(
    'gl_FragColor = vec4(mix(uBounce, lv_sky(d), smoothstep(-0.08, 0.02, d.y)), 1.0);')));
  return { scene, pmrem: new THREE.PMREMGenerator(renderer), target: null, dirty: true };
}

export function refreshEnvironment(env, mainScene) {
  if (!env.dirty) return;
  env.dirty = false;
  const t = env.pmrem.fromScene(env.scene, 0, 1, 200);
  mainScene.environment = t.texture;
  if (env.target) env.target.dispose();
  env.target = t;
}

// Sky uniforms of one blended preset. dir / color / intensity: the key light (sun or moon).
export function applySky(p, light) {
  skyUniforms.uZenith.value.setRGB(...p.sky_zenith);
  skyUniforms.uHorizon.value.setRGB(...p.haze_color);
  skyUniforms.uFalloff.value = p.sky_falloff;
  skyUniforms.uGlow.value = p.sun_glow;
  skyUniforms.uGlowColor.value.setRGB(...light.color);
  skyUniforms.uSunDir.value.set(...light.dir);
  skyUniforms.uDisc.value = p.sun_glow > 0 ? 30 : 0;
  // Light leaving the ground: albedo x (sun + sky irradiance) / pi, 0.6 for what buildings hide; at night the lit streets.
  const g = p.ground_albedo, cosz = Math.max(light.dir[1], 0), k = light.intensity * cosz * (1 / Math.PI) * 0.6;
  const sky = p.sky_zenith.map((z, i) => 0.6 * (0.55 * z + 0.45 * p.haze_color[i]));
  skyUniforms.uBounce.value.setRGB(...[0, 1, 2].map((i) => g[i] * (k * light.color[i] + sky[i]) + p.street_bounce[i]));
}

// One sun shadow map that follows the view: a square around the point the camera looks at on the ground, as wide as the camera is high.
// The city is static, so the map is redrawn only after the camera, the light or the loaded tiles changed enough.
export function setupShadows(renderer, sun, size) {
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate = false;
  sun.castShadow = true;
  sun.shadow.mapSize.set(size, size);
  return { focus: new THREE.Vector3(1e9, 0, 0), dir: new THREE.Vector3(), half: 0, dirty: true };
}

export function updateShadows(st, renderer, sun, camera, dir, cfg) {
  if (sun.intensity < cfg.min_light) { if (sun.castShadow) { sun.castShadow = false; renderer.shadowMap.needsUpdate = true; } return; }
  sun.castShadow = true;
  const f = new THREE.Vector3();
  camera.getWorldDirection(f);
  const low = 1 + 2 * (1 - THREE.MathUtils.smoothstep(dir.y, 0.15, 0.5));  // a low sun throws shade three times as far: the map grows with it (loop 47)
  const h = Math.max(camera.position.y, 10), half = Math.min(cfg.max_half_m, Math.max(cfg.min_half_m, h * cfg.height_factor) * low);
  const reach = Math.min(half * 0.85, f.y < -0.02 ? h / -f.y * Math.hypot(f.x, f.z) : half);
  const flat = Math.hypot(f.x, f.z) || 1;
  const focus = new THREE.Vector3(camera.position.x + f.x / flat * reach, 0, camera.position.z + f.z / flat * reach);
  if (!st.dirty && focus.distanceTo(st.focus) < half * 0.12 && Math.abs(half - st.half) < half * 0.2 && dir.angleTo(st.dir) < 0.004) return;
  st.dirty = false;
  st.dir.copy(dir);
  st.half = half;
  const texel = 2 * half / sun.shadow.mapSize.x;
  focus.x = Math.round(focus.x / texel) * texel;  // steps of whole texels: edges do not crawl
  focus.z = Math.round(focus.z / texel) * texel;
  st.focus.copy(focus);
  st.away = 1.4 * half + 700;
  const c = sun.shadow.camera, away = st.away;
  Object.assign(c, { left: -half, right: half, top: half, bottom: -half, near: 10, far: 2 * away });
  c.updateProjectionMatrix();
  sun.position.copy(focus).addScaledVector(dir, away);
  sun.target.position.copy(focus);
  sun.target.updateMatrixWorld();
  sun.shadow.bias = -(0.1 + 0.5 * texel) / (2 * away);  // in metres: over 5 m of it had eaten the shade under cars and eaves (loop 46)
  sun.shadow.normalBias = texel * 1.2;
  renderer.shadowMap.needsUpdate = true;
}
