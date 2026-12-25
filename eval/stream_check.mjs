// Streaming check (loop 12, #7): runs web/stream.js in Node against web/tiles/manifest.json (build output).
// Ground truth for "the tile is on screen" comes from web/hotspots.js projectPoint (a separate code path): a hero
// tile counts as visible when any bbox corner (or the footprint centre at bbox mid-height) projects inside the
// 640x360 frame in front of the camera and the tile is within load_m. Prints STREAM_JSON {...}.
//  1 start sets: every camera in cameras.json and every hotspot fly-to view wants each visible tile; ring wanted.
//  2 tour: 60 s lap at 30 fps, streamStep every update_s with the lookahead views, loads share
//    one line (0.15 s, then 6 MB/s for all of them together), max_inflight; pop-in = visible tile frames not yet resident.
//  3 LRU stress: same tour, then every camera and fly-to view in turn, with max_resident 2: evictable residents
//    never exceed max(cap, wanted), evictions happen, no reload within 1 s of an unload; second run identical.
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const S = await import(pathToFileURL(join(ROOT, 'web', 'stream.js')).href);
const { projectPoint, toScreen } = await import(pathToFileURL(join(ROOT, 'web', 'hotspots.js')).href);
const { tourView } = await import(pathToFileURL(join(ROOT, 'web', 'tod.js')).href);
const manifest = JSON.parse(readFileSync(join(ROOT, 'web', 'tiles', 'manifest.json'), 'utf8'));
const js = readFileSync(join(ROOT, 'web', 'main.js'), 'utf8');
const P = manifest.streaming;
const tiles = manifest.tiles;
const byId = Object.fromEntries(tiles.map((t) => [t.id, t]));
const LINE_BPS = 6e6;  // one 48 Mbit/s line shared by every load in flight (loop 36; before, 4 MB/s for each of them)
const W = 640, H = 360, aspect = W / H;
const always = (t) => P.always_kinds.includes(t.kind);

