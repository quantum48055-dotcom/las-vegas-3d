// Las Vegas 3D viewer: loads the tile manifest, streams tiles, exposes window.__metrics for eval.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { blendPresets, blendLight, todSegment, tourPoint, presetT } from './tod.js';
import { newSkyDome, newEnvironment, refreshEnvironment, applySky, setupShadows, updateShadows } from './sky.js';
import { projectPoint, toScreen, cardLines, nearestHotspot } from './hotspots.js';
import { carpetDefines, FACADE_UNIFORMS, LED_UNIFORMS } from './shader_params.js';
import { buildCellGrid, newFades, stepFades, writeFades, LOD_PARS } from './lod.js';
import { newProps, parseProps, updateProps, propUniforms } from './props.js';
import { newStreamState, streamStep, markLoaded, markUnloaded, markFailed } from './stream.js';

const metrics = { calls: 0, triangles: 0, tilesLoaded: 0, tilesTotal: 0, tilesWanted: 0, tilesStreamed: 0, loads: 0,
  unloads: 0, loadMs: 0, errors: [], done: false };
window.__metrics = metrics;
window.addEventListener('error', (e) => metrics.errors.push(String(e.message)));

const t0 = performance.now();
const renderer = new THREE.WebGLRenderer({ antialias: true, logarithmicDepthBuffer: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.toneMapping = THREE.AgXToneMapping;
renderer.info.autoReset = false;  // draw() counts the whole frame, bloom passes included
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(50, window.innerWidth / window.innerHeight, 1, 200000);
const sun = new THREE.DirectionalLight(0xffffff, 3);
scene.add(sun, sun.target);
const controls = new OrbitControls(camera, renderer.domElement);

// Bloom (loop 13, #2): RenderPass (linear HDR, half float) -> UnrealBloomPass -> OutputPass (AgX + sRGB), the same order
// as Blender's compositor Glare "Bloom" before the view transform (blender/bloom.py). Strength per lighting preset
// (bloom_strength), radius/threshold from data/lighting.json bloom; strength 0 (day) skips the bloom pass.
// Every frame goes through the composer (loop 14): the sky dome and every material reach the same AgX + sRGB output, day and
// night; a 4x multisampled half-float target keeps edges smooth.
const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(window.innerWidth, window.innerHeight,
  { type: THREE.HalfFloatType, samples: 4 }));
composer.setPixelRatio(renderer.getPixelRatio());
composer.addPass(new RenderPass(scene, camera));
const bloomPass = new UnrealBloomPass(new THREE.Vector2(window.innerWidth, window.innerHeight), 0, 0.45, 0.9);
composer.addPass(bloomPass);
// Grade (loop 21): saturation around luminance, contrast around 0.18, on scene-linear colour (blender/bloom.py add_grade).
const gradePass = new ShaderPass({
  uniforms: { tDiffuse: { value: null }, uContrast: { value: 1 }, uSaturation: { value: 1 } },
  vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
  fragmentShader: `varying vec2 vUv; uniform sampler2D tDiffuse; uniform float uContrast; uniform float uSaturation;
    void main(){ vec3 c = texture2D(tDiffuse, vUv).rgb; c = mix(vec3(dot(c, vec3(0.2126, 0.7152, 0.0722))), c, uSaturation);
      gl_FragColor = vec4(0.18 * pow(max(c, vec3(0.0)) / 0.18, vec3(uContrast)), 1.0); }`,
});
composer.addPass(gradePass);
composer.addPass(new OutputPass());
function draw() {
  refreshEnvironment(environment, scene);
  if (shadows) updateShadows(shadows, renderer, sun, camera, lightDir, manifest.lighting.shadows);
  renderer.info.reset();
  bloomPass.enabled = bloomPass.strength > 0;
  composer.render();
}
controls.enableDamping = true;

let manifest = null;

// City carpet (loop 6): web/carpet.glsl drawn on the terrain material (desert_ground*) from world position;
// data/carpet.json (manifest.carpet) becomes CP_* #defines, the emission scale is a uniform per preset.
const carpetUniforms = { uCarpetEmission: { value: 0.0 } };
let carpetGLSL = '';

// Several shader patches can sit on one material (facade windows, LED, LOD fade): they run in order and name the program.
function patchMaterial(material, key, fn) {
  const list = material.userData.lvPatches || [];
  list.push([key, fn]);
  material.userData.lvPatches = list;
  material.onBeforeCompile = (sh) => { for (const [, f] of list) f(sh); };
  material.customProgramCacheKey = () => list.map((p) => p[0]).join('|');
  material.needsUpdate = true;
}

function applyCarpet(material) {
  if (!material || !material.name.startsWith('desert_ground') || material.userData.lvCarpet) return;
  material.userData.lvCarpet = true;
  const defs = carpetDefines(manifest.carpet, manifest.facade);
  patchMaterial(material, 'carpet', (sh) => {
    sh.uniforms.uCarpetEmission = carpetUniforms.uCarpetEmission;
    sh.vertexShader = 'varying vec3 vLvWorld;\n' + sh.vertexShader.replace('#include <project_vertex>',
      '#include <project_vertex>\nvLvWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;');
    sh.fragmentShader = 'varying vec3 vLvWorld;\nuniform float uCarpetEmission;\n' + defs + carpetGLSL + '\n' +
      sh.fragmentShader
        .replace('#include <color_fragment>', '#include <color_fragment>\nCarpet lvC = lv_carpet(vLvWorld.x, -vLvWorld.z, vLvWorld.y);\ndiffuseColor.rgb = lv_carpet_albedo(lvC);')
        .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += lv_carpet_glow(lvC, uCarpetEmission);');
  });
}

// Window lights (loop 10): web/facade.glsl (the LV_Facade function, parity-tested against Blender) on every facade
// part, i.e. a mesh whose COLOR_0 carries (seed, facade_type / 255) with facade_type > 0 and TEXCOORD_0 = facade UV
// in decimetres (geo/optimize.mjs). Occupancy + emission come from the blended lighting preset (window_occupancy / window_emission).
const facadeUniforms = {
  uWinOcc: { value: 0.0 }, uWinEmission: { value: 0.0 },
  uWinWarm: { value: new THREE.Color() }, uWinCool: { value: new THREE.Color() },
};
let facadeGLSL = '';

function isFacadeMesh(o) {
  const c = o.geometry && o.geometry.attributes.color;
  if (!(c && o.geometry.attributes.uv && c.itemSize >= 2 && c.count > 0)) return false;
  return /building$/.test(o.material.name) || c.getY(0) > 0.001;  // vertex order changes in compression: never judge a tile by vertex 0
}

function applyFacade(o) {
  const g = o.geometry;
  // Own attribute names so three.js never treats them as albedo colour or a texture UV.
  g.setAttribute('lvFacadeUV', g.attributes.uv);
  g.setAttribute('lvFacadeCol', g.attributes.color);
  const styled = /building$/.test(o.material.name);  // buildings take walls, glass and window shapes from the style table (loop 18)
  const material = o.material.clone();  // facade meshes only; other meshes keep the shared material
  material.name = o.material.name + '__facade';
  material.userData = {};
  const fp = manifest.facade, n = fp.styles.length;
  patchMaterial(material, styled ? 'facade-styled' : 'facade', (sh) => {
    for (const [k, u] of Object.entries(FACADE_UNIFORMS)) sh.uniforms[u] = { value: fp[k] };
    Object.assign(sh.uniforms, facadeUniforms);
    sh.uniforms.uStWall = { value: fp.styles.map((s) => new THREE.Vector3(...s.wall)) };
    sh.uniforms.uStGlass = { value: fp.styles.map((s) => new THREE.Vector3(...s.glass)) };
    sh.uniforms.uStPar = { value: fp.styles.map((s) => new THREE.Vector3(s.open, s.blank, s.occ)) };
    sh.uniforms.uGlass = { value: new THREE.Vector3(fp.wall_rough, fp.glass_rough, fp.glass_metal) };
    // seed, type and style are flat: an interpolated seed drifts in the last bits and flips window hashes inside one wall.
    sh.vertexShader = 'attribute vec2 lvFacadeUV;\nattribute vec4 lvFacadeCol;\nvarying vec2 vLvUV;\nflat varying vec3 vLvSeed;\n' +
      sh.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\nvLvUV = lvFacadeUV * 0.1;\nvLvSeed = lvFacadeCol.xyz;');
    sh.fragmentShader = `varying vec2 vLvUV;\nflat varying vec3 vLvSeed;\nuniform float uWinOcc;\nuniform float uWinEmission;\n` +
      `uniform vec3 uWinWarm;\nuniform vec3 uWinCool;\nuniform vec3 uStWall[${n}];\nuniform vec3 uStGlass[${n}];\nuniform vec3 uStPar[${n}];\nuniform vec3 uGlass;\n` +
      facadeGLSL + '\n' + sh.fragmentShader
        .replace('#include <color_fragment>', '#include <color_fragment>\n' + (styled
          ? 'int lvS = int(vLvSeed.z * 255.0 + 0.5);\nvec3 lvP = uStPar[lvS];\nfloat lvWall = step(0.001, vLvSeed.y);\n' +
            'vec3 lvF = lvWall * lv_facade_aa(vLvUV, vLvSeed.x, uWinOcc * lvP.z, lvP.xy);\ndiffuseColor.rgb = mix(uStWall[lvS], uStGlass[lvS], lvF.x);'
          : 'vec3 lvF = step(0.001, vLvSeed.y) * lv_facade_aa(vLvUV, vLvSeed.x, uWinOcc, vec2(0.0));'))
        .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>' + (styled ? '\nroughnessFactor = mix(uGlass.x, uGlass.y, lvF.x);' : ''))
        .replace('#include <metalnessmap_fragment>', '#include <metalnessmap_fragment>' + (styled ? '\nmetalnessFactor = uGlass.z * lvF.x;' : ''))
        .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n' +
          'totalEmissiveRadiance += uWinEmission * ((lvF.y - lvF.z) * uWinWarm + lvF.z * uWinCool);');
  });
  o.material = material;
}

