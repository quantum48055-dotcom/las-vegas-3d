"""Neon on the towers (loop 26, functions only): light ribbons along roof edges and tower corners, one program and colour per building.
TEXCOORD_0 = (metres along the ribbon, 0..1 across), COLOR_0 = (linear RGB, program / 2)."""
import math

import numpy as np

from geo.export import mesh_primitive
from geo.project import load_json


def rand(seed, salt):
    v = math.sin(seed * 517.3 + salt * 12.9898) * 43758.5453
    return v - math.floor(v)


def choose(b, c):
    """(colour, program, corners too) or None when the building stays dark."""
    if b["type"] not in ("resort", "office") or b["h"] < c["min_h_m"] or rand(b["gseed"], 1) < c["dark_share"] * (1.8 if b["type"] == "office" else 1.0):
        return None
    p, prog = rand(b["gseed"], 2), 0
    while prog < 2 and p > c["program_share"][prog]:
        p -= c["program_share"][prog]
        prog += 1
    return c["colors"][int(rand(b["gseed"], 3) * len(c["colors"]))], prog, rand(b["gseed"], 4) < c["corner_share"]


def wash_of(b, c):
    return c["wash_pool"][int(rand(b["gseed"], 5) * len(c["wash_pool"]))] if b["type"] in ("resort", "office") and b["h"] >= 20 else 0


def neon_primitive(blds, material):
    c = load_json("data/neon.json")
    P, U, C, k = [], [], [], 0
    N = []
    for b in blds:
        look = choose(b, c)
        if not look:
            continue
        col, prog, corners = look
        ring = np.asarray(b["rings"][0], float)
        area = 0.5 * float(np.sum(ring[:, 0] * np.roll(ring[:, 1], -1) - np.roll(ring[:, 0], -1) * ring[:, 1]))
        ring = ring if area > 0 else ring[::-1]
        top, base = b["z0"] + b["h"], b["z0"]
        nxt = np.roll(ring, -1, 0)
        d = nxt - ring
        ln = np.hypot(d[:, 0], d[:, 1])
        n = np.stack([d[:, 1], -d[:, 0]], 1) / np.maximum(ln, 1e-6)[:, None]
        s = np.concatenate([[0], np.cumsum(ln)])
        for q in np.flatnonzero(ln > 1.0):
            a, e = ring[q] + n[q] * c["offset_m"], nxt[q] + n[q] * c["offset_m"]
            y0, y1 = top - c["ribbon_m"], top + 0.05
            P.append([(a[0], y0, -a[1]), (e[0], y0, -e[1]), (e[0], y1, -e[1]), (a[0], y1, -a[1])])
            U.append([(s[q], 0), (s[q + 1], 0), (s[q + 1], 1), (s[q], 1)])
            N.append((n[q][0], 0, -n[q][1]))
            C.append((*col, prog / 2))
        if not corners:
            continue
        for q in range(len(ring)):
            r = q - 1
            if ln[q] < 7 or ln[r] < 7 or n[r] @ n[q] > 0.6 or n[r][0] * n[q][1] - n[r][1] * n[q][0] <= 0:
                continue
            m = (n[r] + n[q]) / np.linalg.norm(n[r] + n[q])
            t, o = np.array([-m[1], m[0]]) * c["corner_m"] / 2, ring[q] + m * (c["offset_m"] + 0.15)
            lo, hi, h = base + min(12.0, b["h"] * 0.2), top - c["ribbon_m"], b["h"]
            P.append([((o - t)[0], lo, -(o - t)[1]), ((o + t)[0], lo, -(o + t)[1]), ((o + t)[0], hi, -(o + t)[1]), ((o - t)[0], hi, -(o - t)[1])])
            U.append([(0, 0), (0, 1), (h, 1), (h, 0)])
            N.append((m[0], 0, -m[1]))
            C.append((*col, prog / 2))
    if not P:
        return None
    k = len(P)
    idx = (np.arange(k)[:, None] * 4 + np.array([0, 1, 2, 0, 2, 3])).ravel()
    return mesh_primitive(np.array(P).reshape(-1, 3), idx, normals=np.repeat(np.array(N), 4, 0), uvs=np.array(U, float).reshape(-1, 2), colors=np.repeat(np.array(C), 4, 0), material=material)
