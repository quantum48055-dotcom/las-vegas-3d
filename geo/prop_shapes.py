"""Prototype meshes of the instanced props (loop 20, functions only): unit height (y 0..1) and unit radius, flat arrays shared by the
viewer (manifest.props) and Blender (blender/props.py). Vertex colour RGB is albedo; `glow` marks lamp heads (emissive)."""
import math

import numpy as np

PHI = (1 + 5 ** 0.5) / 2
ICO_V = np.array([(-1, PHI, 0), (1, PHI, 0), (-1, -PHI, 0), (1, -PHI, 0), (0, -1, PHI), (0, 1, PHI), (0, -1, -PHI), (0, 1, -PHI),
                  (PHI, 0, -1), (PHI, 0, 1), (-PHI, 0, -1), (-PHI, 0, 1)], float) / math.hypot(1, PHI)
ICO_F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
         (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]


def merge(parts):
    pos, nrm, col, glow, idx, off = [], [], [], [], [], 0
    for p, n, c, g, i in parts:
        pos.append(p), nrm.append(n), idx.append(np.asarray(i) + off)
        col.append(np.broadcast_to(c, (len(p), 3))), glow.append(np.full(len(p), g))
        off += len(p)
    return tuple(np.concatenate(a) for a in (pos, nrm, col, glow, idx))


def blob(centre, scale, dark, light, sub, seed):
    """Lumpy leaf mass: an icosahedron (subdivided `sub` times), radius jittered per vertex, darker below, normals bent outward."""
    v, f = [tuple(x) for x in ICO_V], list(ICO_F)
    for _ in range(sub):
        mid, nf = {}, []
        for a, b, c in f:
            m = []
            for p, q in ((a, b), (b, c), (c, a)):
                key = (min(p, q), max(p, q))
                if key not in mid:
                    x = np.add(v[p], v[q])
                    v.append(tuple(x / np.linalg.norm(x)))
                    mid[key] = len(v) - 1
                m.append(mid[key])
            nf += [(a, m[0], m[2]), (b, m[1], m[0]), (c, m[2], m[1]), tuple(m)]
        f = nf
    d = np.array(v)
    j = 1 + 0.22 * np.sin(d @ np.array([5.1, 7.3, 4.7]) + seed) * np.cos(d @ np.array([-3.9, 4.1, 6.7]) + 2 * seed)
    t = np.clip(d[:, 1] * 0.5 + 0.5 + 0.25 * (j - 1) / 0.22, 0, 1)[:, None]
    return d * j[:, None] * scale + centre, d, np.asarray(dark) + (np.asarray(light) - dark) * t, 0.0, np.array(f).ravel()


