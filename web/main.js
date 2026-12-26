// Las Vegas 3D viewer: loads the tile manifest, streams tiles, exposes window.__metrics for eval.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { FXAAPass } from 'three/addons/postprocessing/FXAAPass.js';
import { blendPresets, blendLight, todSegment, tourView, flightView, presetT } from './tod.js';
import { newSkyDome, newEnvironment, refreshEnvironment, applySky, setupShadows, updateShadows } from './sky.js';
import { projectPoint, toScreen, cardLines, nearestHotspot } from './hotspots.js';
import { FACADE_UNIFORMS, LED_UNIFORMS, neonUniforms, roomUniforms } from './shader_params.js';
import { buildCellGrid, newFades, stepFades, writeFades, LOD_PARS } from './lod.js';
import { tonePass } from './tone.js';
import { newProps, parseProps, updateProps, propUniforms, bodyMesh } from './props.js';
import { patchZones, setBands, setZones, loadOpenness, setStreetLight } from './zones.js';
import { newTraffic, updateTraffic } from './traffic.js';
import { newFountain, updateFountain } from './fountain.js';
import { newLake, updateLake } from './lake.js';
import { newPano, lookPoint, setPicture, drawPano } from './pano.js';
import { encodeView, decodeView } from './link.js';
import { tierOf, tierManifest, newQuality, stepQuality, lockQuality } from './quality.js';
import { aheadViews, newStreamState, streamStep, markLoaded, markUnloaded, markFailed } from './stream.js';

const metrics = { calls: 0, triangles: 0, tilesLoaded: 0, tilesTotal: 0, tilesWanted: 0, tilesStreamed: 0, loads: 0,
  unloads: 0, loadMs: 0, errors: [], done: false };
window.__metrics = metrics;
window.addEventListener('error', (e) => {
  metrics.errors.push(String(e.message));
  if (/webgl/i.test(e.message)) showLoadError('This browser cannot show 3D graphics (WebGL 2). Try a recent Chrome, Edge, Firefox or Safari.');
});

