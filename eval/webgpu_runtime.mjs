// Runs the WGSL functions of webgpu/facade.js in a compute shader over the sample grids of eval/glsl_runtime.py; writes one float file per case. Usage: node webgpu_runtime.mjs <chrome> <dir>
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { facadeWGSL, ledWGSL, neonWGSL } from '../webgpu/facade.js';

process.env.LV_WEBGPU = '1';
const { openBrowser } = createRequire(import.meta.url)('./browser.cjs');
const dir = process.argv[3], { n, data, cases } = JSON.parse(fs.readFileSync(path.join(dir, 'cases.json')));
const lib = { facade: facadeWGSL(data.facade, data.neon.washes, data.neon.wash_height_m), led: ledWGSL(data.led), neon: neonWGSL(data.neon) };
const b = await openBrowser(process.argv[2]), page = await b.newPage();
await page.goto(`${b.base}/__blank`);
const jobs = cases.map((c) => ({ name: c.name, code: `${lib[c.shader]}
@group(0) @binding(0) var<storage, read_write> result: array<vec4f>;
@compute @workgroup_size(8, 8) fn main(@builtin(global_invocation_id) g: vec3u) {
  let q = vec2f(${c.org[0]}, ${c.org[1]}) + (vec2f(g.xy) + 0.5) * vec2f(${c.step[0]}, ${c.step[1]});
  result[g.y * ${n}u + g.x] = ${c.wgsl};
}` }));
const out = await page.evaluate(async ({ jobs, n }) => {
  const a = await navigator.gpu.requestAdapter(), d = await a.requestDevice(), files = {};
  for (const j of jobs) {
    const m = d.createShaderModule({ code: j.code }), bad = (await m.getCompilationInfo()).messages.filter((x) => x.type === 'error');
    if (bad.length) throw new Error(`${j.name}: ${bad.map((x) => `${x.lineNum}: ${x.message}`).join('; ')}`);
    const p = await d.createComputePipelineAsync({ layout: 'auto', compute: { module: m } }), size = n * n * 16;
    const s = d.createBuffer({ size, usage: GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_SRC }), r = d.createBuffer({ size, usage: GPUBufferUsage.COPY_DST | GPUBufferUsage.MAP_READ });
    const e = d.createCommandEncoder(), c = e.beginComputePass();
    c.setPipeline(p); c.setBindGroup(0, d.createBindGroup({ layout: p.getBindGroupLayout(0), entries: [{ binding: 0, resource: { buffer: s } }] })); c.dispatchWorkgroups(n / 8, n / 8); c.end();
    e.copyBufferToBuffer(s, 0, r, 0, size); d.queue.submit([e.finish()]);
    await r.mapAsync(GPUMapMode.READ);
    const u = new Uint8Array(r.getMappedRange()); let t = '';
    for (let k = 0; k < u.length; k += 32768) t += String.fromCharCode(...u.subarray(k, k + 32768));
    files[j.name] = btoa(t);
  }
  return { files, adapter: `${a.info.vendor} ${a.info.architecture}` };
}, { jobs, n });
for (const [k, v] of Object.entries(out.files)) fs.writeFileSync(path.join(dir, `${k}.f32`), Buffer.from(v, 'base64'));
console.log(out.adapter);
await b.close();
