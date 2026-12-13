"""City carpet parity, Blender side: render the LV_Carpet node group on a horizontal plane (ortho, top
view) across the urban edge and compare per pixel with eval/carpet_ref.py. Prints CARPET_PARITY_JSON {...}."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "blender"))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
import numpy as np  # noqa: E402

from carpet_nodes import build_carpet_group  # noqa: E402
from carpet_ref import carpet_ref  # noqa: E402
from common import load_json, reset_scene  # noqa: E402

W_M, H_M, PX_PER_M, HEIGHT = 2400.0, 1350.0, 0.5, 150.0  # 1200 x 675 px per patch
# Patch south-west corners (east, north): the urban core (urban ~0.66-1.0) and, from loop 7 (#24), the urban
# edge (urban ~0.1-0.5) where collectors and their lamps switch off.
# Origins sit off whole metres so pixel centres never land exactly on a 45 / 60 m lamp-dash boundary.
PATCHES = {"core": (7300.13, -2099.71), "edge": (11000.13, -2099.71)}
# Two renders per patch: RGB = three binary outputs of the group each.
PASSES = (("Road", "Built", "LotLit"), ("Lamp", "Arterial", "Urban"))
REF_KEY = {"Road": "road", "Built": "built", "LotLit": "lot_lit", "Lamp": "lamp", "Arterial": "arterial"}


def make_plane(scene, group, e0, n0, outs):
    mesh = bpy.data.meshes.new("cp")
    z = HEIGHT
    mesh.from_pydata([(e0, n0, z), (e0 + W_M, n0, z), (e0 + W_M, n0 + H_M, z), (e0, n0 + H_M, z)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new("cp", mesh)
    scene.collection.objects.link(ob)
    mat = bpy.data.materials.new("cp")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    grp = nt.nodes.new("ShaderNodeGroup")
    grp.node_tree = group
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    emit = nt.nodes.new("ShaderNodeEmission")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(geo.outputs["Position"], sep.inputs[0])
    for a, b in (("X", "East"), ("Y", "North"), ("Z", "Height")):
        nt.links.new(sep.outputs[a], grp.inputs[b])
    for i, name in enumerate(outs):
        nt.links.new(grp.outputs[name], comb.inputs[i])
    nt.links.new(comb.outputs[0], emit.inputs[0])
    nt.links.new(emit.outputs[0], out.inputs[0])
    mesh.materials.append(mat)


def render_patch(cp, fp, e0, n0, outs, tag):
    scene = reset_scene()
    make_plane(scene, build_carpet_group(cp, fp), e0, n0, outs)
    cam = bpy.data.cameras.new("c")
    cam.type = "ORTHO"
    cam.ortho_scale = max(W_M, H_M)
    cam.clip_end = 10000.0
    ob = bpy.data.objects.new("c", cam)
    scene.collection.objects.link(ob)
    ob.location = (e0 + W_M / 2, n0 + H_M / 2, HEIGHT + 500)
    scene.camera = ob
    r = scene.render
    r.engine = "CYCLES"
    r.resolution_x, r.resolution_y = int(W_M * PX_PER_M), int(H_M * PX_PER_M)
    r.filter_size = 0.01
    scene.cycles.samples = 1
    scene.cycles.use_denoising = False
    scene.view_settings.view_transform = "Standard"
    scene.world = bpy.data.worlds.new("w")
    tmp = os.path.join(ROOT, "build", "parity_carpet_%s.exr" % tag)
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    r.image_settings.file_format = "OPEN_EXR"
    r.filepath = tmp
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(tmp)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)  # row 0 = bottom (south)
    bpy.data.images.remove(img)
    return px


def main():
    cp, fp = load_json("data/carpet.json"), load_json("data/facade.json")
    res = {"patches": {}}
    ok = True
    for pname, (e0, n0) in PATCHES.items():
        pr = {}
        ref = None
        for pi, outs in enumerate(PASSES):
            px = render_patch(cp, fp, e0, n0, outs, "%s%d" % (pname, pi))
            h, w = px.shape[:2]
            if ref is None:
                es = e0 + (np.arange(w) + 0.5) / PX_PER_M
                ns = n0 + (np.arange(h) + 0.5) / PX_PER_M
                E, N = np.meshgrid(es, ns)
                ref = carpet_ref(E, N, np.full(E.shape, HEIGHT), cp, fp)
                pr["pixels"] = int(w * h)
                pr["urban_range"] = [round(float(ref["urban"].min()), 3), round(float(ref["urban"].max()), 3)]
            for ch, name in enumerate(outs):
                if name == "Urban":
                    err = float(np.abs(px[..., ch] - ref["urban"]).max())
                    pr["urban_max_abs_err"] = round(err, 5)
                    ok &= err <= 0.01
                    continue
                k = REF_KEY[name]
                mism = float(np.mean((px[..., ch] > 0.5) != (ref[k] > 0.5)))
                pr[k + "_mismatch"] = round(mism, 4)
                frac = float((ref[k] > 0.5).mean())
                pr[k + "_frac"] = round(float((px[..., ch] > 0.5).mean()), 4)
                rel = mism / frac if frac > 0 else 0.0  # mismatch relative to the class's own area (small classes)
                pr[k + "_rel_mismatch"] = round(rel, 4)
                ok &= mism <= 0.02 and (rel <= 0.05 or k in ("built",))
        res["patches"][pname] = pr
    core = res["patches"]["core"]
    res["pass"] = bool(ok and 0 < core["built_frac"] < 0.9 and core["road_frac"] > 0.005 and core["lamp_frac"] > 0.0005
                       and res["patches"]["edge"]["urban_range"][0] < 0.3 < res["patches"]["edge"]["urban_range"][1])
    print("CARPET_PARITY_JSON " + json.dumps(res))


if __name__ == "__main__":
    main()
