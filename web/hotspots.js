// Hotspot math (loop 11): pure functions on plain arrays, no three.js import, so eval/hotspot_check.mjs runs them
// in Node and main.js uses the same code for the markers and the fly-to views.

const sub = (a, b) => a.map((x, i) => x - b[i]);
const dot = (a, b) => a.reduce((s, x, i) => s + x * b[i], 0);
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const norm = (a) => { const l = Math.hypot(...a) || 1; return a.map((x) => x / l); };

// Project world point p through a look-at camera {pos, target, fov_deg (vertical)} at the given aspect.
// Returns [x, y] in normalised device coordinates (-1..1, y up) and depth along the view axis (> 0 = in front).
export function projectPoint(cam, aspect, p) {
  const f = norm(sub(cam.target, cam.pos));
  const r = norm(cross(f, [0, 1, 0]));
  const u = cross(r, f);
  const d = sub(p, cam.pos);
  const z = dot(d, f);
  const t = Math.tan((cam.fov_deg * Math.PI) / 360);
  return { x: dot(d, r) / (z * t * aspect), y: dot(d, u) / (z * t), depth: z };
}

// NDC -> CSS pixels; visible when in front of the camera and inside the frame (with a margin in NDC units).
export function toScreen(ndc, width, height, margin = 0) {
  const inside = ndc.depth > 0 && Math.abs(ndc.x) <= 1 - margin && Math.abs(ndc.y) <= 1 - margin;
  return { left: ((ndc.x + 1) / 2) * width, top: ((1 - ndc.y) / 2) * height, inside };
}

// Card text lines for one manifest hotspot (label shown as the title; textContent only, never HTML).
export function cardLines(h) {
  return { title: h.label, facts: h.facts.join(' · '), blurb: h.blurb };
}

// Index of the hotspot whose anchor is nearest to a world point (tour highlight), or -1 beyond maxDist.
export function nearestHotspot(hotspots, p, maxDist) {
  let best = -1, bestD = maxDist;
  hotspots.forEach((h, i) => {
    const d = Math.hypot(h.base[0] - p[0], h.base[2] - p[2]);
    if (d < bestD) { bestD = d; best = i; }
  });
  return best;
}
