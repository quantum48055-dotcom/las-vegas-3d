"""Blender mirror of web/led.glsl (loop 13, #2): the LED content function as the LV_LED shader node group, and its
application to every LED material (landmarks.json parts with led: true; matched by material name). Cycles uses t = 0.
Inputs A (angle fraction 0..1, = glTF u) and Z (height fraction 0..1, = glTF v; the importer stores V as 1 - v)."""
import math

import bpy

from common import load_json

GROUP = "LV_LED"
LED_TAG = "lv_led"


def _math(nodes, links, op, a, b):
    n = nodes.new("ShaderNodeMath")
    n.operation = op
    for i, x in enumerate((a, b)):
        if isinstance(x, (int, float)):
            n.inputs[i].default_value = float(x)
        else:
            links.new(x, n.inputs[i])
    return n.outputs[0]


def _wave(nodes, links, A, Z, k, q, w_t, phase):
    """0.5 + 0.5 sin(TAU (k A + q Z) + w_t + phase); w_t = w * t is a constant here, set_led_time moves it."""
    arg = _math(nodes, links, "ADD", _math(nodes, links, "MULTIPLY", A, k), _math(nodes, links, "MULTIPLY", Z, q))
    arg = _math(nodes, links, "ADD", _math(nodes, links, "MULTIPLY", arg, 2.0 * math.pi), w_t + phase)
    arg.node.label = "LV_phase"
    return _math(nodes, links, "ADD", _math(nodes, links, "MULTIPLY", _math(nodes, links, "SINE", arg, 0.0), 0.5), 0.5)


def build_led_group(params=None, t=0.0):
    p = params or load_json("data/led.json")
    if GROUP in bpy.data.node_groups:
        bpy.data.node_groups.remove(bpy.data.node_groups[GROUP])
    g = bpy.data.node_groups.new(GROUP, "ShaderNodeTree")
    for name in ("A", "Z"):
        g.interface.new_socket(name, in_out="INPUT", socket_type="NodeSocketFloat")
    g.interface.new_socket("Color", in_out="OUTPUT", socket_type="NodeSocketVector")
    nodes, links = g.nodes, g.links
    gi, go = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")
    A, Z = gi.outputs["A"], gi.outputs["Z"]
    s1 = _wave(nodes, links, A, Z, p["k1"], p["q1"], p["w1"] * t, 0.0)
    s2 = _wave(nodes, links, A, Z, p["k2"], -p["q2"], p["w2"] * t, p["p2"])
    lum = _math(nodes, links, "ADD", _math(nodes, links, "MULTIPLY", _math(nodes, links, "MULTIPLY", s2, s2),
                                           1.0 - p["base"]), p["base"])
    ca, cb = p["color_a"], p["color_b"]
    diff = nodes.new("ShaderNodeVectorMath")  # color_a + (color_b - color_a) * s1
    diff.operation = "MULTIPLY_ADD"
    diff.inputs[0].default_value = tuple(cb[i] - ca[i] for i in range(3))
    links.new(s1, diff.inputs[1])
    diff.inputs[2].default_value = tuple(ca)
    sc = nodes.new("ShaderNodeVectorMath")
    sc.operation = "SCALE"
    links.new(diff.outputs[0], sc.inputs[0])
    links.new(lum, sc.inputs["Scale"])
    links.new(sc.outputs[0], go.inputs["Color"])
    return g


def set_led_time(t):
    """Moves the pattern to time t in place (a film's frames), the materials keep their group."""
    p, g = load_json("data/led.json"), bpy.data.node_groups.get(GROUP)
    if g:
        waves = [n for n in g.nodes if n.label == "LV_phase"]
        for n, phase in zip(waves, (p["w1"] * t, p["w2"] * t + p["p2"])):
            n.inputs[1].default_value = phase


def _led_materials():
    names = {spec["material"] for lm in load_json("data/landmarks.json")["landmarks"]
             for spec in lm.get("parts", {}).values() if spec.get("led")}
    out = []
    for ob in bpy.data.objects:
        if ob.type != "MESH" or not ob.data.uv_layers:
            continue
        for slot in ob.material_slots:
            m = slot.material
            if m is not None and m.use_nodes and m.name.split(".")[0] in names and m not in [x[0] for x in out]:
                out.append((m, ob.data.uv_layers[0].name))
    return out


def apply_led(preset):
    """LED content -> emission on LED materials, scaled by the preset's led_emission. Before the haze mix."""
    em = float(preset.get("led_emission", 0.0))
    if em <= 0.0:
        return 0
    group = bpy.data.node_groups.get(GROUP) or build_led_group()
    n = 0
    for mat, uv_name in _led_materials():
        if mat.get(LED_TAG):
            continue
        nt = mat.node_tree
        bsdf = next((x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            continue
        nodes, links = nt.nodes, nt.links
        uvn = nodes.new("ShaderNodeUVMap")
        uvn.uv_map = uv_name
        sep = nodes.new("ShaderNodeSeparateXYZ")
        links.new(uvn.outputs["UV"], sep.inputs[0])
        flip = _math(nodes, links, "SUBTRACT", 1.0, sep.outputs["Y"])
        grp = nodes.new("ShaderNodeGroup")
        grp.node_tree = group
        links.new(sep.outputs["X"], grp.inputs["A"])
        links.new(flip, grp.inputs["Z"])
        em_col = bsdf.inputs.get("Emission Color") or bsdf.inputs.get("Emission")
        links.new(grp.outputs["Color"], em_col)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = em
        mat[LED_TAG] = True
        n += 1
    return n
