// Compile web/carpet.glsl (with the CP_* defines main.js would prepend) through glslang (GLSL 450 -> SPIR-V).
// Static runtime proxy while no browser can run (G2 static). Prints GLSL_CARPET_JSON {...}.
import fs from 'fs';
import path from 'path';
import { createRequire } from 'module';
import { pathToFileURL } from 'url';
const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const tools = process.env.LV_TOOLS || path.join(process.env.HOME, '.lv3d_tools');
const require = createRequire(path.join(tools, 'node_modules', 'x.js'));
const { carpetDefines } = await import(pathToFileURL(path.join(ROOT, 'web/shader_params.js')).href);
const cp = JSON.parse(fs.readFileSync(path.join(ROOT, 'data/carpet.json'), 'utf8'));
const fp = JSON.parse(fs.readFileSync(path.join(ROOT, 'data/facade.json'), 'utf8'));
let glsl = fs.readFileSync(path.join(ROOT, 'web/carpet.glsl'), 'utf8');
if (process.argv.includes('--self-test-broken')) glsl = glsl.replace('return c;', 'return c');  // must fail
const shader = '#version 450\nlayout(location=0) in vec3 vLvWorld;\nlayout(location=0) out vec4 o;\n' +
  'layout(set=0, binding=0) uniform U { float uCarpetEmission; };\n' + carpetDefines(cp, fp) + glsl +
  '\nvoid main(){ Carpet c = lv_carpet(vLvWorld.x, -vLvWorld.z, vLvWorld.y); o = vec4(lv_carpet_albedo(c) + lv_carpet_glow(c, uCarpetEmission), 1.0); }\n';
let res;
try {
  const mod = require('@webgpu/glslang/dist/node-devel/glslang.js')();
  // Emscripten modules are thenables that resolve to themselves: strip .then before awaiting readiness.
  const glslang = await new Promise((ok) => { mod.then((m) => { delete m.then; ok(m); }); });
  const spv = glslang.compileGLSL(shader, 'fragment', false);
  res = { pass: spv.length > 0, spirv_words: spv.length };
} catch (e) {
  res = { pass: false, error: String(e).slice(0, 400) };
}
console.log('GLSL_CARPET_JSON ' + JSON.stringify(res));
