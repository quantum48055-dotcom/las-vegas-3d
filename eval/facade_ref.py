"""Reference (numpy) implementation of the facade window function, used by the parity test.
Returns (window, lit, cool): cool marks the lit windows whose hash h < occupancy * cool_share."""
import numpy as np


def window_hash(cu, cv, seed, p):
    """2-D sine-free hash (loop 10), float32 like the GPU and Cycles."""
    f = np.float32
    k, k2 = f(p["hash_ku"]), f(p["hash_k2"])
    pu = cu.astype(f) + f(seed) * f(p["hash_seed"])
    pv = cv.astype(f) + f(seed) * f(p["hash_seed"])
    a = pu * k
    a = a - np.floor(a)
    b = pv * k
    b = b - np.floor(b)
    d = a * (b + k2) + b * (a + k2) + a * (a + k2)
    x = (a + b + f(2.0) * d) * (a + d)
    return x - np.floor(x)


def facade_ref(u, v, seed, occupancy, p):
    bay, flo = p["bay_w_m"], p["floor_h_m"]
    lu = np.mod(u / bay, 1.0) * bay
    lv = np.mod(v / flo, 1.0) * flo
    half_gap = (bay - p["window_w_m"]) / 2.0
    win = ((lu > half_gap) & (lu < bay - half_gap) & (lv > p["sill_m"]) & (lv < p["sill_m"] + p["window_h_m"])).astype(np.float32)
    cu, cv = np.floor(u / bay), np.floor(v / flo)
    h = window_hash(cu, cv, seed, p)
    lit = win * (h < occupancy)
    cool = lit * (h < occupancy * p["cool_share"])
    return win, lit, cool
