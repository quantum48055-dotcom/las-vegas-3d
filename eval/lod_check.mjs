// LOD crossfade check (loop 17): web/lod.js in Node against the built manifest. Prints LOD_JSON {...}.
// Every streamed tile owns cells, no two share one; a fade-in/out takes fade_s; at any time each cell shows exactly one layer per
// dither value (far where d < fade, tile where d < fade fails), bytes match fades; a tile re-wanted while leaving turns around.
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const L = await import(pathToFileURL(join(ROOT, 'web', 'lod.js')).href);
const man = JSON.parse(readFileSync(join(ROOT, 'web', 'tiles', 'manifest.json'), 'utf8'));
const js = readFileSync(join(ROOT, 'web', 'main.js'), 'utf8');
const g = L.buildCellGrid(man.tiles);
const all = Object.values(g.cells).flat();
const streamed = man.tiles.filter((t) => !man.streaming.always_kinds.includes(t.kind));
const far = man.tiles.filter((t) => t.kind === 'far');
const T = man.streaming.fade_s, dt = 1 / 60, f = L.newFades(), bytes = new Uint8Array(g.ni * g.nj);
const id = streamed[0].id;
f[id] = { fade: 0, target: 1 };
let t = 0, mono = true, last = 0;
while (f[id].fade < 1 && t < 10) { L.stepFades(f, dt, T); mono &&= f[id].fade >= last; last = f[id].fade; t += dt; }
L.writeFades(f, g, bytes);
const byteOk = g.cells[id].every((k) => bytes[k] === 255) && bytes.reduce((a, b) => a + (b > 0), 0) === g.cells[id].length;
f[id].target = 0; L.stepFades(f, T / 2, T); f[id].target = 1; L.stepFades(f, T, T);
const turned = f[id].fade === 1;
f[id].target = 0; const gone = L.stepFades(f, 10, T);
const res = { tiles: streamed.length, far_tiles: far.length, far_mb: +(far.reduce((a, x) => a + x.bytes, 0) / 1e6).toFixed(2),
  cells: all.length, unique: new Set(all).size === all.length, fade_in_s: +t.toFixed(3), monotonic: mono, bytes_ok: byteOk,
  turns_around: turned, freed: gone[0] === id && !(id in f),
  wired: ['applyLod(o.material', 'updateFades(dt)', 'lv_dither(gl_FragCoord.xy) < lv_cell_fade', 'lv_dither(gl_FragCoord.xy) >= uTileFade'].every((k) => js.includes(k)) };
res.pass = res.unique && streamed.every((x) => (g.cells[x.id] || []).length > 0) && far.length > 0 && Math.abs(t - T) < 0.05 && mono && byteOk && turned && res.freed && res.wired;
console.log('LOD_JSON ' + JSON.stringify(res));
