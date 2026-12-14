// Las Vegas 3D viewer: loads the tile manifest, streams tiles, exposes window.__metrics for eval.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { blendPresets, blendLight, todSegment, tourPoint, presetT } from './tod.js';

const metrics = { calls: 0, triangles: 0, tilesLoaded: 0, tilesTotal: 0, loadMs: 0, errors: [], done: false };
window.__metrics = metrics;
window.addEventListener('error', (e) => metrics.errors.push(String(e.message)));

const t0 = performance.now();
const renderer = new THREE.WebGLRenderer({ antialias: true, logarithmicDepthBuffer: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.toneMapping = THREE.AgXToneMapping;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(50, window.innerWidth / window.innerHeight, 1, 200000);
const sun = new THREE.DirectionalLight(0xffffff, 3);
const hemi = new THREE.HemisphereLight(0xbfd4ff, 0x6b5a45, 0.6);
scene.add(sun, hemi);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;

let manifest = null;

// City carpet (loop 6): web/carpet.glsl drawn on the terrain material (desert_ground*) from world position;
// data/carpet.json (manifest.carpet) becomes CP_* #defines, the emission scale is a uniform per preset.
const carpetUniforms = { uCarpetEmission: { value: 0.0 } };
let carpetGLSL = '';

function carpetDefines(cp, fp) {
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

function applyCarpet(material) {
  if (!material || !material.name.startsWith('desert_ground') || material.userData.lvCarpet) return;
  material.userData.lvCarpet = true;
  const defs = carpetDefines(manifest.carpet, manifest.facade);
  material.onBeforeCompile = (sh) => {
    sh.uniforms.uCarpetEmission = carpetUniforms.uCarpetEmission;
    sh.vertexShader = 'varying vec3 vLvWorld;\n' + sh.vertexShader.replace('#include <project_vertex>',
      '#include <project_vertex>\nvLvWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    sh.fragmentShader = 'varying vec3 vLvWorld;\nuniform float uCarpetEmission;\n' + defs + carpetGLSL + '\n' +
      sh.fragmentShader
        .replace('#include <color_fragment>', '#include <color_fragment>\nCarpet lvC = lv_carpet(vLvWorld.x, -vLvWorld.z, vLvWorld.y);\ndiffuseColor.rgb = lv_carpet_albedo(lvC);')
        .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += lv_carpet_glow(lvC, uCarpetEmission);');
  };
  material.needsUpdate = true;
}

// Window lights (loop 10): web/facade.glsl (the LV_Facade function, parity-tested against Blender) on every facade
// part, i.e. a mesh whose COLOR_0 carries (seed, facade_type / 255) with facade_type > 0 and TEXCOORD_0 = facade UV
// in metres. Occupancy + emission come from the blended lighting preset (window_occupancy / window_emission).
const facadeUniforms = {
  uWinOcc: { value: 0.0 }, uWinEmission: { value: 0.0 },
  uWinWarm: { value: new THREE.Color() }, uWinCool: { value: new THREE.Color() },
};
let facadeGLSL = '';
const FACADE_UNIFORMS = { bay_w_m: 'uBayW', floor_h_m: 'uFloorH', window_w_m: 'uWinW', window_h_m: 'uWinH', sill_m: 'uSill',
  hash_ku: 'uHashKu', hash_seed: 'uHashSeed', hash_k2: 'uHashK2', cool_share: 'uCoolShare' };

function isFacadeMesh(o) {
  const c = o.geometry && o.geometry.attributes.color;
  return Boolean(c && o.geometry.attributes.uv && c.itemSize >= 2 && c.count > 0 && c.getY(0) > 0.001);
}

function applyFacade(o) {
  const g = o.geometry;
  // Own attribute names so three.js never treats them as albedo colour or a texture UV.
  g.setAttribute('lvFacadeUV', g.attributes.uv);
  g.setAttribute('lvFacadeCol', g.attributes.color);
  const material = o.material.clone();  // facade meshes only; other meshes keep the shared material
  material.name = o.material.name + '__facade';
  const fp = manifest.facade;
  material.onBeforeCompile = (sh) => {
    for (const [k, u] of Object.entries(FACADE_UNIFORMS)) sh.uniforms[u] = { value: fp[k] };
    Object.assign(sh.uniforms, facadeUniforms);
    sh.vertexShader = 'attribute vec2 lvFacadeUV;\nattribute vec4 lvFacadeCol;\nvarying vec2 vLvUV;\nvarying vec2 vLvSeed;\n' +
      sh.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\nvLvUV = lvFacadeUV;\nvLvSeed = lvFacadeCol.xy;');
    sh.fragmentShader = 'varying vec2 vLvUV;\nvarying vec2 vLvSeed;\nuniform float uWinOcc;\nuniform float uWinEmission;\n' +
      'uniform vec3 uWinWarm;\nuniform vec3 uWinCool;\n' + facadeGLSL + '\n' +
      sh.fragmentShader.replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n' +
        'vec3 lvF = lv_facade(vLvUV, vLvSeed.x, uWinOcc);\n' +
        'totalEmissiveRadiance += step(0.001, vLvSeed.y) * uWinEmission * ((lvF.y - lvF.z) * uWinWarm + lvF.z * uWinCool);');
  };
  o.material = material;
}

// Gradient sky dome (loop 5): zenith -> haze_color at the horizon -> haze_color below it, so the
// viewer never shows lower sky past the far terrain (matches blender/haze.py below_horizon_world).
const skyUniforms = { zenith: { value: new THREE.Color() }, horizon: { value: new THREE.Color() } };
const skyDome = new THREE.Mesh(
  new THREE.SphereGeometry(180000, 32, 16),
  new THREE.ShaderMaterial({
    uniforms: skyUniforms, side: THREE.BackSide, depthWrite: false, fog: false,
    vertexShader: 'varying vec3 vDir; void main(){ vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: 'uniform vec3 zenith; uniform vec3 horizon; varying vec3 vDir; void main(){ float t = smoothstep(0.0, 0.35, vDir.y); gl_FragColor = vec4(mix(horizon, zenith, t), 1.0); }',
  }));
skyDome.renderOrder = -1;
skyDome.frustumCulled = false;
scene.add(skyDome);

function sunVector(elevDeg, azDeg) {
  const el = THREE.MathUtils.degToRad(elevDeg), az = THREE.MathUtils.degToRad(azDeg);
  // azimuth clockwise from north; scene axes x east, y up, z -north
  return new THREE.Vector3(Math.sin(az) * Math.cos(el), Math.sin(el), -Math.cos(az) * Math.cos(el));
}

function applyHaze(p) {
  // Shared haze: factor = 1 - exp(-(haze_density * viewZ)^2) is exactly THREE.FogExp2 (blender/haze.py).
  if (!scene.fog) scene.fog = new THREE.FogExp2(new THREE.Color(...p.haze_color), p.haze_density);
  scene.fog.color.setRGB(...p.haze_color);
  scene.fog.density = p.haze_density;
  skyUniforms.zenith.value.setRGB(...p.sky_zenith);
  skyUniforms.horizon.value.setRGB(...p.haze_color);
  scene.background = null;
}

// Key light of one preset: the sun when it is up, else the moon (night).
function lightFor(p) {
  if (!(p.sun_strength > 0)) {
    const d = sunVector(p.moon_elevation, p.moon_azimuth);
    return { dir: [d.x, d.y, d.z], color: p.moon_color, intensity: p.moon_strength };
  }
  const d = sunVector(Math.max(p.sun_elevation, 5), p.sun_azimuth);
  return { dir: [d.x, d.y, d.z], color: p.sun_color, intensity: p.sun_strength * 0.75 };
}

// Time of day (loop 8): t in [0, 1] over data/lighting.json time_of_day.stops; at a stop it is exactly that preset.
let timeOfDay = 0;
function applyTime(t) {
  const tod = manifest.lighting.time_of_day;
  const presets = manifest.lighting.presets;
  timeOfDay = Math.min(Math.max(t, 0), 1);
  const p = blendPresets(presets, tod.stops, timeOfDay);
  const seg = todSegment(tod.stops, timeOfDay);
  const L = blendLight(lightFor(presets[seg.a]), lightFor(presets[seg.b]), seg.w);
  applyHaze(p);
  carpetUniforms.uCarpetEmission.value = p.carpet_emission || 0.0;
  facadeUniforms.uWinOcc.value = p.window_occupancy || 0.0;
  facadeUniforms.uWinEmission.value = p.window_emission || 0.0;
  hemi.intensity = p.hemi_strength;
  sun.color = new THREE.Color(...L.color);
  sun.intensity = L.intensity;
  sun.position.set(...L.dir).multiplyScalar(10000);
  const slider = document.getElementById('tod');
  if (slider) slider.value = String(timeOfDay);
  const label = document.getElementById('todLabel');
  if (label) label.textContent = seg.w < 0.5 ? labelOf(seg.a) : labelOf(seg.b);
  return p;
}
window.__setTime = applyTime;

function labelOf(name) {
  const s = manifest.lighting.time_of_day.stops.find((x) => x.preset === name);
  return s ? s.label : name;
}

function applyPreset(name) {
  return applyTime(presetT(manifest.lighting.time_of_day.stops, name));
}

function setCamera(id) {
  stopTour();
  const cams = manifest.cameras;
  const c = cams.cameras.find((k) => k.id === id) || cams.cameras[0];
  camera.fov = c.fov_deg;
  camera.position.set(...c.pos);
  controls.target.set(...c.target);
  camera.lookAt(controls.target);
  camera.updateProjectionMatrix();
  skyDome.position.copy(camera.position);
  applyPreset(c.preset);
  renderer.render(scene, camera);
  metrics.calls = renderer.info.render.calls;
  metrics.triangles = renderer.info.render.triangles;
  return { calls: metrics.calls, triangles: metrics.triangles };
}
window.__setCamera = setCamera;

// Tour playback (loop 8): closed Catmull-Rom through data/splines.json tour.points, one lap per duration_s,
// looking at tour.look_at, played at tour.time_of_day. Orbit controls are off while it plays.
let tourU = 0, tourOn = false;
function tourAt(u) {
  const tour = manifest.tour;
  const p = tourPoint(tour.points, tour.closed, u);
  camera.position.set(...p);
  controls.target.set(...tour.look_at);  // so a later controls.update() keeps this aim
  camera.lookAt(controls.target);
  return p;
}
window.__tourAt = tourAt;

function startTour() {
  tourOn = true;
  controls.enabled = false;
  if (typeof manifest.tour.time_of_day === 'number') applyTime(manifest.tour.time_of_day);
  document.getElementById('tour').textContent = 'Pause tour';
}

function stopTour() {
  if (!tourOn) return;
  tourOn = false;
  controls.target.set(...manifest.tour.look_at);
  controls.enabled = true;
  document.getElementById('tour').textContent = 'Play tour';
}

function buildUI() {
  const tod = manifest.lighting.time_of_day;
  const slider = document.getElementById('tod');
  slider.addEventListener('input', () => applyTime(parseFloat(slider.value)));
  document.getElementById('tour').addEventListener('click', () => (tourOn ? stopTour() : startTour()));
  const box = document.getElementById('cams');
  for (const c of manifest.cameras.cameras.filter((k) => k.role !== 'check')) {
    const b = document.createElement('button');
    b.textContent = c.id.replace(/_/g, ' ');
    b.addEventListener('click', () => setCamera(c.id));
    box.appendChild(b);
  }
  window.addEventListener('keydown', (e) => {
    if (e.target && e.target.tagName === 'INPUT' && e.target.type !== 'range') return;
    if (e.key === 't') (tourOn ? stopTour() : startTour());
    const k = parseInt(e.key, 10);
    const cams = manifest.cameras.cameras.filter((c) => c.role !== 'check');
    if (k >= 1 && k <= cams.length) setCamera(cams[k - 1].id);
  });
  applyTime(tod.start);
}

const clock = new THREE.Clock();
function frame() {
  const dt = clock.getDelta();
  if (tourOn) {
    tourU = (tourU + dt / manifest.tour.duration_s) % 1;
    tourAt(tourU);
  } else {
    controls.update();
  }
  skyDome.position.copy(camera.position);
  renderer.render(scene, camera);
}

async function loadTiles() {
  const loader = new GLTFLoader();
  metrics.tilesTotal = manifest.tiles.length;
  await Promise.all(manifest.tiles.map((t) => loader.loadAsync(t.url).then((g) => {
    g.scene.name = t.id;
    // COLOR_0 carries the facade seed/type (see geo/export.py), never albedo.
    g.scene.traverse((o) => {
      if (!o.isMesh || !o.material) return;
      o.material.vertexColors = false;
      applyCarpet(o.material);
      if (isFacadeMesh(o)) applyFacade(o);
    });
    scene.add(g.scene);
    metrics.tilesLoaded += 1;
  }).catch((e) => metrics.errors.push(`${t.id}: ${e.message || e}`))));
}

async function main() {
  const cfg = await (await fetch('config.json')).json();
  manifest = await (await fetch(cfg.manifest)).json();
  carpetGLSL = await (await fetch('carpet.glsl')).text();
  facadeGLSL = await (await fetch('facade.glsl')).text();
  facadeUniforms.uWinWarm.value.setRGB(...manifest.facade.window_warm);
  facadeUniforms.uWinCool.value.setRGB(...manifest.facade.window_cool);
  await loadTiles();
  buildUI();
  setCamera(cfg.start_camera);
  metrics.loadMs = Math.round(performance.now() - t0);
  metrics.done = true;
  document.getElementById('hud').textContent = `${metrics.tilesLoaded}/${metrics.tilesTotal} tiles`;
  renderer.setAnimationLoop(frame);
}

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

main().catch((e) => { metrics.errors.push(String(e)); metrics.done = true; });