// LED content (loop 13, #2): web/led.glsl (the LV_LED function, parity-tested against Blender) on every LED part
// (landmarks.json parts with led: true, matched by glTF material name; TEXCOORD_0 = angle fraction, height fraction).
// Emission per blended preset (led_emission); the bands drift with uLedTime (Cycles renders t = 0).
const ledUniforms = { uLedEmission: { value: 0.0 }, uLedTime: { value: 0.0 }, uLedA: { value: new THREE.Color() }, uLedB: { value: new THREE.Color() } };
let ledGLSL = '';
// Lidar ground (loop 16): baked albedo + night glow textures per tile; the glow scales with the preset (ground_glow).
const groundMaterials = new Set();
let groundGlow = 0;
const glowMaterials = new Set();  // glow_* landmark materials (floodlights, bulbs), scaled by landmark_glow (loop 19)
let landmarkGlow = 0;
let ledMaterialNames = new Set();

function isLedMesh(o) {
  return Boolean(o.geometry && o.geometry.attributes.uv && ledMaterialNames.has(o.material.name));
}

function applyLed(o) {
  const material = o.material.clone();
  material.name = o.material.name + '__led';
  material.userData = {};
  const lp = manifest.led;
  patchMaterial(material, 'led', (sh) => {
    for (const [k, u] of Object.entries(LED_UNIFORMS)) sh.uniforms[u] = { value: lp[k] };
    Object.assign(sh.uniforms, ledUniforms);
    sh.vertexShader = 'varying vec2 vLvLed;\n' +
      sh.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\nvLvLed = uv;');
    sh.fragmentShader = 'varying vec2 vLvLed;\nuniform float uLedEmission;\n' + ledGLSL + '\n' +
      sh.fragmentShader.replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n' +
        'totalEmissiveRadiance += uLedEmission * lv_led(vLvLed.x, vLvLed.y, uLedTime);');
  });
  o.material = material;
}

