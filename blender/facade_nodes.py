"""Blender mirror of web/facade.glsl: the window-grid function as a shader node group.

Both read data/facade.json. Inputs: facade UV in metres (TEXCOORD_0 -> UV map), seed from COLOR_0.r.
Output 'Window' = 1 inside a window pane, 'Lit' = 1 for an occupied (lit) window.
Hash (sine-free, identical in GLSL / Cycles / numpy): p = fract(cu*ku + cv*kv + seed); h = fract(p*(p+k2)).
"""
import bpy

from common import load_json

GROUP = "LV_Facade"


def _math(nodes, op, a=None, b=None, links=None, val_b=None):
    n = nodes.new("ShaderNodeMath")
    n.operation = op
    if a is not None:
        links.new(a, n.inputs[0])
    if b is not None:
        links.new(b, n.inputs[1])
    elif val_b is not None:
        n.inputs[1].default_value = val_b
    return n.outputs[0]


def build_facade_group(params=None):
    p = params or load_json("data/facade.json")
    if GROUP in bpy.data.node_groups:
        bpy.data.node_groups.remove(bpy.data.node_groups[GROUP])
    g = bpy.data.node_groups.new(GROUP, "ShaderNodeTree")
    for name, typ in (("U", "NodeSocketFloat"), ("V", "NodeSocketFloat"), ("Seed", "NodeSocketFloat"),
                      ("Occupancy", "NodeSocketFloat")):
        g.interface.new_socket(name, in_out="INPUT", socket_type=typ)
    for name in ("Window", "Lit"):
        g.interface.new_socket(name, in_out="OUTPUT", socket_type="NodeSocketFloat")
    nodes, links = g.nodes, g.links
    gi, go = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")
    U, V, S, O = gi.outputs["U"], gi.outputs["V"], gi.outputs["Seed"], gi.outputs["Occupancy"]
    bay, flo = p["bay_w_m"], p["floor_h_m"]
    # local coords inside the bay/floor cell
    lu = _math(nodes, "MULTIPLY", _math(nodes, "FRACT", _math(nodes, "DIVIDE", U, links=links, val_b=bay), links=links), links=links, val_b=bay)
    lv = _math(nodes, "MULTIPLY", _math(nodes, "FRACT", _math(nodes, "DIVIDE", V, links=links, val_b=flo), links=links), links=links, val_b=flo)
    half_gap = (bay - p["window_w_m"]) / 2.0
    in_u = _math(nodes, "MULTIPLY", _math(nodes, "GREATER_THAN", lu, links=links, val_b=half_gap),
                 _math(nodes, "LESS_THAN", lu, links=links, val_b=bay - half_gap), links=links)
    in_v = _math(nodes, "MULTIPLY", _math(nodes, "GREATER_THAN", lv, links=links, val_b=p["sill_m"]),
                 _math(nodes, "LESS_THAN", lv, links=links, val_b=p["sill_m"] + p["window_h_m"]), links=links)
    win = _math(nodes, "MULTIPLY", in_u, in_v, links=links)
    cu = _math(nodes, "FLOOR", _math(nodes, "DIVIDE", U, links=links, val_b=bay), links=links)
    cv = _math(nodes, "FLOOR", _math(nodes, "DIVIDE", V, links=links, val_b=flo), links=links)
    dot = _math(nodes, "ADD", _math(nodes, "MULTIPLY", cu, links=links, val_b=p["hash_ku"]),
                _math(nodes, "MULTIPLY", cv, links=links, val_b=p["hash_kv"]), links=links)
    q = _math(nodes, "FRACT", _math(nodes, "ADD", dot, S, links=links), links=links)
    h = _math(nodes, "FRACT", _math(nodes, "MULTIPLY", q, _math(nodes, "ADD", q, links=links, val_b=p["hash_k2"]), links=links), links=links)
    lit = _math(nodes, "MULTIPLY", win, _math(nodes, "LESS_THAN", h, O, links=links), links=links)
    links.new(win, go.inputs["Window"])
    links.new(lit, go.inputs["Lit"])
    return g
