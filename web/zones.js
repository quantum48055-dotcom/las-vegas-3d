// Light that big luminous objects throw on their surroundings (loop 24): the canopy's LED vault, the sphere, the roadside sign. Cycles traces
// it; here each zone is a glowing capsule (segment a-b, radius r) lighting every surface by form factor r^2 / d^2, soft around corners.
import * as THREE from 'three';

const MAX = 6;
export const zoneUniforms = {
  uZoneA: { value: Array.from({ length: MAX }, () => new THREE.Vector4(0, -1e6, 0, 1)) }, uZoneB: { value: Array.from({ length: MAX }, () => new THREE.Vector3(0, -1e6, 0)) },
  uZoneC: { value: Array.from({ length: MAX }, () => new THREE.Vector3()) },
};

const GLSL = `
uniform vec4 uZoneA[${MAX}]; uniform vec3 uZoneB[${MAX}]; uniform vec3 uZoneC[${MAX}];
vec3 lv_zones(vec3 p, vec3 n) {
  vec3 sum = vec3(0.0);
  for (int i = 0; i < ${MAX}; i++) {
    vec3 a = (viewMatrix * vec4(uZoneA[i].xyz, 1.0)).xyz, ab = (viewMatrix * vec4(uZoneB[i], 1.0)).xyz - a;
    vec3 v = a + ab * clamp(dot(p - a, ab) / max(dot(ab, ab), 1e-3), 0.0, 1.0) - p;
    float d2 = dot(v, v), r2 = uZoneA[i].w * uZoneA[i].w;
    sum += uZoneC[i] * r2 / max(d2, r2) * clamp(dot(n, v) / sqrt(max(d2, 1e-3)) * 0.8 + 0.2, 0.0, 1.0);
  }
  return sum;
}
`;

export function patchZones(sh) {
  Object.assign(sh.uniforms, zoneUniforms);
  sh.fragmentShader = GLSL + sh.fragmentShader.replace('#include <lights_fragment_end>',
    '#include <lights_fragment_end>\nreflectedLight.indirectDiffuse += material.diffuseColor * lv_zones(-vViewPosition, normal);');
}

// zones: manifest.zones; led / glow: the preset's scales for LED and glow_* parts.
export function setZones(zones, led, glow) {
  zones.slice(0, MAX).forEach((z, i) => {
    const k = z.kind === 'led' ? led : glow;
    zoneUniforms.uZoneA.value[i].set(...z.a, z.r);
    zoneUniforms.uZoneB.value[i].set(...z.b);
    zoneUniforms.uZoneC.value[i].set(z.color[0] * k, z.color[1] * k, z.color[2] * k);
  });
}
