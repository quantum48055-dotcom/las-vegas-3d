// Trees, palms, lamps, roof units, parked cars, lane paint and people (WebGPU version). All instances of the loaded tiles lie in one buffer on the graphics
// card. Each frame a compute shader drops what is out of view or too far and writes the draw calls itself, so the script does nothing per tree and turning the
// camera costs no refill. A second, wider selection feeds the sun's shadow map.
import * as THREE from 'three/webgpu';
import { Fn, If, storage, instanceIndex, vertexIndex, uniform, uniformArray, atomicAdd, atomicStore, float, int, uint, vec2, vec3, vec4, attribute, varying, varyingProperty, cameraPosition, transformNormalToView, positionWorld,
  normalWorld, normalView, wgslFn, mix, smoothstep, dot, length, max, abs, step, select, frontFacing, sin, cos } from 'three/tsl';
import { parseProps } from './props_data.js';
import { groundLight, volumeLight, lit } from './light.js';

export { parseProps };
const PAGE = 256, STRIDE = 8, DRAWS = 2;  // near and simple shape per type
export const propUniforms = { lamp: uniform(0), sunDrop: uniform(new THREE.Vector2()), rear: uniform(new THREE.Vector3()), front: uniform(new THREE.Vector3()) };
export const LAYER = { main: 1, shadow: 2, mirror: 3 };

const LEAF = wgslFn(`
fn lf_leaf(p: vec3f, d: f32) -> vec2f {  // (0 = gap, shade): crowns are clumps of leaves with gaps; far away the mean colour stays
  let k = 1.0 - smoothstep(30.0, 100.0, d);
  if (k <= 0.0) { return vec2f(1.0, 1.0); }
  let a = lf_noise(p * 2.6); let b = lf_noise(p * 8.0);
  return vec2f(select(1.0, 0.0, a * 0.5 + b * 0.5 < 0.40 * k), mix(1.0, 0.45 + 1.1 * b, k));
}`, [wgslFn(`fn lf_noise(p: vec3f) -> f32 { let i = floor(p); var f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(lf_hash(i), lf_hash(i + vec3f(1.0, 0.0, 0.0)), f.x), mix(lf_hash(i + vec3f(0.0, 1.0, 0.0)), lf_hash(i + vec3f(1.0, 1.0, 0.0)), f.x), f.y),
             mix(mix(lf_hash(i + vec3f(0.0, 0.0, 1.0)), lf_hash(i + vec3f(1.0, 0.0, 1.0)), f.x), mix(lf_hash(i + vec3f(0.0, 1.0, 1.0)), lf_hash(i + vec3f(1.0, 1.0, 1.0)), f.x), f.y), f.z); }`,
[wgslFn('fn lf_hash(p0: vec3f) -> f32 { var p = fract(p0 * 0.1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }')])]);

function geometryOf(s) {
  const g = new THREE.BufferGeometry(), n = s.p.length / 3, rgbg = new Float32Array(s.c);
  g.setAttribute('position', new THREE.Float32BufferAttribute(s.p, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(s.n, 3));
  g.setAttribute('aColor', new THREE.BufferAttribute(rgbg, 4));  // colour, glow mark
  g.setIndex(s.i);
  g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e9);
  if (rgbg.length !== n * 4) throw new Error('prop shape');
  return g;
}

