// 360 degree pictures from Blender, faded over the live city and then shown alone (WebGPU version of web/pano.js).
import * as THREE from 'three/webgpu';
import { texture, sampler, uniform, uv, wgslFn, float } from 'three/tsl';

const LOOK = wgslFn(`
fn pn_look(q: vec2f, inv: mat4x4f, pic: texture_2d<f32>, smp: sampler, fade: f32) -> vec4f {
  let d = normalize((inv * vec4f(q.x * 2.0 - 1.0, (1.0 - q.y) * 2.0 - 1.0, 0.0, 1.0)).xyz);
  let u = 0.25 - atan2(d.x, d.z) / 6.2831853;
  return vec4f(textureSampleLevel(pic, smp, vec2f(fract(u), acos(clamp(d.y, -1.0, 1.0)) / 3.14159265), 0.0).rgb, fade);
}`);

export function newPano() {
  const p = { id: null, fade: 0, token: 0 }, inv = uniform(new THREE.Matrix4()), fade = uniform(0);
  const blank = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1);
  blank.needsUpdate = true;
  const pic = texture(blank), m = new THREE.Matrix4();
  p.init = () => {
    const mat = new THREE.NodeMaterial();
    Object.assign(mat, { transparent: true, depthTest: false, depthWrite: false, fog: false, name: 'panorama' });
    mat.fragmentNode = LOOK(uv(), inv, pic, sampler(pic), fade);
    p.quad = new THREE.QuadMesh(mat);
  };
  p.show = (tex) => { if (pic.value !== blank) pic.value.dispose(); tex.wrapS = THREE.RepeatWrapping; pic.value = tex; };
  p.draw = (renderer, camera, alone) => {
    fade.value = alone ? 1 : p.fade;
    m.copy(camera.matrixWorld).setPosition(0, 0, 0);
    // directions of the picture's corners: rotation of the camera x inverse projection without depth
    const t = Math.tan(camera.fov * Math.PI / 360);
    inv.value.copy(m).multiply(new THREE.Matrix4().set(t * camera.aspect, 0, 0, 0, 0, t, 0, 0, 0, 0, 0, -1, 0, 0, 0, 1));
    const { autoClear, outputColorSpace } = renderer;
    renderer.autoClear = alone;
    renderer.outputColorSpace = THREE.LinearSRGBColorSpace;  // the picture already went through Blender's view transform
    p.quad.render(renderer);
    Object.assign(renderer, { autoClear, outputColorSpace });
  };
  return p;
}

export function lookPoint(p) {
  const a = p.look_deg * Math.PI / 180, e = p.look_up_deg * Math.PI / 180;
  return [p.pos[0] + Math.sin(a) * Math.cos(e), p.pos[1] + Math.sin(e), p.pos[2] - Math.cos(a) * Math.cos(e)];
}
