// Resolution control check (loop 36): web/quality.js against modelled graphics chips. Frame time = fixed + pixels * cost, and never
// under the 60 Hz display interval. Prints QUALITY_JSON {...}: a fast chip keeps full resolution, a middling one settles under slow_ms
// without pumping, a hopeless one stops at min_ratio, a pause changes nothing, a passing load recovers, the lock holds full size.
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const Q = await import(pathToFileURL(join(ROOT, 'web', 'quality.js')).href);
const P = JSON.parse(readFileSync(join(ROOT, 'data', 'quality.json'), 'utf8'));
const js = readFileSync(join(ROOT, 'web', 'main.js'), 'utf8');

function run(base, costMs, seconds, load = () => 1) {
  const q = Q.newQuality(base, P), trace = [];
  let t = 0;
  while (t < seconds * 1000) {
    const ms = Math.max(1000 / 60, 3 + costMs * load(t / 1000) * (q.ratio / base) ** 2);
    if (Q.stepQuality(q, ms)) trace.push([+(t / 1000).toFixed(1), +q.ratio.toFixed(3)]);
    t += ms;
    q.last = ms;
  }
  return { ratio: +q.ratio.toFixed(3), last_ms: +q.last.toFixed(1), changes: q.changes, late_changes: trace.filter((x) => x[0] > seconds / 2).length };
}
const fast = run(2, 6, 60), middling = run(2, 55, 120), hopeless = run(1, 900, 120), hot = run(1.5, 9, 120, (t) => (t < 20 ? 6 : 1));
const paused = Q.newQuality(1, P);
for (let i = 0; i < 300; i += 1) Q.stepQuality(paused, i % 50 ? 16.7 : 9000);
const locked = Q.newQuality(2, P);
locked.ratio = 1; Q.lockQuality(locked);
for (let i = 0; i < 300; i += 1) Q.stepQuality(locked, 200);
const checks = {
  fast_full: fast.ratio === 2 && fast.changes === 0,
  middling_settles: middling.last_ms <= P.slow_ms && middling.late_changes === 0,
  hopeless_floor: hopeless.ratio === P.min_ratio && hopeless.late_changes === 0,
  load_recovers: hot.changes > 0 && hot.ratio === 1.5 && hot.late_changes === 0,
  pause_ignored: paused.changes === 0,
  lock_full: locked.ratio === 2 && locked.changes === 0,
  wired: ['stepQuality(quality', 'lockQuality(quality)', 'newQuality('].every((k) => js.includes(k)),
};
console.log('QUALITY_JSON ' + JSON.stringify({ fast, middling, hopeless, hot, checks, pass: Object.values(checks).every(Boolean) }));
