"""Landmark massing from data/landmarks.json (functions only).

A landmark with a "profile" is lathed: rows [h_m, radius_m, lobe, part]. lobe > 0 gives a three-lobed
section r(t) = r * (1 - lobe * (1 - cos 3t) / 2). Optional "segments" (default 48) and "rotation_deg" make
square sections (segments 4, rotation 45 -> axis-aligned sides, radius = corner distance); sections with
<= 8 segments are flat-shaded. A landmark with a "wheel" spec (observation wheel) is built by wheel_meshes:
rim torus, hub, cable spokes, spherical cabins and an A-frame support, all from data. Each run of rows with the same part becomes one
primitive whose material is parts[part].material (landmarks.json "materials"). Facade parts carry the facade convention:
TEXCOORD_0 = (perimeter metres, height metres), COLOR_0 = (seed, facade_type / 255, 0, 1).
"""
import math
from itertools import groupby

import numpy as np

from geo.export import byte_exact, mesh_primitive
from geo.project import load_json, lonlat_to_local
from geo.terrain import ground_y, vertex_normals

SEGMENTS = 48


def landmark_local(lm):
    return lonlat_to_local(lm["lon"], lm["lat"])


SPECS = ("profile", "wheel", "lattice", "vault", "sign")


def is_built(lm):
    return any(k in lm for k in SPECS)


def anchor(lm):
    """Local (east, north) of a landmark: its published point, or the middle of a measured axis (vault)."""
    if "vault" in lm:
        a = lm["vault"]["axis_en"]
        return (a[0] + a[2]) / 2, (a[1] + a[3]) / 2
    return landmark_local(lm)


def landmarks_in_tile(tile):
    cx, cn = tile["center_en"]
    s = tile["size_m"] / 2.0
    out = []
    for lm in load_json("data/landmarks.json")["landmarks"]:
        if not is_built(lm):
            continue
        e, n = anchor(lm)
        if cx - s <= e < cx + s and cn - s <= n < cn + s:
            out.append(lm)
    return out


def ring(cx, cz, y, r, lobe, segments=SEGMENTS, rot=0.0):
    t = np.linspace(0.0, 2.0 * math.pi, segments + 1) + rot  # seam vertex duplicated for UVs
    rr = r * (1.0 - lobe * (1.0 - np.cos(3.0 * t)) / 2.0)
    pts = np.stack([cx + rr * np.cos(t), np.full_like(t, y), cz - rr * np.sin(t)], 1)
    u = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    return pts, u


def flatten(pos, uv, idx):
    """Unshare vertices so smooth vertex normals become per-face (hard edges)."""
    idx = np.asarray(idx, np.uint32)
    return pos[idx], uv[idx], np.arange(len(idx), dtype=np.uint32)


def drop_degenerate(pos, uv, idx, eps=1e-9):
    """Remove zero-area triangles (lathe caps over r = 0, sphere poles) and the vertices only they used,
    so every shipped normal is unit length (glTF validator)."""
    pos, uv = np.asarray(pos, float), np.asarray(uv, float)
    tri = np.asarray(idx, np.int64).reshape(-1, 3)
    area = np.linalg.norm(np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]]), axis=1)
    tri = tri[area > eps]
    used = np.unique(tri)
    remap = np.full(len(pos), -1, np.int64)
    remap[used] = np.arange(len(used))
    return pos[used], uv[used], remap[tri].astype(np.uint32).ravel()


def facade_perimeter(cx, cz, rows, segments, rot, bay_w):
    """Loop 11 (#36): one u span for every ring of a smooth facade part, the largest ring's perimeter snapped to
    whole bays, so window columns stay vertical where the radius changes (no per-ring bay count)."""
    longest = max(ring(cx, cz, 0.0, r, lobe, segments, rot)[1][-1] for _, r, lobe in rows)
    return max(1, round(longest / bay_w)) * bay_w