const t0 = performance.now();
const renderer = new THREE.WebGLRenderer({ antialias: true, logarithmicDepthBuffer: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.toneMapping = THREE.NoToneMapping;  // web/tone.js does it for the whole picture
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
// What is above the threshold in the brightest channel, as in Blender's glare: a red tail lamp and blue neon glow too, a lit window hardly (loop 50).
bloomPass.materialHighPassFilter.fragmentShader = `uniform sampler2D tDiffuse; uniform float luminosityThreshold; varying vec2 vUv;
void main() { vec4 c = texture2D(tDiffuse, vUv); float v = max(c.r, max(c.g, c.b)); gl_FragColor = vec4(c.rgb * max(v - luminosityThreshold, 0.0) / max(v, 1e-4), 1.0); }`;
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
composer.addPass(tonePass(renderer));
// The 4x edges are averaged in linear light, so a lamp or lit window next to the night stays jagged after the tone curve; FXAA
// smooths what is left on the finished picture (loop 43).
const edges = new FXAAPass();
edges.material.fragmentShader = edges.material.fragmentShader.replace('_SubpixelBlending = 1.0', '_SubpixelBlending = 0.0')
  .replace('return l.contrast < threshold;', 'return l.contrast < threshold || (l.m > max(l.n, l.s) && l.m > max(l.e, l.w));  // a light of one pixel stays');
composer.addPass(edges);
function draw() {
  if (pano.id && pano.fade >= 1) { drawPano(pano, renderer, camera); return; }
  refreshEnvironment(environment, scene);
  if (manifest) setBands(manifest.led, ledUniforms.uLedEmission.value, ledUniforms.uLedTime.value);
  if (shadows) updateShadows(shadows, renderer, sun, camera, lightDir, manifest.lighting.shadows);
  renderer.info.reset();
  bloomPass.enabled = bloomPass.strength > 0;
  composer.render();
  if (pano.id) drawPano(pano, renderer, camera);
}
controls.enableDamping = true;

let manifest = null;

// Several shader patches can sit on one material (facade windows, LED, LOD fade): they run in order and name the program.
function patchMaterial(material, key, fn) {
  const list = material.userData.lvPatches || [];
  list.push([key, fn]);
  material.userData.lvPatches = list;
  material.onBeforeCompile = (sh) => { for (const [, f] of list) f(sh); };
  material.customProgramCacheKey = () => list.map((p) => p[0]).join('|');
  material.needsUpdate = true;
}

// Window lights (loop 10): web/facade.glsl (the LV_Facade function, parity-tested against Blender) on every facade
// part, i.e. a mesh whose COLOR_0 carries (seed, facade_type / 255) with facade_type > 0 and TEXCOORD_0 = facade UV
// in decimetres (geo/optimize.mjs). Occupancy + emission come from the blended lighting preset (window_occupancy / window_emission).
const facadeUniforms = {
  uWash: { value: 0.0 }, uWinOcc: { value: 0.0 }, uWinEmission: { value: 0.0 },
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
    sh.uniforms.uStPar = { value: fp.styles.map((s) => new THREE.Vector4(s.open, s.blank, s.mull, s.occ)) };
    sh.uniforms.uRoom = { value: new THREE.Vector4(...roomUniforms(fp).uRoom) };
    sh.uniforms.uRoom2 = { value: new THREE.Vector3(...roomUniforms(fp).uRoom2) };
    sh.uniforms.uShop = { value: new THREE.Vector4(...roomUniforms(fp).uShop) };
    sh.uniforms.uGoods = { value: new THREE.Vector3(...roomUniforms(fp).uGoods) };
    sh.uniforms.uGoods2 = { value: new THREE.Vector4(...roomUniforms(fp).uGoods2) };
    sh.uniforms.uAwning = { value: new THREE.Vector4(...roomUniforms(fp).uAwning) };
    sh.uniforms.uGoodsCol = { value: fp.goods_colors.map((c) => new THREE.Vector3(...c)) };
    sh.uniforms.uAwnCol = { value: fp.awning_colors.map((c) => new THREE.Vector3(...c)) };
    sh.uniforms.uRelief = { value: new THREE.Vector4(...roomUniforms(fp).uRelief) };
    sh.uniforms.uStShop = { value: fp.styles.map((s) => s.shop) };
    sh.uniforms.uWashCol = { value: manifest.neon.washes.map((w) => new THREE.Vector3(...w)) };
    sh.uniforms.uWashH = { value: manifest.neon.wash_height_m };
    sh.uniforms.uGlass = { value: new THREE.Vector3(fp.wall_rough, fp.glass_rough, fp.glass_metal) };
    // The seed travels as the linear value of an sRGB byte; the hash takes the byte / 255, so 16-bit quantisation cannot shift it (loop 25).
    // seed, type and style are flat: an interpolated seed drifts in the last bits and flips window hashes inside one wall.
    sh.vertexShader = 'attribute vec2 lvFacadeUV;\nattribute vec4 lvFacadeCol;\nvarying vec2 vLvUV;\nflat varying vec3 vLvSeed;\nflat varying float vLvWash;\n' +
      sh.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\nvLvUV = lvFacadeUV * 0.1;\nvLvSeed = vec3(floor((1.055 * pow(lvFacadeCol.x, 1.0 / 2.4) - 0.055) * 255.0 + 0.5) / 255.0, lvFacadeCol.yz);\nvLvWash = lvFacadeCol.w;');
    sh.fragmentShader = `varying vec2 vLvUV;\nflat varying vec3 vLvSeed;\nflat varying float vLvWash;\nuniform vec3 uWashCol[${manifest.neon.washes.length}];\nuniform float uWash;\nuniform float uWashH;\nuniform float uWinOcc;\nuniform float uWinEmission;\n` +
      `uniform vec3 uWinWarm;\nuniform vec3 uWinCool;\nuniform vec3 uStWall[${n}];\nuniform vec3 uStGlass[${n}];\nuniform vec4 uStPar[${n}];\nuniform float uStShop[${n}];\nuniform vec3 uAwnCol[${fp.awning_colors.length}];\nuniform vec3 uGoodsCol[${fp.goods_colors.length}];\nuniform vec3 uGlass;\n` +
      facadeGLSL + '\n' + sh.fragmentShader
        .replace('#include <color_fragment>', '#include <color_fragment>\n' + (styled
          ? 'int lvS = int(vLvSeed.z * 255.0 + 0.5);\nvec4 lvP = uStPar[lvS];\nfloat lvWall = step(0.001, vLvSeed.y);\n' +
            'vec3 lvF = lvWall * lv_facade_aa(vLvUV, vLvSeed.x, uWinOcc * lvP.w, vec4(lvP.xyz, uStShop[lvS]));\ndiffuseColor.rgb = mix(uStWall[lvS], uStGlass[lvS], lvF.x) * mix(1.0, lv_relief(vLvUV, vLvSeed.x, vec4(lvP.xyz, uStShop[lvS])), lvWall * (1.0 - smoothstep(0.05, 0.25, max(fwidth(vLvUV.x), fwidth(vLvUV.y)))));\n' +
            'vec3 lvAw = lvWall * lv_awning(vLvUV, vLvSeed.x, uStShop[lvS], max(fwidth(vLvUV.y), 1e-4));\ndiffuseColor.rgb = mix(diffuseColor.rgb, mix(uAwnCol[int(lvAw.y * ' + fp.awning_colors.length + '.0)], uAwnCol[0], lvAw.z), lvAw.x);\nvec2 lvDy = lv_dye(vLvUV, vLvSeed.x, uStShop[lvS]);\nvec3 lvTint = mix(vec3(1.0), uGoodsCol[int(lvDy.y * ' + fp.goods_colors.length + '.0)], lvDy.x * (1.0 - smoothstep(0.08, 0.3, max(fwidth(vLvUV.x), fwidth(vLvUV.y)))));'
          : 'vec3 lvF = step(0.001, vLvSeed.y) * lv_facade_aa(vLvUV, vLvSeed.x, uWinOcc, vec4(0.0));\nvec3 lvTint = vec3(1.0);'))
        .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>' + (styled ? '\nroughnessFactor = mix(uGlass.x, uGlass.y, lvF.x);' : ''))
        .replace('#include <metalnessmap_fragment>', '#include <metalnessmap_fragment>' + (styled ? '\nmetalnessFactor = uGlass.z * lvF.x;' : ''))
        .replace('#include <aomap_fragment>', '#include <aomap_fragment>\n' +  // lower walls see less sky: the street and the blocks across hide it (loop 25; Cycles traces it)
          'float lvOpen = mix(1.0, mix(0.55, 1.0, smoothstep(0.0, 75.0, vLvUV.y)), step(0.001, vLvSeed.y));\nreflectedLight.indirectDiffuse *= lvOpen;\nreflectedLight.indirectSpecular *= lvOpen;')
        .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n' +
          'totalEmissiveRadiance += uWinEmission * ((lvF.y - lvF.z) * uWinWarm + lvF.z * uWinCool) * lvTint;' + (styled ? '\ntotalEmissiveRadiance += uWash * uWashCol[int(vLvWash * 255.0 + 0.5)] * uStWall[lvS] * (lvWall - lvF.x) * exp(-max(vLvUV.y, 0.0) / uWashH);' : ''));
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

// Texture coordinate of the ground mesh from its place in the tile (loop 29): not shipped, v runs down from the north edge.
function groundUV(o, t) {
  const p = o.geometry.attributes.position, uv = new Float32Array(p.count * 2), v = new THREE.Vector3();
  o.updateWorldMatrix(true, false);
  for (let i = 0; i < p.count; i += 1) {
    v.fromBufferAttribute(p, i).applyMatrix4(o.matrixWorld);
    uv[i * 2] = Math.min(1, Math.max(0, (v.x - t.center[0]) / t.size_m + 0.5));
    uv[i * 2 + 1] = Math.min(1, Math.max(0, (v.z - t.center[2]) / t.size_m + 0.5));
  }
  o.geometry.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
}

// Ground grain (loop 28): sand ripples, stones and asphalt aggregate finer than the 1 m lidar texture, near the camera only.
function applyGrain(material) {
  patchMaterial(material, 'grain', (sh) => {
    sh.vertexShader = 'varying vec3 vGrain;\n' + sh.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\nvGrain = vec3(modelMatrix * vec4(transformed, 1.0));');
    sh.fragmentShader = `varying vec3 vGrain;
float gr_hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float gr_noise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(gr_hash(i), gr_hash(i + vec2(1, 0)), f.x), mix(gr_hash(i + vec2(0, 1)), gr_hash(i + vec2(1, 1)), f.x), f.y); }
` + sh.fragmentShader.replace('#include <map_fragment>', `#include <map_fragment>
  { float d = distance(vGrain, cameraPosition), g = 0.0;  // strengths: this value noise swings about 1.7 times as far as Cycles' gradient noise (loop 47)
    g += (gr_noise(vGrain.xz * 0.45) - 0.5) * 0.19 * (1.0 - smoothstep(150.0, 420.0, d));
    g += (gr_noise(vGrain.xz * 2.3) - 0.5) * 0.15 * (1.0 - smoothstep(35.0, 110.0, d));
    g += (gr_noise(vGrain.xz * 11.0) - 0.5) * 0.15 * (1.0 - smoothstep(8.0, 28.0, d));
    diffuseColor.rgb *= 1.0 + g; }`);
  });
}

// Neon ribbons (loop 26): web/neon.glsl on every material named neon; UV in decimetres, COLOR_0 = (colour, program).
const neonShared = { uNeonGlow: { value: 0 }, uNeonTime: { value: 0 } };
let neonGLSL = '';
function applyNeon(o) {
  o.geometry.setAttribute('lvNeonUV', o.geometry.attributes.uv);
  o.geometry.setAttribute('lvNeonCol', o.geometry.attributes.color);
  const n = neonUniforms(manifest.neon);
  patchMaterial(o.material, 'neon', (sh) => {
    Object.assign(sh.uniforms, neonShared, { uNeonBulb: { value: new THREE.Vector4(...n.uNeonBulb) }, uNeonMove: { value: new THREE.Vector4(...n.uNeonMove) } });
    sh.vertexShader = 'attribute vec2 lvNeonUV;\nattribute vec4 lvNeonCol;\nvarying vec2 vNeonUV;\nflat varying vec4 vNeonCol;\n' + sh.vertexShader.replace('#include <project_vertex>',
      '#include <project_vertex>\nvNeonUV = lvNeonUV * 0.1;\nvNeonCol = lvNeonCol;');
    sh.fragmentShader = 'varying vec2 vNeonUV;\nflat varying vec4 vNeonCol;\nuniform float uNeonGlow;\nuniform float uNeonTime;\n' + neonGLSL + '\n' +
      sh.fragmentShader.replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += uNeonGlow * lv_neon(vNeonUV, vNeonCol.rgb, vNeonCol.a, uNeonTime);');
  });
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
  neonShared.uNeonGlow.value = p.neon_glow || 0;
  facadeUniforms.uWash.value = p.wash_glow || 0;
  facadeUniforms.uWinOcc.value = p.window_occupancy || 0.0;
  facadeUniforms.uWinEmission.value = p.window_emission || 0.0;
  ledUniforms.uLedEmission.value = p.led_emission || 0.0;
  groundGlow = p.ground_glow || 0.0;
  setStreetLight(manifest.lighting.street_light, groundGlow);
  for (const m of groundMaterials) m.emissiveIntensity = groundGlow;
  propUniforms.uLampEmission.value = p.lamp_emission || 0.0;
  setZones(manifest.zones, p.led_emission || 0, p.landmark_glow || 0);
  trafficUniforms.uTrafficGlow.value = p.traffic_glow || 0;
  lightCars();
  sunShare = Math.max(0, Math.sin(p.sun_elevation * Math.PI / 180)) * Math.min(1, p.sun_strength / 3);
  trafficUniforms.uHaze.value = p.haze_density;
  landmarkGlow = p.landmark_glow || 0.0;
  for (const m of glowMaterials) m.emissiveIntensity = landmarkGlow;
  bloomPass.strength = (p.bloom_strength || 0.0) * manifest.lighting.bloom.viewer_scale;
  gradePass.uniforms.uContrast.value = p.contrast;
  gradePass.uniforms.uSaturation.value = p.saturation;
  renderer.toneMappingExposure = 2 ** (p.exposure || 0);  // stops, as Blender's view exposure (loop 14)
  sun.color = new THREE.Color(...L.color);
  sun.intensity = L.intensity;
  lightDir.set(...L.dir);
  sun.position.copy(sun.target.position).addScaledVector(lightDir, (shadows && shadows.away) || 6000);
  const low = Math.min(Math.max((L.dir[1] - 0.15) / 0.15, 0), 1);  // near sunset buildings shade the streets: the plate slips back under its car (loop 50)
  const drop = sun.intensity >= manifest.lighting.shadows.min_light ? -low * Math.min(0.7 / Math.max(L.dir[1], 0.1), 1.4 / Math.max(Math.hypot(L.dir[0], L.dir[2]), 1e-3)) : 0;  // never further than the shade still touches the car
  propUniforms.uSunDrop.value.set(L.dir[0] * drop, L.dir[2] * drop);
  applySky(p, L);
  environment.dirty = true;
  scene.environmentIntensity = p.env_gain;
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
  flight = null;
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
window.__setCamera = async (id) => { if (lockQuality(quality)) applyRatio(); trafficT = 0; ledUniforms.uLedTime.value = 0; neonShared.uNeonTime.value = 0; setCamera(id); await settleTiles(); return setCamera(id); };

// Tour playback (loops 8, 25): the night flyover of geo/tour.py, one lap per duration_s, scrubbable. Orbit controls are off while it plays.
let tourU = 0, tourOn = false;
function tourAt(u) {
  const v = tourView(manifest.tour, u);
  tourU = ((u % 1) + 1) % 1;
  camera.position.set(...v.pos);
  controls.target.set(...v.look);  // so a later controls.update() keeps this aim
  camera.lookAt(controls.target);
  if (Math.abs(v.time - timeOfDay) > 0.004) applyTime(v.time);
  const bar = document.getElementById('tourpos');
  if (bar) bar.value = String(tourU);
  return v.pos;
}
window.__tourAt = tourAt;

// Fly-to (loop 25): the camera glides to a view instead of jumping; dragging or any other command takes over at once.
let flight = null;
function currentView() { return { pos: camera.position.toArray(), target: controls.target.toArray(), fov_deg: camera.fov }; }
function setView(v) {
  controls.enableDamping = false;  // what is left of a drag must not push the new view
  controls.update();
  controls.enableDamping = true;
  camera.fov = v.fov_deg;
  camera.position.set(...v.pos);
  controls.target.set(...v.target);
  camera.lookAt(controls.target);
  camera.updateProjectionMatrix();
}
function flyView(v, preset) {
  const from = currentView(), d = Math.hypot(...v.pos.map((x, i) => x - from.pos[i]));
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) { flight = null; setView(v); if (preset) applyPreset(preset); return; }  // no glide
  flight = { from, to: v, time: 0, dur: Math.min(4.5, 1.4 + d / 2200), t0: timeOfDay, t1: preset ? presetT(manifest.lighting.time_of_day.stops, preset) : timeOfDay };
}
function stepFlight(dt) {
  flight.time += Math.min(dt, 0.25);  // a slow frame slows the glide, it never skips it
  const w = Math.min(1, flight.time / flight.dur);
  setView(flightView(flight.from, flight.to, w));
  if (flight.t0 !== flight.t1) applyTime(flight.t0 + (flight.t1 - flight.t0) * w);
  if (w >= 1) flight = null;
}
controls.addEventListener('start', () => { flight = null; });

window.__lv = { bloomPass, scene, camera, renderer, controls, sun, draw, view: currentView, tour: () => ({ on: tourOn, u: tourU }), time: () => timeOfDay, flying: () => Boolean(flight), pano: () => ({ id: pano.id, fade: pano.fade }), setPano: (v) => { pano.fade = v; },
  setFade: (v) => { for (const f of Object.values(fades)) { f.fade = v; f.target = v || 0.001; } updateFades(0); draw(); }, resume: () => { quality.locked = false; renderer.setAnimationLoop(frame); } };  // eval + debugging handles

function startTour() {
  flight = null;
  exitPano();
  tourOn = true;
  controls.enabled = false;
  camera.fov = 50;
  camera.updateProjectionMatrix();
  document.getElementById('tour').textContent = 'Pause tour';
  document.getElementById('tour').setAttribute('aria-pressed', 'true');
}

function stopTour() {
  if (!tourOn) return;
  tourOn = false;
  controls.enabled = true;
  document.getElementById('tour').textContent = 'Play tour';
  document.getElementById('tour').setAttribute('aria-pressed', 'false');
}

function buildUI() {
  const tod = manifest.lighting.time_of_day;
  const slider = document.getElementById('tod');
  slider.addEventListener('input', () => { exitPano(); applyTime(parseFloat(slider.value)); });
  document.getElementById('tour').addEventListener('click', () => (tourOn ? stopTour() : startTour()));
  const fold = document.getElementById('fold');
  fold.addEventListener('click', () => {
    const shut = document.getElementById('ui').classList.toggle('folded');
    fold.textContent = shut ? 'Show controls' : 'Hide';
    fold.setAttribute('aria-expanded', String(!shut));
  });
  document.getElementById('link').addEventListener('click', copyLink);
  if (metrics.tier === 'phone') fold.click();  // the city first, the panel on demand
  document.getElementById('tourpos').addEventListener('input', (e) => { flight = null; exitPano(); controls.enabled = !tourOn; tourAt(parseFloat(e.target.value)); });
  const box = document.getElementById('cams');
  const views = manifest.cameras.cameras.filter((k) => k.role !== 'check').concat(manifest.cameras.cameras.filter((k) => k.ui));
  for (const c of views) {
    const b = document.createElement('button');
    b.textContent = c.label;
    b.addEventListener('click', () => { stopTour(); exitPano(); flyView({ pos: c.pos, target: c.target, fov_deg: c.fov_deg }, c.preset); });
    box.appendChild(b);
  }
  window.addEventListener('keydown', (e) => {
    if (e.target && e.target.tagName === 'INPUT' && e.target.type !== 'range') return;
    if (e.key === 't') (tourOn ? stopTour() : startTour());
    const k = parseInt(e.key, 10);
    if (k >= 1 && k <= views.length) document.getElementById('cams').children[k - 1].click();
  });
  applyTime(tod.start);
}

// Screen readers hear what changed on the picture (loop 38).
function say(text) { document.getElementById('live').textContent = text; }

// Loading screen: tiles of the start view that have arrived; errors say what to do next.
function showProgress(have, want) {
  const pct = want ? Math.round(100 * Math.min(1, have / want)) : 0;
  const bar = document.getElementById('loadbar');
  if (pct < Number(bar.getAttribute('aria-valuenow'))) return;
  bar.setAttribute('aria-valuenow', String(pct));
  bar.firstElementChild.style.width = `${pct}%`;
}
function showLoadError(text) {
  document.getElementById('loading').classList.remove('done');
  document.getElementById('loadtext').textContent = text;
  document.getElementById('loadbar').hidden = true;
  const again = document.getElementById('retry');
  again.hidden = false;
  again.addEventListener('click', () => window.location.reload());
}

// Links to a view (loop 38, web/link.js): #at=...&t=...&place=... or #view=<camera id> or #tour=<0..1>.
function viewNow() { return { ...currentView(), time: timeOfDay, place: openId, tour: tourOn ? tourU : -1 }; }
async function copyLink() {
  const url = `${window.location.href.split('#')[0]}#${encodeView(viewNow())}`;
  window.history.replaceState(null, '', url);
  const done = await navigator.clipboard.writeText(url).then(() => true, () => false);
  const b = document.getElementById('link');
  b.textContent = done ? 'Link copied' : 'The link is in the address bar';
  say(b.textContent);
  setTimeout(() => { b.textContent = 'Copy link'; }, 2500);
}
function followLink() {
  const v = decodeView(window.location.hash, { far_m: 60000, places: manifest.hotspots.map((h) => h.id), views: manifest.cameras.cameras.map((c) => c.id) });
  if (v.view) setCamera(v.view);
  if (v.place) { openCard(v.place); if (!v.pos) flyTo(v.place, true); }
  if (v.pos) { stopTour(); exitPano(); flight = null; setView(v); }
  if (v.time !== undefined) applyTime(v.time);
  if (v.tour !== undefined) { startTour(); tourAt(v.tour); }
  return Object.keys(v).length > 0;
}

// Arrow keys on the picture turn the view around its target, plus and minus zoom; the same limits as the mouse.
function keyMove(e) {
  const turn = { ArrowLeft: [-0.08, 0], ArrowRight: [0.08, 0], ArrowUp: [0, -0.05], ArrowDown: [0, 0.05] }[e.key];
  const zoom = { '+': 0.88, '=': 0.88, '-': 1.14 }[e.key];
  if (!turn && !zoom) return;
  e.preventDefault();
  if (tourOn) stopTour();
  flight = null;
  const s = new THREE.Spherical().setFromVector3(camera.position.clone().sub(controls.target));
  if (turn) { s.theta += turn[0]; s.phi = Math.min(Math.max(1.55, s.phi), Math.max(0.05, s.phi + turn[1])); }
  if (zoom) s.radius *= zoom;
  camera.position.setFromSpherical(s).add(controls.target);
  stayAboveGround();
  camera.lookAt(controls.target);
}

// Hotspots (loop 11, P5): manifest.hotspots (geo/hotspots.py from data/hotspots.json + landmarks.json) become
// screen-space markers, a "Places" list and a card with facts, a fly-to view and a panorama slot. Marker
// positions use web/hotspots.js projectPoint (the same math eval/hotspot_check.mjs runs). Text via textContent.
let cfg = null, spotEls = [], openId = null;
const pano = newPano();

function hotspotById(id) { return manifest.hotspots.find((h) => h.id === id); }

function flyTo(id, instant) {
  const h = hotspotById(id);
  if (!h) return null;
  stopTour();
  exitPano();
  if (instant) { flight = null; setView(h.view); if (h.preset) applyPreset(h.preset); } else flyView(h.view, h.preset);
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
  card.querySelector('.pano').hidden = !panoOf(id);
  card.hidden = false;
  say(`${L.title}. ${L.facts}`);
  spotEls.forEach((el) => el.classList.toggle('open', el.dataset.id === id));
  return L;
}

function closeCard() { openCard(null); }

// Panorama (loops 11, 39, web/pano.js): config.json panos[key] = picture, manifest.panos = where it was taken. The camera glides to that
// spot while the picture loads, then the picture fades in over the live city; dragging looks around, the wheel zooms the lens.
function panoOf(id) {
  const h = hotspotById(id), url = h && h.pano && cfg.panos ? cfg.panos[h.pano] : null;
  return url ? { url, ...manifest.panos.find((p) => p.id === h.pano) } : null;
}

async function showPano(id) {
  const p = panoOf(id);
  if (!p) return false;
  exitPano();
  stopTour();
  const token = pano.token += 1, back = currentView();
  flyView({ pos: p.pos, target: lookPoint(p), fov_deg: 65 }, p.live || p.preset);
  const b = document.querySelector('#card .pano');
  b.textContent = 'Loading panorama';
  try {
    const tex = await new THREE.TextureLoader().loadAsync(p.url);
    while (flight && token === pano.token) await new Promise((r) => { setTimeout(r, 60); });
    if (token !== pano.token) { tex.dispose(); return false; }
    setPicture(pano, tex);
  } catch (e) {
    metrics.errors.push(`panorama ${id}: ${e.message || e}`);
    b.textContent = 'Panorama did not load, try again';
    return false;
  }
  setView({ pos: p.pos, target: lookPoint(p), fov_deg: 65 });
  Object.assign(pano, { id, back, fade: 0 });
  document.body.classList.add('in-pano');  // the picture has the screen to itself, the card stays
  Object.assign(controls, { rotateSpeed: -0.35, enableZoom: false, enablePan: false });
  b.textContent = 'Back to the live city';
  say(`Panorama of ${hotspotById(id).label}`);
  return true;
}

function exitPano() {
  pano.token += 1;
  document.querySelector('#card .pano').textContent = 'Panorama';
  if (!pano.id) return;
  pano.id = null;
  document.body.classList.remove('in-pano');
  Object.assign(controls, { rotateSpeed: 1, enableZoom: true, enablePan: true });
  setView(pano.back);
}

// The wheel changes the lens inside a panorama: 28 to 90 degrees.
function panoZoom(e) {
  if (!pano.id) return;
  camera.fov = Math.min(90, Math.max(28, camera.fov * Math.exp(e.deltaY * 0.0008)));
  camera.updateProjectionMatrix();
}

function buildHotspots() {
  const layer = document.getElementById('spots');
  const list = document.getElementById('places');
  for (const h of manifest.hotspots) {
    const el = document.createElement('button');
    el.className = 'spot';
    el.dataset.id = h.id;
    el.title = h.label;
    el.setAttribute('aria-label', h.label);
    el.addEventListener('click', () => openCard(h.id));
    layer.appendChild(el);
    spotEls.push(el);
    const b = document.createElement('button');
    b.textContent = h.label.replace(/^Welcome to .*/, 'Welcome sign').replace(/ (at|canopy).*/, (m) => (m === ' canopy' ? m : ''));
    b.setAttribute('aria-label', h.label);
    b.addEventListener('click', () => { openCard(h.id); flyTo(h.id); });
    list.appendChild(b);
  }
  const card = document.getElementById('card');
  card.querySelector('.close').addEventListener('click', closeCard);
  card.querySelector('.fly').addEventListener('click', () => openId && flyTo(openId));
  card.querySelector('.pano').addEventListener('click', () => (pano.id ? exitPano() : openId && showPano(openId)));
  window.addEventListener('keydown', (e) => { if (e.key === 'Escape') { exitPano(); closeCard(); } });
}

// A marker whose place hides behind buildings fades: one ray per frame, places in turn.
const hiddenSpots = new Set(), ray = new THREE.Raycaster();
let spotTurn = 0;
function occlusionStep() {
  const h = manifest.hotspots[spotTurn = (spotTurn + 1) % manifest.hotspots.length];
  const to = new THREE.Vector3(...h.anchor).sub(camera.position), d = to.length();
  ray.set(camera.position, to.divideScalar(d));
  ray.far = d - 5;
  const near = [];
  for (const g of tileGroups.values()) g.traverse((o) => { if (o.isMesh && /building/.test(o.material.name)) near.push(o); });
  let hit = false;
  for (const o of near) {  // spheres first: only meshes the ray passes are tested triangle by triangle
    if (!o.geometry.boundingSphere) o.geometry.computeBoundingSphere();
    if (!ray.ray.intersectsSphere(o.geometry.boundingSphere.clone().applyMatrix4(o.matrixWorld))) continue;
    if (ray.intersectObject(o, false).length) { hit = true; break; }
  }
  if (hit) hiddenSpots.add(h.id); else hiddenSpots.delete(h.id);
}

// The camera never sinks into streets or roofs (loop 38): a ray straight down through the ground meshes under it.
const DOWN = new THREE.Vector3(0, -1, 0), EYE_M = 1.5;
function stayAboveGround() {
  const p = camera.position;
  if (p.y > 420) return;  // above every roof
  ray.set(new THREE.Vector3(p.x, 4000, p.z), DOWN);
  ray.far = 5000;
  let top = -Infinity;
  for (const t of manifest.tiles) {
    const g = tileGroups.get(t.id);
    if (!g || t.kind === 'far' || t.kind === 'ring' || Math.abs(p.x - t.center[0]) > t.size_m / 2 || Math.abs(p.z - t.center[2]) > t.size_m / 2) continue;
    g.traverse((o) => { if (o.isMesh && /_ground/.test(o.material.name)) for (const h of ray.intersectObject(o, false)) top = Math.max(top, h.point.y); });
  }
  if (p.y < top + EYE_M) p.y = top + EYE_M;
}

function updateHotspots() {
  const cam = { pos: camera.position.toArray(), target: controls.target.toArray(), fov_deg: camera.fov };
  const w = renderer.domElement.clientWidth, hgt = renderer.domElement.clientHeight;
  const near = tourOn ? nearestHotspot(manifest.hotspots, cam.pos, manifest.tour.highlight_m || 900) : -1;
  manifest.hotspots.forEach((h, i) => {
    const s = toScreen(projectPoint(cam, camera.aspect, h.anchor), w, hgt);
    const el = spotEls[i];
    el.hidden = !s.inside || Boolean(pano.id);
    el.style.transform = `translate(${s.left.toFixed(1)}px, ${s.top.toFixed(1)}px)`;
    el.classList.toggle('near', i === near);
    el.classList.toggle('behind', hiddenSpots.has(h.id));
  });
}

window.__hotspots = {
  ids: () => manifest.hotspots.map((h) => h.id), open: openCard, flyTo, showPano, close: closeCard,
  screen: () => spotEls.map((el) => ({ id: el.dataset.id, hidden: el.hidden, transform: el.style.transform })),
};

// Drawing resolution follows the frame time (loop 36, web/quality.js); a new ratio resizes the canvas buffers, never the layout.
let quality = null;
function applyRatio() { renderer.setPixelRatio(quality.ratio); composer.setPixelRatio(quality.ratio); }

const clock = new THREE.Clock();
let frames = 0;
function frame() {
  const real = clock.getDelta(), start = performance.now();
  const dt = Math.min(real, 1);  // back from a hidden tab the tour and the traffic carry on where they were
  if (stepQuality(quality, real * 1000)) applyRatio();
  frames += 1;
  if (frames % 6 === 0) occlusionStep();
  if (tourOn) {
    tourAt(tourU + dt / manifest.tour.duration_s);
  } else if (flight) {
    stepFlight(dt);
  } else {
    if (controls.update() && frames % 4 === 0 && !pano.id) stayAboveGround();
    if (pano.id) pano.fade = Math.min(1, pano.fade + dt / 0.8);
  }
  skyDome.position.copy(camera.position);
  updateHotspots();
  ledUniforms.uLedTime.value += dt;
  neonShared.uNeonTime.value += dt;
  streamAcc += dt;
  updateFades(dt);
  if (updateProps(props, camera.position, false) && shadows) shadows.dirty = true;
  trafficT += dt;
  updateTraffic(traffic, trafficT, camera, trafficUniforms.uTrafficGlow.value);
  updateFountain(fountain, trafficT + 16, camera, landmarkGlow, sunShare);
  updateLake(lake, trafficT + 16, camera, 0.02 + 0.9 * sunShare);
  if (streamAcc >= manifest.streaming.update_s) { streamAcc = 0; streamUpdate(); }
  metrics.cpuMs = 0.95 * (metrics.cpuMs || performance.now() - start) + 0.05 * (performance.now() - start);  // script time of a frame, drawing excluded
  draw();
}

// Tile streaming (loop 12, #7): web/stream.js decides from the camera (plus the tour lookahead_s seconds ahead) which
// tiles to load and unload, with data/streaming.json distances, an in-flight cap and LRU eviction; the far terrain
// ring (always_kinds) loads at start and stays. main() waits only for the start camera's tile set.
const streamState = newStreamState();
const tileGroups = new Map();
const everLoaded = new Set();
// Traffic (loop 24): loaded after the start view, a pure function of trafficT.
// The pools of light a car throws on the road shine back on it: colours of data/traffic.json streak, scaled by the preset.
function lightCars() {
  if (!traffic) return;
  const k = traffic.data.streak, g = trafficUniforms.uTrafficGlow.value;
  propUniforms.uRearPool.value.setRGB(...k.tail.map((v) => v * k.tail_l * g));
  propUniforms.uFrontPool.value.setRGB(...k.beam.map((v) => v * k.beam_l * g));
}
const trafficUniforms = { uTrafficGlow: { value: 0 }, uHaze: { value: 0 } };
let traffic = null, trafficT = 0, fountain = null, lake = null, sunShare = 0;
async function loadTraffic() {
  const data = await (await fetch(manifest.traffic.url)).json();
  traffic = newTraffic(data, scene, trafficUniforms, bodyMesh(manifest.props, 'traffic_car', 900));
  lightCars();
}
let props = null;  // instanced trees, streetlights, rooftop units (loop 20, web/props.js)
let streamAcc = 0, streamClock = 0;
const gltfLoader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);

// What the lake's mirror leaves out: instances and every tile further than mirror_near_m from the lake, so the second pass stays small.
function mirrorHides() {
  const c = lake.mid, far = manifest.fountain.mirror_near_m;
  const away = manifest.tiles.filter((t) => tileGroups.has(t.id) && Math.hypot(t.center[0] - c.x, t.center[2] - c.z) > far).map((t) => tileGroups.get(t.id));
  return [...props.meshes.flat(), traffic && traffic.mesh, traffic && traffic.body, ...away];
}

function currentViews() {
  const now = { pos: camera.position.toArray(), target: controls.target.toArray(), fov_deg: camera.fov, aspect: camera.aspect };
  if (tourOn) {
    return aheadViews((s) => {
      const v = tourView(manifest.tour, tourU + s / manifest.tour.duration_s);
      return s ? { pos: v.pos, target: v.look, fov_deg: camera.fov, aspect: camera.aspect } : now;
    }, manifest.streaming);
  }
  return flight ? [now, { ...flight.to, aspect: camera.aspect }] : [now];  // the destination loads while the camera is on its way
}

// Tiles ship deflated (loop 35, geo/pack.py): the browser inflates the stream itself.
async function unpack(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return new Response(r.body.pipeThrough(new DecompressionStream('deflate'))).arrayBuffer();
}

function loadTile(t) {
  if (tileGroups.has(t.id)) {  // still fading out: turn it around instead of fetching it again
    fades[t.id].target = 1;
    markLoaded(streamState, t.id, streamClock);
    return Promise.resolve();
  }
  const propsFile = t.props ? unpack(t.url.replace(/glb\.z$/, 'props.z')) : null;
  return Promise.all([unpack(t.url).then((b) => gltfLoader.parseAsync(b, '')), propsFile]).then(([g, buf]) => {
    if (buf) { props.tiles.set(t.id, parseProps(buf, t)); props.dirty = true; }
    g.scene.name = t.id;
    const tileFade = { value: 0 };
    g.scene.userData.fade = tileFade;
    const patched = new Set();
    // COLOR_0 carries the facade seed/type (see geo/export.py), never albedo.
    g.scene.traverse((o) => {
      if (!o.isMesh || !o.material) return;
      o.material.vertexColors = false;
      if (/^(lidar|far)_ground/.test(o.material.name)) {
        groundMaterials.add(o.material);
        o.material.emissiveIntensity = groundGlow;
        if (o.material.map) o.material.map.anisotropy = 8;
        if (!o.geometry.attributes.uv) groundUV(o, t);
        if (/^lidar_ground/.test(o.material.name) && !patched.has(o.material)) applyGrain(o.material);
      }
      if (o.material.name.startsWith('glow_')) { glowMaterials.add(o.material); o.material.emissiveIntensity = landmarkGlow; }
      o.castShadow = t.kind !== 'far' && t.kind !== 'ring' && !/_ground/.test(o.material.name);
      o.receiveShadow = true;
      if (o.material.name === 'neon') { applyNeon(o); o.castShadow = false; } else if (isFacadeMesh(o)) applyFacade(o);
      else if (isLedMesh(o)) applyLed(o);
      if (t.kind !== 'ring' && !patched.has(o.material) && !o.material.name.endsWith('__led')) patchMaterial(o.material, 'zones', patchZones);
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
    if (!metrics.done) showProgress(metrics.loads, metrics.tilesWanted);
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
  if (updateProps(props, camera.position, true) && shadows) shadows.dirty = true;
  updateTraffic(traffic, trafficT, camera, trafficUniforms.uTrafficGlow.value);
  updateFountain(fountain, trafficT + 16, camera, landmarkGlow, sunShare);
  updateLake(lake, trafficT + 16, camera, 0.02 + 0.9 * sunShare);
  updateFades(1e6);  // settled views show the final LOD, no dither
}

async function main() {
  cfg = await (await fetch('config.json')).json();
  manifest = await (await fetch(cfg.manifest)).json();
  metrics.tier = tierOf(manifest.quality, { asked: new URLSearchParams(window.location.search).get('tier'),
    coarse: window.matchMedia('(pointer: coarse)').matches, short_px: Math.min(window.screen.width, window.screen.height) });
  const tier = manifest.quality.tiers[metrics.tier];
  manifest = tierManifest(manifest, tier);
  quality = newQuality(Math.min(window.devicePixelRatio, tier.max_ratio), manifest.quality);
  composer.renderTarget1.samples = composer.renderTarget2.samples = tier.samples;
  applyRatio();
  facadeGLSL = await (await fetch('facade.glsl')).text();
  neonGLSL = await (await fetch('neon.glsl')).text();
  ledGLSL = await (await fetch('led.glsl')).text();
  ledUniforms.uLedA.value.setRGB(...manifest.led.color_a);
  ledUniforms.uLedB.value.setRGB(...manifest.led.color_b);
  ledMaterialNames = new Set(manifest.led_materials || []);
  bloomPass.threshold = manifest.lighting.bloom.threshold;
  bloomPass.radius = manifest.lighting.bloom.radius;
  facadeUniforms.uWinWarm.value.setRGB(...manifest.facade.window_warm);
  facadeUniforms.uWinCool.value.setRGB(...manifest.facade.window_cool);
  shadows = setupShadows(renderer, sun, Math.min(tier.shadow_px, renderer.capabilities.maxTextureSize));
  initLod();
  await loadOpenness(manifest.openness, manifest.lighting.openness.bounce);
  props = newProps(manifest.props, scene);
  fountain = newFountain(manifest.fountain, scene);
  lake = newLake(manifest.fountain, scene, mirrorHides, tier.mirror_px);
  buildUI();
  buildHotspots();
  setCamera(cfg.start_camera);
  followLink();
  window.addEventListener('hashchange', followLink);
  Object.assign(renderer.domElement, { tabIndex: 0, ariaLabel: 'Las Vegas from the air. Arrow keys turn the view, plus and minus zoom.' });
  renderer.domElement.setAttribute('role', 'application');
  renderer.domElement.addEventListener('keydown', keyMove);
  renderer.domElement.addEventListener('wheel', panoZoom, { passive: true });
  await settleTiles();
  if (!metrics.loads) throw new Error('no tile loaded');
  document.getElementById('loading').classList.add('done');
  metrics.loadMs = Math.round(performance.now() - t0);
  metrics.done = true;
  renderer.setAnimationLoop(frame);
  await loadTraffic();
  metrics.trafficLanes = traffic.lanes.length;
}

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
  composer.setSize(window.innerWidth, window.innerHeight);
});

main().catch((e) => { metrics.errors.push(String(e)); metrics.done = true; showLoadError('The city did not load. Check your connection and try again.'); });
