"""numpy reference of the neon pattern (web/neon.glsl, blender/neon_nodes.py), loop 26."""
import numpy as np


def neon_ref(u, v, col, prog, t, p):
    """Linear RGB, shape u.shape + (3,)."""
    col = np.asarray(col, float)
    dx, dy = ((u / p["bulb_every_m"]) % 1.0 - 0.5) * p["bulb_every_m"], (v - 0.5) * p["ribbon_m"]
    if prog < 0.25:
        return np.broadcast_to(col, (*np.shape(u), 3))
    if prog < 0.75:
        on = np.where((u / p["chase_m"] - t * p["chase_speed"]) % 1.0 <= 0.5, 1.0, p["chase_low"])
        return ((np.hypot(dx, dy) <= p["bulb_r_m"]) * on * 1.8)[..., None] * col
    w = (0.5 + 0.5 * np.sin(2 * np.pi * u / p["wave_m"] - t * p["wave_speed"]))[..., None]
    return col + (col[[1, 2, 0]] - col) * w
