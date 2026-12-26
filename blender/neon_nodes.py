"""Neon ribbons in Cycles (loop 26, functions only): node mirror of web/neon.glsl at t = 0, on every material named neon*."""
import bpy

from common import load_json


def _m(nt, op, a, b=None, c=None):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    for k, v in enumerate((a, b, c)):
        if isinstance(v, (int, float)):
            n.inputs[k].default_value = v
        elif v is not None:
            nt.links.new(v, n.inputs[k])
    return n.outputs[0]


def _clock(nt, x, label):
    """x + a constant that set_neon_time moves."""
    out = _m(nt, "ADD", x, 0.0)
    out.node.label = label
    return out


def pattern_channels(nt, u, v, rgb, prog, p):
    """The three channels of lv_neon at t = 0."""
    dx = _m(nt, "MULTIPLY", _m(nt, "SUBTRACT", _m(nt, "FRACT", _m(nt, "DIVIDE", u, p["bulb_every_m"])), 0.5), p["bulb_every_m"])
    dy = _m(nt, "MULTIPLY", _m(nt, "SUBTRACT", v, 0.5), p["ribbon_m"])
    dist = _m(nt, "SQRT", _m(nt, "ADD", _m(nt, "MULTIPLY", dx, dx), _m(nt, "MULTIPLY", dy, dy)))
    on = _m(nt, "MULTIPLY_ADD", _m(nt, "LESS_THAN", _m(nt, "FRACT", _clock(nt, _m(nt, "DIVIDE", u, p["chase_m"]), "LV_chase")), 0.5), 1.0 - p["chase_low"], p["chase_low"])
    bulb = _m(nt, "MULTIPLY", _m(nt, "MULTIPLY", _m(nt, "LESS_THAN", dist, p["bulb_r_m"]), on), 1.8)
    w = _m(nt, "MULTIPLY_ADD", _m(nt, "SINE", _clock(nt, _m(nt, "MULTIPLY", u, 6.2831853 / p["wave_m"]), "LV_wave")), 0.5, 0.5)
    steady, waving = _m(nt, "LESS_THAN", prog, 0.25), _m(nt, "GREATER_THAN", prog, 0.75)
    bulbs = _m(nt, "SUBTRACT", _m(nt, "SUBTRACT", 1.0, steady), waving)
    base = _m(nt, "MULTIPLY_ADD", bulbs, bulb, steady)
    out = []
    for k in range(3):
        c, nxt = rgb[k], rgb[(k + 1) % 3]
        wave = _m(nt, "ADD", c, _m(nt, "MULTIPLY", _m(nt, "SUBTRACT", nxt, c), w))
        out.append(_m(nt, "ADD", _m(nt, "MULTIPLY", c, base), _m(nt, "MULTIPLY", wave, waving)))
    return out


def set_neon_time(t):
    """Chase and colour waves at time t, in place (a film's frames); as in web/neon.glsl."""
    p = load_json("data/neon.json")
    shift = {"LV_chase": -t * p["chase_speed"], "LV_wave": -t * p["wave_speed"]}
    for m in bpy.data.materials:
        for n in m.node_tree.nodes if m.node_tree else ():
            if n.label in shift:
                n.inputs[1].default_value = shift[n.label]


def apply_neon(preset):
    p, s = load_json("data/neon.json"), float(preset.get("neon_glow", 0.0))
    for ob in bpy.data.objects:
        if ob.type != "MESH" or not ob.data.color_attributes or not ob.data.uv_layers:
            continue
        for slot in ob.material_slots:
            m = slot.material
            if m is None or not m.name.startswith("neon") or m.get("lv_neon"):
                continue
            nt = m.node_tree
            uv, at = nt.nodes.new("ShaderNodeUVMap"), nt.nodes.new("ShaderNodeAttribute")
            uv.uv_map, at.attribute_name = ob.data.uv_layers[0].name, ob.data.color_attributes[0].name
            xy, rgb = nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(uv.outputs[0], xy.inputs[0])
            nt.links.new(at.outputs["Color"], rgb.inputs[0])
            ch = pattern_channels(nt, xy.outputs["X"], _m(nt, "SUBTRACT", 1.0, xy.outputs["Y"]), [rgb.outputs[k] for k in range(3)], at.outputs["Alpha"], p)
            com = nt.nodes.new("ShaderNodeCombineColor")
            for k in range(3):
                nt.links.new(ch[k], com.inputs[k])
            b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
            for link in list(b.inputs["Base Color"].links):
                nt.links.remove(link)
            b.inputs["Base Color"].default_value = (0.05, 0.05, 0.055, 1)
            nt.links.new(com.outputs[0], b.inputs["Emission Color"])
            b.inputs["Emission Strength"].default_value = s
            m["lv_neon"] = True
