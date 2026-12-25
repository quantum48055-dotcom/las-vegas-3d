// Phone check (loop 37): the viewer in a touch-screen Chrome of 390 x 780 at 2x, without any hint in the address. Every camera is drawn
// once; prints PHONE_JSON {...} with the most draw calls and triangles, the start load and the tier it picked, and saves three pictures.
// Usage: node eval/phone_check.cjs <chrome-path> [outdir]
const fs = require('fs');
const path = require('path');
const zlib = require('zlib');
const { ROOT, openBrowser } = require('./browser.cjs');
const OUT = process.argv[3] || path.join(ROOT, 'state', 'previews', 'latest');
const BUDGET = { tris: 600000, calls: 150, start_mb: 6 };
const PICTURES = ['day_aerial', 'street_day', 'strip_night'];

(async () => {
  const b = await openBrowser(process.argv[2]);
  const page = await b.newPage({ viewport: { width: 390, height: 780 }, screen: { width: 390, height: 780 }, deviceScaleFactor: 2, hasTouch: true, isMobile: true });
  page.setDefaultTimeout(150000);
  await page.goto(b.base + '/');
  await page.waitForFunction(() => window.__metrics && window.__metrics.done);
  const sent = (f) => { const raw = fs.readFileSync(f); return (/\.(js|json|html|glsl)$/.test(f) ? zlib.gzipSync(raw).length : raw.length) / 1e6; };
  const startMb = [...new Set(b.served)].reduce((s, f) => s + sent(f), 0);
  await page.waitForFunction(() => window.__metrics.trafficLanes > 0);
  await page.screenshot({ path: path.join(OUT, 'phone_ui.png') });
  await page.evaluate(() => { window.__lv.renderer.setAnimationLoop(null); document.body.classList.add('bare'); });
  await page.addStyleTag({ content: 'body.bare > :not(canvas) { display: none !important; }' });
  const shots = [];
  for (const c of JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cameras.json'))).cameras) {
    shots.push({ camera: c.id, ...await page.evaluate((id) => window.__setCamera(id), c.id) });
    if (PICTURES.includes(c.id)) await page.screenshot({ path: path.join(OUT, `phone_${c.id}.png`) });
  }
  const info = await page.evaluate(() => ({ tier: window.__metrics.tier, ratio: window.__lv.renderer.getPixelRatio(), errors: window.__metrics.errors }));
  const res = { ...info, start_mb: +startMb.toFixed(2), calls: Math.max(...shots.map((s) => s.calls)), triangles: Math.max(...shots.map((s) => s.triangles)), budget: BUDGET, shots };
  res.errors = [...res.errors, ...b.errors];
  res.pass = res.tier === 'phone' && !res.errors.length && res.start_mb <= BUDGET.start_mb && res.calls <= BUDGET.calls && res.triangles <= BUDGET.tris;
  console.log('PHONE_JSON ' + JSON.stringify(res));
  await b.close();
})().catch((e) => { console.log('PHONE_JSON ' + JSON.stringify({ pass: false, error: String(e).slice(0, 400) })); process.exit(1); });
