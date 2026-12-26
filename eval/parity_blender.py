"""Facade parity, Blender side: render the LV_Facade node group on a UV-in-metres plane and
compare per pixel with eval/facade_ref.py. Prints PARITY_JSON {...}. Run with pip bpy or blender -b -P."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "blender"))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
import numpy as np  # noqa: E402

from common import load_json, reset_scene  # noqa: E402
from facade_nodes import build_facade_group  # noqa: E402
from facade_ref import dye_ref, facade_ref  # noqa: E402

W_M, H_M, PX_PER_M = 30.0, 35.0, 4  # 120 x 140 px
SEED = 0.37
ST = (0.7, 0.35, 3.0, 0.6)  # open, blank, mull, shop share (loops 18, 27, 31)
OCC = load_json("data/lighting.json")["presets"]["night"]["window_occupancy"]  # loop 10: from the night preset


def make_plane(scene, group):
    mesh = bpy.data.meshes.new("parity")
    mesh.from_pydata([(0, 0, 0), (W_M, 0, 0), (W_M, H_M, 0), (0, H_M, 0)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new("parity", mesh)
    scene.collection.objects.link(ob)
    mat = bpy.data.materials.new("parity")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    grp = nt.nodes.new("ShaderNodeGroup")
    grp.node_tree = group
    grp.inputs["Seed"].default_value = SEED
    grp.inputs["Occupancy"].default_value = OCC
    grp.inputs["Open"].default_value, grp.inputs["Blank"].default_value, grp.inputs["Mull"].default_value, grp.inputs["Shop"].default_value = ST
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    emit = nt.nodes.new("ShaderNodeEmission")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(geo.outputs["Position"], sep.inputs[0])
    nt.links.new(sep.outputs[0], grp.inputs["U"])
    nt.links.new(sep.outputs[1], grp.inputs["V"])
    nt.links.new(grp.outputs["Window"], comb.inputs[0])
    nt.links.new(grp.outputs["Lit"], comb.inputs[1])
    nt.links.new(grp.outputs["Cool"], comb.inputs[2])
    nt.links.new(comb.outputs[0], emit.inputs[0])
    nt.links.new(emit.outputs[0], out.inputs[0])
    mesh.materials.append(mat)


def picture(path):
    """Render the scene and read it back (rows from the bottom)."""
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    bpy.data.images.remove(img)
    return px


def main():
    scene = reset_scene()
    p = load_json("data/facade.json")
    make_plane(scene, build_facade_group(p))
    cam = bpy.data.cameras.new("c")
    cam.type = "ORTHO"
    cam.ortho_scale = max(W_M, H_M)
    ob = bpy.data.objects.new("c", cam)
    scene.collection.objects.link(ob)
    ob.location = (W_M / 2, H_M / 2, 10)
    scene.camera = ob
    r = scene.render
    r.engine = "CYCLES"
    r.resolution_x, r.resolution_y = int(W_M * PX_PER_M), int(H_M * PX_PER_M)
    r.filter_size = 0.01
    scene.cycles.samples = 1
    scene.cycles.use_denoising = False
    scene.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("w")
    scene.world = world
    tmp = os.path.join(ROOT, "build", "parity.exr")
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    r.image_settings.file_format = "OPEN_EXR"
    r.filepath = tmp
    px = picture(tmp)
    nt = bpy.data.materials["parity"].node_tree  # once more for the coloured goods (loop 49)
    grp, comb = (next(n for n in nt.nodes if n.type == t) for t in ("GROUP", "COMBXYZ"))
    for k, name in enumerate(("Goods", "Dye")):
        nt.links.new(grp.outputs[name], comb.inputs[k])
    dye = picture(tmp)
    h, w = px.shape[:2]
    # pixel centres in metres (ortho_scale spans the larger dimension = H_M)
    xs = (np.arange(w) + 0.5) / PX_PER_M + (W_M - w / PX_PER_M) / 2
    ys = (np.arange(h) + 0.5) / PX_PER_M
    U, V = np.meshgrid(xs, ys)
    win, lit, cool = facade_ref(U, V, SEED, OCC, p, ST)
    mism_w, mism_l, mism_c = (float(np.mean(np.abs(px[..., k] - r) > 0.02)) for k, r in enumerate((win, lit, cool)))  # brightness too (loop 27)
    on, number = dye_ref(U, V, SEED, p, ST[3])
    mism_d = float(np.mean((np.abs(dye[..., 0] - on) > 0.02) | (on * np.abs(dye[..., 1] - number) > 0.02)))
    # Occupancy statistic on a large reference grid (400 x 400 cells, one sample per window centre, 8 seeds):
    # share of windows lit must track the preset occupancy, cool share must track occupancy * cool_share.
    cu, cv = np.meshgrid(np.arange(400), np.arange(400))
    uc, vc = (cu + 0.5) * p["bay_w_m"], cv * p["floor_h_m"] + p["sill_m"] + p["window_h_m"] / 2
    shares = [facade_ref(uc, vc, s, OCC, p) for s in np.linspace(0.05, 0.95, 8)]
    lit_share = float(np.mean([(sh[1] > 0).mean() for sh in shares]))
    cool_share = float(np.mean([(sh[2] > 0).mean() for sh in shares]))
    # Neighbour independence (loop 10): the 1-D hash lit windows in diagonal stripes. |corr| of the lit mask
    # with itself shifted by small offsets must stay near 0.
    L = (shares[0][1] > 0).astype(float)
    corr = max(abs(float(np.corrcoef(L[:-4, :-4].ravel(), np.roll(np.roll(L, -dy, 0), -dx, 1)[:-4, :-4].ravel())[0, 1]))
               for dx, dy in ((1, 0), (0, 1), (1, 1), (1, -1), (2, 1), (1, 2), (3, 1), (1, 3)))
    occ_ok = corr <= 0.05 and abs(lit_share - OCC) <= 0.05 and abs(cool_share - OCC * p["cool_share"]) <= 0.05
    res = {"pixels": int(w * h), "window_mismatch": round(mism_w, 4), "lit_mismatch": round(mism_l, 4),
           "cool_mismatch": round(mism_c, 4), "dye_mismatch": round(mism_d, 4), "occupancy": OCC, "lit_share_ref": round(lit_share, 4),
           "cool_share_ref": round(cool_share, 4), "occupancy_ok": occ_ok, "neighbour_corr_max": round(corr, 4),
           "window_frac": round(float((win > 0).mean()), 3), "lit_frac": round(float((lit > 0).mean()), 3),
           "pass": mism_w <= 0.02 and mism_l <= 0.02 and mism_c <= 0.01 and mism_d <= 0.02 and occ_ok}
    print("PARITY_JSON " + json.dumps(res))


if __name__ == "__main__":
    main()
