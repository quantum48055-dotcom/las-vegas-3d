// Links to a view (loop 38): the camera, the time of day, the open place and the running tour in the address after #. Pure functions
// (eval/ui_check.cjs follows such a link in the browser, eval/link_check.mjs tests odd input in Node).
const num = (v, digits) => String(+v.toFixed(digits));

// {pos, target, fov_deg, time, place, tour} -> "at=x,y,z,tx,ty,tz,fov&t=0.5&place=sphere"
export function encodeView(v) {
  if (v.tour >= 0) return `tour=${num(v.tour, 4)}`;
  return `at=${[...v.pos, ...v.target].map((x) => num(x, 1)).join(',')},${num(v.fov_deg, 1)}&t=${num(v.time, 3)}${v.place ? `&place=${v.place}` : ''}`;
}

const inside = (x, limit) => Number.isFinite(x) && Math.abs(x) <= limit;

// The text after # -> {pos, target, fov_deg, time, place, tour, view}; anything missing or out of range is left out.
export function decodeView(hash, limits) {
  const q = new URLSearchParams(hash.replace(/^#/, '')), out = {};
  const at = (q.get('at') || '').split(',').map(Number);
  if (at.length === 7 && at.slice(0, 6).every((x) => inside(x, limits.far_m)) && at[6] >= 5 && at[6] <= 120 && Math.hypot(at[0] - at[3], at[1] - at[4], at[2] - at[5]) > 0.5) {
    Object.assign(out, { pos: at.slice(0, 3), target: at.slice(3, 6), fov_deg: at[6] });
  }
  const unit = (key) => { const x = q.get(key) ? Number(q.get(key)) : NaN; return x >= 0 && x <= 1 ? x : undefined; };
  if (unit('t') !== undefined) out.time = unit('t');
  if (unit('tour') !== undefined) out.tour = unit('tour');
  if (limits.places.includes(q.get('place'))) out.place = q.get('place');
  if (limits.views.includes(q.get('view'))) out.view = q.get('view');
  return out;
}
