// Traffic (WebGPU version): the same cars on the same lanes at the same moments as web/traffic.js and blender/traffic.py, but worked out on the graphics card.
// A compute shader moves every car along its lane, keeps the ones in view and writes two draw calls: streaks of light, and car bodies close by.
import * as THREE from 'three/webgpu';
import { Fn, If, storage, instanceIndex, uniform, uniformArray, atomicAdd, atomicStore, float, int, uint, vec2, vec3, vec4, attribute, varying, cameraPosition, cameraViewMatrix, cameraProjectionMatrix, positionGeometry, clamp, dot, exp, floor, max, min, mix, pow, select, smoothstep, sqrt, step, sin, cos, atan, length } from 'three/tsl';
import { hash, parseLanes } from './traffic_data.js';
import { LAYER, propMaterial, setFrustum } from './props.js';

export const glow = uniform(0), haze = uniform(0);
const now = uniform(0), pixel = uniform(0);

export function newTraffic(data, scene, shape) {
  const lanes = parseLanes(data), points = lanes.reduce((s, l) => s + l.n, 0), max1 = lanes.reduce((s, l) => s + l.cars, 0), bodies = 900;
  const pts = new Float32Array(points * 4), rec = new Float32Array(max1 * 8);
  let at = 0, car = 0;
  for (const l of lanes) {
    for (let k = 0; k < l.n; k += 1) pts.set(l.pts.subarray(k * 3, k * 3 + 3), (at + k) * 4);
    for (let k = 0; k < l.cars; k += 1) {  // start on the lane, speed, first point, points | length, paint, -, -
      rec.set([(k + 0.85 * hash(l.id * 31.7 + k)) * l.len / l.cars, l.speed, at, l.n, l.len, Math.floor(hash(l.id * 1000 + k) * shape.tints.length), 0, 0], car * 8);
      car += 1;
    }
    at += l.n;
  }
  const P = storage(new THREE.StorageBufferAttribute(pts, 4), 'vec4', points).toReadOnly(), C = storage(new THREE.StorageBufferAttribute(rec, 4), 'vec4', max1 * 2).toReadOnly();
  const outS = new THREE.StorageBufferAttribute(new Float32Array(max1 * 8), 4), outB = new THREE.StorageBufferAttribute(new Float32Array(bodies * 8), 4);
  const Sw = storage(outS, 'vec4', max1 * 2), Bw = storage(outB, 'vec4', bodies * 2), S = storage(outS, 'vec4', max1 * 2).toReadOnly(), B = storage(outB, 'vec4', bodies * 2).toReadOnly();
  const args = new THREE.IndirectStorageBufferAttribute(new Uint32Array([12, 0, 0, 0, 0, shape.near.i.length, 0, 0, 0, 0]), 5), A = storage(args, 'uint', 10).toAtomic();
  const cut = uniformArray(Array.from({ length: 6 }, () => new THREE.Vector4()), 'vec4'), eye = uniform(new THREE.Vector3());
  const reset = Fn(() => { atomicStore(A.element(instanceIndex.mul(5).add(1)), 0); })().compute(2);
  const move = Fn(() => {
    const a = C.element(instanceIndex.mul(2)).toVar(), b = C.element(instanceIndex.mul(2).add(1)).toVar();
    const s0 = a.x.add(a.y.mul(now)), s = s0.sub(floor(s0.div(b.x)).mul(b.x)).toVar(), f = s.div(data.step_m), i = min(a.w.sub(2), floor(f)).toVar(), w = f.sub(i);
    const p = P.element(int(a.z.add(i))).xyz.toVar(), d = P.element(int(a.z.add(i).add(1))).xyz.sub(p).toVar(), pos = p.add(d.mul(w)).toVar();
    const q = pos.sub(eye), d2 = dot(q, q).toVar(), inside = float(1).toVar();
    for (let k = 0; k < 6; k += 1) inside.mulAssign(step(-60, dot(cut.element(k).xyz, pos).add(cut.element(k).w)));
    If(d2.lessThan(data.far_m ** 2).and(inside.greaterThan(0.5)), () => {
      const yaw = atan(d.z.negate(), d.x), size = min(1, min(s.div(data.ends_m), b.x.sub(s).div(data.ends_m)));
      If(glow.greaterThan(0), () => {
        const n = atomicAdd(A.element(1), 1).toVar();
        Sw.element(n.mul(2)).assign(vec4(pos, yaw)); Sw.element(n.mul(2).add(1)).assign(vec4(size, 0, 0, 0));
      });
      If(d2.lessThan(data.car_m ** 2), () => {
        const n = atomicAdd(A.element(6), 1).toVar();
        If(n.lessThan(bodies), () => { Bw.element(n.mul(2)).assign(vec4(pos, yaw)); Bw.element(n.mul(2).add(1)).assign(vec4(size, b.y, 0, 0)); }).Else(() => { atomicStore(A.element(6), bodies); });
      });
    });
  })().compute(max1);

  const quad = new THREE.BufferGeometry();
  quad.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3));
  quad.setIndex([0, 1, 2, 0, 2, 3, 2, 1, 0, 3, 2, 0]);
  quad.setIndirect(args, 0);
  const streaks = new THREE.Mesh(quad, streakMaterial(data, S.element(instanceIndex.mul(2)), S.element(instanceIndex.mul(2).add(1)).x));
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(shape.near.p, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(shape.near.n, 3));
  g.setAttribute('aColor', new THREE.Float32BufferAttribute(shape.near.c, 4));
  g.setIndex(shape.near.i);
  g.setIndirect(args, 20);
  const paint = uniformArray(shape.tints.map((c) => new THREE.Vector3(...c)), 'vec3'), ba = B.element(instanceIndex.mul(2)), bb = B.element(instanceIndex.mul(2).add(1));
  const body = new THREE.Mesh(g, propMaterial({ inst: { pos: ba.xyz, yaw: ba.w, size: vec2(bb.x.mul(2.3), bb.x.mul(1.5)), tint: paint.element(int(bb.y)) }, body: true }));
  for (const [m, name] of [[streaks, 'traffic_streaks'], [body, 'traffic_car']]) { Object.assign(m, { frustumCulled: false, name }); m.layers.set(LAYER.main); }
  streaks.renderOrder = 5;
  body.receiveShadow = true;
  scene.add(streaks, body);
  return { data, lanes, streaks, body, reset, move, cut, eye, cars: max1 };
}

