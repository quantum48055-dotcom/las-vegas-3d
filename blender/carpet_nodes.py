"""Blender mirror of web/carpet.glsl: the procedural city carpet as a shader node group (P1, loop 6).

Reads data/carpet.json (+ the sine-free hash constants in data/facade.json). Inputs: East, North (metres,
Blender x / y) and Height (Blender z = scene y). Outputs Urban, Arterial, Road, Built, Tone, LotLit.
eval/carpet_ref.py is the numpy reference; eval/parity_carpet.py renders this group and compares.
apply_carpet() draws it on every terrain material (name starts with "desert_ground"): day albedo
(desert / roof tones / asphalt) and night emission scaled by the preset's carpet_emission.
"""
import bpy

from common import load_json

GROUP = "LV_Carpet"
TAG = "LV_carpet"


def _m(nodes, links, op, a, b=None):
    n = nodes.new("ShaderNodeMath")
    n.operation = op
    for k, v in ((0, a), (1, b)):
        if isinstance(v, (int, float)):
            n.inputs[k].default_value = float(v)
        elif v is not None:
            links.new(v, n.inputs[k])
    return n.outputs[0]


def _line(nodes, links, x, period, width):
    """1 where x is within width/2 of a multiple of period: |fract(x/p + 0.5) - 0.5| * p < w/2."""
    t = _m(nodes, links, "ADD", _m(nodes, links, "DIVIDE", x, period), 0.5)
    d = _m(nodes, links, "MULTIPLY", _m(nodes, links, "ABSOLUTE", _m(nodes, links, "SUBTRACT",
           _m(nodes, links, "FRACT", t), 0.5)), period)
    return _m(nodes, links, "LESS_THAN", d, width * 0.5)


def _hash(nodes, links, cu, cv, seed, fp):
    q = _m(nodes, links, "ADD", _m(nodes, links, "MULTIPLY", cu, fp["hash_ku"]),
           _m(nodes, links, "MULTIPLY", cv, fp["hash_kv"]))
    q = _m(nodes, links, "FRACT", _m(nodes, links, "ADD", q, seed))
    return _m(nodes, links, "FRACT", _m(nodes, links, "MULTIPLY", q, _m(nodes, links, "ADD", q, fp["hash_k2"])))


def build_carpet_group(cp=None, fp=None):
    cp = cp or load_json("data/carpet.json")
    fp = fp or load_json("data/facade.json")
    if GROUP in bpy.data.node_groups:
        bpy.data.node_groups.remove(bpy.data.node_groups[GROUP])
    g = bpy.data.node_groups.new(GROUP, "ShaderNodeTree")
    for name in ("East", "North", "Height"):
        g.interface.new_socket(name, in_out="INPUT", socket_type="NodeSocketFloat")
    for name in ("Urban", "Arterial", "Road", "Built", "Tone", "LotLit"):
        g.interface.new_socket(name, in_out="OUTPUT", socket_type="NodeSocketFloat")
    nodes, links = g.nodes, g.links
    gi, go = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")
    E, N, H = gi.outputs["East"], gi.outputs["North"], gi.outputs["Height"]
    M = lambda op, a, b=None: _m(nodes, links, op, a, b)  # noqa: E731
    de, dn = M("SUBTRACT", E, cp["centre_en"][0]), M("SUBTRACT", N, cp["centre_en"][1])
    r = M("SQRT", M("ADD", M("MULTIPLY", de, de), M("MULTIPLY", dn, dn)))
    clamp = lambda x: M("MINIMUM", M("MAXIMUM", x, 0.0), 1.0)  # noqa: E731
    ur = clamp(M("DIVIDE", M("SUBTRACT", cp["radius_zero_m"], r), cp["radius_zero_m"] - cp["radius_full_m"]))
    uh = clamp(M("DIVIDE", M("SUBTRACT", cp["height_zero_m"], H), cp["height_zero_m"] - cp["height_full_m"]))
    urban = M("MULTIPLY", ur, uh)
    L = lambda x, p, w: _line(nodes, links, x, p, w)  # noqa: E731
    art = M("MAXIMUM", L(E, cp["arterial_period_m"], cp["arterial_width_m"]),
            L(N, cp["arterial_period_m"], cp["arterial_width_m"]))
    col = M("MAXIMUM", L(E, cp["collector_period_m"], cp["collector_width_m"]),
            L(N, cp["collector_period_m"], cp["collector_width_m"]))
    art = M("MULTIPLY", art, M("GREATER_THAN", urban, cp["arterial_min_urban"]))
    col = M("MULTIPLY", col, M("GREATER_THAN", urban, cp["collector_min_urban"]))
    road = M("MAXIMUM", art, col)
    bu, bv = M("FLOOR", M("DIVIDE", E, cp["block_m"])), M("FLOOR", M("DIVIDE", N, cp["block_m"]))
    hb = _hash(nodes, links, bu, bv, cp["seed_block"], fp)
    built = M("MULTIPLY", M("LESS_THAN", hb, M("MULTIPLY", urban, cp["built_scale"])), M("SUBTRACT", 1.0, road))
    tone = _hash(nodes, links, bu, bv, cp["seed_tone"], fp)
    lot_m = cp["lot_m"]
    lu, lv = M("FLOOR", M("DIVIDE", E, lot_m)), M("FLOOR", M("DIVIDE", N, lot_m))
    dot = M("MULTIPLY", L(M("ADD", E, lot_m * 0.5), lot_m, cp["lot_dot_m"]),
            L(M("ADD", N, lot_m * 0.5), lot_m, cp["lot_dot_m"]))
    lit = M("LESS_THAN", _hash(nodes, links, lu, lv, cp["seed_lot"], fp), cp["lot_lit_frac"])
    lot = M("MULTIPLY", M("MULTIPLY", built, dot), lit)
    for name, sock in (("Urban", urban), ("Arterial", art), ("Road", road), ("Built", built), ("Tone", tone),
                       ("LotLit", lot)):
        links.new(sock, go.inputs[name])
    return g


