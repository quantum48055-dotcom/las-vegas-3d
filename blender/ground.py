"""Lidar ground materials (loop 16): the glTF import wires albedo and glow textures; the night glow scales with the preset."""
import bpy


def apply_ground_glow(preset):
    """Emission strength of every lidar ground material = preset ground_glow, of every glow_* landmark material = landmark_glow."""
    k = 0
    for m in bpy.data.materials:
        key = "ground_glow" if m.name.startswith(("lidar_ground", "far_ground")) else "landmark_glow" if m.name.startswith("glow_") else None
        if key and m.use_nodes:
            s = float(preset.get(key, 0.0))
            bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf is not None and "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = s
                k += 1
    return k