// LOD crossfade (loop 17, web/lod.js): far-city fragments drop out where their cell's tile has faded in; tile fragments use the
// tile's own fade, so a building that overhangs its cell stays whole.
let cellGrid = null, fadeBytes = null;
const fades = newFades();
const lodUniforms = { uLodFade: { value: null }, uLodGrid: { value: new THREE.Vector4() } };

function initLod() {
  cellGrid = buildCellGrid(manifest.tiles);
  fadeBytes = new Uint8Array(cellGrid.ni * cellGrid.nj);
  const tex = new THREE.DataTexture(fadeBytes, cellGrid.ni, cellGrid.nj, THREE.RedFormat);
  tex.unpackAlignment = 1;
  lodUniforms.uLodFade.value = tex;
  lodUniforms.uLodGrid.value.set(cellGrid.i0, cellGrid.j0, cellGrid.ni, cellGrid.nj);
}

function applyLod(material, far, tileFade) {
  patchMaterial(material, far ? 'lodfar' : 'lodtile', (sh) => {
    Object.assign(sh.uniforms, lodUniforms, { uTileFade: tileFade });
    sh.vertexShader = 'varying vec2 vLodEN;\n' + sh.vertexShader.replace('#include <project_vertex>',
      '#include <project_vertex>\nvec4 lodW = modelMatrix * vec4(transformed, 1.0);\nvLodEN = vec2(lodW.x, -lodW.z);');
    sh.fragmentShader = LOD_PARS + '\nuniform float uTileFade;\n' + sh.fragmentShader.replace('#include <clipping_planes_fragment>',
      '#include <clipping_planes_fragment>\n' + (far ? 'if (lv_dither(gl_FragCoord.xy) < lv_cell_fade(vLodEN)) discard;'
        : 'if (lv_dither(gl_FragCoord.xy) >= uTileFade) discard;'));
  });
}

