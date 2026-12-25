"""Grade and bloom (loops 13, 21): compositor Glare type Bloom on the linear render, before the AgX view transform, from
data/lighting.json (preset bloom_strength; bloom.threshold, bloom.blender_size). Mirrors the viewer's UnrealBloomPass.
Blender 5.x: scene.compositing_node_group + Group Output; older: scene.use_nodes + scene.node_tree + Composite."""
import bpy

from common import load_json


def add_grade(tree, socket, contrast, saturation):
    """The viewer's grade pass (web/main.js GRADE) on scene-linear colour: saturation around luminance, then contrast around 0.18."""
    sep = tree.nodes.new("CompositorNodeSeparateColor")
    tree.links.new(socket, sep.inputs[0])

    def m(op, a, b, c=None):
        n = tree.nodes.new("ShaderNodeMath")
        n.operation = op
        for k, v in enumerate((a, b, c)):
            if isinstance(v, (int, float)):
                n.inputs[k].default_value = v
            elif v is not None:
                tree.links.new(v, n.inputs[k])
        return n.outputs[0]
    ch = [sep.outputs[k] for k in range(3)]
    luma = m("MULTIPLY_ADD", ch[2], 0.0722, m("MULTIPLY_ADD", ch[1], 0.7152, m("MULTIPLY", ch[0], 0.2126)))
    com = tree.nodes.new("CompositorNodeCombineColor")
    for k, x in enumerate(ch):
        sat = m("MULTIPLY_ADD", x, saturation, m("MULTIPLY", luma, 1.0 - saturation))
        tree.links.new(m("MULTIPLY", m("POWER", m("MULTIPLY", m("MAXIMUM", sat, 0.0), 1 / 0.18), contrast), 0.18), com.inputs[k])
    return com.outputs[0]


def apply_bloom(scene, preset):
    strength = float(preset.get("bloom_strength", 0.0))
    scene.render.use_compositing = True
    b = load_json("data/lighting.json")["bloom"]
    if hasattr(scene.render, "compositor_device"):
        scene.render.compositor_device = "CPU"  # headless: no GPU context (default GPU aborts without EGL)
    if bpy.app.version >= (5, 0, 0):
        tree = bpy.data.node_groups.new("LV_Bloom", "CompositorNodeTree")
        tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        out = tree.nodes.new("NodeGroupOutput")
        scene.compositing_node_group = tree
    else:
        scene.use_nodes = True
        tree = scene.node_tree
        tree.nodes.clear()
        out = tree.nodes.new("CompositorNodeComposite")
    rl = tree.nodes.new("CompositorNodeRLayers")
    img = rl.outputs["Image"]
    if strength > 0.0:
        gl = tree.nodes.new("CompositorNodeGlare")
        if "Type" in gl.inputs:  # 5.x: menu/value sockets
            gl.inputs["Type"].default_value = "Bloom"
            gl.inputs["Threshold"].default_value = b["threshold"]
            gl.inputs["Strength"].default_value = strength
            gl.inputs["Size"].default_value = b["blender_size"]
        else:  # 4.2-4.x node properties
            gl.glare_type = "BLOOM"
            gl.threshold = b["threshold"]
            gl.mix = strength * 2.0 - 1.0
            gl.size = max(1, min(9, round(b["blender_size"] * 9)))
        tree.links.new(img, gl.inputs["Image"])
        img = gl.outputs["Image"]
    tree.links.new(add_grade(tree, img, float(preset["contrast"]), float(preset["saturation"])), out.inputs[0])
    return strength > 0.0
