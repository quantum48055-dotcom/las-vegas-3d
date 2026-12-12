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
from facade_ref import facade_ref  # noqa: E402

W_M, H_M, PX_PER_M = 30.0, 35.0, 4  # 120 x 140 px
SEED, OCC = 0.37, 0.45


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
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    emit = nt.nodes.new("ShaderNodeEmission")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(geo.outputs["Position"], sep.inputs[0])
    nt.links.new(sep.outputs[0], grp.inputs["U"])
    nt.links.new(sep.outputs[1], grp.inputs["V"])
    nt.links.new(grp.outputs["Window"], comb.inputs[0])
    nt.links.new(grp.outputs["Lit"], comb.inputs[1])
    nt.links.new(comb.outputs[0], emit.inputs[0])
    nt.links.new(emit.outputs[0], out.inputs[0])
    mesh.materials.append(mat)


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
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(tmp)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    # pixel centres in metres (ortho_scale spans the larger dimension = H_M)
    xs = (np.arange(w) + 0.5) / PX_PER_M + (W_M - w / PX_PER_M) / 2
    ys = (np.arange(h) + 0.5) / PX_PER_M
    U, V = np.meshgrid(xs, ys)
    win, lit = facade_ref(U, V, SEED, OCC, p)
    bw, bl = px[..., 0] > 0.5, px[..., 1] > 0.5
    mism_w = float(np.mean(bw != (win > 0.5)))
    mism_l = float(np.mean(bl != (lit > 0.5)))
    res = {"pixels": int(w * h), "window_mismatch": round(mism_w, 4), "lit_mismatch": round(mism_l, 4),
           "window_frac": round(float(bw.mean()), 3), "lit_frac": round(float(bl.mean()), 3),
           "pass": mism_w <= 0.02 and mism_l <= 0.02}
    print("PARITY_JSON " + json.dumps(res))


if __name__ == "__main__":
    main()
