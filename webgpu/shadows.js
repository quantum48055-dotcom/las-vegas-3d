// The sun's live shadow map (WebGPU version): one square that follows the view, redrawn only when the camera, the sun or the loaded tiles have moved enough; same rules as web/sky.js.
import * as THREE from 'three/webgpu';
import { LAYER } from './props.js';

export function setupShadows(sun, size) {
  sun.castShadow = true;  // always: switching it would rebuild every shader; at night its strength goes to 0 instead
  sun.shadow.mapSize.set(size, size);
  sun.shadow.autoUpdate = false;
  sun.shadow.camera.layers.enable(LAYER.shadow);
  return { focus: new THREE.Vector3(1e9, 0, 0), dir: new THREE.Vector3(), half: 0, dirty: true, first: true };
}

export function updateShadows(st, sun, camera, dir, cfg) {
  const off = sun.intensity < cfg.min_light;
  sun.shadow.intensity = off ? 0 : 1;
  if (off && !st.first) { sun.position.copy(sun.target.position).addScaledVector(dir, 6000); st.dirty = true; return false; }
  const f = camera.getWorldDirection(new THREE.Vector3()), low = 1 + 2 * (1 - THREE.MathUtils.smoothstep(dir.y, 0.15, 0.5));
  const h = Math.max(camera.position.y, 10), half = Math.min(cfg.max_half_m, Math.max(cfg.min_half_m, h * cfg.height_factor) * low);
  const reach = Math.min(half * 0.85, f.y < -0.02 ? h / -f.y * Math.hypot(f.x, f.z) : half), flat = Math.hypot(f.x, f.z) || 1;
  const focus = new THREE.Vector3(camera.position.x + f.x / flat * reach, 0, camera.position.z + f.z / flat * reach);
  if (!st.dirty && focus.distanceTo(st.focus) < half * 0.12 && Math.abs(half - st.half) < half * 0.2 && dir.angleTo(st.dir) < 0.004) return false;
  const texel = 2 * half / sun.shadow.mapSize.x, away = 1.4 * half + 700, c = sun.shadow.camera;
  focus.x = Math.round(focus.x / texel) * texel;
  focus.z = Math.round(focus.z / texel) * texel;
  Object.assign(st, { dirty: false, first: false, half });
  st.dir.copy(dir);
  st.focus.copy(focus);
  Object.assign(c, { left: -half, right: half, top: half, bottom: -half, near: 10, far: 2 * away });
  c.updateProjectionMatrix();
  sun.position.copy(focus).addScaledVector(dir, away);
  sun.target.position.copy(focus);
  sun.updateMatrixWorld();
  sun.target.updateMatrixWorld();
  sun.shadow.updateMatrices(sun);
  sun.shadow.bias = -(0.1 + 0.5 * texel) / (2 * away);
  sun.shadow.normalBias = texel * 1.2;
  sun.shadow.needsUpdate = true;
  return true;
}
