// Tile streaming math (loop 12, #7): pure functions on plain arrays and objects, no three.js import, so
// eval/stream_check.mjs runs the same code in Node that main.js runs every update_s in the browser.
// A view is {pos, target, fov_deg (vertical), aspect}; a tile is a manifest tile with bbox [[x,y,z],[x,y,z]];
// params is manifest.streaming (data/streaming.json); state is {resident: {id: lastWanted_s}, inflight: {id: 1}, failed: {id: {n, retry_at}}}.
// Loop 13 (#44): a failed tile retries at retry_at = failure time + retry_s * 2^(n-1); after retry_max failures it stays failed.

const sub = (a, b) => a.map((x, i) => x - b[i]);
const dot = (a, b) => a.reduce((s, x, i) => s + x * b[i], 0);
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const norm = (a) => { const l = Math.hypot(...a) || 1; return a.map((x) => x / l); };

// Distance limit of a tile: load_m / unload_m are one number or one per tile kind.
const lim = (v, kind) => (typeof v === 'number' ? v : v[kind]);

// World box of a tile; tiles without a bbox fall back to their square footprint, 0-400 m high.
export function tileBox(t) {
  if (t.bbox) return t.bbox;
  const h = t.size_m / 2;
  return [[t.center[0] - h, 0, t.center[2] - h], [t.center[0] + h, 400, t.center[2] + h]];
}

// Distance from a point to the closest point of a box (0 inside).
export function boxDistance(box, p) {
  const d = [0, 1, 2].map((i) => Math.max(box[0][i] - p[i], 0, p[i] - box[1][i]));
  return Math.hypot(...d);
}

function corners(box) {
  const out = [];
  for (const x of [box[0][0], box[1][0]]) for (const y of [box[0][1], box[1][1]]) for (const z of [box[0][2], box[1][2]]) out.push([x, y, z]);
  return out;
}

// Conservative frustum test: the box is culled only when all 8 corners lie outside one of the 4 side planes
// (widened by margin_deg) or behind the camera. A box that may touch the frustum counts as in view.
export function boxInView(box, view, marginDeg = 0) {
  const f = norm(sub(view.target, view.pos));
  const r = norm(cross(f, [0, 1, 0]));
  const u = cross(r, f);
  const m = (marginDeg * Math.PI) / 180;
  const halfV = (view.fov_deg * Math.PI) / 360;
  const tV = Math.tan(Math.min(halfV + m, 1.55));
  const tH = Math.tan(Math.min(Math.atan(Math.tan(halfV) * view.aspect) + m, 1.55));
  const pts = corners(box).map((c) => { const d = sub(c, view.pos); return [dot(d, r), dot(d, u), dot(d, f)]; });
  const tests = [(p) => p[2] < 0, (p) => p[0] > p[2] * tH, (p) => -p[0] > p[2] * tH, (p) => p[1] > p[2] * tV, (p) => -p[1] > p[2] * tV];
  return !tests.some((out) => pts.every(out));
}

// Tiles the views want now: {id: priority} (lower loads first; always_kinds get -1).
export function wantedTiles(tiles, views, params) {
  const want = {};
  for (const t of tiles) {
    if (params.always_kinds.includes(t.kind)) { want[t.id] = -1; continue; }
    const box = tileBox(t);
    for (const v of views) {
      const d = boxDistance(box, v.pos);
      if (d <= params.near_m || (d <= lim(params.load_m, t.kind) && boxInView(box, v, params.margin_deg))) {
        want[t.id] = Math.min(want[t.id] ?? Infinity, d);
      }
    }
  }
  return want;
}

// The views to load for: now, and the path at each lookahead_s step ahead (viewAt(s) -> view, s seconds from now).
export function aheadViews(viewAt, params) { return [0, ...params.lookahead_s].map(viewAt); }

export function newStreamState() { return { resident: {}, inflight: {}, failed: {} }; }

// One streaming update at time now_s: marks wanted resident tiles as used, returns {load, unload} tile ids.
// The caller starts the loads (then calls markLoaded) and removes the unloads (then calls markUnloaded).
export function streamStep(state, tiles, views, params, now) {
  const want = wantedTiles(tiles, views, params);
  const byId = Object.fromEntries(tiles.map((t) => [t.id, t]));
  for (const id of Object.keys(state.resident)) if (id in want) state.resident[id] = now;
  const free = params.max_inflight - Object.keys(state.inflight).length;
  const load = Object.keys(want).filter((id) => !(id in state.resident) && !(id in state.inflight) && !(id in state.failed && now < state.failed[id].retry_at))
    .sort((a, b) => want[a] - want[b] || (a < b ? -1 : 1)).slice(0, Math.max(0, free));
  const minDist = (id) => Math.min(...views.map((v) => boxDistance(tileBox(byId[id]), v.pos)));
  const evictable = Object.keys(state.resident).filter((id) => !(id in want) && !params.always_kinds.includes(byId[id].kind));
  const unload = evictable.filter((id) => minDist(id) > lim(params.unload_m, byId[id].kind));
  const keep = evictable.filter((id) => !unload.includes(id)).sort((a, b) => state.resident[a] - state.resident[b] || (a < b ? -1 : 1));
  const evictableCount = Object.keys(state.resident).filter((id) => !params.always_kinds.includes(byId[id].kind)).length
    - unload.length + load.filter((id) => !params.always_kinds.includes(byId[id].kind)).length;
  let over = evictableCount - params.max_resident;
  while (over > 0 && keep.length) { unload.push(keep.shift()); over -= 1; }
  for (const id of load) state.inflight[id] = 1;
  return { load, unload, wanted: Object.keys(want).length, wantedIds: Object.keys(want) };
}

export function markLoaded(state, id, now) { delete state.inflight[id]; delete state.failed[id]; state.resident[id] = now; }
export function markUnloaded(state, id) { delete state.resident[id]; }
export function markFailed(state, id, now = 0, params = {}) {
  delete state.inflight[id];
  const n = ((state.failed[id] && state.failed[id].n) || 0) + 1;
  const retryS = params.retry_s ?? 2, max = params.retry_max ?? 3;
  state.failed[id] = { n, retry_at: n >= max ? Infinity : now + retryS * 2 ** (n - 1) };
}
// A failed tile that will not retry (gave up); settle and the G2 probe stop waiting for it.
export function gaveUp(state, id) { return id in state.failed && state.failed[id].retry_at === Infinity; }
