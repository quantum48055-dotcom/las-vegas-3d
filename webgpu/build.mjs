// Puts the WebGPU page together. node webgpu/build.mjs <out folder> [--packed]
//   plain   a folder for any web server (python -m http.server -d <out>)
//   packed  opens by double click: every data file becomes a small script under city/, because browsers forbid pages from disk to fetch files
// Needs esbuild and three 0.187 in LV_TOOLS (default ~/.lv3d_tools) and the built city in web/tiles (python -m geo.build_tiles).
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { createRequire } from 'node:module';

const ROOT = path.resolve(import.meta.dirname, '..'), TOOLS = process.env.LV_TOOLS || path.join(os.homedir(), '.lv3d_tools'), packed = process.argv.includes('--packed');
const out = path.resolve(process.argv[2]), esbuild = createRequire(path.join(TOOLS, 'x.js'))('esbuild');

const three = {
  name: 'three', setup(b) {
    const dir = fs.realpathSync(path.join(TOOLS, 'node_modules', 'three'));  // a link would bring in a second copy of three.js
    b.onResolve({ filter: /^three(\/webgpu)?$/ }, () => ({ path: path.join(dir, 'build/three.webgpu.js') }));  // the loaders and controls too: one copy of three.js
    b.onResolve({ filter: /^three\/tsl$/ }, () => ({ path: path.join(dir, 'build/three.tsl.js') }));
    b.onResolve({ filter: /^three\/addons\// }, (a) => ({ path: path.join(dir, 'examples/jsm', a.path.slice(13)) }));
    // Edge smoothing without the blur over single lights (as in the first viewer).
    b.onLoad({ filter: /FXAANode\.js$/ }, (a) => ({ contents: fs.readFileSync(a.path, 'utf8').replace('_SubpixelBlending = float( 1.0 )', '_SubpixelBlending = float( 0.0 )'), loader: 'js' }));
  },
};
fs.mkdirSync(out, { recursive: true });
await esbuild.build({ entryPoints: [path.join(ROOT, 'webgpu/main.js')], bundle: true, format: 'iife', minify: packed, target: 'chrome120', outfile: path.join(out, 'app.js'), plugins: [three], legalComments: 'eof', logLevel: 'warning', logOverride: { 'empty-import-meta': 'silent' } });

const files = new Map([['detail.json', 'webgpu/detail.json'], ['config.json', 'web/config.json']]);
const add = (from, to, ok = () => true) => { for (const f of fs.readdirSync(path.join(ROOT, from))) if (ok(f)) files.set(`${to}/${f}`, `${from}/${f}`); };
add('web/tiles', 'tiles', (f) => !f.startsWith('.'));
add('web/panos', 'panos');
add('webgpu/light', 'light');
const page = fs.readFileSync(path.join(ROOT, 'webgpu/index.html'), 'utf8');
fs.writeFileSync(path.join(out, 'index.html'), packed ? page.replace('<script src="app.js">', '<script>window.LV_PACKED = true;</script>\n<script src="app.js">') : page);
let size = 0;
for (const [to, from] of files) {
  const data = fs.readFileSync(path.join(ROOT, from)), dest = path.join(out, packed ? `city/${to}.js` : to);
  fs.mkdirSync(path.dirname(dest), { recursive: true });
  fs.writeFileSync(dest, packed ? `LV_FILE(${JSON.stringify(to)},"${data.toString('base64')}")` : data);
  size += data.length;
}
console.log(JSON.stringify({ out, packed, files: files.size, city_mb: +(size / 1e6).toFixed(1), app_kb: Math.round(fs.statSync(path.join(out, 'app.js')).size / 1024) }));
