// Hotspot check (loop 11): runs web/hotspots.js in Node against web/tiles/manifest.json (build output) and
// data/landmarks.json, and checks the viewer wiring. Prints HOTSPOT_JSON {...}.
// Per hotspot: label equals landmarks.json, anchor 0-30 m above the measured top, fly-to camera above ground,
// the landmark base and top inside a 640x360 frame of its own view with >= 5 % margin, height >= 25 % of frame.
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const { projectPoint, toScreen, cardLines, nearestHotspot } = await import(pathToFileURL(join(ROOT, 'web', 'hotspots.js')).href);
const manifest = JSON.parse(readFileSync(join(ROOT, 'web', 'tiles', 'manifest.json'), 'utf8'));
const lms = Object.fromEntries(JSON.parse(readFileSync(join(ROOT, 'data', 'landmarks.json'), 'utf8')).landmarks.map((l) => [l.id, l]));
const places = Object.fromEntries(JSON.parse(readFileSync(join(ROOT, 'data', 'hotspots.json'), 'utf8')).hotspots.filter((h) => h.place).map((h) => [h.id, h.place]));
const js = readFileSync(join(ROOT, 'web', 'main.js'), 'utf8');
const html = readFileSync(join(ROOT, 'web', 'index.html'), 'utf8');
const W = 640, H = 360, aspect = W / H, margin = 0.05;

const built = new Set((manifest.landmarks || []).map((l) => l.id));
const hs = manifest.hotspots || [];
const rows = hs.map((h) => {
  const rep = manifest.landmarks.find((l) => l.id === h.id) || { base_y: h.base[1], measured_m: h.height_m };  // a place without a landmark mesh
  const top = rep.base_y + rep.measured_m;
  const v = h.view;
  const pb = projectPoint(v, aspect, h.base);
  const pt = projectPoint(v, aspect, [h.base[0], top, h.base[2]]);
  const sb = toScreen(pb, W, H, margin), st = toScreen(pt, W, H, margin);
  const frac = Math.abs(sb.top - st.top) / H;
  const L = cardLines(h);
  const r = {
    id: h.id, label_ok: L.title === (lms[h.id] || places[h.id]).label && L.facts.length > 0 && L.blurb.length > 0,
    anchor_above_top_m: +(h.anchor[1] - top).toFixed(2), cam_above_ground_m: +(v.pos[1] - v.ground_y).toFixed(2),
    base_px: [Math.round(sb.left), Math.round(sb.top)], top_px: [Math.round(st.left), Math.round(st.top)],
    height_frac: +frac.toFixed(3), in_frame: sb.inside && st.inside,
  };
  r.pass = r.label_ok && r.anchor_above_top_m >= 0 && r.anchor_above_top_m <= 30 && r.cam_above_ground_m >= 1.5 &&
    r.in_frame && frac >= 0.25;
  return r;
});
// Marker visibility from the fixed start camera (day_aerial): projected through the same function main.js uses.
const start = manifest.cameras.cameras.find((c) => c.id === 'day_aerial');
const startVisible = hs.filter((h) => toScreen(projectPoint(start, aspect, h.anchor), W, H).inside).map((h) => h.id);
// Behind-camera points never show; nearestHotspot picks the STRAT from the tour's first point.
const behind = toScreen(projectPoint(start, aspect, [2 * start.pos[0] - start.target[0], start.pos[1], 2 * start.pos[2] - start.target[2]]), W, H).inside;
const tourNear = nearestHotspot(hs, manifest.tour.points[0], manifest.tour.highlight_m || 900);
const wired = ['buildHotspots();', 'updateHotspots();', "from './hotspots.js'", 'cfg.panos', 'textContent = L.title',
  'window.__hotspots'].every((k) => js.includes(k)) && !/innerHTML/.test(js) &&
  ['id="spots"', 'id="card"', 'id="places"', 'class="fly"', 'class="pano"'].every((k) => html.includes(k));
const res = {
  count: hs.length, built: built.size, all_built_covered: [...built].every((id) => hs.some((h) => h.id === id)),
  rows, start_visible: startVisible, behind_hidden: !behind, tour_highlight: tourNear >= 0 ? hs[tourNear].id : null, wired,
};
res.pass = res.count === built.size + Object.keys(places).length && res.all_built_covered && rows.every((r) => r.pass) && res.behind_hidden && wired;
console.log('HOTSPOT_JSON ' + JSON.stringify(res));
