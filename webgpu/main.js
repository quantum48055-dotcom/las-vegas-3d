// Las Vegas 3D, WebGPU version: the live half of the hybrid. Blender's half (baked street, wall and mirror light, panoramas) arrives as files, see light.js.
// The page's own logic (views, tour, places, links, keys, tile streaming) is the one of web/main.js; everything that draws is new.
import * as THREE from 'three/webgpu';
import { texture, uniform, vec4, float, wgslFn, mix, uv } from 'three/tsl';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { blendPresets, blendLight, todSegment, tourView, flightView, presetT } from '../web/tod.js';
import { projectPoint, toScreen, cardLines, nearestHotspot } from '../web/hotspots.js';
import { buildCellGrid, newFades, stepFades } from '../web/lod.js';
import { encodeView, decodeView } from '../web/link.js';
import { newQuality, stepQuality, lockQuality } from '../web/quality.js';
import { aheadViews, newStreamState, streamStep, markLoaded, markUnloaded, markFailed } from '../web/stream.js';
import { bytes, inflated, imageTexture, json, traffic as read } from './files.js';
import { baked, loadLight, setBaked, setSkyCube, setStreetLight, setZones, sky } from './light.js';
import { fog, initMaterials, newSky, setHaze, shine, surfaces } from './materials.js';
import { LAYER, addProps, dropProps, newProps, parseProps, propUniforms, selectProps } from './props.js';
import { glow as trafficGlow, haze as trafficHaze, newTraffic, updateTraffic } from './traffic.js';
import { newFountain, newLake, updateFountain, updateLake } from './water.js';
import { drawPost, grade, newPost } from './post.js';
import { setupShadows, updateShadows } from './shadows.js';
import { adapterName, detailOf, rememberDetail, speedTest } from './machine.js';
import { newPano, lookPoint } from './pano.js';

const metrics = { calls: 0, triangles: 0, tilesLoaded: 0, tilesTotal: 0, tilesWanted: 0, tilesStreamed: 0, loads: 0,
  unloads: 0, loadMs: 0, errors: [], done: false, backend: '', adapter: '', fps: 0 };
window.__metrics = metrics;
window.addEventListener('error', (e) => { metrics.errors.push(String(e.message)); });
window.addEventListener('unhandledrejection', (e) => { metrics.errors.push(String(e.reason && e.reason.message || e.reason)); });

const t0 = performance.now();
let renderer = null, post = null, tier = null, detail = 'balanced', controls = null, skyDome = null, shadows = null, manifest = null;
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(50, window.innerWidth / window.innerHeight, 1, 200000);
camera.layers.enable(LAYER.main);
const sun = new THREE.DirectionalLight(0xffffff, 3);
scene.add(sun, sun.target);
scene.matrixWorldAutoUpdate = true;

function draw() {
  if (pano.id && pano.fade >= 1) { pano.draw(renderer, camera, true); return; }
  if (shadows) { if (updateShadows(shadows, sun, camera, lightDir, manifest.lighting.shadows)) selectProps(props, 'shadow', sun.shadow.camera, camera.position, renderer); }
  camera.updateMatrixWorld();
  selectProps(props, 'main', camera, camera.position, renderer);
  updateTraffic(traffic, trafficT, camera, renderer, renderer.domElement.height);
  updateLake(lake, trafficT + 16, 0.02 + 0.9 * sunShare, camera, renderer, scene);
  drawPost(post);
  if (pano.id) pano.draw(renderer, camera, false);
}

// LOD crossfade (web/lod.js): one table of the 500 m cells for all shaders. Red: how far the detailed tile has faded in; green, blue: which sheet of Blender's light it has (light.js).
let cellGrid = null, cellBytes = null, cellTexture = null, lightInfo = null;
const fades = newFades();
function updateFades(dt) {
  const gone = stepFades(fades, dt, manifest.streaming.fade_s);
  let moved = gone.length > 0;
  for (const id of gone) freeTile(id);
  for (const [id, f] of Object.entries(fades)) {
    const g = tileGroups.get(id);
    if (!g || g.userData.fade.value === f.fade) continue;
    moved = true;
    g.userData.fade.value = f.fade;
    if ((f.fade >= 1) !== g.userData.solid) { g.userData.solid = f.fade >= 1; for (const o of g.userData.meshes) o.material = o.userData.pair[g.userData.solid ? 1 : 0]; }
  }
  if (!moved && dt < 1e5) return;
  for (let k = 0; k < cellGrid.ni * cellGrid.nj; k += 1) cellBytes[k * 4] = 0;
  for (const [id, f] of Object.entries(fades)) for (const k of cellGrid.cells[id] || []) cellBytes[k * 4] = Math.round(f.fade * 255);
  cellTexture.needsUpdate = true;
}

