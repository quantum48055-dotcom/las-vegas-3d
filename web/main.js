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

function sunVector(elevDeg, azDeg) {
  const el = THREE.MathUtils.degToRad(elevDeg), az = THREE.MathUtils.degToRad(azDeg);
  // azimuth clockwise from north; scene axes x east, y up, z -north
  return new THREE.Vector3(Math.sin(az) * Math.cos(el), Math.sin(el), -Math.cos(az) * Math.cos(el));
}

function applyPreset(name) {
  const p = manifest.lighting.presets[name];
  if (name === 'night') {
    scene.background = new THREE.Color(...p.sky_color);
    sun.color = new THREE.Color(...p.moon_color);
    sun.intensity = p.moon_strength;
    sun.position.copy(sunVector(p.moon_elevation, p.moon_azimuth).multiplyScalar(10000));
    return;
  } else {
    scene.background = new THREE.Color(0.55, 0.68, 0.85);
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