function updateFades(dt) {
  for (const id of stepFades(fades, dt, manifest.streaming.fade_s)) freeTile(id);
  for (const [id, f] of Object.entries(fades)) { const g = tileGroups.get(id); if (g) g.userData.fade.value = f.fade; }
  writeFades(fades, cellGrid, fadeBytes);
  lodUniforms.uLodFade.value.needsUpdate = true;
}

// Sky dome, environment light and sun shadows (loop 21): web/sky.js, the same sky function as blender/sky.py.
const skyDome = newSkyDome();
scene.add(skyDome);
const environment = newEnvironment(renderer);
let shadows = null;
const lightDir = new THREE.Vector3(0, 1, 0);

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
  scene.background = null;
}

// Key light of one preset: the sun when it is up, else the moon (night).
function lightFor(p) {
  if (!(p.sun_strength > 0)) {
    const d = sunVector(p.moon_elevation, p.moon_azimuth);
    return { dir: [d.x, d.y, d.z], color: p.moon_color, intensity: p.moon_strength };
  }
  const d = sunVector(p.sun_elevation, p.sun_azimuth);
  return { dir: [d.x, d.y, d.z], color: p.sun_color, intensity: p.sun_strength };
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
  ledUniforms.uLedEmission.value = p.led_emission || 0.0;
  groundGlow = p.ground_glow || 0.0;
  for (const m of groundMaterials) m.emissiveIntensity = groundGlow;
  propUniforms.uLampEmission.value = p.lamp_emission || 0.0;
  landmarkGlow = p.landmark_glow || 0.0;
  for (const m of glowMaterials) m.emissiveIntensity = landmarkGlow;
  bloomPass.strength = (p.bloom_strength || 0.0) * manifest.lighting.bloom.viewer_scale;
  gradePass.uniforms.uContrast.value = p.contrast;
  gradePass.uniforms.uSaturation.value = p.saturation;
  renderer.toneMappingExposure = 2 ** (p.exposure || 0);  // stops, as Blender's view exposure (loop 14)
  sun.color = new THREE.Color(...L.color);
  sun.intensity = L.intensity;
  lightDir.set(...L.dir);
  sun.position.copy(sun.target.position).addScaledVector(lightDir, 6000);
  applySky(p, L);
  environment.dirty = true;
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
  exitPano();
  const cams = manifest.cameras;
  const c = cams.cameras.find((k) => k.id === id) || cams.cameras[0];
  camera.fov = c.fov_deg;
  camera.position.set(...c.pos);
  controls.target.set(...c.target);
  camera.lookAt(controls.target);
  camera.updateProjectionMatrix();
  skyDome.position.copy(camera.position);
  applyPreset(c.preset);
  draw();
  metrics.calls = renderer.info.render.calls;
  metrics.triangles = renderer.info.render.triangles;
  return { calls: metrics.calls, triangles: metrics.triangles };
}
// Eval hook: set a camera, stream its tile set in, then render and report (probe.js screenshots after this).
window.__setCamera = async (id) => { setCamera(id); await settleTiles(); return setCamera(id); };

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
window.__lv = { bloomPass, scene, camera, renderer, controls, sun, draw, resume: () => renderer.setAnimationLoop(frame) };  // eval + debugging handles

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

