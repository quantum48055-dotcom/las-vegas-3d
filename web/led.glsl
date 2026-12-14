// LED content function (loop 13, #2). Mirror of blender/led_nodes.py and eval/led_ref.py; parameters from
// data/led.json (delivered to the viewer inside tiles/manifest.json -> led). Abstract drifting colour bands only.
uniform float uLedK1;
uniform float uLedQ1;
uniform float uLedW1;
uniform float uLedK2;
uniform float uLedQ2;
uniform float uLedW2;
uniform float uLedP2;
uniform float uLedBase;
uniform float uLedTime;
uniform vec3 uLedA;
uniform vec3 uLedB;

// a = angle fraction around the shell (0..1), z = height fraction (0..1), t = seconds.
vec3 lv_led(float a, float z, float t) {
  const float TAU = 6.283185307179586;
  float s1 = 0.5 + 0.5 * sin(TAU * (uLedK1 * a + uLedQ1 * z) + uLedW1 * t);
  float s2 = 0.5 + 0.5 * sin(TAU * (uLedK2 * a - uLedQ2 * z) + uLedW2 * t + uLedP2);
  vec3 col = mix(uLedA, uLedB, s1);
  return col * (uLedBase + (1.0 - uLedBase) * s2 * s2);
}
