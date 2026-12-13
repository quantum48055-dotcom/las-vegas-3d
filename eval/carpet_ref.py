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


def carpet_ref(east, north, height, cp, fp):
    """Returns dict of float32 arrays: urban, arterial, road, built, tone, lot_lit."""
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
    lu, lv = np.floor(e / F(cp["lot_m"])), np.floor(n / F(cp["lot_m"]))
    dot = _line(e + F(cp["lot_m"] * 0.5), cp["lot_m"], cp["lot_dot_m"]) * \
        _line(n + F(cp["lot_m"] * 0.5), cp["lot_m"], cp["lot_dot_m"])
    lot = built * dot * (_hash(lu, lv, cp["seed_lot"], fp) < F(cp["lot_lit_frac"]))
    return {"urban": urban, "arterial": art, "road": road, "built": built, "tone": tone, "lot_lit": lot}
