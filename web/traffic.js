// Moving traffic (loop 24): cars on the real road lines (geo/traffic.py). Every car lays a streak of light on the road, beam ahead and red
// tail behind, out to far_m; car bodies are drawn near the camera. Positions are a pure function of time, the same in blender/traffic.py.
import * as THREE from 'three';

export const hash = (x) => { const v = Math.sin(x * 127.1 + 311.7) * 43758.5453; return v - Math.floor(v); };

// traffic.json lanes -> {cls, pts: Float32Array(x, y, z ...), n, len, box}.
export function parseLanes(data) {
  return data.lanes.map((l, id) => {
    const n = (l.length - 1) / 3, pts = new Float32Array(n * 3), a = [0, 0, 0];
    const box = [1e9, 1e9, -1e9, -1e9];
    for (let k = 0; k < n; k += 1) {
      for (let q = 0; q < 3; q += 1) { a[q] += l[1 + k * 3 + q]; pts[k * 3 + q] = a[q] / 10; }
      box[0] = Math.min(box[0], pts[k * 3]); box[2] = Math.max(box[2], pts[k * 3]);
      box[1] = Math.min(box[1], pts[k * 3 + 2]); box[3] = Math.max(box[3], pts[k * 3 + 2]);
    }
    const c = data.classes[l[0]], len = (n - 1) * data.step_m;
    return { id, pts, n, len, box, gap: c.gap_m, speed: c.speed * (0.9 + 0.2 * hash(id + 0.5)), cars: Math.max(1, Math.floor(len / c.gap_m)) };
  });
}

// Car k of a lane at time t: calls put(x, y, z, yaw, size, id); size falls to 0 at the lane ends, where cars come and go.
export function placeCars(lane, t, step, endsM, put) {
  for (let k = 0; k < lane.cars; k += 1) {
    const s = ((k + 0.85 * hash(lane.id * 31.7 + k)) * lane.len / lane.cars + lane.speed * t) % lane.len;
    const f = s / step, i = Math.min(lane.n - 2, Math.floor(f)), w = f - i, o = i * 3, p = lane.pts;
    const dx = p[o + 3] - p[o], dy = p[o + 4] - p[o + 1], dz = p[o + 5] - p[o + 2];
    put(p[o] + dx * w, p[o + 1] + dy * w, p[o + 2] + dz * w, Math.atan2(-dz, dx), Math.min(1, s / endsM, (lane.len - s) / endsM), lane.id * 1000 + k);
  }
}

function streakMaterial(cfg, uniforms) {
  const k = cfg.streak;
  return new THREE.ShaderMaterial({
    uniforms: { ...uniforms, uSize: { value: new THREE.Vector2(k.half_len, k.half_wid) }, uWiden: { value: k.widen }, uPixel: { value: 0 }, uTrail: { value: new THREE.Vector2(k.stretch, k.max_len) }, uFar: { value: cfg.far_m },
      uBeam: { value: new THREE.Vector3(...k.beam).multiplyScalar(k.beam_l) }, uTail: { value: new THREE.Vector3(...k.tail).multiplyScalar(k.tail_l) } },
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false,
    vertexShader: `#include <common>
#include <logdepthbuf_pars_vertex>
attribute vec4 aCar; attribute float aSize; uniform vec2 uSize; uniform float uWiden; uniform float uPixel; uniform vec2 uTrail; uniform float uFar; uniform float uHaze; varying vec2 vP; varying float vK;
void main() {
  float d = distance(aCar.xyz, cameraPosition), wide = max(uSize.y, d * uWiden), drawn = max(wide, 0.9 * d * uPixel);  // never thinner than the pixels can carry, with the light spread over it (loop 47)
  float len = clamp(d * uTrail.x, uSize.x, uTrail.y);  // far cars draw longer trails, dimmed so that the light stays the same (loop 33)
  vec2 q = position.xy * vec2(len, drawn) * aSize;
  float c = cos(aCar.w), s = sin(aCar.w);
  vec4 mvPosition = viewMatrix * vec4(aCar.xyz + vec3(c * q.x + s * q.y, 0.22, -s * q.x + c * q.y), 1.0);
  mvPosition.xyz *= 1.0 - 0.006 * smoothstep(300.0, 1200.0, d);  // same pixel, a little nearer: the coarse far ground no longer covers the streaks (loop 39)
  vP = position.xy;
  vK = uSize.y / drawn * sqrt(uSize.x / len) * exp(-pow(uHaze * mvPosition.z, 2.0)) * (1.0 - smoothstep(0.85 * uFar, uFar, d));
  gl_Position = projectionMatrix * mvPosition;
  #include <logdepthbuf_vertex>
}`,
    fragmentShader: `#include <common>
#include <logdepthbuf_pars_fragment>
uniform vec3 uBeam; uniform vec3 uTail; uniform float uTrafficGlow; varying vec2 vP; varying float vK;
void main() {
  #include <logdepthbuf_fragment>
  float a = clamp(vP.x, -1.0, 1.0), e = max(0.0, 1.0 - vP.y * vP.y),  // edge samples lie a little outside the quad: never subtract light (loop 39)
     b = clamp((a - 0.2) / 0.8, 0.0, 1.0), r = clamp((-a - 0.2) / 0.8, 0.0, 1.0);
  vec3 col = step(0.2, a) * (1.0 - b) * (1.0 - b) * uBeam + step(0.2, -a) * pow(1.0 - r, 1.5) * uTail;
  gl_FragColor = vec4(col * e * vK * uTrafficGlow, 1.0);
}`,
  });
}