// Hotspots (loop 11, P5): manifest.hotspots (geo/hotspots.py from data/hotspots.json + landmarks.json) become
// screen-space markers, a "Places" list and a card with facts, a fly-to view and a panorama slot. Marker
// positions use web/hotspots.js projectPoint (the same math eval/hotspot_check.mjs runs). Text via textContent.
let cfg = null, spotEls = [], openId = null, panoMesh = null;

function hotspotById(id) { return manifest.hotspots.find((h) => h.id === id); }

function flyTo(id) {
  const h = hotspotById(id);
  if (!h) return null;
  stopTour();
  exitPano();
  camera.fov = h.view.fov_deg;
  camera.position.set(...h.view.pos);
  controls.target.set(...h.view.target);
  camera.lookAt(controls.target);
  camera.updateProjectionMatrix();
  if (h.preset) applyPreset(h.preset);
  return h.view;
}

function openCard(id) {
  const h = hotspotById(id);
  const card = document.getElementById('card');
  if (!h) { card.hidden = true; openId = null; return null; }
  openId = id;
  const L = cardLines(h);
  card.querySelector('.title').textContent = L.title;
  card.querySelector('.facts').textContent = L.facts;
  card.querySelector('.blurb').textContent = L.blurb;
  const pano = card.querySelector('.pano');
  const url = h.pano && cfg.panos ? cfg.panos[h.pano] : null;
  pano.disabled = !url;
  pano.title = url ? 'Open the 360° panorama' : 'Panorama arrives with the photoreal pass';
  card.hidden = false;
  spotEls.forEach((el) => el.classList.toggle('open', el.dataset.id === id));
  return L;
}

function closeCard() { openCard(null); }

// Panorama slot: config.json panos[key] = equirect image URL (P6 Cycles render). Shown on a back-faced sphere
// around the hotspot's view position; orbiting turns in place. Exit restores the city.
function showPano(id) {
  const h = hotspotById(id);
  const url = h && h.pano && cfg.panos ? cfg.panos[h.pano] : null;
  if (!url) return false;
  flyTo(id);
  new THREE.TextureLoader().load(url, (tex) => {
    tex.colorSpace = THREE.SRGBColorSpace;
    exitPano();
    panoMesh = new THREE.Mesh(new THREE.SphereGeometry(400, 64, 32),
      new THREE.MeshBasicMaterial({ map: tex, side: THREE.BackSide, fog: false, depthTest: false }));
    panoMesh.position.copy(camera.position);
    panoMesh.renderOrder = 10;
    scene.add(panoMesh);
    const dir = new THREE.Vector3().subVectors(controls.target, camera.position).normalize();
    controls.target.copy(camera.position).add(dir.multiplyScalar(1));
    document.getElementById('card').querySelector('.pano').textContent = 'Exit panorama';
  }, undefined, (e) => metrics.errors.push(`pano ${id}: ${e.message || e}`));
  return true;
}

function exitPano() {
  if (!panoMesh) return;
  scene.remove(panoMesh);
  panoMesh.geometry.dispose();
  panoMesh.material.map.dispose();
  panoMesh.material.dispose();
  panoMesh = null;
  document.getElementById('card').querySelector('.pano').textContent = 'Panorama';
}

function buildHotspots() {
  const layer = document.getElementById('spots');
  const list = document.getElementById('places');
  for (const h of manifest.hotspots) {
    const el = document.createElement('button');
    el.className = 'spot';
    el.dataset.id = h.id;
    el.title = h.label;
    el.addEventListener('click', () => openCard(h.id));
    layer.appendChild(el);
    spotEls.push(el);
    const b = document.createElement('button');
    b.textContent = h.label;
    b.addEventListener('click', () => { openCard(h.id); flyTo(h.id); });
    list.appendChild(b);
  }
  const card = document.getElementById('card');
  card.querySelector('.close').addEventListener('click', closeCard);
  card.querySelector('.fly').addEventListener('click', () => openId && flyTo(openId));
  card.querySelector('.pano').addEventListener('click', () => (panoMesh ? exitPano() : openId && showPano(openId)));
  window.addEventListener('keydown', (e) => { if (e.key === 'Escape') { exitPano(); closeCard(); } });
}