function visibleTiles(view) {
  const out = [];
  for (const t of tiles) {
    if (always(t)) continue;
    const b = S.tileBox(t);
    if (S.boxDistance(b, view.pos) > (P.load_m[t.kind] ?? P.load_m)) continue;
    const pts = [];
    for (const x of [b[0][0], b[1][0]]) for (const y of [b[0][1], b[1][1]]) for (const z of [b[0][2], b[1][2]]) pts.push([x, y, z]);
    pts.push([(b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2, (b[0][2] + b[1][2]) / 2]);
    if (pts.some((p) => toScreen(projectPoint(view, aspect, p), W, H).inside)) out.push(t.id);
  }
  return out;
}

// 1 start sets
const views = [
  ...manifest.cameras.cameras.map((c) => ({ id: 'camera:' + c.id, pos: c.pos, target: c.target, fov_deg: c.fov_deg, aspect })),
  ...(manifest.hotspots || []).map((h) => ({ id: 'flyto:' + h.id, pos: h.view.pos, target: h.view.target, fov_deg: h.view.fov_deg, aspect })),
];
const startRows = views.map((v) => {
  const want = S.wantedTiles(tiles, [v], P);
  const vis = visibleTiles(v);
  const missing = vis.filter((id) => !(id in want));
  const extra = Object.keys(want).filter((id) => !always(byId[id]) && !vis.includes(id));
  const bytes = Object.keys(want).reduce((s, id) => s + byId[id].bytes, 0);
  const ringOk = tiles.filter(always).every((t) => t.id in want);
  return { view: v.id, wanted: Object.keys(want).length, visible: vis.length, missing, extra_conservative: extra.length,
    mb: +(bytes / 1e6).toFixed(3), pass: missing.length === 0 && ringOk };
});
const allBytes = tiles.reduce((s, t) => s + t.bytes, 0);

// 2 + 3 simulation
function simulate(params, extraViews = []) {
  const st = S.newStreamState();
  const pending = [];  // [finish_s, id]
  const lastUnload = {};
  const log = { frames: 0, visFrames: 0, popFrames: 0, loads: 0, unloads: 0, thrash: 0, maxEvictable: 0, capViolations: 0, seen: new Set(), visSeen: new Set() };
  const fps = 30, dur = manifest.tour.duration_s;
  let acc = params.update_s, lineFree = 0;
  const seq = [];
  for (let f = 0; f < dur * fps; f += 1) seq.push({ kind: 'tour', u: f / (dur * fps) });
  for (const v of extraViews) for (let f = 0; f < 3 * fps; f += 1) seq.push({ kind: 'view', v });
  seq.forEach((s, f) => {
    const now = f / fps;
    let view, views2;
    if (s.kind === 'tour') {
      const viewAt = (ahead) => { const v = tourView(manifest.tour, s.u + ahead / dur); return { pos: v.pos, target: v.look, fov_deg: 50, aspect }; };
      views2 = S.aheadViews(viewAt, params);
      view = views2[0];
    } else { view = s.v; views2 = [s.v]; }
    for (let i = pending.length - 1; i >= 0; i -= 1) {
      if (pending[i][0] <= now) { S.markLoaded(st, pending[i][1], now); log.seen.add(pending[i][1]); pending.splice(i, 1); }
    }
    acc += 1 / fps;
    if (acc >= params.update_s) {
      acc = 0;
      const step = S.streamStep(st, tiles, views2, params, now);
      for (const id of step.unload) { S.markUnloaded(st, id); lastUnload[id] = now; log.unloads += 1; }
      for (const id of step.load) {
        if (lastUnload[id] !== undefined && now - lastUnload[id] < 1 && s.kind === 'tour') log.thrash += 1;
        lineFree = Math.max(now + 0.15, lineFree) + byId[id].bytes / LINE_BPS;
        pending.push([lineFree, id]); log.loads += 1;
      }
      const evictable = Object.keys(st.resident).filter((id) => !always(byId[id])).length;
      log.maxEvictable = Math.max(log.maxEvictable, evictable);
      const wantedEvictable = Object.keys(S.wantedTiles(tiles, views2, params)).filter((id) => !always(byId[id])).length;
      if (evictable > Math.max(params.max_resident, wantedEvictable)) log.capViolations += 1;
    }
    const vis = visibleTiles(view);
    vis.forEach((id) => log.visSeen.add(id));
    log.frames += 1; log.visFrames += vis.length;
    log.popFrames += vis.filter((id) => !(id in st.resident)).length;
  });
  return { ...log, seen: [...log.seen].sort(), visSeen: [...log.visSeen].sort() };
}

const tour = simulate(P);
const tourPop = tour.visFrames ? tour.popFrames / tour.visFrames : 0;
const tourOk = tour.visSeen.every((id) => tour.seen.includes(id)) && tourPop <= 0.05 && tour.thrash === 0;
const stressParams = { ...P, max_resident: 60 };
const stressViews = views.map((v) => ({ ...v }));
const s1 = simulate(stressParams, stressViews);
const s2 = simulate(stressParams, stressViews);
const det = JSON.stringify(s1) === JSON.stringify(s2);
const stressOk = s1.capViolations === 0 && s1.unloads > 0 && s1.thrash <= 0.02 * s1.loads && det;
// Loop 13 (#44): retry with backoff. One hero tile fails `failures` times, then the host recovers. Step every update_s;
// record when each load attempt starts. Attempts must be spaced retry_s, 2x, 4x...; after retry_max failures, no more.
function retrySim(failures) {
  const st = S.newStreamState();
  const cam = manifest.cameras.cameras.find((c) => c.id === 'day_aerial');
  const view = { pos: cam.pos, target: cam.target, fov_deg: cam.fov_deg, aspect: 16 / 9 };
  const victim = Object.keys(S.wantedTiles(manifest.tiles, [view], P)).filter((id) => !P.always_kinds.includes(manifest.tiles.find((t) => t.id === id).kind)).sort()[0];
  const attempts = [];
  let fails = 0;
  for (let i = 0; i <= 200; i += 1) {
    const now = i * P.update_s;
    const step = S.streamStep(st, manifest.tiles, [view], P, now);
    for (const id of step.load) {
      if (id !== victim) { S.markLoaded(st, id, now); continue; }
      attempts.push(now);
      if (fails < failures) { fails += 1; S.markFailed(st, id, now, P); } else S.markLoaded(st, id, now);
    }
  }
  const gaps = attempts.slice(1).map((t, j) => +(t - attempts[j]).toFixed(3));
  return { victim, attempts: attempts.length, gaps, loaded: victim in st.resident, gave_up: S.gaveUp(st, victim) };
}
const r2 = retrySim(2), rAll = retrySim(99);
const expGap = (n) => P.retry_s * 2 ** n;
const gapsOk = (g) => g.every((x, j) => x >= expGap(j) - 1e-9 && x <= expGap(j) + P.update_s + 1e-9);
const retryOk = r2.attempts === 3 && r2.loaded && gapsOk(r2.gaps) && rAll.attempts === P.retry_max && !rAll.loaded && rAll.gave_up
  && gapsOk(rAll.gaps) && JSON.stringify(retrySim(2)) === JSON.stringify(r2);
const wiring = ['streamStep(', 'markLoaded(', 'markUnloaded(', 'markFailed(streamState, t.id, streamClock, manifest.streaming)', 'manifest.streaming', 'aheadViews(', 'settleTiles']
  .filter((k) => !js.includes(k));
const startCam = manifest.cameras.cameras.find((c) => c.id === JSON.parse(readFileSync(join(ROOT, 'web', 'config.json'), 'utf8')).start_camera);
const startRow = startRows.find((r) => r.view === 'camera:' + startCam.id);
const res = {
  params: P, start: startRows, start_camera: startCam.id, start_tiles_mb: startRow.mb, all_tiles_mb: +(allBytes / 1e6).toFixed(3),
  tour: { loads: tour.loads, unloads: tour.unloads, seen: tour.seen, visible_seen: tour.visSeen, pop_pct: +(100 * tourPop).toFixed(2),
    vis_tile_frames: tour.visFrames, thrash: tour.thrash, pass: tourOk },
  stress: { max_resident: 60, loads: s1.loads, unloads: s1.unloads, max_evictable: s1.maxEvictable, cap_violations: s1.capViolations,
    thrash: s1.thrash, pop_pct: +(100 * (s1.visFrames ? s1.popFrames / s1.visFrames : 0)).toFixed(2), deterministic: det, pass: stressOk },
  retry: { recover_after_2: r2, never_recover: rAll, pass: retryOk },
  wiring_missing: wiring,
};
res.pass = startRows.every((r) => r.pass) && tourOk && stressOk && retryOk && wiring.length === 0 && startRow.mb < res.all_tiles_mb;
console.log('STREAM_JSON ' + JSON.stringify(res));
