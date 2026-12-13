// Las Vegas 3D viewer: loads the tile manifest, streams tiles, exposes window.__metrics for eval.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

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
scene.add(sun, new THREE.HemisphereLight(0xbfd4ff, 0x6b5a45, 0.6));

let manifest = null;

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
  scene.fog = new THREE.FogExp2(new THREE.Color(...p.haze_color), p.haze_density);
  skyUniforms.zenith.value.setRGB(...p.sky_zenith);
  skyUniforms.horizon.value.setRGB(...p.haze_color);
  scene.background = null;
}

function applyPreset(name) {
  const p = manifest.lighting.presets[name];
  applyHaze(p);
  if (name === 'night') {
    sun.color = new THREE.Color(...p.moon_color);
    sun.intensity = p.moon_strength;
    sun.position.copy(sunVector(p.moon_elevation, p.moon_azimuth).multiplyScalar(10000));
    return;
  } else {
    sun.color = new THREE.Color(...p.sun_color);
    sun.intensity = p.sun_strength * 0.75;
  }
  sun.position.copy(sunVector(Math.max(p.sun_elevation, 5), p.sun_azimuth).multiplyScalar(10000));
}

function setCamera(id) {
  const cams = manifest.cameras;
  const c = cams.cameras.find((k) => k.id === id) || cams.cameras[0];
  camera.fov = c.fov_deg;
  camera.position.set(...c.pos);
  camera.lookAt(new THREE.Vector3(...c.target));
  camera.updateProjectionMatrix();
  skyDome.position.copy(camera.position);
  applyPreset(c.preset);
  renderer.render(scene, camera);
  metrics.calls = renderer.info.render.calls;
  metrics.triangles = renderer.info.render.triangles;
  return { calls: metrics.calls, triangles: metrics.triangles };
}
window.__setCamera = setCamera;

async function loadTiles() {
  const loader = new GLTFLoader();
  metrics.tilesTotal = manifest.tiles.length;
  await Promise.all(manifest.tiles.map((t) => loader.loadAsync(t.url).then((g) => {
    g.scene.name = t.id;
    // COLOR_0 carries the facade seed/type (see geo/export.py), never albedo.
    g.scene.traverse((o) => { if (o.isMesh && o.material) o.material.vertexColors = false; });
    scene.add(g.scene);
    metrics.tilesLoaded += 1;
  }).catch((e) => metrics.errors.push(`${t.id}: ${e.message || e}`))));
}

async function main() {
  const cfg = await (await fetch('config.json')).json();
  manifest = await (await fetch(cfg.manifest)).json();
  await loadTiles();
  setCamera(cfg.start_camera);
  metrics.loadMs = Math.round(performance.now() - t0);
  metrics.done = true;
  document.getElementById('hud').textContent = `${metrics.tilesLoaded}/${metrics.tilesTotal} tiles`;
  renderer.setAnimationLoop(() => renderer.render(scene, camera));
}

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

main().catch((e) => { metrics.errors.push(String(e)); metrics.done = true; });