function updateHotspots() {
  const cam = { pos: camera.position.toArray(), target: controls.target.toArray(), fov_deg: camera.fov };
  const w = renderer.domElement.clientWidth, hgt = renderer.domElement.clientHeight;
  const near = tourOn ? nearestHotspot(manifest.hotspots, cam.pos, manifest.tour.highlight_m || 900) : -1;
  manifest.hotspots.forEach((h, i) => {
    const s = toScreen(projectPoint(cam, camera.aspect, h.anchor), w, hgt);
    const el = spotEls[i];
    el.hidden = !s.inside || Boolean(panoMesh);
    el.style.transform = `translate(${s.left.toFixed(1)}px, ${s.top.toFixed(1)}px)`;
    el.classList.toggle('near', i === near);
  });
}

window.__hotspots = {
  ids: () => manifest.hotspots.map((h) => h.id), open: openCard, flyTo, showPano, close: closeCard,
  screen: () => spotEls.map((el) => ({ id: el.dataset.id, hidden: el.hidden, transform: el.style.transform })),
};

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
  updateHotspots();
  ledUniforms.uLedTime.value += dt;
  streamAcc += dt;
  updateFades(dt);
  updateProps(props, camera.position, false);
  if (streamAcc >= manifest.streaming.update_s) { streamAcc = 0; streamUpdate(); }
  draw();
}

// Tile streaming (loop 12, #7): web/stream.js decides from the camera (plus the tour point lookahead_s ahead) which
// tiles to load and unload, with data/streaming.json distances, an in-flight cap and LRU eviction; the far terrain
// ring (always_kinds) loads at start and stays. main() waits only for the start camera's tile set.
const streamState = newStreamState();
const tileGroups = new Map();
const everLoaded = new Set();
let props = null;  // instanced trees, streetlights, rooftop units (loop 20, web/props.js)
let streamAcc = 0, streamClock = 0;
const gltfLoader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);

function currentViews() {
  const dir = new THREE.Vector3();
  camera.getWorldDirection(dir);
  const p = camera.position;
  const views = [{ pos: [p.x, p.y, p.z], target: [p.x + dir.x, p.y + dir.y, p.z + dir.z], fov_deg: camera.fov, aspect: camera.aspect }];
  if (tourOn) {
    const tour = manifest.tour;
    const ahead = tourPoint(tour.points, tour.closed, (tourU + manifest.streaming.lookahead_s / tour.duration_s) % 1);
    views.push({ pos: ahead, target: tour.look_at, fov_deg: camera.fov, aspect: camera.aspect });
  }
  return views;
}

function loadTile(t) {
  if (tileGroups.has(t.id)) {  // still fading out: turn it around instead of fetching it again
    fades[t.id].target = 1;
    markLoaded(streamState, t.id, streamClock);
    return Promise.resolve();
  }
  const propsFile = t.props ? fetch(t.url.replace(/glb$/, 'props')).then((r) => { if (!r.ok) throw new Error('props ' + r.status); return r.arrayBuffer(); }) : null;
  return Promise.all([gltfLoader.loadAsync(t.url), propsFile]).then(([g, buf]) => {
    if (buf) { props.tiles.set(t.id, parseProps(buf, t)); props.dirty = true; }
    g.scene.name = t.id;
    const tileFade = { value: 0 };
    g.scene.userData.fade = tileFade;
    const patched = new Set();
    // COLOR_0 carries the facade seed/type (see geo/export.py), never albedo.
    g.scene.traverse((o) => {
      if (!o.isMesh || !o.material) return;
      o.material.vertexColors = false;
      applyCarpet(o.material);
      if (/^(lidar|far)_ground/.test(o.material.name)) {
        groundMaterials.add(o.material);
        o.material.emissiveIntensity = groundGlow;
        if (o.material.map) o.material.map.anisotropy = 8;
      }
      if (o.material.name.startsWith('glow_')) { glowMaterials.add(o.material); o.material.emissiveIntensity = landmarkGlow; }
      o.castShadow = t.kind !== 'far' && t.kind !== 'ring' && !/_ground/.test(o.material.name);
      o.receiveShadow = true;
      if (isFacadeMesh(o)) applyFacade(o);
      else if (isLedMesh(o)) applyLed(o);
      if (t.kind !== 'ring' && !patched.has(o.material)) {
        patched.add(o.material);
        applyLod(o.material, t.kind === 'far', tileFade);
      }
    });
    scene.add(g.scene);
    tileGroups.set(t.id, g.scene);
    shadows.dirty = true;
    if (cellGrid.cells[t.id]) fades[t.id] = { fade: 0, target: 1 };
    markLoaded(streamState, t.id, streamClock);
    everLoaded.add(t.id);
    metrics.loads += 1;
  }).catch((e) => { markFailed(streamState, t.id, streamClock, manifest.streaming); metrics.errors.push(`${t.id}: ${e.message || e}`); });
}

