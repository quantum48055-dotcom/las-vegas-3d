// Viewer controls check (loop 8): runs web/tod.js in Node against data/lighting.json and data/splines.json,
// and checks the controls are wired in web/index.html + web/main.js. Prints VIEWER_CONTROLS_JSON {...}.
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const { blendPresets, tourPoint } = await import(pathToFileURL(join(ROOT, 'web', 'tod.js')).href);
const lighting = JSON.parse(readFileSync(join(ROOT, 'data', 'lighting.json'), 'utf8'));
const tour = JSON.parse(readFileSync(join(ROOT, 'web', 'tiles', 'manifest.json'), 'utf8')).tour;
const html = readFileSync(join(ROOT, 'web', 'index.html'), 'utf8');
const js = readFileSync(join(ROOT, 'web', 'main.js'), 'utf8');
const { presets } = lighting;
const stops = lighting.time_of_day.stops;

const flat = (p) => {
  const out = {};
  for (const [k, v] of Object.entries(p)) {
    if (typeof v === 'number') out[k] = v;
    else if (Array.isArray(v)) v.forEach((x, j) => { if (typeof x === 'number') out[`${k}[${j}]`] = x; });
  }
  return out;
};

// 1. exact at stops, continuous between them
let stopErr = 0;
for (const s of stops) {
  const want = flat(presets[s.preset]);
  const got = flat(blendPresets(presets, stops, s.t));
  for (const [k, v] of Object.entries(want)) stopErr = Math.max(stopErr, Math.abs(got[k] - v));
}
const keys = [...new Set(Object.values(presets).flatMap((p) => Object.keys(flat(p))))];
const range = {};
for (const k of keys) {
  const vals = Object.values(presets).map((p) => flat(p)[k]).filter((x) => x !== undefined);
  range[k] = Math.max(...vals) - Math.min(...vals) || 1;
}
let maxStep = 0;
let prev = flat(blendPresets(presets, stops, 0));
for (let i = 1; i <= 1000; i += 1) {
  const cur = flat(blendPresets(presets, stops, i / 1000));
  for (const k of keys) if (k in cur && k in prev) maxStep = Math.max(maxStep, Math.abs(cur[k] - prev[k]) / range[k]);
  prev = cur;
}
const blendOk = stopErr <= 1e-9 && maxStep <= 0.02;

// 2. tour spline
const pts = tour.points;
let cpErr = 0;
pts.forEach((p, i) => {
  const q = tourPoint(pts, tour.closed, i / (tour.closed ? pts.length : pts.length - 1));
  cpErr = Math.max(cpErr, ...p.map((x, j) => Math.abs(q[j] - x)));
});
const a0 = tourPoint(pts, tour.closed, 0), a1 = tourPoint(pts, tour.closed, 1);
const closeErr = Math.max(...a0.map((x, j) => Math.abs(x - a1[j])));
const ys = pts.map((p) => p[1]);
const yLo = Math.min(...ys), yHi = Math.max(...ys), band = Math.max(yHi * 0.05, 1);
const N = 400;
let yMin = Infinity, yMax = -Infinity, sMin = Infinity, sMax = 0;
let last = tourPoint(pts, tour.closed, 0);
for (let i = 1; i <= N; i += 1) {
  const q = tourPoint(pts, tour.closed, i / N);
  yMin = Math.min(yMin, q[1]); yMax = Math.max(yMax, q[1]);
  const d = Math.hypot(q[0] - last[0], q[1] - last[1], q[2] - last[2]);
  sMin = Math.min(sMin, d); sMax = Math.max(sMax, d);
  last = q;
}
const stepRatio = sMax / sMin;
const tourOk = cpErr <= 1e-6 && (!tour.closed || closeErr <= 1e-6) && yMin >= yLo - band && yMax <= yHi + band &&
  stepRatio <= 3 && tour.looks.length === pts.length && tour.duration_s > 0;

// 3. wiring
const scored = JSON.parse(readFileSync(join(ROOT, 'data', 'cameras.json'), 'utf8')).cameras.filter((c) => c.role !== 'check');
const wiring = {
  slider: /id="tod"[^>]*type="range"/.test(html),
  tour_button: html.includes('id="tour"'),
  camera_box: html.includes('id="cams"') && js.includes("filter((k) => k.role !== 'check')") && scored.length === 3,
  orbit_pinned: js.includes("from 'three/addons/controls/OrbitControls.js'") && html.includes('"three/addons/": "https://cdn.jsdelivr.net/npm/three@0.187.0/examples/jsm/"'),
  hooks: ['window.__setTime', 'window.__tourAt', 'window.__setCamera'].every((h) => js.includes(h)),
  data_driven: js.includes('manifest.lighting.time_of_day') && js.includes('manifest.tour.duration_s') && js.includes('applySky(p, L)'),
};
const wiringOk = Object.values(wiring).every(Boolean);

const res = {
  blend: { max_stop_err: stopErr, max_step_norm: +maxStep.toFixed(5), pass: blendOk },
  tour: { control_point_err_m: cpErr, closed_err_m: closeErr, y_range: [+yMin.toFixed(2), +yMax.toFixed(2)],
    step_ratio: +stepRatio.toFixed(3), pass: tourOk },
  wiring: { ...wiring, pass: wiringOk },
  pass: blendOk && tourOk && wiringOk,
};
console.log('VIEWER_CONTROLS_JSON ' + JSON.stringify(res));
process.exit(res.pass ? 0 : 1);
