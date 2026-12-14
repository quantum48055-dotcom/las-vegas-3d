"""numpy reference for the LED content function (data/led.json); web/led.glsl and blender/led_nodes.py mirror it."""
import numpy as np

TAU = 6.283185307179586


def led_ref(a, z, t, p):
    s1 = 0.5 + 0.5 * np.sin(TAU * (p["k1"] * a + p["q1"] * z) + p["w1"] * t)
    s2 = 0.5 + 0.5 * np.sin(TAU * (p["k2"] * a - p["q2"] * z) + p["w2"] * t + p["p2"])
    ca, cb = np.asarray(p["color_a"]), np.asarray(p["color_b"])
    col = ca + (cb - ca) * s1[..., None]
    lum = p["base"] + (1.0 - p["base"]) * s2 * s2
    return col * lum[..., None]
