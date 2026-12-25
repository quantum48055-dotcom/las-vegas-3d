"""Landmarks that are not lathes (loop 19, functions only): open lattice tower, barrel-vault canopy, 1959 welcome sign. All shapes come
from data/landmarks.json specs (lattice / vault / sign); parts name their material, led parts carry (angle, height) fractions."""
import math

import numpy as np


def _boxes(items):
    from geo.landmarks import box_between, merge_parts
    return merge_parts([box_between(a, b, w) for a, b, w in items if np.linalg.norm(np.subtract(b, a)) > 1e-3])


def lattice_parts(lm, base):
    """{part: (pos, uv, idx)} centred on the origin column (cx, cz added by the caller)."""
    s = lm["lattice"]
    bw, cw = s["beam_w"], s["chord_w"]
    beams = []
    corner = lambda q, h, half: np.array([q[0] * half, base + h, q[1] * half])  # noqa: E731
    quad = [(-1, -1), (1, -1), (1, 1), (-1, 1)]

    def cage(h0, a0, h1, a1, centre0=(0, 0), centre1=(0, 0)):
        lo = [corner(q, h0, a0) + [centre0[0], 0, centre0[1]] for q in quad]
        hi = [corner(q, h1, a1) + [centre1[0], 0, centre1[1]] for q in quad]
        for k in range(4):
            n = (k + 1) % 4
            beams.append((lo[k], hi[k], cw))
            beams.append((hi[k], hi[n], bw))
            beams.append((lo[k], hi[n], bw))
            beams.append((lo[n], hi[k], bw))
    for (h0, a0, l0), (h1, a1, l1) in zip(s["levels"], s["levels"][1:]):
        if l0 > 0:  # four separate legs, each its own braced cage
            w1 = l1 if l1 > 0 else a1 / 2
            for q in quad:
                c0, c1 = (a0 - l0 / 2, a1 - w1 / 2)
                cage(h0, l0 / 2, h1, w1 / 2, (q[0] * c0, q[1] * c0), (q[0] * c1, q[1] * c1))
        else:
            n = max(1, int(round((h1 - h0) / (a0 * 1.8))))
            for k in range(n):
                f0, f1 = k / n, (k + 1) / n
                cage(h0 + (h1 - h0) * f0, a0 + (a1 - a0) * f0, h0 + (h1 - h0) * f1, a0 + (a1 - a0) * f1)
    solid = []
    for h, half, t in s["decks"]:
        solid.append((np.array([0, base + h, 0]), np.array([0, base + h + t, 0]), half * 2))
    for (h0, a0), (h1, a1) in zip(s["top"], s["top"][1:]):
        solid.append((np.array([0, base + h0, 0]), np.array([0, base + h1, 0]), (a0 + a1)))
    return {"frame": _boxes(beams), "decks": _boxes(solid)}


def vault_parts(lm, ground):
    """Barrel vault along axis_en: outer shell, LED underside (uv = fraction along, across), columns and ribs. World positions."""
    v = lm["vault"]
    e0, n0, e1, n1 = v["axis_en"]
    a, b = np.array([e0, 0, -n0]), np.array([e1, 0, -n1])
    ln = float(np.linalg.norm(b - a))
    d = (b - a) / ln
    side = np.array([-d[2], 0, d[0]])
    hw, rise = v["width_m"] / 2, v["peak_m"] - v["spring_m"]
    nu, nv = v["bays"] * 4, 18
    gnd = lambda f: float(ground(e0 + (e1 - e0) * f, n0 + (n1 - n0) * f))  # noqa: E731
    base = lambda f: gnd(0.5)  # the vault is level, only the columns follow the street  # noqa: E731

    def sheet(off, flip):
        pos, uv, idx = [], [], []
        for i in range(nu + 1):
            f = i / nu
            for j in range(nv + 1):
                t = math.pi * j / nv
                p = a + d * ln * f + side * math.cos(t) * (hw - off)
                p = p + [0, base(f) + v["spring_m"] + math.sin(t) * (rise - off), 0]
                pos.append(p)
                uv.append([f, j / nv])
        k = nv + 1
        for i in range(nu):
            for j in range(nv):
                q = i * k + j
                tri = [q, q + 1, q + k, q + 1, q + k + 1, q + k]
                idx += tri if not flip else [tri[0], tri[2], tri[1], tri[3], tri[5], tri[4]]
        return np.array(pos), np.array(uv), np.array(idx, np.uint32)
    outer = sheet(0.0, False)
    c = outer[0].mean(0)
    p, i = outer[0], outer[2].reshape(-1, 3)
    n = np.cross(p[i[:, 1]] - p[i[:, 0]], p[i[:, 2]] - p[i[:, 0]])
    if (n[:, 1]).sum() < 0:
        outer = sheet(0.0, True)
        inner = sheet(0.6, False)
    else:
        inner = sheet(0.6, True)
    del c
    frame = []
    for q in range(v["bays"] + 1):
        f = q / v["bays"]
        for s in (-1, 1):
            foot = a + d * ln * f + side * s * (hw - 0.4) + [0, gnd(f), 0]
            frame.append((foot, [foot[0], base(f) + v["spring_m"] + 0.5, foot[2]], v["col_w_m"]))
        inset = 0.6 + 0.45 * v["rib_w_m"]  # ribs stand proud of the light surface, one unbroken arc each
        pts = [a + d * ln * f + side * math.cos(t) * (hw - inset) + [0, base(f) + v["spring_m"] + math.sin(t) * (rise - inset), 0] for t in np.linspace(0, math.pi, 21)]
        frame += [(x, y, v["rib_w_m"]) for x, y in zip(pts, pts[1:])]
    return {"shell": outer, "screen": inner, "frame": _boxes(frame)}


