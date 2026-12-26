// Instanced props (loop 20): trees, palms, shrubs, streetlights and rooftop units. Each tile brings a <tile>.props.z file
// (geo/props.py, geo/pack.py); the prototypes come in manifest.props (geo/prop_shapes.py), the same meshes Blender uses. One InstancedMesh per type and
// detail level serves the whole city and is refilled when the camera has moved or tiles came and went.
import * as THREE from 'three';
import { patchZones } from './zones.js';

const STRIDE = 8;  // floats kept per instance: x, y, z, type, yaw, height, radius, shade
const REFILL_M = 45;
export const propUniforms = { uLampEmission: { value: 0 }, uSunDrop: { value: new THREE.Vector2() },
  uRearPool: { value: new THREE.Color(0, 0, 0) }, uFrontPool: { value: new THREE.Color(0, 0, 0) } };

// Inflated .props.z (geo/pack.py: byte planes per column, x as differences) -> Float32Array of world-space instances.
export function parseProps(buf, tile) {
  const b = new Uint8Array(buf), n = b.length / 10, out = new Float32Array(n * STRIDE);
  const west = tile.center[0] - tile.size_m / 2, north = tile.center[2] - tile.size_m / 2;
  const u16 = (o, k) => b[o + k] | (b[o + n + k] << 8);
  for (let k = 0, x = 0; k < n; k += 1) {
    x = (x + u16(0, k)) & 0xffff;
    const z = u16(2 * n, k), y = (u16(4 * n, k) << 16) >> 16;
    out.set([west + x / 50, y / 10, north + z / 50, b[6 * n + k], b[7 * n + k] / 256 * 2 * Math.PI, b[8 * n + k] / 5, b[9 * n + k] / 10,
      (((x * 97 + z * 57) >> 3) & 255) / 255], k * STRIDE);
  }
  return out;
}

// Sort instances into per-type near / simple lists around a camera position: {lists: [[near idx...], [simple idx...]] per type}.
export function selectProps(tiles, types, pos) {
  const lists = types.map(() => [[], []]);
  const far = Math.max(...types.map((t) => t.max_m));
  for (const [, a] of tiles) {
    for (let o = 0; o < a.length; o += STRIDE) {
      const dx = a[o] - pos.x, dy = a[o + 1] - pos.y, dz = a[o + 2] - pos.z, d2 = dx * dx + dy * dy + dz * dz;
      if (d2 > far * far) continue;
      const t = types[a[o + 3]];
      if (d2 > (t.max_m + REFILL_M) ** 2) continue;
      lists[a[o + 3]][d2 < t.near_m * t.near_m ? 0 : 1].push(a, o);
    }
  }
  return lists;
}

const LEAF = `
float lf_hash(vec3 p) { p = fract(p * 0.1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
float lf_noise(vec3 p) { vec3 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(lf_hash(i), lf_hash(i + vec3(1, 0, 0)), f.x), mix(lf_hash(i + vec3(0, 1, 0)), lf_hash(i + vec3(1, 1, 0)), f.x), f.y),
             mix(mix(lf_hash(i + vec3(0, 0, 1)), lf_hash(i + vec3(1, 0, 1)), f.x), mix(lf_hash(i + vec3(0, 1, 1)), lf_hash(i + vec3(1, 1, 1)), f.x), f.y), f.z); }
`;

// body: a car in traffic, whose own light pools on the road (web/traffic.js) shine back on its tail and nose (loop 47; Cycles traces it).
export function propMaterial(maxM, leafy, body) {
  const m = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.85, metalness: 0, side: leafy ? THREE.DoubleSide : THREE.FrontSide });
  m.name = 'props';
  m.onBeforeCompile = (sh) => {
    patchZones(sh, 1.25);
    sh.uniforms.uLampEmission = propUniforms.uLampEmission;
    if (body) Object.assign(sh.uniforms, { uRearPool: propUniforms.uRearPool, uFrontPool: propUniforms.uFrontPool });
    sh.uniforms.uSunDrop = propUniforms.uSunDrop;
    sh.uniforms.uPropMax = { value: maxM };
    sh.vertexShader = 'attribute float aGlow;\nvarying vec3 vGlow;\nvarying vec4 vLeaf;\nuniform float uPropMax;\nuniform vec2 uSunDrop;\n' + sh.vertexShader.replace('#include <color_vertex>', '#include <color_vertex>\nif (aGlow > 0.0) vColor.rgb = color;  // lamps keep their colour whatever the paint (loop 42), as in blender/props.py\nif (aGlow < -0.1 && aGlow > -0.5) vColor.rgb *= 0.5;  // fronds shade each other: fitted to the Cycles frames (loop 43)').replace('#include <begin_vertex>',
      '#include <begin_vertex>\nvGlow = max(aGlow, 0.0) * color;\nvLeaf = vec4((modelMatrix * instanceMatrix * vec4(position, 1.0)).xyz, step(aGlow, -0.5));\nif (abs(aGlow + 0.38) < 0.01) { vec3 ax = instanceMatrix[0].xyz, az = instanceMatrix[2].xyz, w = vec3(uSunDrop.x, 0.0, uSunDrop.y) * length(instanceMatrix[1].xyz); transformed += vec3(dot(ax, w) / dot(ax, ax), 0.0, dot(az, w) / dot(az, az)); }  // the shade beside a car (loop 46)\ntransformed *= 1.0 - smoothstep(0.8 * uPropMax, uPropMax, distance(instanceMatrix[3].xyz, cameraPosition));');
    if (leafy) {  // crowns are clumps of leaves with gaps, not solid lumps (loop 34); far away the mean colour stays
      sh.fragmentShader = LEAF + sh.fragmentShader.replace('#include <color_fragment>', `#include <color_fragment>
  if (vLeaf.w > 0.5) { float d = distance(vLeaf.xyz, cameraPosition), k = 1.0 - smoothstep(30.0, 100.0, d), a = lf_noise(vLeaf.xyz * 2.6), b = lf_noise(vLeaf.xyz * 8.0);
    if (a * 0.5 + b * 0.5 < 0.40 * k) discard;
    diffuseColor.rgb *= mix(1.0, 0.45 + 1.1 * b, k); }`);
    }
    if (body) {
      sh.vertexShader = 'uniform vec3 uRearPool; uniform vec3 uFrontPool; varying vec3 vPool;\n' + sh.vertexShader.replace('#include <begin_vertex>',
        '#include <begin_vertex>\nvPool = (uRearPool * max(-normal.x, 0.0) + uFrontPool * max(normal.x, 0.0)) * (0.45 - 0.25 * position.y);');
      sh.fragmentShader = 'varying vec3 vPool;\n' + sh.fragmentShader.replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += diffuseColor.rgb * vPool;');
    }
    sh.fragmentShader = 'varying vec4 vLeaf;\nvarying vec3 vGlow;\nuniform float uLampEmission;\n' + sh.fragmentShader.replace('#include <emissivemap_fragment>',
      '#include <emissivemap_fragment>\ntotalEmissiveRadiance += vGlow * uLampEmission;');
  };
  m.customProgramCacheKey = () => (leafy ? 'props-leaf' : body ? 'props-body' : 'props');
  return m;
}