def planar_face_u(pos, cx, cz, rows, segments, rot, bay_w):
    """Loop 12 (#40): u for flat lathe faces (unshared triangles from flatten). Each triangle belongs to the face of
    its centroid angle; u = face start + distance along that face's base edge (widest ring), each edge snapped to whole
    bays, so window columns stay vertical in the face plane instead of fanning to an r = 0 apex."""
    widest = max(rows, key=lambda row: row[1])
    base, _ = ring(cx, cz, 0.0, widest[1], widest[2], segments, rot)
    edges = base[1:] - base[:-1]
    lengths = np.linalg.norm(edges[:, [0, 2]], axis=1)
    snapped = np.maximum(1, np.round(lengths / bay_w)) * bay_w
    start = np.concatenate([[0.0], np.cumsum(snapped)[:-1]])
    dirs = edges[:, [0, 2]] / np.maximum(lengths, 1e-9)[:, None]
    tri = pos.reshape(-1, 3, 3)
    cen = tri.mean(axis=1)
    ang = np.mod(np.arctan2(-(cen[:, 2] - cz), cen[:, 0] - cx) - rot, 2.0 * math.pi)
    face = np.minimum((ang / (2.0 * math.pi / segments)).astype(int), segments - 1)
    rel = tri[:, :, [0, 2]] - base[face][:, None, :][:, :, [0, 2]]
    along = np.einsum("tvk,tk->tv", rel, dirs[face])
    return (start[face][:, None] + along * (snapped / lengths)[face][:, None]).ravel()


def lathe(cx, cz, base_y, rows, cap=True, segments=SEGMENTS, rot=0.0, u_span=None, face_bay=None):
    """rows: [[h, r, lobe], ...] bottom to top. Returns positions, uvs, indices (CCW outward).
    u_span: when set, u = (arc fraction of the ring) * u_span on every ring instead of the ring's own arc length.
    face_bay: flat lathes (segments <= 8) only; when set, u is planar per face (planar_face_u) in whole bays."""
    k = segments + 1
    pos, uv = [], []
    for h, r, lobe in rows:
        pts, u = ring(cx, cz, base_y + h, r, lobe, segments, rot)
        if u_span is not None:
            u = u / u[-1] * u_span if u[-1] > 0 else np.linspace(0.0, u_span, len(u))
        pos.append(pts)
        uv.append(np.stack([u, np.full_like(u, h)], 1))
    pos, uv = np.concatenate(pos), np.concatenate(uv)
    idx = []
    for j in range(len(rows) - 1):
        for i in range(segments):
            a, b = j * k + i, j * k + i + 1
            c, d = a + k, b + k
            idx += [a, b, c, b, d, c]  # t runs counter-clockwise seen from above -> outward faces
    if cap:
        top = len(pos)
        h_top = rows[-1][0]
        pos = np.vstack([pos, [[cx, base_y + h_top, cz]]])
        uv = np.vstack([uv, [[0.0, h_top]]])
        j = len(rows) - 1
        for i in range(segments):
            idx += [j * k + i, j * k + i + 1, top]
    if segments <= 8:
        pos, uv, idx = flatten(pos, uv, idx)
        if face_bay is not None:
            uv = uv.copy()
            uv[:, 0] = planar_face_u(pos, cx, cz, rows, segments, rot, face_bay)
        return pos, uv, idx
    return pos, uv, np.asarray(idx, np.uint32)