const lightDir = new THREE.Vector3(0, 1, 0);
function sunVector(elevDeg, azDeg) {
  const el = THREE.MathUtils.degToRad(elevDeg), az = THREE.MathUtils.degToRad(azDeg);
  return new THREE.Vector3(Math.sin(az) * Math.cos(el), Math.sin(el), -Math.cos(az) * Math.cos(el));  // azimuth clockwise from north; x east, y up, z -north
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

// Time of day: t in [0, 1] over data/lighting.json time_of_day.stops; at a stop it is exactly that preset. Blender's light blends between the same two stops.
let timeOfDay = 0, landmarkGlow = 0, sunShare = 0;
function applyTime(t) {
  const tod = manifest.lighting.time_of_day, presets = manifest.lighting.presets;
  timeOfDay = Math.min(Math.max(t, 0), 1);
  const p = blendPresets(presets, tod.stops, timeOfDay), seg = todSegment(tod.stops, timeOfDay);
  const l = blendLight(lightFor(presets[seg.a]), lightFor(presets[seg.b]), seg.w);
  fog.color.value.set(...p.haze_color);
  fog.density.value = p.haze_density;
  Object.entries({ neon: p.neon_glow, wash: p.wash_glow, occ: p.window_occupancy, windows: p.window_emission, led: p.led_emission, ground: p.ground_glow, landmark: p.landmark_glow }).forEach(([k, v]) => { shine[k].value = v || 0; });
  landmarkGlow = p.landmark_glow || 0;
  setStreetLight(manifest.lighting.street_light, p.ground_glow || 0);
  setZones(manifest.zones, p.led_emission || 0, landmarkGlow);
  propUniforms.lamp.value = p.lamp_emission || 0;
  trafficGlow.value = p.traffic_glow || 0;
  trafficHaze.value = p.haze_density;
  lightCars();
  sunShare = Math.max(0, Math.sin(p.sun_elevation * Math.PI / 180)) * Math.min(1, p.sun_strength / 3);
  grade.bloom.value = (p.bloom_strength || 0) * manifest.lighting.bloom.viewer_scale;
  grade.contrast.value = p.contrast;
  grade.saturation.value = p.saturation;
  grade.exposure.value = 2 ** (p.exposure || 0);
  sun.color.setRGB(...l.color);
  sun.intensity = l.intensity;
  lightDir.set(...l.dir);
  const low = Math.min(Math.max((l.dir[1] - 0.15) / 0.15, 0), 1);
  const drop = sun.intensity >= manifest.lighting.shadows.min_light ? -low * Math.min(0.7 / Math.max(l.dir[1], 0.1), 1.4 / Math.max(Math.hypot(l.dir[0], l.dir[2]), 1e-3)) : 0;
  propUniforms.sunDrop.value.set(l.dir[0] * drop, l.dir[2] * drop);
  sky.zenith.value.set(...p.sky_zenith); sky.horizon.value.set(...p.haze_color); sky.glowColor.value.set(...l.color); sky.sunDir.value.set(...l.dir);
  sky.falloff.value = p.sky_falloff; sky.glow.value = p.sun_glow; sky.disc.value = p.sun_glow > 0 ? 30 : 0;
  const k = l.intensity * Math.max(l.dir[1], 0) / Math.PI * 0.6;  // what the ground throws back up where Blender has not baked it
  setSkyCube(p, l, [0, 1, 2].map((i) => p.ground_albedo[i] * (k * l.color[i] + 0.6 * (0.55 * p.sky_zenith[i] + 0.45 * p.haze_color[i])) + p.street_bounce[i]));
  setBaked(seg, lightInfo);
  const slider = document.getElementById('tod'), label = document.getElementById('todLabel');
  slider.value = String(timeOfDay);
  label.textContent = seg.w < 0.5 ? labelOf(seg.a) : labelOf(seg.b);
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
  drawNow();
  count();
  return { calls: metrics.calls, triangles: metrics.triangles };
}
// Eval hook: set a camera, stream its tile set in, then render and report (probe.js screenshots after this).
window.__setCamera = async (id) => { if (lockQuality(quality)) applyRatio(); trafficT = 0; shine.time.value = 0; setCamera(id); await settleTiles(); return setCamera(id); };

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

// The scene is drawn once per animation frame, however often it is asked for; a test that draws twice in a row needs a new frame each time.
const drawNow = () => { renderer._nodes.nodeFrame.update(); draw(); };
window.__lv = { scene, camera, sun, draw: drawNow, baked, get renderer() { return renderer; }, get controls() { return controls; }, get lake() { return lake; }, get props() { return props; }, get post() { return post; }, tiles: () => tileGroups, view: currentView,
  tour: () => ({ on: tourOn, u: tourU }), time: () => timeOfDay, flying: () => Boolean(flight), pano: () => ({ id: pano.id, fade: pano.fade }), setPano: (v) => { pano.fade = v; },
  setFade: (v) => { for (const f of Object.values(fades)) { f.fade = v; f.target = v || 0.001; } updateFades(0); drawNow(); },
  resume: () => { quality.locked = false; renderer.setAnimationLoop(frame); } };  // for the tests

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
  const pick = document.getElementById('detail');
  for (const [id, d] of Object.entries(tier.levels)) pick.add(new Option(d.label, id, false, id === detail));
  pick.addEventListener('change', () => { rememberDetail(pick.value); window.location.hash = encodeView(viewNow()); window.location.reload(); });
  document.getElementById('speed').addEventListener('click', () => runSpeedTest());
  if (window.innerWidth < 640) fold.click();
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
    const tex = await imageTexture(p.url, false);
    while (flight && token === pano.token) await new Promise((r) => { setTimeout(r, 60); });
    if (token !== pano.token) { tex.dispose(); return false; }
    pano.show(tex);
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


// Drawing resolution follows the frame time (web/quality.js) inside the limits of the detail level; the browser stretches the picture to the window.
let quality = null;
function applyRatio() { renderer.setPixelRatio(quality.ratio); }
function count() { const r = renderer.info.render; metrics.calls = r.drawCalls || r.calls; metrics.triangles = r.triangles; }

// The line at the top: what draws the city, how fast, at which resolution.
let hudAt = 0, hudFrames = 0;
function readout(now) {
  hudFrames += 1;
  if (now - hudAt < 500) return;
  metrics.fps = hudFrames * 1000 / (now - hudAt);
  hudAt = now; hudFrames = 0;
  const c = renderer.domElement;
  document.getElementById('hud').textContent = `${metrics.backend} · ${metrics.adapter} · ${metrics.fps.toFixed(0)} frames a second · ${c.width} x ${c.height}`;
}

const timer = new THREE.Timer();
let frames = 0;
function frame(now) {
  const began = performance.now();
  timer.update(now);
  const real = timer.getDelta(), dt = Math.min(real, 1);
  if (stepQuality(quality, real * 1000)) applyRatio();
  frames += 1;
  if (frames % 6 === 0) occlusionStep();
  if (tourOn) tourAt(tourU + dt / manifest.tour.duration_s);
  else if (flight) stepFlight(dt);
  else {
    if (controls.update() && frames % 4 === 0 && !pano.id) stayAboveGround();
    if (pano.id) pano.fade = Math.min(1, pano.fade + dt / 0.8);
  }
  skyDome.position.copy(camera.position);
  updateHotspots();
  shine.time.value += dt;
  streamAcc += dt;
  updateFades(dt);
  trafficT += dt;
  updateFountain(fountain, trafficT + 16, camera, landmarkGlow, sunShare);
  if (streamAcc >= manifest.streaming.update_s) { streamAcc = 0; streamUpdate(); }
  metrics.cpuMs = 0.95 * (metrics.cpuMs || 0) + 0.05 * (performance.now() - began);  // script time of a frame, drawing excluded
  draw();
  count();
  readout(now);
}

async function runSpeedTest() {
  const b = document.getElementById('speed');
  b.disabled = true;
  const views = ['day_aerial', 'street_day', 'golden_strip', 'strip_night', 'lake_night'].map((id) => manifest.cameras.cameras.find((c) => c.id === id));
  const text = await speedTest({ views, go: async (v) => { stopTour(); exitPano(); flight = null; setView({ pos: v.pos, target: v.target, fov_deg: v.fov_deg }); applyPreset(v.preset); await settleTiles(); }, metrics, detail: tier.levels[detail].label,
    canvas: renderer.domElement, say: (t) => { b.textContent = t; }, tour: { start: () => { startTour(); tourAt(0.3); }, stop: stopTour } });
  b.disabled = false;
  b.textContent = 'Speed test';
  const box = document.getElementById('report');
  box.hidden = false;
  box.querySelector('pre').textContent = text;
  return text;
}
window.__speedTest = runSpeedTest;

// Tile streaming (web/stream.js): which tiles to load and to drop, from the camera and where it is going.
const streamState = newStreamState(), tileGroups = new Map(), everLoaded = new Set();
let traffic = null, trafficT = 0, fountain = null, lake = null, props = null, streamAcc = 0, streamClock = 0, ledNames = new Set();
function lightCars() {
  if (!traffic) return;
  const k = traffic.data.streak, g = trafficGlow.value;
  propUniforms.rear.value.set(...k.tail.map((v) => v * k.tail_l * g));
  propUniforms.front.value.set(...k.beam.map((v) => v * k.beam_l * g));
}
const gltfLoader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);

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

