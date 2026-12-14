// Viewer probe: serve web/, open it in headless Chromium with software WebGL (SwiftShader),
// wait for window.__metrics.done, screenshot the 3 fixed cameras, print PROBE_JSON {...}.
// Usage: NODE_PATH=<tools>/node_modules node eval/probe.js <chromium-path> [outdir]
const http = require('http');
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..');
const WEB = path.join(ROOT, 'web');
const THREE = path.join(process.env.NODE_PATH || '', 'three');
const OUT = process.argv[3] || path.join(ROOT, 'state', 'previews', 'latest');
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.glb': 'model/gltf-binary', '.glsl': 'text/plain' };

function serve() {
  return new Promise((resolve) => {
    const srv = http.createServer((req, res) => {
      const url = decodeURIComponent(req.url.split('?')[0]);
      const file = path.join(WEB, url === '/' ? 'index.html' : url);
      if (!file.startsWith(WEB) || !fs.existsSync(file)) { res.writeHead(404); return res.end(); }
      res.writeHead(200, { 'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream' });
      fs.createReadStream(file).pipe(res);
    });
    srv.listen(0, '127.0.0.1', () => resolve(srv));
  });
}

(async () => {
  const srv = await serve();
  const port = srv.address().port;
  const browser = await chromium.launch({ executablePath: process.argv[2],
    args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const page = await browser.newPage({ viewport: { width: 640, height: 360 } });
  const consoleErrors = [];
  page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text()); });
  page.on('pageerror', (e) => consoleErrors.push(String(e)));
  // Serve the pinned three.js from the local npm copy so no CDN is needed in CI.
  await page.route(/cdn\.jsdelivr\.net\/npm\/three@[^/]+\/(.*)$/, (route) => {
    const rel = route.request().url().replace(/^.*three@[^/]+\//, '');
    const file = path.join(THREE, rel);
    if (!fs.existsSync(file)) return route.fulfill({ status: 404 });
    route.fulfill({ status: 200, contentType: 'text/javascript', body: fs.readFileSync(file) });
  });
  await page.goto(`http://127.0.0.1:${port}/`);
  await page.waitForFunction(() => window.__metrics && window.__metrics.done, null, { timeout: 120000 });
  const metrics = await page.evaluate(() => window.__metrics);
  // Loop 12 (#7): tiles stream by view; play the tour for one lap in 0.25 s steps so every tile it sees loads.
  const tour = await page.evaluate(async () => {
    const seen = new Set();
    for (let u = 0; u < 1; u += 0.01) { window.__tourAt(u); await window.__stream.settle(); Object.keys(window.__stream.state().resident).forEach((id) => seen.add(id)); }
    return [...seen];
  });
  const cams = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'cameras.json'))).cameras;
  const shots = [];
  for (const c of cams) {
    const info = await page.evaluate((id) => window.__setCamera(id), c.id);
    const file = path.join(OUT, `viewer_${c.id}.png`);
    await page.screenshot({ path: file });
    shots.push({ camera: c.id, ...info, file: path.relative(ROOT, file) });
  }
  const maxCalls = Math.max(...shots.map((s) => s.calls));
  const maxTris = Math.max(...shots.map((s) => s.triangles));
  console.log('PROBE_JSON ' + JSON.stringify({ ...metrics, tourTiles: tour, calls: maxCalls, triangles: maxTris,
    errors: [...metrics.errors, ...consoleErrors], shots }));
  await browser.close();
  srv.close();
})().catch((e) => { console.error(e); process.exit(1); });
