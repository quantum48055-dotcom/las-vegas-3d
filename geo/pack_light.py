"""Blender's baked light (blender/bake_light.py, build/light/*.npz) -> the pictures the WebGPU viewer reads: webgpu/light/ (functions only).

ground_<state>.webp  one 252 x 252 sheet per 500 m cell (2 m per element + 1 element of the neighbours all round), denoised
volume_<state>.webp  72 slices (6 directions x 12 heights) of 12 x 12 bricks of 21 x 21 nodes
floors.webp          ground height under every node, 16 bits in two channels (lossless)
light.json           which cell has which sheet, value ranges, the formula height -> slice

Values are stored as cube roots of value / peak: 8 bits then hold a dark roof and a street under neon alike. Run: python3 -m geo.pack_light [--partial]"""
import glob
import json
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from geo.project import ROOT

SRC, OUT = os.path.join(ROOT, "build", "light"), os.path.join(ROOT, "webgpu", "light")
STATES = ("day", "golden", "night")
LEVELS_M = (1.2, 4.5, 9, 15, 24, 36, 52, 74, 102, 140, 200, 300)
PX, NODES, ACROSS = 250, 21, 12


def blocks_of(state):
    return {tuple(map(tuple, d["cells"])): d for d in (np.load(p) for p in sorted(glob.glob(os.path.join(SRC, f"{state}_*.npz"))) if ".part" not in p)}


def denoise(img):
    """Intel's denoiser through Blender's compositor on a linear float picture (rows x columns x 3)."""
    import bpy
    h, w = img.shape[:2]
    s = bpy.data.scenes.new("denoise")
    src = bpy.data.images.new("noisy", w, h, float_buffer=True)
    src.colorspace_settings.name = "Non-Color"
    src.pixels.foreach_set(np.concatenate([img, np.ones((h, w, 1))], -1).astype(np.float32).ravel())
    src.update()
    s.collection.objects.link(cam := bpy.data.objects.new("cam", bpy.data.cameras.new("cam")))
    s.camera, s.render.engine, s.cycles.samples, s.cycles.device = cam, "CYCLES", 1, "CPU"
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = w, h, 100
    s.render.use_compositing, s.render.compositor_device = True, "CPU"
    tree = bpy.data.node_groups.new("denoise", "CompositorNodeTree")
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    a, d, o = tree.nodes.new("CompositorNodeImage"), tree.nodes.new("CompositorNodeDenoise"), tree.nodes.new("NodeGroupOutput")
    a.image = src
    tree.links.new(a.outputs["Image"], d.inputs["Image"])
    tree.links.new(d.outputs["Image"], o.inputs[0])
    s.compositing_node_group = tree
    s.view_settings.view_transform = "Raw"
    s.render.image_settings.file_format, s.render.image_settings.color_mode, s.render.image_settings.color_depth = "OPEN_EXR", "RGB", "32"
    s.render.filepath = path = os.path.join(SRC, "denoised.exr")
    bpy.ops.render.render(write_still=True, scene=s.name)
    back = bpy.data.images.load(path)
    back.colorspace_settings.name = "Non-Color"
    out = np.empty(w * h * 4, np.float32)
    back.pixels.foreach_get(out)
    for i in (src, back):
        bpy.data.images.remove(i)
    bpy.data.scenes.remove(s)
    os.remove(path)
    return out.reshape(h, w, 4)[..., :3]