def sign_parts(lm, base):
    """Roadside sign: stretched-diamond panel with a bulb rim between two posts, eight-pointed star on top. Local x = panel width."""
    h, w = lm["height_m"], lm["sign"]["width_m"]
    y0, y1 = base + 2.1, base + h - 1.55
    ym, hh = (y0 + y1) / 2, (y1 - y0) / 2
    t = np.linspace(0, 2 * math.pi, 48, endpoint=False)  # stretched diamond with round shoulders (superellipse, exponent 1.45)
    oval = lambda f: [(f * w / 2 * math.copysign(abs(math.cos(q)) ** (2 / 1.45), math.cos(q)),  # noqa: E731
                       f * hh * math.copysign(abs(math.sin(q)) ** (2 / 1.45), math.sin(q))) for q in t]
    out = oval(1.0)

    def face(shape, depth, dx=0.0, dy=0.0):
        pos, uv, idx = [], [], []
        for z in (depth, -depth):
            k0 = len(pos)
            pos.append([dx, ym + dy, z])
            uv.append([0, 0])
            pos += [[dx + x, ym + dy + y, z] for x, y in shape]
            uv += [[x, y] for x, y in shape]
            for q in range(len(shape)):
                p1, p2 = k0 + 1 + q, k0 + 1 + (q + 1) % len(shape)
                idx += [k0, p1, p2] if z > 0 else [k0, p2, p1]
        return np.array(pos, float), np.array(uv, float), np.array(idx, np.uint32)
    from geo.landmarks import merge_parts
    disc = [(0.36 * math.cos(q), 0.36 * math.sin(q)) for q in t[::4]]
    panel = face(out, 0.16)
    band = face(oval(0.86), 0.19)  # painted inner field; plain colour, no lettering (G4)
    discs = merge_parts([face(disc, 0.24, dx=(k - 3) * w * 0.105, dy=hh * 0.42) for k in range(7)])  # seven blank discs of the 1959 shape
    per = []
    ring = np.array(out + out[:1])
    seg = np.linalg.norm(np.diff(ring, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    for q in np.arange(0, s[-1], 0.38):  # bulbs along the rim
        x, y = np.interp(q, s, ring[:, 0]), np.interp(q, s, ring[:, 1])
        per.append((np.array([x, ym + y - 0.07, 0.0]), np.array([x, ym + y + 0.07, 0.0]), 0.44))
    edge = [(np.array([*a, 0.0]) + [0, ym, 0], np.array([*b, 0.0]) + [0, ym, 0], 0.36) for a, b in zip(ring[:-1], ring[1:])]
    rim = [(p, q, 0.16) for a, b, _ in per for p, q in ((a + [0, 0, 0.2], b + [0, 0, 0.2]), (a - [0, 0, 0.2], b - [0, 0, 0.2]))]
    posts = [(np.array([x, base, 0.0]), np.array([x, base + h - 1.3, 0.0]), 0.28) for x in (-w * 0.30, w * 0.30)]
    c = np.array([-w * 0.30, base + h - 0.75, 0.0])
    star = [(c, c + (0.75 if k % 2 == 0 else 0.45) * np.array([math.cos(k * math.pi / 4), math.sin(k * math.pi / 4), 0]), 0.16) for k in range(8)]
    return {"posts": _boxes(posts), "panel": panel, "band": band, "discs": discs, "edge": _boxes(edge), "rim": _boxes(rim), "star": _boxes(star)}


def special_parts(lm, e, n, base, ground):
    """{part: (pos, uv, idx)} in scene axes for a lattice / vault / sign landmark."""
    if "vault" in lm:
        return vault_parts(lm, ground)
    parts = lattice_parts(lm, base) if "lattice" in lm else sign_parts(lm, base)
    yaw = math.radians(lm.get("sign", {}).get("yaw_deg", 0.0))
    c, s = math.cos(yaw), math.sin(yaw)
    out = {}
    for k, (pos, uv, idx) in parts.items():
        x, z = pos[:, 0].copy(), pos[:, 2].copy()
        pos = np.stack([e + x * c + z * s, pos[:, 1], -n - x * s + z * c], 1)
        out[k] = (pos, uv, idx)
    return out
