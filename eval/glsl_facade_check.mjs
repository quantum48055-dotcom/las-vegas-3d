// Compile web/facade.glsl plus the window-light lines main.js injects after <emissivemap_fragment> through
// glslang (GLSL 450 -> SPIR-V). Static runtime proxy while no browser can run (G2 static), loop 10.
// --self-test-broken drops a semicolon and must fail. Prints GLSL_FACADE_JSON {...}.
import fs from 'fs';
import path from 'path';
import { createRequire } from 'module';
const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const tools = process.env.LV_TOOLS || path.join(process.env.HOME, '.lv3d_tools');
const require = createRequire(path.join(tools, 'node_modules', 'x.js'));
const main = fs.readFileSync(path.join(ROOT, 'web/main.js'), 'utf8');
// The injected statements, taken from main.js itself (the JS string concatenation after the emissive include).
const m = main.match(/'#include <emissivemap_fragment>\\n' \+\s*([\s\S]*?)\);\n  \}\);/);
const injected = m ? new Function('return ' + m[1] + ';')() : '';
let glsl = fs.readFileSync(path.join(ROOT, 'web/facade.glsl'), 'utf8');
if (process.argv.includes('--self-test-broken')) glsl = glsl.replace('return vec3(win, lit, cool);', 'return vec3(win, lit, cool)');
// three.js declares uniforms as plain `uniform float`; Vulkan GLSL needs them in a block, so lift them.
const uniforms = [...glsl.matchAll(/uniform float (\w+);/g)].map((x) => `float ${x[1]};`).join(' ');
const body = glsl.replace(/uniform float \w+;[^\n]*\n/g, '');
const shader = '#version 450\nlayout(location=0) in vec2 vLvUV;\nlayout(location=1) in vec2 vLvSeed;\n' +
  'layout(location=0) out vec4 o;\n' +
  `layout(set=0, binding=0) uniform U { ${uniforms} float uWinOcc; float uWinEmission; vec3 uWinWarm; vec3 uWinCool; };\n` +
  body + '\nvoid main(){ vec3 totalEmissiveRadiance = vec3(0.0);\n' + injected + '\no = vec4(totalEmissiveRadiance, 1.0); }\n';
let res;
try {
  const mod = require('@webgpu/glslang/dist/node-devel/glslang.js')();
  const glslang = await new Promise((ok) => { mod.then((x) => { delete x.then; ok(x); }); });
  const spv = glslang.compileGLSL(shader, 'fragment', false);
  res = { pass: spv.length > 0 && /lv_facade(_aa)?\(/.test(injected) && glsl.includes('vec3 lv_facade_aa('), spirv_words: spv.length, injected_lines: injected.split('\n').length };
} catch (e) {
  res = { pass: false, error: String(e).slice(0, 400), injected_found: Boolean(injected) };
}
console.log('GLSL_FACADE_JSON ' + JSON.stringify(res));