function streakMaterial(cfg, car, size) {
  const k = cfg.streak, m = new THREE.NodeMaterial(), p = positionGeometry.xy;
  Object.assign(m, { transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false, name: 'streaks' });
  const d = length(car.xyz.sub(cameraPosition)), wide = max(k.half_wid, d.mul(k.widen)), drawn = max(wide, d.mul(pixel).mul(0.9)), len = clamp(d.mul(k.stretch), k.half_len, k.max_len);
  const q = vec2(p.x.mul(len), p.y.mul(drawn)).mul(size), c = cos(car.w), s = sin(car.w);
  const mv = cameraViewMatrix.mul(vec4(car.xyz.add(vec3(c.mul(q.x).add(s.mul(q.y)), 0.22, s.negate().mul(q.x).add(c.mul(q.y)))), 1));
  const near = mv.xyz.mul(float(1).sub(smoothstep(300, 1200, d).mul(0.006)));
  m.vertexNode = cameraProjectionMatrix.mul(vec4(near, 1));
  const at = varying(p, 'vStreak'), strength = varying(float(k.half_wid).div(drawn).mul(sqrt(float(k.half_len).div(len))).mul(exp(pow(haze.mul(near.z.abs()), 2).negate())).mul(float(1).sub(smoothstep(cfg.far_m * 0.85, cfg.far_m, d))), 'vStreakK');
  const a = clamp(at.x, -1, 1), e = max(0, float(1).sub(at.y.mul(at.y))), b = clamp(a.sub(0.2).div(0.8), 0, 1), r = clamp(a.negate().sub(0.2).div(0.8), 0, 1);
  const beam = vec3(...k.beam.map((v) => v * k.beam_l)), tail = vec3(...k.tail.map((v) => v * k.tail_l));
  const col = beam.mul(step(0.2, a).mul(float(1).sub(b)).mul(float(1).sub(b))).add(tail.mul(step(0.2, a.negate()).mul(pow(float(1).sub(r), 1.5))));
  m.fragmentNode = vec4(col.mul(e).mul(strength).mul(glow), 1);
  return m;
}

export function updateTraffic(t, time, camera, renderer, heightPx) {
  if (!t) return;
  now.value = time;
  pixel.value = 2 * Math.tan(camera.fov * Math.PI / 360) / heightPx;
  t.eye.value.copy(camera.position);
  setFrustum(t.cut, camera, renderer);
  renderer.compute([t.reset, t.move]);
}
