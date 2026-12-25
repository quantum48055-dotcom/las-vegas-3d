// Viewer control math (loop 8): time-of-day preset blending and the tour spline.
// Pure functions on plain numbers/arrays, no three.js import, so eval/viewer_controls_check.mjs runs them in Node.

const lerp = (a, b, w) => a + (b - a) * w;

// Stops come from data/lighting.json time_of_day.stops: [{t, preset, label}], t ascending in [0, 1].
export function todSegment(stops, t) {
  const n = stops.length;
  if (t <= stops[0].t) return { a: stops[0].preset, b: stops[0].preset, w: 0 };
  if (t >= stops[n - 1].t) return { a: stops[n - 1].preset, b: stops[n - 1].preset, w: 0 };
  let i = 0;
  while (i < n - 2 && t >= stops[i + 1].t) i += 1;
  return { a: stops[i].preset, b: stops[i + 1].preset, w: (t - stops[i].t) / (stops[i + 1].t - stops[i].t) };
}

// Blends every numeric or numeric-array key the two presets share; a key one preset lacks takes the other's
// value (e.g. moon_* only on night). w = 0 returns preset a's values unchanged (exact at the stops).
export function blendPair(pa, pb, w) {
  const out = {};
  for (const k of new Set([...Object.keys(pa), ...Object.keys(pb)])) {
    const a = k in pa ? pa[k] : pb[k];
    const b = k in pb ? pb[k] : pa[k];
    if (typeof a === 'number' && typeof b === 'number') out[k] = w === 0 ? a : lerp(a, b, w);
    else if (Array.isArray(a) && Array.isArray(b) && a.length === b.length) out[k] = a.map((x, j) => (w === 0 ? x : lerp(x, b[j], w)));
    else out[k] = w < 0.5 ? a : b;
  }
  return out;
}

export function blendPresets(presets, stops, t) {
  const s = todSegment(stops, t);
  return blendPair(presets[s.a], presets[s.b], s.w);
}

// Light blend: {dir: [x,y,z] unit, color: [r,g,b], intensity}. Direction lerped then renormalised.
export function blendLight(la, lb, w) {
  if (w === 0) return la;
  const d = la.dir.map((x, j) => lerp(x, lb.dir[j], w));
  const len = Math.hypot(d[0], d[1], d[2]) || 1;
  return { dir: d.map((x) => x / len), color: la.color.map((x, j) => lerp(x, lb.color[j], w)), intensity: lerp(la.intensity, lb.intensity, w) };
}

// Uniform Catmull-Rom through the control points (closed loop or open), u in [0, 1] over the whole path.
export function tourPoint(points, closed, u) {
  const n = points.length;
  const segs = closed ? n : n - 1;
  let f = (closed ? ((u % 1) + 1) % 1 : Math.min(Math.max(u, 0), 1)) * segs;
  let i = Math.floor(f);
  if (i >= segs) { i = segs - 1; f = segs; }
  const s = f - i;
  const at = (k) => (closed ? points[((k % n) + n) % n] : points[Math.min(Math.max(k, 0), n - 1)]);
  const p0 = at(i - 1), p1 = at(i), p2 = at(i + 1), p3 = at(i + 2);
  const s2 = s * s, s3 = s2 * s;
  return p1.map((_, j) => 0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * s + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * s2 +
    (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * s3));
}

// Tour view at u: {pos, look, time}. Points and looks are evenly spaced samples (geo/tour.py); times [[u, slider t], ...] ascending.
export function tourView(tour, u) {
  const w = ((u % 1) + 1) % 1, T = tour.times;
  let i = 0;
  while (i < T.length - 2 && w >= T[i + 1][0]) i += 1;
  const f = Math.min(1, Math.max(0, (w - T[i][0]) / (T[i + 1][0] - T[i][0])));
  return { pos: tourPoint(tour.points, tour.closed, w), look: tourPoint(tour.looks, tour.closed, w), time: lerp(T[i][1], T[i + 1][1], f) };
}

// Camera flight between two views (fly-to): eased, over an arc that rises with the distance. w in [0, 1]; exact at both ends.
export function flightView(a, b, w) {
  if (w >= 1) return b;
  const e = w * w * w * (w * (6 * w - 15) + 10), d = Math.hypot(b.pos[0] - a.pos[0], b.pos[2] - a.pos[2]);
  const pos = a.pos.map((x, j) => lerp(x, b.pos[j], e));
  pos[1] += Math.min(0.28 * d, 650) * 4 * e * (1 - e);
  return { pos, target: a.target.map((x, j) => lerp(x, b.target[j], e)), fov_deg: lerp(a.fov_deg, b.fov_deg, e) };
}

// Stop t for a preset name (camera buttons jump the slider to their preset).
export function presetT(stops, name) {
  const s = stops.find((x) => x.preset === name);
  return s ? s.t : 0;
}