def landmark_meshes(lm, material_index, seed):
    """Return (meshes, info) for one profiled landmark. material_index: material name -> glTF material id."""
    if "wheel" in lm:
        return wheel_meshes(lm, material_index)
    e, n = anchor(lm)
    base = float(ground_y(e, n))
    if "profile" not in lm:
        from geo.landmark_parts import special_parts
        meshes = []
        for part, (pos, uv, idx) in special_parts(lm, e, n, base, ground_y).items():
            pos, uv, idx = drop_degenerate(pos, uv, idx)
            meshes.append((f"{lm['id']}__{part}", [mesh_primitive(pos, idx, normals=vertex_normals(pos, idx), uvs=uv,
                                                                  material=material_index[lm["parts"][part]["material"]])]))
        return meshes, {"id": lm["id"], "base_y": round(base, 3), "height_m": lm["height_m"]}
    cx, cz = e, -n
    segs, rot = int(lm.get("segments", SEGMENTS)), math.radians(lm.get("rotation_deg", 0.0))
    prof = lm["profile"]
    groups = [(part, [r[:3] for r in rows]) for part, rows in groupby(prof, key=lambda r: r[3])]
    meshes = []
    bay_w = load_json("data/facade.json")["bay_w_m"]
    for gi, (part, rows) in enumerate(groups):
        spec = lm["parts"][part]
        u_span = face_bay = None
        if spec.get("facade_type") is not None and segs > 8:  # smooth facade parts: one u span per part (#36)
            u_span = facade_perimeter(cx, cz, rows, segs, rot, bay_w)
        elif spec.get("facade_type") is not None:  # flat facade parts: planar u per face (#40)
            face_bay = bay_w
        if spec.get("led"):  # LED parts (loop 13, #2): u = angle fraction 0..1, v = height fraction 0..1 (data/led.json)
            u_span = 1.0
        pos, uv, idx = drop_degenerate(*lathe(cx, cz, base, rows, cap=gi == len(groups) - 1, segments=segs, rot=rot,
                                              u_span=u_span, face_bay=face_bay))
        if spec.get("led"):
            uv = uv.copy()
            uv[:, 1] = uv[:, 1] / float(lm["height_m"])
        colors = None
        if spec.get("facade_type") is not None:
            colors = np.tile([byte_exact(seed), spec["facade_type"] / 255.0, 0.0, 1.0], (len(pos), 1))
        prim = mesh_primitive(pos, idx, normals=vertex_normals(pos, idx), uvs=uv, colors=colors,
                              material=material_index[spec["material"]])
        meshes.append((f"{lm['id']}__{part}", [prim]))
    info = {"id": lm["id"], "base_y": round(base, 3), "height_m": lm["height_m"]}
    return meshes, info


