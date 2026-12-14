"""Bloom (loop 13, #2): compositor Glare type Bloom on the linear render, before the AgX view transform, from
data/lighting.json (preset bloom_strength; bloom.threshold, bloom.blender_size). Mirrors the viewer's UnrealBloomPass.
Blender 5.x: scene.compositing_node_group + Group Output; older: scene.use_nodes + scene.node_tree + Composite."""
import bpy

from common import load_json


def apply_bloom(scene, preset):
    strength = float(preset.get("bloom_strength", 0.0))
    scene.render.use_compositing = strength > 0.0
    if strength <= 0.0:
        return False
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
    tree.links.new(rl.outputs["Image"], gl.inputs["Image"])
    tree.links.new(gl.outputs["Image"], out.inputs[0])
    return True
