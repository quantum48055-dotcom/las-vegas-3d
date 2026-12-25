"""The shared sky (loop 21, functions only): web/sky.js lv_sky() as Blender world nodes. Zenith to horizon gradient, a glow around the
sun, haze_color below the horizon (blender/haze.py below_horizon_world)."""
from sun import to_sun_scene


def _m(nt, op, a, b=0.0, c=None):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    for k, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[k].default_value = v
        else:
            nt.links.new(v, n.inputs[k])
    return n.outputs[0]


def _smooth(nt, x, lo, hi):
    n = nt.nodes.new("ShaderNodeMapRange")
    n.interpolation_type = "SMOOTHSTEP"
    n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = lo, hi
    nt.links.new(x, n.inputs["Value"])
    return n.outputs["Result"]


def sky_socket(world, p, light_dir_scene, light_color):
    nt = world.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    z = sep.outputs["Z"]
    up = _m(nt, "MAXIMUM", z, 0.0)
    t = _m(nt, "POWER", _m(nt, "SUBTRACT", 1.0, up), float(p["sky_falloff"]))
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    nt.links.new(t, mix.inputs["Factor"])
    a, b = [s for s in mix.inputs if s.type == "RGBA"]
    a.default_value, b.default_value = (*p["sky_zenith"], 1.0), (*p["haze_color"], 1.0)
    d = (light_dir_scene[0], -light_dir_scene[2], light_dir_scene[1])  # scene -> Blender axes
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    nt.links.new(tc.outputs["Generated"], dot.inputs[0])
    dot.inputs[1].default_value = d
    s = _m(nt, "MAXIMUM", dot.outputs["Value"], 0.0)
    g = _m(nt, "ADD", _m(nt, "MULTIPLY", _m(nt, "POWER", s, 6.0), 0.25), _m(nt, "POWER", s, 48.0))
    g = _m(nt, "MULTIPLY", _m(nt, "MULTIPLY", g, _smooth(nt, z, -0.05, 0.05)), float(p["sun_glow"]))
    glow = nt.nodes.new("ShaderNodeVectorMath")
    glow.operation = "SCALE"
    glow.inputs[0].default_value = tuple(light_color)
    nt.links.new(g, glow.inputs["Scale"])
    add = nt.nodes.new("ShaderNodeVectorMath")
    add.operation = "ADD"
    nt.links.new(next(o for o in mix.outputs if o.type == "RGBA"), add.inputs[0])
    nt.links.new(glow.outputs[0], add.inputs[1])
    return add.outputs[0]


def key_light(p):
    """(to-light direction in scene axes, colour) of a preset: the sun when it is up, else the moon (web/main.js lightFor)."""
    sun = p.get("sun_strength", 0.0) > 0
    return to_sun_scene(p["sun_elevation"], p["sun_azimuth"]) if sun else to_sun_scene(p["moon_elevation"], p["moon_azimuth"]), \
        p["sun_color"] if sun else p["moon_color"]
