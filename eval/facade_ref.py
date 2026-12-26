"""Reference (numpy) implementation of the facade window function, used by the parity tests.
Returns (window, lit, cool): lit is the room's brightness (0 = dark); cool = lit where the hash h < occupancy * cool_share.
st = (open, blank, mull, shop share) of a style."""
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


def room(cu, cv, seed, p):
    """Two steady 0..1 numbers per cell (loop 27) for brightness and curtains; linear in the cell, so float32 agrees everywhere."""
    f = np.float32
    a = (cu.astype(f) + f(seed) * f(p["hash_seed"])) * f(p["hash_ku"])
    b = (cv.astype(f) + f(seed) * f(p["hash_seed"])) * f(p["hash_ku"])
    a, b = a - np.floor(a), b - np.floor(b)
    r1, r2 = a * f(7.31) + b * f(5.17), a * f(3.73) + b * f(9.13)
    return r1 - np.floor(r1), r2 - np.floor(r2)


def window_rect(p, open_):
    """(width, height, sill) of the window for a style's open value."""
    return (p["window_w_m"] + (p["open_w"] * p["bay_w_m"] - p["window_w_m"]) * open_,
            p["window_h_m"] + (p["open_h"] * p["floor_h_m"] - p["window_h_m"]) * open_,
            p["sill_m"] + (p["open_sill"] * p["floor_h_m"] - p["sill_m"]) * open_)


def facade_ref(u, v, seed, occupancy, p, st=(0.0, 0.0, 0.0, 0.0)):
    """Shops (loop 31): a share st[3] of the ground-floor cells become wide, bright, mostly lit panes."""
    base = facade_cells(u, v, seed, occupancy, p, st)
    if st[3] <= 0:
        return base
    f, cu, cv = np.float32, np.floor(u / p["bay_w_m"]), np.floor(v / p["floor_h_m"])
    a = (cu.astype(f) + f(seed) * f(p["hash_seed"])) * f(p["hash_ku"])
    b = (cv.astype(f) + f(seed) * f(p["hash_seed"])) * f(p["hash_ku"])
    r = (a - np.floor(a)) * f(5.31) + (b - np.floor(b)) * f(8.77)
    shop = (np.abs(cv) < 0.5) & (r - np.floor(r) + 1e-4 <= st[3])
    front = facade_cells(u, v, seed, p["shop_occ"] if occupancy > 0 else 0.0, p, (1.0, 0.0, p["shop_mull"]))
    w, hgt, sill = window_rect(p, 1.0)
    x = (np.mod(u / p["bay_w_m"], 1.0) * p["bay_w_m"] - (p["bay_w_m"] - w) / 2) / w
    y = (np.mod(v / p["floor_h_m"], 1.0) * p["floor_h_m"] - sill) / hgt
    r = (a - np.floor(a)) * f(6.17) + (b - np.floor(b)) * f(4.43) + np.floor(x * p["goods_columns"]) * f(0.618) + np.floor(y * p["goods_rows"]) * f(0.377)
    r, low, (thick, half, h0, span) = r - np.floor(r), p["goods_low"], p["goods_item"]
    fx, fy, tone = x * p["goods_columns"] % 1.0, y * p["goods_rows"] % 1.0, r * f(7.31)
    item = np.where((np.abs(fx - 0.5) <= half) & (fy <= h0 + span * r), low + (1 - low) * (tone - np.floor(tone)), 1.0)
    goods = np.where(y <= p["goods_top"], np.where(fy <= thick, low, item), 1.0)  # shelves with goods (loops 41, 43)
    clear = 1 - awning_ref(u, v, seed, p, st[3])[0]
    front = (front[0] * clear, front[1] * p["shop_level"] * goods * clear, front[2] * p["shop_level"] * goods * clear)
    return tuple(np.where(shop, s, w) for s, w in zip(front, base))


def dye_ref(u, v, seed, p, share):
    """Colour of the goods in the shop windows (loop 49): (goods 0 / 1, colour number)."""
    f, cu, cv = np.float32, np.floor(u / p["bay_w_m"]), np.floor(v / p["floor_h_m"])
    a = (cu.astype(f) + f(seed) * f(p["hash_seed"])) * f(p["hash_ku"])
    b = (cv.astype(f) + f(seed) * f(p["hash_seed"])) * f(p["hash_ku"])
    a, b, (w, hgt, sill) = a - np.floor(a), b - np.floor(b), window_rect(p, 1.0)
    s = a * f(5.31) + b * f(8.77)
    shop = (np.abs(cv) < 0.5) & (s - np.floor(s) + 1e-4 <= share)
    x = (np.mod(u / p["bay_w_m"], 1.0) * p["bay_w_m"] - (p["bay_w_m"] - w) / 2) / w
    y = (np.mod(v / p["floor_h_m"], 1.0) * p["floor_h_m"] - sill) / hgt
    r = a * f(6.17) + b * f(4.43) + np.floor(x * p["goods_columns"]) * f(0.618) + np.floor(y * p["goods_rows"]) * f(0.377)
    r, (thick, half, h0, span) = r - np.floor(r), p["goods_item"]
    fx, fy = x * p["goods_columns"] % 1.0, y * p["goods_rows"] % 1.0
    on = shop & (np.abs(fx - 0.5) <= half) & (fy <= h0 + span * r) & (fy >= thick) & (y <= p["goods_top"]) & (y >= 0)
    return on.astype(f), np.mod(r * f(11.3), 1.0)


