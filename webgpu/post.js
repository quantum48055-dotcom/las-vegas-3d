// From scene light to the screen (WebGPU version): glow around bright lights, the grade, Blender's own AgX curve (web/tone.js holds the fit), edge smoothing.
import * as THREE from 'three/webgpu';
import { pass, uniform, texture, sampler, wgslFn, wgsl, vec4, rtt, uv, float, screenCoordinate } from 'three/tsl';
import { bloom } from 'three/addons/tsl/display/BloomNode.js';
import { fxaa } from 'three/addons/tsl/display/FXAANode.js';
import { TONE } from './tone_data.js';

const STEPS = 512;
function curveTexture(t) {
  const n = t.curve.length - 1, a = new Uint16Array(STEPS);
  for (let k = 0; k < STEPS; k += 1) { const x = (k / (STEPS - 1)) * n, i = Math.min(Math.floor(x), n - 1); a[k] = THREE.DataUtils.toHalfFloat(t.curve[i] + (t.curve[i + 1] - t.curve[i]) * (x - i)); }
  return Object.assign(new THREE.DataTexture(a, STEPS, 1, THREE.RedFormat, THREE.HalfFloatType), { minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, needsUpdate: true });
}
const mat = (m) => `mat3x3f(${[0, 1, 2].map((c) => m.map((r) => r[c]).join(', ')).join(', ')})`;
const FINISH = wgslFn(`
fn po_finish(c0: vec3f, at: vec2f, exposure: f32, contrast: f32, saturation: f32, curve: texture_2d<f32>, smp: sampler) -> vec4f {
  let g = mix(vec3f(dot(c0, vec3f(0.2126, 0.7152, 0.0722))), c0, saturation);
  let c1 = 0.18 * pow(max(g, vec3f(0.0)) / 0.18, vec3f(contrast)) * exposure;
  let x = clamp((log2(max(${mat(TONE.to)} * c1, vec3f(1e-10))) + 12.47393) / 16.499999, vec3f(0.0), vec3f(1.0)) * ${1 - 1 / STEPS} + ${0.5 / STEPS};
  let v = vec3f(textureSampleLevel(curve, smp, vec2f(x.r, 0.5), 0.0).r, textureSampleLevel(curve, smp, vec2f(x.g, 0.5), 0.0).r, textureSampleLevel(curve, smp, vec2f(x.b, 0.5), 0.0).r);
  let c = clamp(${mat(TONE.back)} * pow(v, vec3f(2.4)), vec3f(0.0), vec3f(1.0));
  let s = mix(c * 12.92, 1.055 * pow(max(c, vec3f(1e-9)), vec3f(1.0 / 2.4)) - 0.055, step(vec3f(0.0031308), c));
  let n = fract(52.9829189 * fract(dot(at, vec2f(0.06711056, 0.00583715)))) - 0.5;  // half a step of noise: no bands in the night sky
  return vec4f(s + n / 255.0, 1.0);
}`);
const BRIGHT = wgslFn('fn po_bright(c: vec4f, t: f32) -> vec4f { let v = max(c.r, max(c.g, c.b)); return vec4f(c.rgb * max(v - t, 0.0) / max(v, 1e-4), 1.0); }');

export const grade = { exposure: uniform(1), contrast: uniform(1), saturation: uniform(1), bloom: uniform(0) };

// Two chains share one scene pass: with glow (golden hour, night) and without (day), so that daylight pays nothing for it.
export function newPost(renderer, scene, camera, cfg, tier) {
  const view = pass(scene, camera, { samples: tier.samples, type: THREE.HalfFloatType }), color = view.getTextureNode('output'), curve = texture(curveTexture(TONE));
  const finish = (c) => FINISH(c, screenCoordinate.xy, grade.exposure, grade.contrast, grade.saturation, curve, sampler(curve));
  const halo = bloom(color, grade.bloom, cfg.bloom.radius, cfg.bloom.threshold);
  halo.highPassFn = ({ input, threshold }) => BRIGHT(input, threshold);
  halo.setResolutionScale(tier.bloom_scale);
  const chain = (c) => {
    const p = new THREE.RenderPipeline(renderer), out = finish(c);
    p.outputColorTransform = false;
    p.outputNode = tier.fxaa ? fxaa(out) : out;
    return p;
  };
  return { view, plain: chain(color.rgb), glowing: chain(color.rgb.add(halo.rgb)), halo };
}
export function drawPost(p) { (grade.bloom.value > 0 ? p.glowing : p.plain).render(); }
