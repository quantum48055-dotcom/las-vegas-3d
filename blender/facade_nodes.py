"""Blender mirror of web/facade.glsl: the window-grid function as a shader node group.

Both read data/facade.json. Inputs: facade UV in metres (TEXCOORD_0 -> UV map), seed from COLOR_0.r.
Output 'Window' = 1 inside a window pane, 'Lit' = 1 for an occupied (lit) window,
'Cool' = 1 for a lit window whose hash h < occupancy * cool_share (cool-white instead of warm).
Hash: 2-D, sine-free, identical in GLSL / Cycles / numpy (data/facade.json _hash; loop 10 replaced the 1-D hash).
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
    for name in ("Window", "Lit", "Cool"):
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
    # 2-D sine-free hash (loop 10): a = fract(pu*k), b = fract(pv*k); d = a(b+k2) + b(a+k2) + a(a+k2);
    # h = fract((a + b + 2d)(a + d)), pu/pv = cell + seed*hash_seed.
    k, k2 = p["hash_ku"], p["hash_k2"]
    sk = _math(nodes, "MULTIPLY", S, links=links, val_b=p["hash_seed"])
    a = _math(nodes, "FRACT", _math(nodes, "MULTIPLY", _math(nodes, "ADD", cu, sk, links=links), links=links, val_b=k), links=links)
    b = _math(nodes, "FRACT", _math(nodes, "MULTIPLY", _math(nodes, "ADD", cv, sk, links=links), links=links, val_b=k), links=links)
    d = _math(nodes, "ADD", _math(nodes, "ADD",
              _math(nodes, "MULTIPLY", a, _math(nodes, "ADD", b, links=links, val_b=k2), links=links),
              _math(nodes, "MULTIPLY", b, _math(nodes, "ADD", a, links=links, val_b=k2), links=links), links=links),
              _math(nodes, "MULTIPLY", a, _math(nodes, "ADD", a, links=links, val_b=k2), links=links), links=links)
    x = _math(nodes, "MULTIPLY",
              _math(nodes, "ADD", _math(nodes, "ADD", a, b, links=links), _math(nodes, "MULTIPLY", d, links=links, val_b=2.0), links=links),
              _math(nodes, "ADD", a, d, links=links), links=links)
    h = _math(nodes, "FRACT", x, links=links)
    lit = _math(nodes, "MULTIPLY", win, _math(nodes, "LESS_THAN", h, O, links=links), links=links)
    links.new(win, go.inputs["Window"])
    links.new(lit, go.inputs["Lit"])
    cool_thr = _math(nodes, "MULTIPLY", O, links=links, val_b=p["cool_share"])
    links.new(_math(nodes, "MULTIPLY", lit, _math(nodes, "LESS_THAN", h, cool_thr, links=links), links=links), go.inputs["Cool"])
    return g


WIN_TAG = "lv_windows"


def _facade_mesh_materials():
    """(material, uv map name, colour attribute name) for every mesh carrying the facade convention (COLOR_0)."""
    out, seen = [], set()
    for ob in bpy.data.objects:
        if ob.type != "MESH" or not ob.data.color_attributes or not ob.data.uv_layers:
            continue
        for slot in ob.material_slots:
            mat = slot.material
            if mat is None or not mat.use_nodes or mat.name in seen:
                continue
            seen.add(mat.name)
            out.append((mat, ob.data.uv_layers[0].name, ob.data.color_attributes[0].name))
    return out


def apply_windows_to_material(mat, uv_name, col_name, occupancy, emission, fp):
    """Lit windows -> emission. U, V from the glTF UV (the importer stores V as 1 - v), seed = colour R,
    facade parts only (colour G = facade_type / 255 > 0; meshes without the attribute read 0)."""
    if mat.get(WIN_TAG):
        return False
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        return False
    nodes, links = nt.nodes, nt.links
    uvn = nodes.new("ShaderNodeUVMap")
    uvn.uv_map = uv_name
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(uvn.outputs["UV"], sep.inputs[0])
    att = nodes.new("ShaderNodeAttribute")
    att.attribute_type = "GEOMETRY"
    att.attribute_name = col_name
    rgb = nodes.new("ShaderNodeSeparateColor")
    links.new(att.outputs["Color"], rgb.inputs[0])
    grp = nodes.new("ShaderNodeGroup")
    grp.node_tree = bpy.data.node_groups.get(GROUP) or build_facade_group(fp)
    grp.label = WIN_TAG
    links.new(sep.outputs["X"], grp.inputs["U"])
    flip = nodes.new("ShaderNodeMath")  # V = 1 - uv.y
    flip.operation = "SUBTRACT"
    flip.inputs[0].default_value = 1.0
    links.new(sep.outputs["Y"], flip.inputs[1])
    links.new(flip.outputs[0], grp.inputs["V"])
    links.new(rgb.outputs[0], grp.inputs["Seed"])
    grp.inputs["Occupancy"].default_value = occupancy
    gate = _math(nodes, "MULTIPLY", _math(nodes, "GREATER_THAN", rgb.outputs[1], links=links, val_b=0.001),
                 links=links, val_b=emission)
    warm = _math(nodes, "MULTIPLY", _math(nodes, "SUBTRACT", grp.outputs["Lit"], grp.outputs["Cool"], links=links),
                 gate, links=links)
    cool = _math(nodes, "MULTIPLY", grp.outputs["Cool"], gate, links=links)
    cols = []
    for w, c in ((warm, fp["window_warm"]), (cool, fp["window_cool"])):
        v = nodes.new("ShaderNodeVectorMath")
        v.operation = "SCALE"
        v.inputs[0].default_value = tuple(c)
        links.new(w, v.inputs["Scale"])
        cols.append(v.outputs[0])
    add = nodes.new("ShaderNodeVectorMath")
    add.operation = "ADD"
    links.new(cols[0], add.inputs[0])
    links.new(cols[1], add.inputs[1])
    em_col = bsdf.inputs.get("Emission Color") or bsdf.inputs.get("Emission")
    if em_col.is_linked:  # keep an existing emission and add the windows on top
        prev = em_col.links[0].from_socket
        add2 = nodes.new("ShaderNodeVectorMath")
        add2.operation = "ADD"
        links.new(prev, add2.inputs[0])
        links.new(add.outputs[0], add2.inputs[1])
        links.new(add2.outputs[0], em_col)
    else:
        links.new(add.outputs[0], em_col)
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = 1.0
    mat[WIN_TAG] = True
    return True


def apply_windows(preset):
    """Occupancy window lights (loop 10) on every facade material, from the preset's window_occupancy /
    window_emission (data/lighting.json). Call after the tiles are imported and before the haze mix."""
    occ, em = float(preset.get("window_occupancy", 0.0)), float(preset.get("window_emission", 0.0))
    if occ <= 0.0 or em <= 0.0:
        return 0
    fp = load_json("data/facade.json")
    return sum(apply_windows_to_material(m, uv, col, occ, em, fp) for m, uv, col in _facade_mesh_materials())