// Surface of one kind of prop. inst: vertex-stage {pos, yaw, size: vec2(radius, height), tint}; body: a car in traffic that its own lights colour.
export function propMaterial({ inst, leafy, body, maxM, flat }) {
  const m = new THREE.MeshStandardNodeMaterial({ roughness: 0.85, metalness: 0, side: leafy ? THREE.DoubleSide : THREE.FrontSide });
  const c = attribute('aColor', 'vec4'), p = attribute('position', 'vec3'), n = attribute('normal', 'vec3'), mark = c.a;
  const co = cos(inst.yaw), si = sin(inst.yaw), turn = (v) => vec3(co.mul(v.x).add(si.mul(v.z)), v.y, si.negate().mul(v.x).add(co.mul(v.z)));
  const shrink = maxM ? float(1).sub(smoothstep(maxM * 0.8, maxM, length(inst.pos.sub(cameraPosition)))) : float(1);
  const shade = abs(mark.add(0.38)).lessThan(0.01);  // the painted shade beside a car moves with the sun
  const local = turn(vec3(p.x.mul(inst.size.x), p.y.mul(inst.size.y), p.z.mul(inst.size.x))).add(select(shade, vec3(propUniforms.sunDrop.x, 0, propUniforms.sunDrop.y).mul(inst.size.y), vec3(0)));
  m.positionNode = inst.pos.add(local.mul(shrink));
  const nw = turn(vec3(n.x.div(max(inst.size.x, 0.01)), n.y.div(max(inst.size.y, 0.01)), n.z.div(max(inst.size.x, 0.01)))).normalize();
  const vn = varying(nw, 'vPropN');
  const face = leafy ? select(frontFacing, float(1), float(-1)) : float(1), N = vn.normalize().mul(face);
  m.normalNode = transformNormalToView(N);
  const tone = select(mark.greaterThan(0), c.rgb, c.rgb.mul(inst.tint).mul(select(mark.lessThan(-0.1).and(mark.greaterThan(-0.5)), float(0.5), float(1))));
  let col = varying(tone, 'vPropC');
  const glow = varying(max(mark, 0).mul(c.rgb), 'vPropG');
  if (leafy) {
    const leaf = varying(step(mark, -0.5), 'vPropL'), q = LEAF(positionWorld, length(positionWorld.sub(cameraPosition)));
    m.maskNode = leaf.lessThan(0.5).or(q.x.greaterThan(0.5));
    col = col.mul(mix(float(1), q.y, leaf));
  }
  m.colorNode = col;
  const E = flat ? groundLight(vec3(0, 1, 0), 1.25) : volumeLight({ n: N, push: 0, lit: 1.25 });
  let e = lit(col, float(0), float(0.85), E).add(glow.mul(propUniforms.lamp));
  if (body) e = e.add(col.mul(varying(propUniforms.rear.mul(max(n.x.negate(), 0)).add(propUniforms.front.mul(max(n.x, 0))).mul(float(0.55).sub(p.y.mul(0.3))), 'vPropPool')));
  m.emissiveNode = e;
  m.name = 'props';
  return m;
}

const planes = () => uniformArray(Array.from({ length: 6 }, () => new THREE.Vector4()), 'vec4');
const m4 = new THREE.Matrix4(), fr = new THREE.Frustum();
export function setFrustum(u, camera, renderer) {
  m4.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
  fr.setFromProjectionMatrix(m4, camera.coordinateSystem, camera.reversedDepth);
  fr.planes.forEach((q, k) => u.array[k].set(q.normal.x, q.normal.y, q.normal.z, Number.isFinite(q.constant) ? q.constant : 1e9));
  return renderer;
}

export function newProps(types, scene, budget) {
  const cap = Math.ceil(budget / PAGE) * PAGE, data = new THREE.StorageBufferAttribute(new Float32Array(cap * STRIDE).fill(255), 4);
  const src = storage(data, 'vec4', cap * 2).toReadOnly(), T = types.length;
  const near2 = uniformArray(types.map((t) => t.near_m ** 2), 'float'), max2 = uniformArray(types.map((t) => t.max_m ** 2), 'float');
  const base = uniformArray(types.map(() => 0), 'uint'), room = uniformArray(types.map(() => 0), 'uint'), count = uniform(0, 'uint');
  const p = { types, scene, tiles: new Map(), data, cap, free: Array.from({ length: cap / PAGE }, (_, k) => cap / PAGE - 1 - k), top: 0, kinds: new Uint32Array(T), base, room, count, dirty: false, sets: {} };

  // One selection: visible list + draw calls + the compute shaders that fill them.
  const select1 = (name, layer, wide) => {
    const args = new THREE.IndirectStorageBufferAttribute(new Uint32Array(T * DRAWS * 5), 5), list = new THREE.StorageBufferAttribute(new Uint32Array(cap), 1);
    const drawsW = storage(args, 'uint', T * DRAWS * 5).toAtomic(), listW = storage(list, 'uint', cap), listR = storage(list, 'uint', cap).toReadOnly(), cut = planes(), eye = uniform(new THREE.Vector3());
    const reset = Fn(() => { atomicStore(drawsW.element(instanceIndex.mul(5).add(1)), 0); })().compute(T * DRAWS);
    const pick = Fn(() => {
      const a = src.element(instanceIndex.mul(2)).toVar(), b = src.element(instanceIndex.mul(2).add(1)).toVar();
      If(a.w.lessThan(T), () => {
        const t = int(a.w), d = a.xyz.sub(eye), d2 = dot(d, d), r = max(b.y, b.z);  // radius and height share one bounding ball
        If(d2.lessThan(max2.element(t)), () => {
          const c = a.xyz.add(vec3(0, b.y.mul(0.5), 0)), inside = float(1).toVar();
          for (let k = 0; k < 6; k += 1) inside.mulAssign(step(r.negate(), dot(cut.element(k).xyz, c).add(cut.element(k).w)));
          If(inside.greaterThan(0.5), () => {
            const far = d2.greaterThanEqual(near2.element(t)), at = uint(t).mul(2).add(select(far, uint(1), uint(0)));
            const slot = atomicAdd(drawsW.element(at.mul(5).add(1)), 1);
            // near shapes fill a type's room from the front, simple ones from the back
            listW.element(base.element(t).add(select(far, room.element(t).sub(1).sub(slot), slot))).assign(instanceIndex);
          });
        });
      });
    })().compute(1);
    const meshes = [];
    types.forEach((t, k) => ['near', 'simple'].forEach((shape, l) => {
      if (t.name === 'traffic_car' || (wide && (t.flat || t.still || (l && t.thin)))) return;
      const g = geometryOf(t[shape]);
      args.array.set([g.index.count, 0, 0, 0, 0], (k * 2 + l) * 5);
      g.setIndirect(args, (k * 2 + l) * 20);
      const first = base.element(k), row = l ? first.add(room.element(k)).sub(1).sub(instanceIndex) : first.add(instanceIndex), id = listR.element(row);
      const a = src.element(id.mul(2)), b = src.element(id.mul(2).add(1));  // x y z type | yaw height radius shade
      const tn = t.tints, tints = tn && uniformArray(tn.map((c) => new THREE.Vector3(...c)), 'vec3');
      const tint = tn ? tints.element(int(b.w.mul(tn.length)).min(tn.length - 1)) : vec3(1, 1, 0.96).mul(b.w.mul(0.56).add(0.72));
      const inst = { pos: a.xyz, yaw: b.x, size: vec2(b.z, b.y), tint };
      const m = new THREE.Mesh(g, propMaterial({ inst, leafy: t.leafy, maxM: t.max_m, flat: t.flat }));
      Object.assign(m, { frustumCulled: false, castShadow: Boolean(wide), receiveShadow: !wide, name: `props_${t.name}_${shape}_${name}` });
      m.layers.set(layer);
      scene.add(m);
      meshes.push(m);
    }));
    args.needsUpdate = true;
    p.sets[name] = { args, reset, pick, cut, eye, meshes };
  };
  select1('main', LAYER.main, false);
  if (types.some((t) => !t.still)) select1('shadow', LAYER.shadow, true);
  return p;
}

