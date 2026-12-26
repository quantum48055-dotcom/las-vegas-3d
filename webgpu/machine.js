// What this computer is and how fast it draws the city (WebGPU version).
export function adapterName(i) {
  const v = { intel: 'Intel', nvidia: 'NVIDIA', amd: 'AMD', qualcomm: 'Qualcomm', apple: 'Apple', google: 'software' }[i.vendor] || i.vendor || 'graphics card';
  return i.description || `${v}${i.architecture ? ` ${i.architecture}` : ''}`;
}

// Chips that share the computer's memory start on the middle level; the menu and ?detail= win over the guess.
export function detailOf(cfg, info) {
  const asked = new URLSearchParams(window.location.search).get('detail');
  if (cfg.levels[asked]) return asked;
  let kept = null;
  try { kept = window.localStorage.getItem('lv-detail'); } catch (e) { /* no storage: guess again next time */ }
  if (cfg.levels[kept]) return kept;
  return info.vendor === 'nvidia' || /arc|alchemist|battlemage|rdna-3|rdna-4/i.test(`${info.architecture} ${info.description}`) ? 'high' : 'balanced';
}
export function rememberDetail(id) { try { window.localStorage.setItem('lv-detail', id); } catch (e) { /* the choice holds for this visit through the reload link */ } }

// Four seconds at each view and a stretch of the tour, frame by frame. Returns a short text to read or to send on.
export async function speedTest({ views, go, metrics, detail, canvas, say, tour, seconds = 4 }) {
  const rows = [], measure = (s) => new Promise((done) => {
    const ms = []; let last = 0, start = 0;
    const tick = (t) => { if (!start) start = t; else ms.push(t - last); last = t; if (t - start < s * 1000) requestAnimationFrame(tick); else done(ms); };
    requestAnimationFrame(tick);
  });
  const row = (name, ms) => { const s = [...ms].sort((a, b) => a - b), mean = s.reduce((a, b) => a + b, 0) / s.length; rows.push(`${name}: ${(1000 / mean).toFixed(0)} frames a second (slowest ones ${(1000 / s[Math.floor(s.length * 0.95)]).toFixed(0)}), ${canvas.width} x ${canvas.height}`); };
  for (const v of views) {
    say(`Testing: ${v.label}`);
    await go(v);
    await measure(1.5);
    row(v.label, await measure(seconds));
  }
  say('Testing: night flyover');
  tour.start();
  await measure(1);
  row('Night flyover', await measure(seconds * 2));
  tour.stop();
  return [`Las Vegas 3D speed test`, `${metrics.backend}, ${metrics.adapter}, detail ${detail}, window ${window.innerWidth} x ${window.innerHeight} at ${window.devicePixelRatio}`, ...rows, `Errors: ${metrics.errors.length ? metrics.errors.slice(0, 3).join(' | ') : 'none'}`].join('\n');
}