function geometryOf(s) {
  const g = new THREE.BufferGeometry(), n = s.p.length / 3, rgb = new Float32Array(n * 3), glow = new Float32Array(n);
  for (let k = 0; k < n; k += 1) { rgb.set(s.c.slice(k * 4, k * 4 + 3), k * 3); glow[k] = s.c[k * 4 + 3]; }
  g.setAttribute('position', new THREE.Float32BufferAttribute(s.p, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(s.n, 3));
  g.setAttribute('color', new THREE.BufferAttribute(rgb, 3));
  g.setAttribute('aGlow', new THREE.BufferAttribute(glow, 1));
  g.setIndex(s.i);
  return g;
}

// One instanced mesh of a prototype that something else moves (web/traffic.js car bodies).
export function bodyMesh(types, name, count) {
  const t = types.find((x) => x.name === name), m = new THREE.InstancedMesh(geometryOf(t.near), propMaterial(1e9, false, true), count);
  m.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(count * 3), 3);
  m.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  Object.assign(m, { frustumCulled: false, receiveShadow: true, count: 0, name });
  m.userData.tints = t.tints;
  return m;
}

export function newProps(types, scene) {
  const mats = types.map((t) => propMaterial(t.max_m, t.leafy));
  return { types, scene, tiles: new Map(), dirty: false, at: new THREE.Vector3(1e9, 0, 0), count: 0,
    geos: types.map((t) => [geometryOf(t.near), geometryOf(t.simple)]), mats, meshes: types.map(() => [null, null]) };
}

function meshFor(p, k, l, need) {
  let m = p.meshes[k][l];
  if (!m || m.instanceMatrix.count < need) {
    if (m) { p.scene.remove(m); m.dispose(); }
    m = new THREE.InstancedMesh(p.geos[k][l], p.mats[k], Math.ceil(need * 1.4) + 64);
    m.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(m.instanceMatrix.count * 3), 3);
    m.frustumCulled = false;
    m.castShadow = !(p.types[k].flat || p.types[k].still || (l && p.types[k].thin));  // thin: far away its shade is under a pixel (loop 47)
    m.receiveShadow = true;
    m.name = `props_${p.types[k].name}_${l ? 'simple' : 'near'}`;
    p.meshes[k][l] = m;
    p.scene.add(m);
  }
  return m;
}

export function updateProps(p, pos, force) {
  if (!p || !(force || p.dirty || p.at.distanceToSquared(pos) > REFILL_M * REFILL_M)) return false;
  p.dirty = false;
  p.at.copy(pos);
  p.count = 0;
  selectProps(p.tiles, p.types, pos).forEach((ls, k) => ls.forEach((list, l) => {
    const n = list.length / 2;
    if (!n) { if (p.meshes[k][l]) p.meshes[k][l].count = 0; return; }
    const m = meshFor(p, k, l, n), M = m.instanceMatrix.array, C = m.instanceColor.array;
    for (let q = 0; q < n; q += 1) {
      const a = list[2 * q], o = list[2 * q + 1], c = Math.cos(a[o + 4]) * a[o + 6], s = Math.sin(a[o + 4]) * a[o + 6], w = q * 16, f = 0.72 + 0.56 * a[o + 7], tn = p.types[k].tints, tc = tn && tn[Math.min(tn.length - 1, Math.floor(a[o + 7] * tn.length))];
      // yaw is counter-clockwise from +x seen from above; scene z points south
      M[w] = c; M[w + 1] = 0; M[w + 2] = -s; M[w + 3] = 0; M[w + 4] = 0; M[w + 5] = a[o + 5]; M[w + 6] = 0; M[w + 7] = 0;
      M[w + 8] = s; M[w + 9] = 0; M[w + 10] = c; M[w + 11] = 0; M[w + 12] = a[o]; M[w + 13] = a[o + 1]; M[w + 14] = a[o + 2]; M[w + 15] = 1;
      if (tc) C.set(tc, q * 3); else { C[q * 3] = f; C[q * 3 + 1] = f; C[q * 3 + 2] = f * 0.96; }
    }
    m.count = n;
    p.count += n;
    m.instanceMatrix.needsUpdate = true;
    m.instanceColor.needsUpdate = true;
  }));
  return true;  // the shadow map has to follow: before loop 46 trees, cars and people near a new camera threw no shade
}
