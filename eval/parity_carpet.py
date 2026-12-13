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

E0, N0, W_M, H_M, PX_PER_M, HEIGHT = 7300.0, -2100.0, 2400.0, 1350.0, 0.5, 150.0  # 1200 x 675 px, crosses the urban edge


def make_plane(scene, group):
    mesh = bpy.data.meshes.new("cp")
    z = HEIGHT
    mesh.from_pydata([(E0, N0, z), (E0 + W_M, N0, z), (E0 + W_M, N0 + H_M, z), (E0, N0 + H_M, z)], [], [(0, 1, 2, 3)])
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
    nt.links.new(grp.outputs["Road"], comb.inputs[0])
    nt.links.new(grp.outputs["Built"], comb.inputs[1])
    nt.links.new(grp.outputs["LotLit"], comb.inputs[2])
    nt.links.new(comb.outputs[0], emit.inputs[0])
    nt.links.new(emit.outputs[0], out.inputs[0])
    mesh.materials.append(mat)


def main():
    scene = reset_scene()
    cp, fp = load_json("data/carpet.json"), load_json("data/facade.json")
    make_plane(scene, build_carpet_group(cp, fp))
    cam = bpy.data.cameras.new("c")
    cam.type = "ORTHO"
    cam.ortho_scale = max(W_M, H_M)
    cam.clip_end = 10000.0
    ob = bpy.data.objects.new("c", cam)
    scene.collection.objects.link(ob)
    ob.location = (E0 + W_M / 2, N0 + H_M / 2, HEIGHT + 500)
    scene.camera = ob
    r = scene.render
    r.engine = "CYCLES"
    r.resolution_x, r.resolution_y = int(W_M * PX_PER_M), int(H_M * PX_PER_M)
    r.filter_size = 0.01
    scene.cycles.samples = 1
    scene.cycles.use_denoising = False
    scene.view_settings.view_transform = "Standard"
    scene.world = bpy.data.worlds.new("w")
    tmp = os.path.join(ROOT, "build", "parity_carpet.exr")
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    r.image_settings.file_format = "OPEN_EXR"
    r.filepath = tmp
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(tmp)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)  # row 0 = bottom (south)
    es = E0 + (np.arange(w) + 0.5) / PX_PER_M
    ns = N0 + (np.arange(h) + 0.5) / PX_PER_M
    E, N = np.meshgrid(es, ns)
    ref = carpet_ref(E, N, np.full(E.shape, HEIGHT), cp, fp)
    res = {"pixels": int(w * h)}
    ok = True
    for k, ch in (("road", 0), ("built", 1), ("lot_lit", 2)):
        mism = float(np.mean((px[..., ch] > 0.5) != (ref[k] > 0.5)))
        res[k + "_mismatch"] = round(mism, 4)
        res[k + "_frac"] = round(float((px[..., ch] > 0.5).mean()), 4)
        ok &= mism <= 0.02
    res["urban_range"] = [round(float(ref["urban"].min()), 3), round(float(ref["urban"].max()), 3)]
    res["pass"] = bool(ok and 0 < res["built_frac"] < 0.9 and res["road_frac"] > 0.005)
    print("CARPET_PARITY_JSON " + json.dumps(res))


if __name__ == "__main__":
    main()
