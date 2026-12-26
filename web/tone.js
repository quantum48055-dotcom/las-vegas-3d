// Blender's AgX view transform for the viewer, fitted by blender/tone_fit.py (loop 47) and tested by eval/tone_check.py: three.js' own AgX
// lifts dark and middle tones by up to 14 of 255, which made shade weak and the night bluish.
import * as THREE from 'three';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';

export const TONE = /*fit*/{"to": [[0.52488, 0.31405, 0.10515], [0.08967, 0.71155, 0.14503], [0.09026, 0.18025, 0.67552]], "back": [[1.3362, -0.49795, -0.11662], [-0.11716, 0.9209, -0.08217], [-0.15042, -0.19617, 1.06824]], "curve": [0.0013, 0.00407, 0.00706, 0.01027, 0.01367, 0.01729, 0.02117, 0.0253, 0.02967, 0.03431, 0.03926, 0.04453, 0.05014, 0.05614, 0.06256, 0.06944, 0.0768, 0.08471, 0.09324, 0.10242, 0.11231, 0.12301, 0.13463, 0.14722, 0.16084, 0.17568, 0.19191, 0.20959, 0.22873, 0.24969, 0.27274, 0.2978, 0.32481, 0.35448, 0.38711, 0.42202, 0.45849, 0.49785, 0.54026, 0.5833, 0.62457, 0.66422, 0.70334, 0.74087, 0.77578, 0.80822, 0.83891, 0.86773, 0.89455, 0.9196, 0.94318, 0.96521, 0.98563, 1.00459, 1.02233, 1.03891, 1.05439, 1.06898, 1.08275, 1.09557, 1.10727, 1.11805, 1.1281, 1.13731, 1.14557]}/*end*/;

const num = (v) => { const s = String(v); return /[.e]/.test(s) ? s : s + '.0'; };
const mat = (m) => 'mat3(' + [0, 1, 2].map((c) => m.map((r) => num(r[c])).join(', ')).join(', ') + ')';  // GLSL matrices are written column by column

const STEPS = 512;
function curveTexture(t) {
  const n = t.curve.length - 1, a = new Uint16Array(STEPS);
  for (let k = 0; k < STEPS; k += 1) {
    const x = (k / (STEPS - 1)) * n, i = Math.min(Math.floor(x), n - 1);
    a[k] = THREE.DataUtils.toHalfFloat(t.curve[i] + (t.curve[i + 1] - t.curve[i]) * (x - i));
  }
  const tex = new THREE.DataTexture(a, STEPS, 1, THREE.RedFormat, THREE.HalfFloatType);
  Object.assign(tex, { minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, needsUpdate: true });
  return tex;
}

// One curve for the whole picture: scene-linear in, display sRGB out.
export function toneGLSL(t) {
  return `uniform sampler2D uCurve;
vec3 lv_tone(vec3 color) {
  vec3 x = clamp((log2(max(${mat(t.to)} * color, vec3(1e-10))) + 12.47393) / 16.499999, 0.0, 1.0) * ${num(1 - 1 / STEPS)} + ${num(0.5 / STEPS)};
  vec3 v = vec3(texture2D(uCurve, vec2(x.r, 0.5)).r, texture2D(uCurve, vec2(x.g, 0.5)).r, texture2D(uCurve, vec2(x.b, 0.5)).r);
  vec3 c = clamp(${mat(t.back)} * pow(v, vec3(2.4)), 0.0, 1.0);
  return mix(c * 12.92, 1.055 * pow(max(c, vec3(1e-9)), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
}`;
}

// The last step before the edges are smoothed, in place of three's OutputPass.
export function tonePass(renderer) {
  const pass = new ShaderPass({
    uniforms: { tDiffuse: { value: null }, uExposure: { value: 1 }, uCurve: { value: curveTexture(TONE) } },
    vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: `varying vec2 vUv; uniform sampler2D tDiffuse; uniform float uExposure;\n${toneGLSL(TONE)}
void main(){ gl_FragColor = vec4(lv_tone(texture2D(tDiffuse, vUv).rgb * uExposure), 1.0); }`,
  });
  pass.material.toneMapped = false;
  const draw = pass.render.bind(pass);
  pass.render = (...a) => { pass.uniforms.uExposure.value = renderer.toneMappingExposure; draw(...a); };
  return pass;
}
