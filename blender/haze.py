"""Distance haze / aerial perspective (P1 #8), the same math as three.js FogExp2 in web/main.js:
factor = 1 - exp(-(haze_density * view_z_depth)^2), mixed toward haze_color on every material, and a
below-horizon world mask so no camera sees the lower half of the sky (P1 #7). Functions only."""
import math

import bpy

HAZE_TAG = "LV_haze"


def haze_factor(depth_m, density):
    """Reference formula shared with the eval parity test (three.js FogExp2)."""
    return 1.0 - math.exp(-(density * depth_m) ** 2)


def _math(nt, op, a=None, b=None, label=""):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.label = label
    for k, v in ((0, a), (1, b)):
        if isinstance(v, (int, float)):
            n.inputs[k].default_value = v
        elif v is not None:
            nt.links.new(v, n.inputs[k])
    return n


def haze_factor_socket(nt, density):
    """Build 1 - exp(-(density * ViewZDepth)^2) from Camera Data; returns the factor output socket."""
    cam = nt.nodes.new("ShaderNodeCameraData")
    m = _math(nt, "MULTIPLY", cam.outputs["View Z Depth"], float(density), HAZE_TAG + "_density")
    sq = _math(nt, "POWER", m.outputs[0], 2.0, HAZE_TAG + "_square")
    neg = _math(nt, "MULTIPLY", sq.outputs[0], -1.0, HAZE_TAG + "_negate")
    ex = _math(nt, "EXPONENT", neg.outputs[0], None, HAZE_TAG + "_exp")
    one = _math(nt, "SUBTRACT", 1.0, ex.outputs[0], HAZE_TAG + "_factor")
    return one.outputs[0]


def apply_haze_to_material(mat, preset):
    """Insert Mix(surface, Emission(haze_color)) before the material output. Idempotent per material."""
    if mat is None or not mat.use_nodes or mat.get(HAZE_TAG):
        return False
    nt = mat.node_tree
    out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None) or \
        next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if out is None or not out.inputs["Surface"].links:
        return False
    src = out.inputs["Surface"].links[0].from_socket
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*preset["haze_color"], 1.0)
    em.inputs["Strength"].default_value = 1.0
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.label = HAZE_TAG
    nt.links.new(haze_factor_socket(nt, preset["haze_density"]), mix.inputs[0])
    nt.links.new(src, mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    mat[HAZE_TAG] = True
    return True


def apply_haze(preset):
    """Haze on every material in the file (call after the tiles are imported)."""
    return sum(apply_haze_to_material(m, preset) for m in bpy.data.materials)


def below_horizon_world(world, sky_socket, sky_strength, preset):
    """World = sky above the horizon, haze_color below it (smooth over ~0.35 deg; loop 6 sharpened it from ~1.5 deg so the band under the far terrain edge stays haze-coloured)."""
    nt = world.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
    for n in [n for n in nt.nodes if n.type == "BACKGROUND"]:
        nt.nodes.remove(n)
    up = nt.nodes.new("ShaderNodeBackground")
    if sky_socket is None:
        up.inputs[0].default_value = (*preset["sky_color"], 1.0)
    else:
        nt.links.new(sky_socket, up.inputs[0])
    up.inputs[1].default_value = sky_strength
    down = nt.nodes.new("ShaderNodeBackground")
    down.inputs[0].default_value = (*preset["haze_color"], 1.0)
    down.inputs[1].default_value = 1.0
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = -0.006
    mr.inputs["From Max"].default_value = 0.0
    mr.inputs["To Min"].default_value = 1.0
    mr.inputs["To Max"].default_value = 0.0
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.label = HAZE_TAG + "_horizon"
    nt.links.new(mr.outputs["Result"], mix.inputs[0])
    nt.links.new(up.outputs[0], mix.inputs[1])
    nt.links.new(down.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return mix
