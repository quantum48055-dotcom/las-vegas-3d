// Loop 13 (#2): compile web/led.glsl plus the LED emission line main.js injects after <emissivemap_fragment> through
// glslang (GLSL 450 -> SPIR-V); static runtime proxy while no browser can run (G2 static). Prints GLSL_LED_JSON {...}.
import fs from 'fs';
import path from 'path';
import { createRequire } from 'module';
const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const tools = process.env.LV_TOOLS || path.join(process.env.HOME, '.lv3d_tools');
const require = createRequire(path.join(tools, 'node_modules', 'x.js'));
const main = fs.readFileSync(path.join(ROOT, 'web/main.js'), 'utf8');
const m = main.match(/'(totalEmissiveRadiance \+= uLedEmission \* lv_led\([^']*\);)'/);
const injected = m ? m[1] : '';
let glsl = fs.readFileSync(path.join(ROOT, 'web/led.glsl'), 'utf8');
if (process.argv.includes('--self-test-broken')) glsl = glsl.replace('vec3 col = mix(uLedA, uLedB, s1);', 'vec3 col = mix(uLedA, uLedB, s1)');
const uniforms = [...glsl.matchAll(/uniform (float|vec3) (\w+);/g)].map((x) => `${x[1]} ${x[2]};`).join(' ');
const body = glsl.replace(/uniform (float|vec3) \w+;[^\n]*\n/g, '');
const shader = '#version 450\nlayout(location=0) in vec2 vLvLed;\nlayout(location=0) out vec4 o;\n' +
  `layout(set=0, binding=0) uniform U { ${uniforms} float uLedEmission; };\n` + body +
  '\nvoid main(){ vec3 totalEmissiveRadiance = vec3(0.0);\n' + injected + '\no = vec4(totalEmissiveRadiance, 1.0); }\n';
let res;
try {
  const mod = require('@webgpu/glslang/dist/node-devel/glslang.js')();
  const glslang = await new Promise((ok) => { mod.then((x) => { delete x.then; ok(x); }); });
  const spv = glslang.compileGLSL(shader, 'fragment', false);
  const wiring = ['applyLed(o)', "fetch('led.glsl')", 'manifest.led_materials', 'UnrealBloomPass', 'OutputPass', 'p.bloom_strength', 'p.led_emission']
    .filter((k) => !main.includes(k));
  res = { pass: spv.length > 0 && Boolean(injected) && wiring.length === 0, spirv_words: spv.length, wiring_missing: wiring };
} catch (e) {
  res = { pass: false, error: String(e).slice(0, 400), injected_found: Boolean(injected) };
}
console.log('GLSL_LED_JSON ' + JSON.stringify(res));