// Graphics cards want 4-byte steps between vertices and no 3-component 16-bit numbers: attributes are laid out anew once, on arrival.
function plainAttribute(a, size) {
  const out = new Float32Array(a.count * size);
  for (let k = 0; k < a.count; k += 1) { out[k * size] = a.getX(k); if (size > 1) out[k * size + 1] = a.getY(k); if (size > 2) out[k * size + 2] = a.getZ(k); if (size > 3) out[k * size + 3] = a.itemSize > 3 ? a.getW(k) : 1; }
  return new THREE.BufferAttribute(out, size);
}
const v3 = new THREE.Vector3();
function layOut(o, t) {
  const g = o.geometry, n = new THREE.BufferGeometry(), ground = /^(lidar|far)_ground/.test(o.material.name);
  o.updateWorldMatrix(true, false);
  n.setIndex(g.index);
  n.setAttribute('position', plainAttribute(g.attributes.position, 3).applyMatrix4(o.matrixWorld));  // in place in the city: no matrix per object left to follow
  if (g.attributes.normal) n.setAttribute('normal', plainAttribute(g.attributes.normal, 3).applyNormalMatrix(new THREE.Matrix3().getNormalMatrix(o.matrixWorld)));
  else n.computeVertexNormals();
  if (g.attributes.color) {
    const c = new Uint8Array(g.attributes.color.count * 4), a = g.attributes.color;
    if (a.array instanceof Uint8Array && !a.isInterleavedBufferAttribute && a.itemSize === 4) n.setAttribute('color', a);
    else n.setAttribute('color', plainAttribute(a, 4));
    if (!c) throw new Error('colour');
  }
  if (g.attributes.uv) n.setAttribute('uv', plainAttribute(g.attributes.uv, 2));
  else if (ground) {  // the ground's place in its tile is its texture coordinate, v from the north edge
    const p = n.attributes.position, uvs = new Float32Array(p.count * 2);
    for (let i = 0; i < p.count; i += 1) { v3.fromBufferAttribute(p, i); uvs[i * 2] = Math.min(1, Math.max(0, (v3.x - t.center[0]) / t.size_m + 0.5)); uvs[i * 2 + 1] = Math.min(1, Math.max(0, (v3.z - t.center[2]) / t.size_m + 0.5)); }
    n.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
  }
  n.computeBoundingSphere();
  n.computeBoundingBox();
  return n;
}

