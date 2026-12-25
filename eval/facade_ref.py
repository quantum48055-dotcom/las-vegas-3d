"""Reference (numpy) implementation of the facade window function, used by the parity tests.
Returns (window, lit, cool): cool marks the lit windows whose hash h < occupancy * cool_share. st = (open, blank) of a style."""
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


def window_rect(p, open_):
    """(width, height, sill) of the window for a style's open value."""
    return (p["window_w_m"] + (p["open_w"] * p["bay_w_m"] - p["window_w_m"]) * open_,
            p["window_h_m"] + (p["open_h"] * p["floor_h_m"] - p["window_h_m"]) * open_,
            p["sill_m"] + (p["open_sill"] * p["floor_h_m"] - p["sill_m"]) * open_)


def facade_ref(u, v, seed, occupancy, p, st=(0.0, 0.0)):
    bay, flo = p["bay_w_m"], p["floor_h_m"]
    lu = np.mod(u / bay, 1.0) * bay
    lv = np.mod(v / flo, 1.0) * flo
    w, hgt, sill = window_rect(p, st[0])
    half_gap = (bay - w) / 2.0
    h = window_hash(np.floor(u / bay), np.floor(v / flo), seed, p)
    h17 = h * np.float32(17.0)
    win = ((lu > half_gap) & (lu < bay - half_gap) & (lv > sill) & (lv < sill + hgt) & (h17 - np.floor(h17) >= st[1])).astype(np.float32)
    lit = win * (h < occupancy)
    cool = lit * (h < occupancy * p["cool_share"])
    return win, lit, cool
