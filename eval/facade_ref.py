"""Reference (numpy) implementation of the facade window function, used by the parity test."""
import numpy as np


def facade_ref(u, v, seed, occupancy, p):
    bay, flo = p["bay_w_m"], p["floor_h_m"]
    lu = np.mod(u / bay, 1.0) * bay
    lv = np.mod(v / flo, 1.0) * flo
    half_gap = (bay - p["window_w_m"]) / 2.0
    win = ((lu > half_gap) & (lu < bay - half_gap) & (lv > p["sill_m"]) & (lv < p["sill_m"] + p["window_h_m"])).astype(np.float32)
    cu, cv = np.floor(u / bay), np.floor(v / flo)
    f = np.float32
    q = cu.astype(f) * f(p["hash_ku"]) + cv.astype(f) * f(p["hash_kv"]) + f(seed)
    q = q - np.floor(q)
    h = q * (q + f(p["hash_k2"]))
    h = h - np.floor(h)
    lit = win * (h < occupancy)
    return win, lit