function loadTile(t) {
  if (tileGroups.has(t.id)) {
    fades[t.id].target = 1;
    markLoaded(streamState, t.id, streamClock);
    return Promise.resolve();
  }
  return Promise.all([inflated(t.url).then((b) => gltfLoader.parseAsync(b, '')), t.props ? inflated(t.url.replace(/glb\.z$/, 'props.z')) : null]).then(([g, buf]) => {
    const group = new THREE.Group(), fade = { value: 0 }, meshes = [];
    if (buf) addProps(props, t.id, parseProps(buf, t));
    group.name = t.id;
    const nearLake = Math.hypot(t.center[0] - lake.mid.x, t.center[2] - lake.mid.z) < manifest.fountain.mirror_near_m, wide = t.kind === 'far' || t.kind === 'ring';
    g.scene.updateMatrixWorld(true);
    g.scene.traverse((o) => {
      if (!o.isMesh || !o.material) return;
      o.material.vertexColors = false;
      const ground = /_ground/.test(o.material.name);
      if (o.material.map) o.material.map.anisotropy = 8;
      const m = new THREE.Mesh(layOut(o, t), null);
      m.userData = { fade, pair: surfaces(o, t.kind, ledNames, cellGrid) };
      m.material = m.userData.pair[wide ? 1 : 0];
      m.name = o.name;
      m.castShadow = !wide && !ground && o.material.name !== 'neon';
      m.receiveShadow = true;
      m.matrixAutoUpdate = false;
      if ((nearLake && !ground) || wide && !ground) m.layers.enable(LAYER.mirror);
      if (/^ring|terrain/.test(t.kind)) m.layers.enable(LAYER.mirror);
      group.add(m);
      meshes.push(m);
    });
    Object.assign(group.userData, { fade, meshes, solid: wide });
    if (wide) fade.value = 1;
    scene.add(group);
    tileGroups.set(t.id, group);
    shadows.dirty = true;
    if (cellGrid.cells[t.id]) fades[t.id] = { fade: 0, target: 1 };
    markLoaded(streamState, t.id, streamClock);
    everLoaded.add(t.id);
    metrics.loads += 1;
    if (!metrics.done) showProgress(metrics.loads, metrics.tilesWanted);
  }).catch((e) => { markFailed(streamState, t.id, streamClock, manifest.streaming); metrics.errors.push(`${t.id}: ${e.message || e}`); });
}