export function newTraffic(data, scene, uniforms, bodyMesh) {
  const lanes = parseLanes(data), max = lanes.reduce((s, l) => s + l.cars, 0);
  const g = new THREE.InstancedBufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3));
  g.setIndex([0, 1, 2, 0, 2, 3, 2, 1, 0, 3, 2, 0]);
  const car = new THREE.InstancedBufferAttribute(new Float32Array(max * 4), 4).setUsage(THREE.DynamicDrawUsage);
  const size = new THREE.InstancedBufferAttribute(new Float32Array(max), 1).setUsage(THREE.DynamicDrawUsage);
  g.setAttribute('aCar', car);
  g.setAttribute('aSize', size);
  const mesh = new THREE.Mesh(g, streakMaterial(data, uniforms));
  mesh.frustumCulled = false;
  mesh.renderOrder = 5;
  mesh.name = 'traffic_streaks';
  const buffer = new THREE.Vector2();
  mesh.onBeforeRender = (renderer, _, cam) => { mesh.material.uniforms.uPixel.value = 2 * Math.tan(cam.fov * Math.PI / 360) / renderer.getDrawingBufferSize(buffer).y; mesh.material.uniformsNeedUpdate = true; };
  scene.add(mesh, bodyMesh);
  return { data, lanes, mesh, body: bodyMesh, car, size, cars: 0 };
}

export function updateTraffic(tr, t, camera, glow) {
  if (!tr) return;
  const P = camera.position, far = tr.data.far_m, near2 = tr.data.car_m ** 2, M = tr.body.instanceMatrix.array, C = tr.body.instanceColor.array, tints = tr.body.userData.tints;
  const bodies = tr.body.instanceMatrix.count;
  let n = 0, m = 0;
  for (const l of tr.lanes) {
    const dx = Math.max(l.box[0] - P.x, 0, P.x - l.box[2]), dz = Math.max(l.box[1] - P.z, 0, P.z - l.box[3]);
    if (dx * dx + dz * dz > far * far) continue;
    placeCars(l, t, tr.data.step_m, tr.data.ends_m, (x, y, z, yaw, size, id) => {
      const d2 = (x - P.x) ** 2 + (y - P.y) ** 2 + (z - P.z) ** 2;
      if (d2 > far * far) return;
      if (glow > 0) { tr.car.array.set([x, y, z, yaw], n * 4); tr.size.array[n] = size; n += 1; }
      if (d2 < near2 && m < bodies) {
        const c = Math.cos(yaw) * 2.3 * size, s = Math.sin(yaw) * 2.3 * size;
        M.set([c, 0, -s, 0, 0, 1.5 * size, 0, 0, s, 0, c, 0, x, y, z, 1], m * 16);
        C.set(tints[Math.floor(hash(id) * tints.length)], m * 3);
        m += 1;
      }
    });
  }
  tr.cars = n;
  tr.mesh.geometry.instanceCount = n;
  tr.mesh.visible = n > 0;
  tr.body.count = m;
  for (const [a, k] of [[tr.car, n * 4], [tr.size, n], [tr.body.instanceMatrix, m * 16], [tr.body.instanceColor, m * 3]]) { a.clearUpdateRanges(); a.addUpdateRange(0, k); a.needsUpdate = true; }
}
