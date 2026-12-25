"""Lidar ground materials (loop 16): the glTF import wires albedo and glow textures; the night glow scales with the preset."""
import bpy


def add_grain(mat):
    """The viewer's ground grain (web/main.js applyGrain) with Cycles' noise: same scales and strengths."""
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None or mat.get("lv_grain") or not bsdf.inputs["Base Color"].links:
        return
    src = bsdf.inputs["Base Color"].links[0].from_socket
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    total = None
    for scale, amp in ((0.45, 0.30), (2.3, 0.26), (11.0, 0.30)):
        t = nt.nodes.new("ShaderNodeTexNoise")
        t.inputs["Scale"].default_value, t.inputs["Detail"].default_value = scale, 0.0
        nt.links.new(geo.outputs["Position"], t.inputs["Vector"])
        m = nt.nodes.new("ShaderNodeMath")
        m.operation = "MULTIPLY_ADD"
        nt.links.new(t.outputs[0], m.inputs[0])
        m.inputs[1].default_value, m.inputs[2].default_value = amp, 1.0 - amp / 2
        if total is None:
            total = m.outputs[0]
        else:
            p = nt.nodes.new("ShaderNodeMath")
            p.operation = "MULTIPLY"
            nt.links.new(total, p.inputs[0])
            nt.links.new(m.outputs[0], p.inputs[1])
            total = p.outputs[0]
    s = nt.nodes.new("ShaderNodeVectorMath")
    s.operation = "SCALE"
    nt.links.new(src, s.inputs[0])
    nt.links.new(total, s.inputs["Scale"])
    nt.links.new(s.outputs[0], bsdf.inputs["Base Color"])
    mat["lv_grain"] = True


def apply_ground_glow(preset):
    """Emission strength of every lidar ground material = preset ground_glow, of every glow_* landmark material = landmark_glow."""
    k = 0
    for m in bpy.data.materials:
        key = "ground_glow" if m.name.startswith(("lidar_ground", "far_ground")) else "landmark_glow" if m.name.startswith("glow_") else None
        if key and m.use_nodes:
            if m.name.startswith("lidar_ground"):
                add_grain(m)
            s = float(preset.get(key, 0.0))
            bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf is not None and "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = s
                k += 1
    return k
