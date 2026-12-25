// Viewer probe: open web/ in headless Chrome (software WebGL), wait for window.__metrics.done, fly one tour lap so every tile
// it sees streams in, then screenshot every fixed camera without the UI overlay (viewer_<id>.png), one frame with the
// UI and a hotspot card open (viewer_ui.png), and print PROBE_JSON {...}. Draw calls count the whole frame (bloom passes included).
// Usage: node eval/probe.js <chrome-path> [outdir]
const fs = require('fs');
const path = require('path');
const zlib = require('zlib');
const { ROOT, openBrowser } = require('./browser.cjs');
const OUT = process.argv[3] || path.join(ROOT, 'state', 'previews', 'latest');

(async () => {
  const b = await openBrowser(process.argv[2]);
  const page = await b.newPage();
  await page.goto(b.base + '/');
  await page.waitForFunction(() => window.__metrics && window.__metrics.done, null, { timeout: 120000 });
  const metrics = await page.evaluate(() => ({ ...window.__metrics }));
  // Start load as transferred: every file fetched until the start view stood; text goes gzipped, as any static host sends it.
  const load = { files: 0, raw_mb: 0, transfer_mb: 0, tiles_mb: 0 };
  for (const f of new Set(b.served)) {
    const raw = fs.readFileSync(f), text = /\.(js|json|html|glsl|css)$/.test(f), n = text ? zlib.gzipSync(raw).length : raw.length;
    load.files += 1; load.raw_mb += raw.length / 1e6; load.transfer_mb += n / 1e6;
    if (/tiles\/.*\.(glb|props)\.z$/.test(f)) load.tiles_mb += n / 1e6;
  }
  await page.waitForFunction(() => window.__metrics.trafficLanes > 0, null, { timeout: 60000 });
  const tour = await page.evaluate(async () => {
    const seen = new Set();
    for (let u = 0; u < 1; u += 0.0125) {
      window.__tourAt(u);
      await window.__stream.settle();
      Object.keys(window.__stream.state().resident).forEach((id) => seen.add(id));
    }
    return [...seen];
  });
  await page.evaluate(() => window.__lv.renderer.setAnimationLoop(null));  // cameras are drawn once each; no frames in between
  page.setDefaultTimeout(120000);
  const cams = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cameras.json'))).cameras;
  const shots = [];
  await page.addStyleTag({ content: 'body.bare #ui, body.bare #hud, body.bare #spots, body.bare #card, body.bare #credits { display: none !important; }' });
  await page.evaluate(() => document.body.classList.add('bare'));
  for (const c of cams) {
    const info = await page.evaluate((id) => window.__setCamera(id), c.id);
    const file = path.join(OUT, `viewer_${c.id}.png`);
    await page.screenshot({ path: file });
    shots.push({ camera: c.id, ...info, file: path.relative(ROOT, file) });
  }
  await page.evaluate(async () => { window.__lv.resume(); document.body.classList.remove('bare'); const id = window.__hotspots.ids()[0]; await window.__setCamera('day_aerial'); window.__hotspots.open(id); });
  await page.setViewportSize({ width: 1280, height: 720 });
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(OUT, 'viewer_ui.png') });
  const after = await page.evaluate(() => ({ errors: window.__metrics.errors, wantedMissing: window.__metrics.wantedMissing }));
  console.log('PROBE_JSON ' + JSON.stringify({ ...metrics, load, wantedMissing: after.wantedMissing, tourTiles: tour,
    calls: Math.max(...shots.map((s) => s.calls)), triangles: Math.max(...shots.map((s) => s.triangles)),
    errors: [...after.errors, ...b.errors], shots }));
  await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