function unloadTile(id) {
  if (fades[id]) fades[id].target = 0;
  markUnloaded(streamState, id);
  metrics.unloads += 1;
}

function freeTile(id) {
  const g = tileGroups.get(id);
  if (!g) return;
  scene.remove(g);
  dropProps(props, id);
  for (const o of g.userData.meshes) {
    o.geometry.dispose();
    for (const m of o.userData.pair) if (m.map || m.emissiveMap) { if (m.map) m.map.dispose(); if (m.emissiveMap) m.emissiveMap.dispose(); m.dispose(); }
  }
  tileGroups.delete(id);
}

function streamUpdate() {
  streamClock = performance.now() / 1000;
  const step = streamStep(streamState, manifest.tiles, currentViews(), manifest.streaming, streamClock);
  step.unload.forEach(unloadTile);
  const byId = Object.fromEntries(manifest.tiles.map((t) => [t.id, t])), pending = step.load.map((id) => loadTile(byId[id]));
  metrics.tilesWanted = step.wanted;
  metrics.wantedMissing = step.wantedIds.filter((id) => !(id in streamState.resident) && !(id in streamState.failed)).length;
  metrics.tilesLoaded = Object.keys(streamState.resident).length;
  metrics.tilesStreamed = everLoaded.size;
  return Promise.all(pending);
}
window.__stream = { state: () => JSON.parse(JSON.stringify(streamState)), update: streamUpdate, settle: () => settleTiles() };

// Stream until everything the current view wants is there.
async function settleTiles() {
  metrics.tilesTotal = manifest.tiles.length;
  for (let i = 0; i <= 2000; i += 1) {
    await streamUpdate();
    if (Object.keys(streamState.inflight).length === 0 && metrics.wantedMissing === 0) break;
    await new Promise((r) => { setTimeout(r, 15); });  // tiles the running picture asked for earlier are still on their way
  }
  updateFountain(fountain, trafficT + 16, camera, landmarkGlow, sunShare);
  updateFades(1e6);
}

// Every shader is built once behind the loading screen (tiles fading in, night with its glow, lake and mirror), so nothing stutters at first sight later.
async function warmUp() {
  const now = currentView(), t = timeOfDay, all = [...tileGroups.values()].flatMap((g) => g.userData.meshes), swap = (k) => all.forEach((m) => { m.material = m.userData.pair[k]; });
  const lakeView = manifest.cameras.cameras.find((c) => c.id === 'lake_night');
  swap(0);
  drawNow();
  setView({ pos: lakeView.pos, target: lakeView.target, fov_deg: lakeView.fov_deg });
  applyTime(1);
  drawNow();
  swap(1);
  drawNow();
  setView(now);
  applyTime(t);
  shadows.dirty = true;
  drawNow();
  await renderer.backend.device.queue.onSubmittedWorkDone();
}