def stick(a, b, ra, rb, color, sides, glow=0.0, cap=False):
    """Tapered prism from a to b."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ax = (b - a) / np.linalg.norm(b - a)
    u = np.cross(ax, [0, 0, 1.0] if abs(ax[2]) < 0.9 else [1.0, 0, 0])
    u /= np.linalg.norm(u)
    w = np.cross(ax, u)
    t = np.arange(sides) * 2 * math.pi / sides
    r = np.cos(t)[:, None] * u + np.sin(t)[:, None] * w
    p, n = np.concatenate([a + r * ra, b + r * rb]), np.concatenate([r, r])
    i = [q for k in range(sides) for q in (k, (k + 1) % sides, sides + k, (k + 1) % sides, sides + (k + 1) % sides, sides + k)]
    if cap:
        p, n = np.concatenate([p, p[sides:], ]), np.concatenate([n, np.tile(ax, (sides, 1))])
        i += [q for k in range(1, sides - 1) for q in (2 * sides, 2 * sides + k, 2 * sides + k + 1)]
    return p, n, color, glow, i


def box(lo, hi, color, glow=0.0, bottom=False):
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    p, n, i = [], [], []
    for ax in range(3):
        for s in (0, 1):
            if ax == 1 and s == 0 and not bottom:
                continue
            u, v = (ax + 1) % 3, (ax + 2) % 3
            q = np.empty((4, 3))
            q[:, ax] = hi[ax] if s else lo[ax]
            q[:, u] = [lo[u], hi[u], hi[u], lo[u]]
            q[:, v] = [lo[v], lo[v], hi[v], hi[v]]
            k = len(p) * 4
            p.append(q), n.append(np.tile(np.eye(3)[ax] * (1 if s else -1), (4, 1)))
            i += [k, k + 1, k + 2, k, k + 2, k + 3] if s else [k, k + 2, k + 1, k, k + 3, k + 2]
    return np.concatenate(p), np.concatenate(n), color, glow, i


def fronds(count, segs, c, droop):
    """Palm crown: `count` drooping fronds of `segs` segments, each a narrow two-sided strip (both windings)."""
    parts = []
    for k in range(count):
        ring = k % 3
        a = 2.399963 * k
        out, lift = np.array([math.cos(a), 0, math.sin(a)]), (0.10, 0.03, -0.05)[ring]
        side = np.array([-out[2], 0, out[0]])
        t = np.linspace(0, 1, segs + 1)
        line = out * t[:, None] * (0.8 + 0.2 * (ring == 1)) + np.array([0, 1, 0]) * (0.93 + lift * np.sin(t * math.pi * 0.7) * 1.2 - droop * t ** 2 * (0.6 + 0.35 * ring))[:, None]
        w = 0.13 * np.sin(np.clip(t * 0.92 + 0.12, 0, 1) * math.pi)[:, None] + 0.012
        p = np.concatenate([line - side * w - [0, 0.008, 0], line + side * w - [0, 0.008, 0]])
        i = [q for s in range(segs) for q in (s, s + 1, segs + 1 + s, s + 1, segs + 2 + s, segs + 1 + s)]
        n = np.tile([out[0] * 0.35, 0.94, out[2] * 0.35], (len(p), 1))
        col = c["frond"] if ring < 2 else (np.asarray(c["frond"]) * 0.55 + np.asarray(c["frond_dry"]) * 0.45)
        parts.append((p, n, col, 0.0, i))
        parts.append((p, n * [1, 0.2, 1], np.asarray(col) * 0.6, 0.0, i[::-1]))
    return parts


def lamp(cfg, color, arm, near):
    c = cfg["colors"]
    s = 6 if near else 3
    parts = [stick((0, 0, 0), (0, 0.97, 0), 0.05, 0.03, c["metal"], s)]
    if arm:  # single arm over the road (+x), unit radius = arm length
        parts += [stick((0, 0.96, 0), (0.86, 0.995, 0), 0.03, 0.022, c["metal"], 3)] if near else []
        parts.append(box((0.8, 0.975, -0.1), (1.16, 0.99, 0.1), color, 1.0, True))
    else:  # lot light: two heads
        parts += [box((0.12 * s0 - 0.16, 0.975, -0.12), (0.12 * s0 + 0.16, 0.99, 0.12), color, 1.0, True) for s0 in ((-2, 2) if near else (0,))]
    return parts


def shapes(cfg):
    """{type: {near, simple}} -> (pos, nrm, col, glow, idx)."""
    c = cfg["colors"]
    leaf, dark, bark = c["leaf"], c["leaf_dark"], c["bark"]
    s = {"tree": ([stick((0, 0, 0), (0.03, 0.45, 0), 0.07, 0.045, bark, 5), blob((0, 0.64, 0), (0.86, 0.33, 0.86), dark, leaf, 1, 0.4),
                   blob((0.36, 0.52, 0.28), (0.55, 0.22, 0.55), dark, leaf, 0, 1.7), blob((-0.38, 0.56, -0.2), (0.56, 0.24, 0.56), dark, leaf, 0, 2.9)],
                  [blob((0, 0.62, 0), (0.95, 0.38, 0.95), dark, leaf, 0, 0.4)]),
         "palm": ([stick((0, 0, 0), (0.05, 0.93, 0), 0.115, 0.075, bark, 6), stick((0.03, 0.8, 0), (0.05, 0.91, 0), 0.1, 0.2, c["frond_dry"], 6)] + fronds(13, 3, c, 0.2),
                  [stick((0, 0, 0), (0.05, 0.93, 0), 0.12, 0.08, bark, 3)] + fronds(6, 1, c, 0.12)),
         "bush": ([blob((0, 0.45, 0), (1.0, 0.55, 1.0), dark, leaf, 0, 0.9)],) * 2,
         "road_lamp": (lamp(cfg, c["lamp_warm"], True, True), lamp(cfg, c["lamp_warm"], True, False)),
         "lot_lamp": (lamp(cfg, c["lamp_white"], False, True), lamp(cfg, c["lamp_white"], False, False)),
         "roof_unit": ([box((-1, 0, -0.7), (1, 0.86, 0.7), c["unit"]), stick((-0.45, 0.86, 0), (-0.45, 1, 0), 0.42, 0.42, c["unit_dark"], 8, cap=True),
                        stick((0.45, 0.86, 0), (0.45, 1, 0), 0.42, 0.42, c["unit_dark"], 8, cap=True)], [box((-1, 0, -0.7), (1, 0.95, 0.7), c["unit"])])}
    return {k: {"near": merge(a), "simple": merge(b)} for k, (a, b) in s.items()}


def manifest_shapes(cfg):
    """JSON-ready prototypes in the order of cfg types."""
    sh = shapes(cfg)
    pack = lambda m: {"p": np.round(m[0], 4).ravel().tolist(), "n": np.round(m[1], 3).ravel().tolist(),  # noqa: E731
                      "c": np.round(np.concatenate([m[2], m[3][:, None]], 1), 4).ravel().tolist(), "i": [int(x) for x in m[4]]}
    return [{**t, "near": pack(sh[t["name"]]["near"]), "simple": pack(sh[t["name"]]["simple"])} for t in cfg["types"]]
