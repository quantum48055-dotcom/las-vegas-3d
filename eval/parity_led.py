"""LED parity (loop 13, #2), Blender side: render the LV_LED node group on an (a, z) unit plane (Emission, Standard view)
and compare per pixel with eval/led_ref.py at t = 0. Prints LED_PARITY_JSON {...}. Run with pip bpy or blender -b -P."""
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
from led_nodes import build_led_group  # noqa: E402
from led_ref import led_ref  # noqa: E402
from neon_nodes import pattern_channels  # noqa: E402
from neon_ref import neon_ref  # noqa: E402

PX = 160  # 160 x 160 px over a, z in [0, 1]


def plane_render(build, name, scale=(1.0, 1.0)):
    """Pixels of an emission built by build(node tree, x socket, y socket) -> colour socket over the unit plane times `scale`."""
    scene = reset_scene()
    mesh = bpy.data.meshes.new("led")
    mesh.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new("led", mesh)
    scene.collection.objects.link(ob)
    mat = bpy.data.materials.new("led")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    geo, sep = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeSeparateXYZ")
    emit, out = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(geo.outputs["Position"], sep.inputs[0])
    axes = []
    for k in range(2):
        m = nt.nodes.new("ShaderNodeMath")
        m.operation = "MULTIPLY"
        m.inputs[1].default_value = scale[k]
        nt.links.new(sep.outputs[k], m.inputs[0])
        axes.append(m.outputs[0])
    nt.links.new(build(nt, *axes), emit.inputs[0])
    nt.links.new(emit.outputs[0], out.inputs[0])
    mesh.materials.append(mat)
    cam = bpy.data.cameras.new("c")
    cam.type = "ORTHO"
    cam.ortho_scale = 1.0
    co = bpy.data.objects.new("c", cam)
    scene.collection.objects.link(co)
    co.location = (0.5, 0.5, 5)
    scene.camera = co
    r = scene.render
    r.engine = "CYCLES"
    r.resolution_x = r.resolution_y = PX
    r.filter_size = 0.01
    scene.cycles.samples = 1
    scene.cycles.use_denoising = False
    scene.view_settings.view_transform = "Standard"
    scene.world = bpy.data.worlds.new("w")
    tmp = os.path.join(ROOT, "build", name + ".exr")
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    r.image_settings.file_format = "OPEN_EXR"
    r.filepath = tmp
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(tmp)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[..., :3]
    return px


def led_socket(nt, a, z):
    grp = nt.nodes.new("ShaderNodeGroup")
    grp.node_tree = build_led_group(load_json("data/led.json"), 0.0)
    nt.links.new(a, grp.inputs["A"])
    nt.links.new(z, grp.inputs["Z"])
    return grp.outputs["Color"]


def neon_socket(prog, col):
    def build(nt, u, v):
        vals = []
        for x in (*col, prog):
            n = nt.nodes.new("ShaderNodeValue")
            n.outputs[0].default_value = x
            vals.append(n.outputs[0])
        com = nt.nodes.new("ShaderNodeCombineColor")
        for k, s in enumerate(pattern_channels(nt, u, v, vals[:3], vals[3], load_json("data/neon.json"))):
            nt.links.new(s, com.inputs[k])
        return com.outputs[0]
    return build


def main():
    p = load_json("data/led.json")
    px = plane_render(led_socket, "parity_led")
    w = h = PX
    c = (np.arange(PX) + 0.5) / PX
    A, Z = np.meshgrid(c, c)
    ref = led_ref(A, Z, 0.0, p)
    err = float(np.abs(px - ref).max())
    hue = np.degrees(np.arctan2(np.sqrt(3) * (ref[..., 1] - ref[..., 2]), 2 * ref[..., 0] - ref[..., 1] - ref[..., 2])) % 360
    seam = float(np.abs(led_ref(np.zeros(50), np.linspace(0, 1, 50), 3.7, p) - led_ref(np.ones(50), np.linspace(0, 1, 50), 3.7, p)).max())
    res = {"pixels": int(w * h), "max_abs_err": round(err, 6), "seam_err": round(seam, 9),
           "hue_p5_p95": [round(float(np.percentile(hue, 5)), 1), round(float(np.percentile(hue, 95)), 1)],
           "pass": err <= 1.0 / 255.0 and seam <= 1e-6}
    U, V = np.meshgrid(c * 16.0, c)
    col, neon = (0.9, 0.4, 0.1), {}
    for k in range(3):
        d = np.abs(plane_render(neon_socket(k / 2, col), f"parity_neon{k}", (16.0, 1.0)) - neon_ref(U, V, col, k / 2, 0.0, load_json("data/neon.json"))).max(-1)
        neon[k] = round(float(np.mean(d > 2 / 255)), 5)  # pixels on a bulb's edge may fall either way
    res.update(neon_mismatch=neon, **{"pass": res["pass"] and max(neon.values()) <= 0.01})
    print("LED_PARITY_JSON " + json.dumps(res))


if __name__ == "__main__":
    main()
