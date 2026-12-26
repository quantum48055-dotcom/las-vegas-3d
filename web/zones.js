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
    float near = min(1.0, r2 / max(d2, 1e-3));
    if (dot(ab, ab) > 16.0 * r2) near = sqrt(near);  // a long source fades with the distance, a compact one with its square
    float wrap = 0.2 + 0.35 * min(1.0, sqrt(r2 / max(d2, 1e-3)));  // a big source close by reaches round the corners (loop 45)
    sum += uZoneC[i] * near * clamp(dot(n, v) / sqrt(max(d2, 1e-3)) * (1.0 - wrap) + wrap, 0.0, 1.0);
  }
  return sum;
}
// The same zones seen in a mirror: a glowing disc of angular radius asin(r / d) around the direction to the zone.
vec3 lv_zone_mirror(vec3 p, vec3 dir) {
  vec3 sum = vec3(0.0);
  float up = smoothstep(0.1, 0.45, (vec4(dir, 0.0) * viewMatrix).y);  // the long source is a vault open below: a level ray meets the houses across, not its glow (loop 47)
  for (int i = 0; i < ${MAX}; i++) {
    vec3 a = (viewMatrix * vec4(uZoneA[i].xyz, 1.0)).xyz, ab = (viewMatrix * vec4(uZoneB[i], 1.0)).xyz - a, w = p - a;
    float b = dot(ab, dir), c = dot(ab, ab), den = max(c - b * b, 1e-3), s = clamp((dot(ab, w) - b * dot(dir, w)) / den, 0.0, 1.0);  // point of the segment nearest to the ray
    vec3 v = a + ab * (c > 1.0 ? s : 0.0) - p;
    float d = max(length(v), 1e-3), k = clamp(uZoneA[i].w / d, 0.0, 0.99);
    sum += uZoneC[i] * (c > 16.0 * uZoneA[i].w * uZoneA[i].w ? up : 1.0) * smoothstep(sqrt(1.0 - k * k) - 0.12, sqrt(1.0 - k * k) + 0.05, dot(v, dir) / d);
  }
  return sum;
}
`;

// Sky openness (loop 40, geo/openness.py): the share of the sky that ground, roofs and props see between the buildings scales the sky light.
// What the walls hide they give back in part: `bounce` of it, from data/lighting.json openness.
export const openUniforms = { uOpenMap: { value: null }, uOpenRect: { value: new THREE.Vector4(0, 0, 1, 1) }, uOpenBounce: { value: 1 },
  uStreetMap: { value: new THREE.Vector4(1, 0, 0, 1) }, uStreetLight: { value: new THREE.Vector4(0, 0, 0, 10) } };
const OPEN = `
uniform sampler2D uOpenMap; uniform vec4 uOpenRect; uniform float uOpenBounce;
uniform vec4 uStreetMap;    // share of the picture's width that is the sky map; peak of the street light; lowest ground; span of the ground heights
uniform vec4 uStreetLight;  // colour x preset, height over which the light of the street fades on a wall
float lv_open(vec3 vp, float weight) {
  vec3 w = cameraPosition + vp * mat3(viewMatrix);  // view space back to the world
  vec2 q = vec2(w.x - uOpenRect.x, uOpenRect.y + w.z) / uOpenRect.zw;
  if (q.x < 0.0 || q.y < 0.0 || q.x > 1.0 || q.y > 1.0) return 1.0;
  q.x = min(q.x * uStreetMap.x, uStreetMap.x - 0.0004);
  return mix(1.0, mix(uOpenBounce, 1.0, textureLod(uOpenMap, q, 0.0).r), weight);
}
// The lit street seen from a wall, a tree or a car above it (loop 43): what faces the ground gets half of the ground's light, fading with height.
// Props that lie or stand under the lamps (LV_LIT: lane paint, car roofs, heads) also catch the lamps' own light from above (loop 47).
vec3 lv_street(vec3 vp, float up) {
  vec3 w = cameraPosition + vp * mat3(viewMatrix);
  vec2 q = vec2(w.x - uOpenRect.x, uOpenRect.y + w.z) / uOpenRect.zw;
  if (q.x < 0.002 || q.y < 0.002 || q.x > 0.998 || q.y > 0.998) return vec3(0.0);
  q = vec2(mix(uStreetMap.x, 1.0, q.x), q.y * 0.5);
  float h = w.y - (uStreetMap.z + uStreetMap.w * textureLod(uOpenMap, q + vec2(0.0, 0.5), 0.0).r);
  // The higher the wall, the wider the ground it looks down on (loop 47). The map holds square roots: over a wide patch the mean square is twice the squared mean.
  float lod = clamp(log2(max(h, 1.0) / 6.0), 0.0, 5.0), g = textureLod(uOpenMap, q, lod).r * (1.0 + 0.083 * lod);
  return uStreetLight.rgb * (g * g * uStreetMap.y * ((0.5 - 0.5 * up) / (1.0 + pow(max(h, 0.0) / uStreetLight.w, 2.0)) + LV_LIT * max(up, 0.0) * exp(-max(h, 0.0) * 0.4)));
}
`;
export async function loadOpenness(info, bounce) {
  const t = await new THREE.TextureLoader().loadAsync(info.url);
  t.flipY = false;
  t.generateMipmaps = true;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  openUniforms.uOpenMap.value = t;
  openUniforms.uOpenRect.value.set(info.west, info.north, info.width_m, info.depth_m);
  openUniforms.uOpenBounce.value = bounce;
  openUniforms.uStreetMap.value.set(info.sky_part, info.street.peak, info.street.low_m, info.street.span_m);
}

// cfg: data/lighting.json street_bounce_night; glow: the preset's ground_glow, the same scale as the pools on the ground.
export function setStreetLight(cfg, glow) {
  openUniforms.uStreetLight.value.set(cfg.color[0] * glow, cfg.color[1] * glow, cfg.color[2] * glow, cfg.fade_m);
}

export function patchZones(sh, lit = 0) {
  Object.assign(sh.uniforms, zoneUniforms, openUniforms);
  sh.fragmentShader = `const float LV_LIT = ${lit.toFixed(2)};` + OPEN + sh.fragmentShader.replace('#include <aomap_fragment>', `#include <aomap_fragment>
  { float lvUp = (vec4(normal, 0.0) * viewMatrix).y, lvSky = lv_open(-vViewPosition, smoothstep(0.35, 0.8, abs(lvUp)));
    reflectedLight.indirectDiffuse *= lvSky; reflectedLight.indirectSpecular *= lvSky;
    if (uStreetLight.r > 0.0) reflectedLight.indirectDiffuse += material.diffuseColor * lv_street(-vViewPosition, lvUp); }`);
  sh.fragmentShader = GLSL + sh.fragmentShader.replace('#include <lights_fragment_end>',
    '#include <lights_fragment_end>\nreflectedLight.directDiffuse += material.diffuseColor * lv_zones(-vViewPosition, normal);\n' +
    'reflectedLight.directSpecular += material.specularColor * (1.0 - material.roughness) * lv_zone_mirror(-vViewPosition, reflect(-normalize(vViewPosition), normal));');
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
