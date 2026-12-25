// Shared headless-browser helpers for the eval harness (loop 14): a static server for web/ (plus the pinned three.js
// from the local npm copy in place of the CDN) and a Chrome launch with software WebGL (SwiftShader).
const http = require('http');
const fs = require('fs');
const path = require('path');
const ROOT = path.resolve(__dirname, '..');
const TOOLS = process.env.LV_TOOLS || path.join(process.env.HOME, '.lv3d_tools');
const { chromium } = require(path.join(TOOLS, 'node_modules', 'playwright'));
const WEB = path.join(ROOT, 'web');
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.glb': 'model/gltf-binary',
  '.glsl': 'text/plain', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.wasm': 'application/wasm' };

const served = [];  // every file the page fetched, for the measured start load
function serve() {
  return new Promise((resolve) => {
    const srv = http.createServer((req, res) => {
      const url = decodeURIComponent(req.url.split('?')[0]);
      if (url === '/__blank') { res.writeHead(200, { 'Content-Type': 'text/html' }); return res.end('<!DOCTYPE html><title>eval</title>'); }
      const file = path.join(WEB, url === '/' ? 'index.html' : url);
      if (url === '/favicon.ico') { res.writeHead(204); return res.end(); }
      if (!file.startsWith(WEB) || !fs.existsSync(file)) { res.writeHead(404); return res.end(); }
      res.writeHead(200, { 'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream' });
      served.push(file);
      fs.createReadStream(file).pipe(res);
    });
    srv.listen(0, '127.0.0.1', () => resolve(srv));
  });
}

async function openBrowser(exe, viewport = { width: 640, height: 360 }) {
  const srv = await serve();
  const base = `http://127.0.0.1:${srv.address().port}`;
  const browser = await chromium.launch({ executablePath: exe,
    args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const errors = [];
  const newPage = async (options = { viewport }) => {
    const page = await browser.newPage(options);
    page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
    page.on('pageerror', (e) => errors.push(String(e)));
    await page.route(/cdn\.jsdelivr\.net\/npm\/three@[^/]+\/(.*)$/, (route) => {
      const file = path.join(TOOLS, 'node_modules', 'three', route.request().url().replace(/^.*three@[^/]+\//, ''));
      if (!fs.existsSync(file)) return route.fulfill({ status: 404 });
      served.push(file);
      return route.fulfill({ status: 200, contentType: file.endsWith('.wasm') ? 'application/wasm' : 'text/javascript', body: fs.readFileSync(file) });
    });
    return page;
  };
  return { base, browser, newPage, errors, served, close: async () => { await browser.close(); srv.close(); } };
}
module.exports = { ROOT, openBrowser };
