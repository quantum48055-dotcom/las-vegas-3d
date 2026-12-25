// Neon pattern (loop 26). Mirror of blender/neon_nodes.py and eval/neon_ref.py; parameters from data/neon.json.
// q = (metres along the ribbon, 0..1 across); prog 0 steady tube, 0.5 chasing bulbs, 1 slow colour wave. Returns linear radiance at scale 1.
uniform vec4 uNeonBulb;   // bulb_every_m, bulb_r_m, ribbon_m, chase_low
uniform vec4 uNeonMove;   // chase_m, chase_speed, wave_m, wave_speed
vec3 lv_neon(vec2 q, vec3 col, float prog, float t) {
  vec2 d = vec2((fract(q.x / uNeonBulb.x) - 0.5) * uNeonBulb.x, (q.y - 0.5) * uNeonBulb.z);
  float bulb = step(length(d), uNeonBulb.y) * mix(uNeonBulb.w, 1.0, step(fract(q.x / uNeonMove.x - t * uNeonMove.y), 0.5)) * 1.8;
  float w = 0.5 + 0.5 * sin(6.2831853 * (q.x / uNeonMove.z) - t * uNeonMove.w);
  vec3 wave = mix(col, col.gbr, w);
  return prog < 0.25 ? col : (prog < 0.75 ? col * bulb : wave);
}