def _mix_rgb(nt, fac, a, b):
    """Linear mix of two colour sockets/constants (ShaderNodeMix, RGBA). a/b: socket or (r, g, b)."""
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    n.clamp_factor = True
    nt.links.new(fac, n.inputs["Factor"])
    for sock_name, v in (("A", a), ("B", b)):
        sock = next(s for s in n.inputs if s.name == sock_name and s.type == "RGBA")
        if isinstance(v, (tuple, list)):
            sock.default_value = (*v, 1.0)
        else:
            nt.links.new(v, sock)
    return next(s for s in n.outputs if s.type == "RGBA")


def apply_carpet_to_material(mat, emission_scale, cp):
    if mat is None or not mat.use_nodes or mat.get(TAG):
        return False
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        return False
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], sep.inputs[0])
    grp = nt.nodes.new("ShaderNodeGroup")
    grp.node_tree = bpy.data.node_groups.get(GROUP) or build_carpet_group(cp)
    grp.label = TAG
    for a, b in (("X", "East"), ("Y", "North"), ("Z", "Height")):
        nt.links.new(sep.outputs[a], grp.inputs[b])
    out = grp.outputs
    roof = _mix_rgb(nt, out["Tone"], cp["roof_a"], cp["roof_b"])
    land = _mix_rgb(nt, out["Built"], cp["desert_color"], roof)
    albedo = _mix_rgb(nt, out["Road"], land, cp["asphalt"])
    nt.links.new(albedo, bsdf.inputs["Base Color"])
    # Night emission: streets (arterial strength, collectors weaker) + lot lights, as one colour * strength 1.
    mm = lambda op, a, b=None: _m(nt.nodes, nt.links, op, a, b)  # noqa: E731
    street_w = mm("ADD", mm("MULTIPLY", out["Road"], cp["collector_strength"]),
                  mm("MULTIPLY", out["Arterial"], cp["arterial_strength"] - cp["collector_strength"]))
    st = nt.nodes.new("ShaderNodeVectorMath")
    st.operation = "SCALE"
    st.inputs[0].default_value = tuple(cp["street_light"])
    nt.links.new(mm("MULTIPLY", street_w, emission_scale), st.inputs["Scale"])
    lt = nt.nodes.new("ShaderNodeVectorMath")
    lt.operation = "SCALE"
    lt.inputs[0].default_value = tuple(cp["lot_light"])
    nt.links.new(mm("MULTIPLY", out["LotLit"], cp["lot_strength"] * emission_scale), lt.inputs["Scale"])
    add = nt.nodes.new("ShaderNodeVectorMath")
    add.operation = "ADD"
    nt.links.new(st.outputs[0], add.inputs[0])
    nt.links.new(lt.outputs[0], add.inputs[1])
    em_col = bsdf.inputs.get("Emission Color") or bsdf.inputs.get("Emission")
    nt.links.new(add.outputs[0], em_col)
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = 1.0
    mat[TAG] = True
    return True


def apply_carpet(preset):
    """Carpet on every terrain material in the file (call after the tiles are imported, before haze)."""
    cp = load_json("data/carpet.json")
    build_carpet_group(cp)
    scale = float(preset.get("carpet_emission", 0.0))
    return sum(apply_carpet_to_material(m, scale, cp) for m in bpy.data.materials
               if m.name.startswith("desert_ground"))
