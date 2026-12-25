"""Lidar ground materials (loop 16): the glTF import wires albedo and glow textures; the night glow scales with the preset."""
import bpy


def apply_ground_glow(preset):
    """Emission strength of every lidar_ground_* material = preset ground_glow (0 by day)."""
    s, k = float(preset.get("ground_glow", 0.0)), 0
    for m in bpy.data.materials:
        if m.name.startswith(("lidar_ground", "far_ground")) and m.use_nodes:
            bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf is not None and "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = s
                k += 1
    return k
