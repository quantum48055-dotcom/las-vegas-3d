// Quality control (loop 36): pure state functions, run by main.js every frame and by eval/quality_check.mjs in Node.
// The drawing resolution follows the measured frame time: slow frames lower it, fast frames raise it again up to the screen's own.
// A level that proved too slow right after a rise becomes the ceiling, so the picture does not pump up and down.

// Which tier a device gets (loop 37): ?tier=phone or ?tier=desktop decides; else a touch screen with a short side under phone_max_px is a phone.
export function tierOf(params, device) {
  if (params.tiers[device.asked]) return device.asked;
  return device.coarse && device.short_px <= params.phone_max_px ? 'phone' : 'desktop';
}

// The manifest as a tier sees it: its streaming distances and its prop distances (phones draw less, nearer).
export function tierManifest(m, tier) {
  return { ...m, streaming: { ...m.streaming, ...tier.streaming },
    props: m.props.map((t) => ({ ...t, max_m: t.max_m * tier.props_scale, near_m: t.near_m * tier.props_scale, still: !tier.props_shadows })) };
}

export function newQuality(base, params) {
  return { params, ratio: base, base, ceiling: base, ms: [], since: 0, rose: false, locked: false, changes: 0 };
}

const mean = (a) => a.reduce((s, x) => s + x, 0) / a.length;

// One drawn frame of dt_ms; returns true when q.ratio changed. Pauses (hidden tab, debugger) are left out.
export function stepQuality(q, dtMs) {
  const p = q.params;
  if (q.locked || dtMs > p.pause_ms) return false;
  q.ms.push(dtMs);
  q.since += dtMs;
  if (q.ms.length > p.window) q.ms.shift();
  if (q.ms.length < p.window && q.since < p.settle_ms * 2) return false;
  if (q.since < p.settle_ms) return false;
  const ms = mean(q.ms);
  let next = q.ratio;
  if (ms > p.slow_ms) {
    next = Math.max(p.min_ratio, q.ratio * p.step);
    if (q.rose) q.ceiling = next;
  } else if (ms < p.fast_ms) next = Math.min(q.ceiling, q.ratio / p.step);
  if (Math.abs(next - q.ratio) < 1e-6) { q.rose = false; q.since = 0; return false; }
  q.rose = next > q.ratio;
  q.ratio = next;
  q.ms = [];
  q.since = 0;
  q.changes += 1;
  return true;
}

// Full resolution, held: pictures and measurements never depend on how fast the machine is.
export function lockQuality(q) { q.locked = true; const changed = q.ratio !== q.base; q.ratio = q.base; return changed; }
