"""Reference (numpy, float32) implementation of the city carpet function (data/carpet.json).
Mirrors web/carpet.glsl and blender/carpet_nodes.py; used by the carpet parity test."""
import numpy as np

F = np.float32


def _hash(cu, cv, seed, fp):
    q = cu.astype(F) * F(fp["hash_ku"]) + cv.astype(F) * F(fp["hash_kv"]) + F(seed)
    q = q - np.floor(q)
    h = q * (q + F(fp["hash_k2"]))
    return h - np.floor(h)


def _line(x, period, width):
    t = x / F(period) + F(0.5)
    d = np.abs((t - np.floor(t)) - F(0.5)) * F(period)
    return (d < F(width * 0.5)).astype(F)


def _lamp(across, along, period, width, inset, lamp_m, spacing):
    """Streetlamps: squares of lamp_m centred lamp_inset_m in from both edges of the road, every spacing m along it."""
    t = across / F(period) + F(0.5)
    d = np.abs((t - np.floor(t)) - F(0.5)) * F(period)
    edge = (np.abs(d - F(width * 0.5 - inset)) < F(lamp_m * 0.5)).astype(F)
    return edge * _line(along, spacing, lamp_m)


def carpet_ref(east, north, height, cp, fp):
    """Returns dict of float32 arrays: urban, arterial, road, built, tone, lot_lit, lamp."""
    e, n, h = (np.asarray(a, F) for a in (east, north, height))
    de, dn = e - F(cp["centre_en"][0]), n - F(cp["centre_en"][1])
    r = np.sqrt(de * de + dn * dn)
    ur = np.clip((F(cp["radius_zero_m"]) - r) / F(cp["radius_zero_m"] - cp["radius_full_m"]), 0, 1)
    uh = np.clip((F(cp["height_zero_m"]) - h) / F(cp["height_zero_m"] - cp["height_full_m"]), 0, 1)
    urban = ur * uh
    art = np.maximum(_line(e, cp["arterial_period_m"], cp["arterial_width_m"]),
                     _line(n, cp["arterial_period_m"], cp["arterial_width_m"]))
    col = np.maximum(_line(e, cp["collector_period_m"], cp["collector_width_m"]),
                     _line(n, cp["collector_period_m"], cp["collector_width_m"]))
    art = art * (urban > F(cp["arterial_min_urban"]))
    col = col * (urban > F(cp["collector_min_urban"]))
    road = np.maximum(art, col)
    bu, bv = np.floor(e / F(cp["block_m"])), np.floor(n / F(cp["block_m"]))
    built = (_hash(bu, bv, cp["seed_block"], fp) < urban * F(cp["built_scale"])).astype(F) * (1 - road)
    tone = _hash(bu, bv, cp["seed_tone"], fp)
    lot_m, dot_m = F(cp["lot_m"]), F(cp["lot_dot_m"])
    lu, lv = np.floor(e / lot_m), np.floor(n / lot_m)
    span = F((cp["lot_m"] - cp["lot_dot_m"]) * cp["lot_jitter"])
    cx = F(cp["lot_m"] * 0.5) + (_hash(lu, lv, cp["seed_jx"], fp) - F(0.5)) * span
    cy = F(cp["lot_m"] * 0.5) + (_hash(lu, lv, cp["seed_jy"], fp) - F(0.5)) * span
    dot = (np.abs((e - lu * lot_m) - cx) < dot_m * F(0.5)).astype(F) * \
        (np.abs((n - lv * lot_m) - cy) < dot_m * F(0.5)).astype(F)
    var = F(cp["lot_density_var"])
    frac = F(cp["lot_lit_frac"]) * ((F(1) - var) + F(2) * var * tone)
    lot = built * dot * (_hash(lu, lv, cp["seed_lot"], fp) < frac)
    L = lambda a, b, cls: _lamp(a, b, cp[cls + "_period_m"], cp[cls + "_width_m"], cp["lamp_inset_m"],  # noqa: E731
                                cp["lamp_m"], cp[cls + "_lamp_spacing_m"])
    lamp_a = np.maximum(L(e, n, "arterial"), L(n, e, "arterial")) * (urban > F(cp["arterial_min_urban"]))
    lamp_c = np.maximum(L(e, n, "collector"), L(n, e, "collector")) * (urban > F(cp["collector_min_urban"])) * (1 - art)
    lamp = np.maximum(lamp_a, lamp_c)
    return {"urban": urban, "arterial": art, "road": road, "built": built, "tone": tone, "lot_lit": lot, "lamp": lamp}
