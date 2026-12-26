// View links (loop 38): web/link.js in Node. Prints LINK_JSON {...}: round trips within rounding, and every kind of bad input left out.
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { readFileSync } from 'node:fs';
const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const { encodeView, decodeView } = await import(pathToFileURL(join(ROOT, 'web', 'link.js')).href);
const man = JSON.parse(readFileSync(join(ROOT, 'web', 'tiles', 'manifest.json'), 'utf8'));
const lim = { far_m: 60000, places: man.hotspots.map((h) => h.id), views: man.cameras.cameras.map((c) => c.id) };
const near = (a, b) => a.every((x, i) => Math.abs(x - b[i]) <= 0.051);
const round = man.cameras.cameras.every((c) => {
  const d = decodeView('#' + encodeView({ ...c, time: 0.4321, place: lim.places[1], tour: -1 }), lim);
  return near(d.pos, c.pos) && near(d.target, c.target) && d.fov_deg === c.fov_deg && d.time === 0.432 && d.place === lim.places[1];
});
const empty = ['', '#', '#at=1,2,3', '#at=a,b,c,d,e,f,50', '#at=1,1,1,1,1,1,50', '#at=1,2,3,4,5,6,500', '#at=1e9,2,3,4,5,6,50', '#t=2', '#t=', '#place=<img>', '#view=nowhere', '#tour=-1']
  .filter((h) => Object.keys(decodeView(h, lim)).length);
const checks = { round_trip: round, bad_input_ignored: empty.length === 0, tour: decodeView('#' + encodeView({ tour: 0.25 }), lim).tour === 0.25, view: decodeView('#view=strip_night', lim).view === 'strip_night' };
console.log('LINK_JSON ' + JSON.stringify({ checks, not_ignored: empty, pass: Object.values(checks).every(Boolean) }));