function unloadTile(id) {
  if (fades[id]) fades[id].target = 0;  // fades out first, freeTile() follows (updateFades)
  markUnloaded(streamState, id);
  metrics.unloads += 1;
}

function freeTile(id) {
  const g = tileGroups.get(id);
  if (!g) return;
  scene.remove(g);
  if (props.tiles.delete(id)) props.dirty = true;
  g.traverse((o) => {
    if (o.geometry) o.geometry.dispose();
    for (const m of [].concat(o.material || [])) {
      groundMaterials.delete(m);
      glowMaterials.delete(m);
      if (m.map) m.map.dispose();
      if (m.emissiveMap) m.emissiveMap.dispose();
      m.dispose();
    }
  });
  tileGroups.delete(id);
}

function streamUpdate() {
  streamClock = performance.now() / 1000;
  const step = streamStep(streamState, manifest.tiles, currentViews(), manifest.streaming, streamClock);
  step.unload.forEach(unloadTile);
  const byId = Object.fromEntries(manifest.tiles.map((t) => [t.id, t]));
  const pending = step.load.map((id) => loadTile(byId[id]));
  metrics.tilesWanted = step.wanted;
  metrics.wantedMissing = step.wantedIds.filter((id) => !(id in streamState.resident) && !(id in streamState.failed)).length;
  metrics.tilesLoaded = Object.keys(streamState.resident).length;
  metrics.tilesStreamed = everLoaded.size;
  const hud = document.getElementById('hud');
  if (hud) hud.textContent = `${metrics.tilesLoaded}/${metrics.tilesTotal} tiles`;
  return Promise.all(pending);
}
window.__stream = { state: () => JSON.parse(JSON.stringify(streamState)), update: streamUpdate, settle: () => settleTiles() };

// Stream until the current view's wanted set is resident (bounded by tile count, in-flight cap per step).
async function settleTiles() {
  metrics.tilesTotal = manifest.tiles.length;
  for (let i = 0; i <= manifest.tiles.length; i += 1) {
    await streamUpdate();
    if (Object.keys(streamState.inflight).length === 0 && metrics.wantedMissing === 0) break;  // #44: by id, not count
  }
  updateProps(props, camera.position, true);
  updateFades(1e6);  // settled views show the final LOD, no dither
}

async function main() {
  cfg = await (await fetch('config.json')).json();
  manifest = await (await fetch(cfg.manifest)).json();
  carpetGLSL = await (await fetch('carpet.glsl')).text();
  facadeGLSL = await (await fetch('facade.glsl')).text();
  ledGLSL = await (await fetch('led.glsl')).text();
  ledUniforms.uLedA.value.setRGB(...manifest.led.color_a);
  ledUniforms.uLedB.value.setRGB(...manifest.led.color_b);
  ledMaterialNames = new Set(manifest.led_materials || []);
  bloomPass.threshold = manifest.lighting.bloom.threshold;
  bloomPass.radius = manifest.lighting.bloom.radius;
  facadeUniforms.uWinWarm.value.setRGB(...manifest.facade.window_warm);
  facadeUniforms.uWinCool.value.setRGB(...manifest.facade.window_cool);
  shadows = setupShadows(renderer, sun, Math.min(manifest.lighting.shadows.map_px, renderer.capabilities.maxTextureSize));
  initLod();
  props = newProps(manifest.props, scene);
  buildUI();
  buildHotspots();
  setCamera(cfg.start_camera);
  await settleTiles();
  metrics.loadMs = Math.round(performance.now() - t0);
  metrics.done = true;
  renderer.setAnimationLoop(frame);
}

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
  composer.setSize(window.innerWidth, window.innerHeight);
});

main().catch((e) => { metrics.errors.push(String(e)); metrics.done = true; });