async function startRenderer() {
  const adapter = navigator.gpu ? await navigator.gpu.requestAdapter({ powerPreference: 'high-performance' }) : null;
  if (!adapter) throw Object.assign(new Error('no WebGPU'), { plain: 'This page needs WebGPU. Open it in an up-to-date Chrome or Edge on Windows, with graphics acceleration switched on under Settings, System.' });
  metrics.adapter = adapterName(adapter.info);
  renderer = new THREE.WebGPURenderer({ antialias: false, alpha: false, reversedDepthBuffer: true, powerPreference: 'high-performance' });
  await renderer.init();
  if (!renderer.backend.isWebGPUBackend) throw Object.assign(new Error('fell back to WebGL'), { plain: 'The browser offered WebGPU but could not start it. Restart the browser, or update the graphics driver.' });
  metrics.backend = 'WebGPU';
  renderer.toneMapping = THREE.NoToneMapping;  // post.js does it for the whole picture
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.backend.device.lost.then((e) => { if (e.reason !== 'destroyed') showLoadError(`The graphics driver stopped the page (${e.message || 'no reason given'}). Try again, or pick a lighter Detail.`); });
  return adapter.info;
}

async function main() {
  const info = await startRenderer();
  tier = await json('detail.json');
  detail = detailOf(tier, info);
  const level = tier.levels[detail];
  metrics.detail = detail;
  cfg = await json('config.json');
  manifest = await json(cfg.manifest);
  manifest = { ...manifest, streaming: { ...manifest.streaming, ...level.stream }, props: manifest.props.map((p) => ({ ...p, max_m: p.max_m * level.props, near_m: p.near_m * Math.min(1, level.props) })) };
  quality = newQuality(level.ratio[1], { ...manifest.quality, min_ratio: level.ratio[0] });
  quality.base = quality.ceiling = Math.min(level.ratio[2], Math.max(window.devicePixelRatio, 1));
  quality.ratio = Math.min(level.ratio[1], quality.base);
  applyRatio();
  renderer.setSize(window.innerWidth, window.innerHeight);
  document.body.appendChild(renderer.domElement);
  controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.addEventListener('start', () => { flight = null; });
  ledNames = new Set(manifest.led_materials || []);
  cellGrid = buildCellGrid(manifest.tiles);
  cellBytes = new Uint8Array(cellGrid.ni * cellGrid.nj * 4);
  const loaded = await loadLight(manifest, await json('light/light.json'), cellGrid, cellBytes);
  cellTexture = loaded.cells; lightInfo = loaded;
  initMaterials(manifest);
  setHaze(scene);
  skyDome = newSky();
  skyDome.layers.enable(LAYER.mirror);
  scene.add(skyDome);
  shadows = setupShadows(sun, level.shadow_px);
  props = newProps(manifest.props, scene, 420000);
  fountain = newFountain(manifest.fountain, scene);
  lake = newLake(manifest.fountain, scene, level.mirror_px);
  post = newPost(renderer, scene, camera, manifest.lighting, level);
  pano.init(renderer);
  buildUI();
  buildHotspots();
  setCamera(cfg.start_camera);
  followLink();
  window.addEventListener('hashchange', followLink);
  Object.assign(renderer.domElement, { tabIndex: 0, ariaLabel: 'Las Vegas from the air. Arrow keys turn the view, plus and minus zoom.' });
  renderer.domElement.setAttribute('role', 'application');
  renderer.domElement.addEventListener('keydown', keyMove);
  renderer.domElement.addEventListener('wheel', panoZoom, { passive: true });
  const shape = manifest.props.find((p) => p.name === 'traffic_car');
  traffic = newTraffic(await json(manifest.traffic.url), scene, shape);
  metrics.trafficLanes = traffic.lanes.length;
  lightCars();
  await settleTiles();
  if (!metrics.loads) throw new Error('no tile loaded');
  metrics.readMb = Math.round(read.bytes / 1e5) / 10;
  document.getElementById('loadtext').textContent = 'Preparing the graphics card';
  await new Promise((r) => { requestAnimationFrame(() => setTimeout(r, 0)); });
  await warmUp();
  metrics.loadMs = Math.round(performance.now() - t0);
  document.getElementById('loading').classList.add('done');
  metrics.done = true;
  renderer.setAnimationLoop(frame);
}

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  if (renderer) renderer.setSize(window.innerWidth, window.innerHeight);
});

main().catch((e) => { metrics.errors.push(String(e.stack || e)); metrics.done = true; showLoadError(e.plain || 'The city did not load. Keep all files of the folder together and try again.'); });