function rooms(p) {
  let at = 0;
  p.kinds.forEach((n, k) => { p.base.array[k] = at; p.room.array[k] = n; at += n; });
  p.count.value = p.top * PAGE;
  for (const s of Object.values(p.sets)) s.pick.count = Math.max(PAGE, p.top * PAGE);
  p.dirty = true;
}

// Instances of a tile that has arrived: a (props_data.js: x y z type yaw height radius shade) goes into free pages of the buffer.
export function addProps(p, id, a) {
  const n = a.length / STRIDE, pages = [];
  if (p.free.length * PAGE < n) return false;
  for (let k = 0; k < n; k += PAGE) {
    const page = p.free.pop(), o = page * PAGE * STRIDE, part = a.subarray(k * STRIDE, Math.min(n, k + PAGE) * STRIDE);
    p.data.array.fill(255, o, o + PAGE * STRIDE);
    p.data.array.set(part, o);
    p.data.addUpdateRange(o, PAGE * STRIDE);
    pages.push(page);
    p.top = Math.max(p.top, page + 1);
  }
  for (let k = 0; k < n; k += 1) p.kinds[a[k * STRIDE + 3]] += 1;
  p.data.needsUpdate = true;
  p.tiles.set(id, { pages, a });
  rooms(p);
  return true;
}

export function dropProps(p, id) {
  const t = p.tiles.get(id);
  if (!t) return;
  for (const page of t.pages) {
    const o = page * PAGE * STRIDE;
    p.data.array.fill(255, o, o + PAGE * STRIDE);
    p.data.addUpdateRange(o, PAGE * STRIDE);
    p.free.push(page);
  }
  for (let k = 0; k < t.a.length; k += STRIDE) p.kinds[t.a[k + 3]] -= 1;
  p.free.sort((x, y) => y - x);  // low pages first: the compute pass stays short
  const used = new Set([...p.tiles.entries()].filter(([q]) => q !== id).flatMap(([, q]) => q.pages));
  p.top = used.size ? Math.max(...used) + 1 : 0;
  p.data.needsUpdate = true;
  p.tiles.delete(id);
  rooms(p);
}

// Choose for one camera (the view, or the sun's shadow box): two short compute passes.
export function selectProps(p, name, camera, eye, renderer) {
  const s = p.sets[name];
  if (!s || !p.top) return;
  setFrustum(s.cut, camera, renderer);
  s.eye.value.copy(eye);
  renderer.compute([s.reset, s.pick]);
}