def box_between(p0, p1, w, up_hint=(0.0, 1.0, 0.0)):
    """Square-section beam of width w from p0 to p1 (scene axes). Flat-shaded; returns pos, uv, idx."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    ax = p1 - p0
    ln = float(np.linalg.norm(ax))
    ax /= ln
    hint = np.asarray(up_hint, float)
    if abs(float(ax @ hint)) > 0.95:
        hint = np.array([1.0, 0.0, 0.0])
    s1 = np.cross(ax, hint)
    s1 /= np.linalg.norm(s1)
    s2 = np.cross(s1, ax)
    h = w / 2.0
    corners = [(-h, -h), (h, -h), (h, h), (-h, h)]
    ring0 = [p0 + a * s1 + b * s2 for a, b in corners]
    ring1 = [p1 + a * s1 + b * s2 for a, b in corners]
    pos = np.array(ring0 + ring1)
    uv = np.array([[i * w, 0.0] for i in range(4)] + [[i * w, ln] for i in range(4)])
    idx = []
    for i in range(4):
        a, b = i, (i + 1) % 4
        idx += [a, b + 4, b, a, a + 4, b + 4]
    idx += [0, 1, 2, 0, 2, 3, 4, 6, 5, 4, 7, 6]
    return flatten(pos, uv, idx)


def uv_sphere(c, r, rows=6, segments=12):
    """Small sphere (cabins). Returns pos, uv, idx."""
    c = np.asarray(c, float)
    pos, uv = [], []
    for j in range(rows + 1):
        a = math.pi * j / rows
        for i in range(segments + 1):
            t = 2.0 * math.pi * i / segments
            pos.append(c + r * np.array([math.sin(a) * math.cos(t), -math.cos(a), -math.sin(a) * math.sin(t)]))
            uv.append([r * t, r * a])
    k = segments + 1
    idx = []
    for j in range(rows):
        for i in range(segments):
            a0, b0 = j * k + i, j * k + i + 1
            idx += [a0, b0, a0 + k, b0, b0 + k, a0 + k]
    return np.array(pos), np.array(uv), np.asarray(idx, np.uint32)


def merge_parts(parts):
    """Concatenate (pos, uv, idx) tuples into one indexed mesh."""
    pos, uv, idx, off = [], [], [], 0
    for p, u, i in parts:
        pos.append(p)
        uv.append(u)
        idx.append(np.asarray(i, np.uint32) + off)
        off += len(p)
    return np.concatenate(pos), np.concatenate(uv), np.concatenate(idx)


def wheel_frame(lm):
    """Hub centre (scene axes), in-plane horizontal unit d, axle unit a, rim radius, cabin radius."""
    w = lm["wheel"]
    e, n = landmark_local(lm)
    base = float(ground_y(e, n))
    yaw = math.radians(w["plane_yaw_deg"])  # direction of the wheel plane, degrees from east toward north
    d = np.array([math.cos(yaw), 0.0, -math.sin(yaw)])
    a = np.array([math.sin(yaw), 0.0, math.cos(yaw)])
    outer = lm["diameter_m"] / 2.0  # diameter to the outside of the cabins
    hub = np.array([e, base + lm["height_m"] - outer, -n])
    rim = outer - 2.0 * w["cabin_radius_m"] - w["cabin_gap_m"]
    return hub, d, a, rim, w["cabin_radius_m"], base


def wheel_meshes(lm, material_index):
    """Observation wheel massing: rim torus, hub, spokes, cabins, one-sided A-frame legs."""
    w = lm["wheel"]
    hub, d, a, R, cr, base = wheel_frame(lm)
    up = np.array([0.0, 1.0, 0.0])
    tube, nseg, ntube = w["rim_tube_m"], 96, 8
    rim_pos, rim_uv = [], []
    for i in range(nseg + 1):
        th = 2.0 * math.pi * i / nseg
        radial = math.cos(th) * d + math.sin(th) * up
        for j in range(ntube + 1):
            ph = 2.0 * math.pi * j / ntube
            rim_pos.append(hub + (R + tube * math.cos(ph)) * radial + tube * math.sin(ph) * a)
            rim_uv.append([R * th, tube * ph])
    k = ntube + 1
    rim_idx = []
    for i in range(nseg):
        for j in range(ntube):
            p, q = i * k + j, (i + 1) * k + j
            rim_idx += [p, q, p + 1, q, q + 1, p + 1]
    structure = [(np.array(rim_pos), np.array(rim_uv), np.asarray(rim_idx, np.uint32))]
    hl = w["hub_length_m"] / 2.0
    structure.append(box_between(hub - hl * a, hub + hl * a, w["hub_radius_m"] * 2.0))
    n_cab = lm["cabins"]
    cabins = []
    for i in range(n_cab):
        th = 2.0 * math.pi * (i + 0.5) / n_cab
        radial = math.cos(th) * d + math.sin(th) * up
        for side in (-1.0, 1.0):  # cable spokes from both hub ends converge on the rim
            structure.append(box_between(hub + side * hl * a + w["hub_radius_m"] * radial,
                                         hub + (R - tube) * radial, w["spoke_w_m"]))
        cabins.append(uv_sphere(hub + (R + tube + w["cabin_gap_m"] + cr - tube) * radial, cr))
    for s in (-1.0, 1.0):  # A-frame legs on one side of the wheel, from the ground to the hub end
        foot = hub + s * w["leg_spread_m"] * d - w["leg_offset_m"] * a
        foot[1] = base
        structure.append(box_between(foot, hub - hl * a, w["leg_w_m"]))
    meshes = []
    led = []
    lt = w.get("led_tube_m")
    if lt:  # thin LED tubes on both faces of the rim: uv = (angle fraction, 0.5) for data/led.json
        for s in (-1.0, 1.0):
            pos, uv, idx = [], [], []
            for i in range(nseg + 1):
                th = 2.0 * math.pi * i / nseg
                radial = math.cos(th) * d + math.sin(th) * up
                for j in range(7):
                    ph = 2.0 * math.pi * j / 6
                    pos.append(hub + (R + lt * 0.5 * math.cos(ph)) * radial + (s * tube + lt * 0.5 * math.sin(ph)) * a)
                    uv.append([i / nseg, 0.5])
            for i in range(nseg):
                for j in range(6):
                    p, q = i * 7 + j, (i + 1) * 7 + j
                    idx += [p, q, p + 1, q, q + 1, p + 1]
            led.append((np.array(pos), np.array(uv), np.asarray(idx, np.uint32)))
    for part, items in (("structure", structure), ("cabins", cabins), *((("rim_led", led),) if led else ())):
        pos, uv, idx = drop_degenerate(*merge_parts(items))
        spec = lm["parts"][part]
        prim = mesh_primitive(pos, idx, normals=vertex_normals(pos, idx), uvs=uv,
                              material=material_index[spec["material"]])
        meshes.append((f"{lm['id']}__{part}", [prim]))
    return meshes, {"id": lm["id"], "base_y": round(base, 3), "height_m": lm["height_m"]}