def awning_ref(u, v, seed, p, share):
    """Awnings over shopfronts (loop 45): (cloth 0 / 1, colour number of the shop, light stripe 0 / 1)."""
    f, cu, cv = np.float32, np.floor(u / p["bay_w_m"]), np.floor(v / p["floor_h_m"])
    part, low, high, stripe = p["awning"]
    a = (cu.astype(f) + f(seed) * f(p["hash_seed"])) * f(p["hash_ku"])
    b = (cv.astype(f) + f(seed) * f(p["hash_seed"])) * f(p["hash_ku"])
    a, b, y = a - np.floor(a), b - np.floor(b), np.mod(v / p["floor_h_m"], 1.0) * p["floor_h_m"]
    r, s = a * f(5.31) + b * f(8.77), a * f(2.71) + b * f(7.97)
    on = (np.abs(cv) < 0.5) & (r - np.floor(r) + 1e-4 <= share) & (s - np.floor(s) <= part) & (y >= low) & (y <= high)
    hue = np.mod(np.floor(cu / 4) * 0.382 + seed * 37.13, 1.0)
    return on.astype(f), hue, ((np.mod(hue * 5.3, 1.0) <= 0.5) & (np.mod(u / (2 * stripe), 1.0) <= 0.5)).astype(f)


def relief_ref(u, v, seed, p, st):
    """Painted relief (loop 34): reveal shadow along the window tops, a joint at every floor."""
    f, cu, cv = np.float32, np.floor(u / p["bay_w_m"]), np.floor(v / p["floor_h_m"])
    lu, lv = np.mod(u / p["bay_w_m"], 1.0) * p["bay_w_m"], np.mod(v / p["floor_h_m"], 1.0) * p["floor_h_m"]
    a = (cu.astype(f) + f(seed) * f(p["hash_seed"])) * f(p["hash_ku"])
    b = (cv.astype(f) + f(seed) * f(p["hash_seed"])) * f(p["hash_ku"])
    r = (a - np.floor(a)) * f(5.31) + (b - np.floor(b)) * f(8.77)
    shop = (np.abs(cv) < 0.5) & (r - np.floor(r) + 1e-4 <= st[3])
    out = np.ones(np.shape(u))
    for sel, o in ((~shop, st[0]), (shop, 1.0)):
        w, hgt, sill = window_rect(p, o)
        rev = (np.abs(lu - p["bay_w_m"] / 2) <= w / 2) & (lv >= sill + hgt - p["reveal_m"]) & (lv <= sill + hgt)
        rev = rev | (sel & (awning_ref(u, v + (p["awning"][2] - p["awning"][1]) / 2, seed, p, st[3])[0] > 0.5))
        out = np.where(sel & rev, p["reveal_shade"], np.where(sel & (lv <= p["ledge_m"]), p["ledge_shade"], out))
    return np.where(awning_ref(u, v, seed, p, st[3])[0] > 0.5, 1.0, out)


def facade_cells(u, v, seed, occupancy, p, st):
    bay, flo = p["bay_w_m"], p["floor_h_m"]
    lu = np.mod(u / bay, 1.0) * bay
    lv = np.mod(v / flo, 1.0) * flo
    w, hgt, sill = window_rect(p, st[0])
    half_gap = (bay - w) / 2.0
    h = window_hash(np.floor(u / bay), np.floor(v / flo), seed, p)
    h17 = h * np.float32(17.0)
    win = ((lu > half_gap) & (lu < bay - half_gap) & (lv > sill) & (lv < sill + hgt) & (h17 - np.floor(h17) >= st[1])).astype(np.float32)
    x, y = (lu - half_gap) / w, (lv - sill) / hgt  # inside the pane
    if st[2] >= 1:
        q = x * st[2]
        win = win * (np.abs(q - np.floor(q + 0.5)) * w / st[2] > p["frame_m"])
    if st[2] >= 2:
        win = win * (np.abs(y - p["transom"]) * hgt > p["frame_m"])
    r1, r2 = room(np.floor(u / bay), np.floor(v / flo), seed, p)
    level = p["level_min"] + p["level_span"] * r1
    level = np.where((r2 < p["curtain_share"]) & (np.abs(x - 0.5) > 0.5 - p["curtain_part"]), level * p["curtain_dim"], level)
    lit = win * (h < occupancy) * level
    cool = lit * (h < occupancy * p["cool_share"])
    return win, lit, cool