def ground_raster(blocks, box):
    """All blocks on one raster of the corridor, NaN where nothing is baked; every block denoised on its own."""
    w, s, e, n = box
    r = np.full(((n - s) // 2, (e - w) // 2, 3), np.nan, np.float32)
    for d in blocks.values():
        b, g = d["box"], d["ground"].astype(np.float32)
        hole = g[..., 3] <= 0
        rgb = np.clip(g[..., :3], 0, 6)
        if hole.any():
            near = ndi.distance_transform_edt(hole, return_distances=False, return_indices=True)
            rgb = rgb[near[0], near[1]]
        rgb = denoise(rgb)
        part = r[(b[1] - s) // 2:(b[3] - s) // 2, (b[0] - w) // 2:(b[2] - w) // 2]
        rgb = np.maximum(rgb, 0)
        for i, j in d["cells"]:  # a block's rectangle can hold cells of no tile
            y, x = (j * 500 - b[1]) // 2, (i * 500 - b[0]) // 2
            part[y:y + PX, x:x + PX] = rgb[y:y + PX, x:x + PX]
    return r


def sheets(raster, cells, box):
    """One sheet per cell with a border of one element from next door (or its own edge where nothing lies next door)."""
    pad = np.pad(raster, ((1, 1), (1, 1), (0, 0)), constant_values=np.nan)
    out = []
    for i, j in cells:
        y, x = (j * 500 - box[1]) // 2, (i * 500 - box[0]) // 2
        q = pad[y:y + PX + 2, x:x + PX + 2].copy()
        bad = np.isnan(q[..., 0])
        near = ndi.distance_transform_edt(bad, return_distances=False, return_indices=True)
        out.append(q[near[0], near[1]])
    return np.stack(out)


def fill_inside(v, inside):
    """Nodes that stand inside a building take the light of the nearest free ones: rows x columns x levels x 6 x 3."""
    free = ~inside
    total, weight = v * free[..., None, None], free.astype(np.float32)
    k = np.array([[0.35, 0.7, 0.35], [0.7, 0, 0.7], [0.35, 0.7, 0.35]], np.float32)[:, :, None]
    for _ in range(12):
        if weight.min() > 0:
            break
        s = ndi.convolve(total, k[..., None, None], mode="constant")
        w = ndi.convolve(weight, k, mode="constant")
        new = (weight == 0) & (w > 0)
        total[new], weight[new] = (s / np.maximum(w, 1e-9)[..., None, None])[new], 1.0
    top = weight == 0
    total[top] = np.median(v, (0, 1), keepdims=True).repeat(v.shape[0], 0).repeat(v.shape[1], 1)[top]
    soft = np.array([[0.05, 0.1, 0.05], [0.1, 0.4, 0.1], [0.05, 0.1, 0.05]], np.float32)[:, :, None]  # takes the last grain out
    return ndi.convolve(total, soft[..., None, None], mode="nearest")


def bricks(blocks, cells):
    vol, floor, at = np.zeros((len(cells), NODES, NODES, len(LEVELS_M), 6, 3), np.float32), np.zeros((len(cells), NODES, NODES), np.float32), {c: k for k, c in enumerate(cells)}
    for d in blocks.values():
        v = fill_inside(np.clip(d["volume"].astype(np.float32), 0, 6), d["inside"])
        for i, j in d["cells"]:
            y, x = int((j * 500 - d["box"][1]) // 25), int((i * 500 - d["box"][0]) // 25)
            k = at[(int(i), int(j))]
            vol[k], floor[k] = v[y:y + NODES, x:x + NODES], d["ground_y"][y:y + NODES, x:x + NODES]
    return vol, floor


def grid_picture(a, across):
    """n x h x w x 3 tiles -> one picture, `across` to a row."""
    n, h, w, _ = a.shape
    rows = -(-n // across)
    out = np.zeros((rows * h, across * w, 3), a.dtype)
    for k in range(n):
        out[k // across * h:(k // across + 1) * h, k % across * w:(k % across + 1) * w] = a[k]
    return out


def store(name, a, peak, quality):
    b = np.round(np.cbrt(np.clip(a / peak, 0, 1)) * 255).astype(np.uint8)
    path = os.path.join(OUT, name)
    Image.fromarray(b).save(path, quality=quality, method=4)
    return {"url": "light/" + name, "peak": round(float(peak), 5), "bytes": os.path.getsize(path)}


def level_formula():
    """Slice number as a polynomial in log2(height + c), fitted to LEVELS_M."""
    h = np.concatenate([np.linspace(a, b, 24) for a, b in zip(LEVELS_M, LEVELS_M[1:])])
    want, best = np.interp(h, LEVELS_M, np.arange(len(LEVELS_M))), None
    for c in np.arange(0.5, 40, 0.5):
        p = np.polynomial.polynomial.polyfit(np.log2(h + c), want, 4)
        err = np.abs(np.polynomial.polynomial.polyval(np.log2(h + c), p) - want).max()
        if best is None or err < best[0]:
            best = (err, c, p)
    return {"n": len(LEVELS_M), "c": float(best[1]), "poly": [round(float(v), 7) for v in best[2]], "max_error": round(float(best[0]), 3)}


def main():
    partial = "--partial" in sys.argv
    os.makedirs(OUT, exist_ok=True)
    got = {s: blocks_of(s) for s in STATES}
    keys = set(got["night"]) if partial else set.intersection(*(set(g) for g in got.values()))
    man = json.load(open(os.path.join(ROOT, "web", "tiles", "manifest.json")))
    hero = sorted({tuple(int(v) for v in q.split("_")) for t in man["tiles"] if t["kind"] == "hero" for q in t["cells"]})
    cells = sorted(tuple(int(v) for v in c) for k in keys for c in k)
    if not partial and cells != hero:
        raise SystemExit(f"baked light is missing for {len(set(hero) - set(cells))} cells: run blender/bake_light.py first")
    a = np.array(cells)
    box = (int(a[:, 0].min() * 500), int(a[:, 1].min() * 500), int((a[:, 0].max() + 1) * 500), int((a[:, 1].max() + 1) * 500))
    info = {"cells": cells, "levels": level_formula(), "ground_across": ACROSS, "states": []}
    for s in STATES:
        blocks = {k: (got[s].get(k) or got["night"][k]) if partial else got[s][k] for k in keys}
        sh = sheets(ground_raster(blocks, box), cells, box)
        vol, floor = bricks(blocks, cells)
        z = np.zeros((72, ACROSS * NODES, ACROSS * NODES, 3), np.float32)
        for f in range(6):
            for l in range(12):
                g = grid_picture(vol[:, :, :, l, f], ACROSS)
                z[f * 12 + l, :g.shape[0]] = g
        info["states"].append({"id": s, "ground": store(f"ground_{s}.webp", grid_picture(sh, ACROSS), np.percentile(sh, 99.97), 82),
                               "volume": store(f"volume_{s}.webp", grid_picture(z, 9), np.percentile(z, 99.99), 90)})
        print(json.dumps(info["states"][-1]), flush=True)
    low, step = float(floor.min()), float(np.ptp(floor)) / 65535
    v = np.round((floor - low) / step).astype(np.uint16).reshape(-1, NODES)
    Image.fromarray(np.stack([v >> 8, v & 255, v * 0], -1).astype(np.uint8)).save(os.path.join(OUT, "floors.webp"), lossless=True, exact=True)
    info["floors"] = {"url": "light/floors.webp", "low_m": round(low, 4), "step_m": step}
    old = os.path.join(OUT, "light.json")
    if os.path.exists(old) and "mirrors" in (prev := json.load(open(old))):
        info["mirrors"] = prev["mirrors"]
    json.dump(info, open(old, "w"))
    print("LIGHT_OK", len(cells), "cells", info["levels"])


if __name__ == "__main__":
    main()
