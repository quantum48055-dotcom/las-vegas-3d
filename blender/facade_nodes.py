"""Blender mirror of web/facade.glsl: the window-grid function as a shader node group.

Both read data/facade.json. Inputs: facade UV in metres (TEXCOORD_0 -> UV map), seed from COLOR_0.r.
Output 'Window' = 1 inside a window pane, 'Lit' = 1 for an occupied (lit) window,
'Cool' = 1 for a lit window whose hash h < occupancy * cool_share (cool-white instead of warm).
Hash: 2-D, sine-free, identical in GLSL / Cycles / numpy (data/facade.json _hash; loop 10 replaced the 1-D hash).
"""
import bpy

from common import load_json

GROUP = "LV_Facade"


def _math(nodes, op, a=None, b=None, links=None, val_b=None, val_c=None):
    n = nodes.new("ShaderNodeMath")
    n.operation = op
    if a is not None:
        links.new(a, n.inputs[0])
    if b is not None:
        links.new(b, n.inputs[1])
    elif val_b is not None:
        n.inputs[1].default_value = val_b
    if val_c is not None:
        n.inputs[2].default_value = val_c
    return n.outputs[0]


def build_facade_group(params=None):
    p = params or load_json("data/facade.json")
    if GROUP in bpy.data.node_groups:
        bpy.data.node_groups.remove(bpy.data.node_groups[GROUP])
    g = bpy.data.node_groups.new(GROUP, "ShaderNodeTree")
    for name, typ in (("U", "NodeSocketFloat"), ("V", "NodeSocketFloat"), ("Seed", "NodeSocketFloat"),
                      ("Occupancy", "NodeSocketFloat"), ("Open", "NodeSocketFloat"), ("Blank", "NodeSocketFloat"), ("Mull", "NodeSocketFloat"), ("Shop", "NodeSocketFloat")):
        g.interface.new_socket(name, in_out="INPUT", socket_type=typ)
    for name in ("Window", "Lit", "Cool", "Relief", "Awning", "Hue", "Stripe", "Goods", "Dye"):
        g.interface.new_socket(name, in_out="OUTPUT", socket_type="NodeSocketFloat")
    nodes, links = g.nodes, g.links
    gi, go = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")
    U, V, S, O = gi.outputs["U"], gi.outputs["V"], gi.outputs["Seed"], gi.outputs["Occupancy"]
    bay, flo = p["bay_w_m"], p["floor_h_m"]
    # local coords inside the bay/floor cell
    lu = _math(nodes, "MULTIPLY", _math(nodes, "FRACT", _math(nodes, "DIVIDE", U, links=links, val_b=bay), links=links), links=links, val_b=bay)
    lv = _math(nodes, "MULTIPLY", _math(nodes, "FRACT", _math(nodes, "DIVIDE", V, links=links, val_b=flo), links=links), links=links, val_b=flo)
    cu = _math(nodes, "FLOOR", _math(nodes, "DIVIDE", U, links=links, val_b=bay), links=links)
    cv = _math(nodes, "FLOOR", _math(nodes, "DIVIDE", V, links=links, val_b=flo), links=links)
    # 2-D sine-free hash (loop 10): a = fract(pu*k), b = fract(pv*k); d = a(b+k2) + b(a+k2) + a(a+k2);
    # h = fract((a + b + 2d)(a + d)), pu/pv = cell + seed*hash_seed.
    k, k2 = p["hash_ku"], p["hash_k2"]
    sk = _math(nodes, "MULTIPLY", S, links=links, val_b=p["hash_seed"])
    a = _math(nodes, "FRACT", _math(nodes, "MULTIPLY", _math(nodes, "ADD", cu, sk, links=links), links=links, val_b=k), links=links)
    b = _math(nodes, "FRACT", _math(nodes, "MULTIPLY", _math(nodes, "ADD", cv, sk, links=links), links=links, val_b=k), links=links)
    room = lambda ka, kb: _math(nodes, "FRACT", _math(nodes, "ADD", _math(nodes, "MULTIPLY", a, links=links, val_b=ka), _math(nodes, "MULTIPLY", b, links=links, val_b=kb), links=links), links=links)  # noqa: E731
    # Shopfronts (loop 31), the mirror of lv_shop: wide, bright, mostly lit panes in a share of the ground-floor cells
    shop = _math(nodes, "MULTIPLY", _math(nodes, "LESS_THAN", _math(nodes, "ABSOLUTE", cv, links=links), links=links, val_b=0.5),
                 _math(nodes, "LESS_THAN", _math(nodes, "ADD", room(5.31, 8.77), links=links, val_b=1e-4), gi.outputs["Shop"], links=links), links=links)
    blend = lambda s, v: _math(nodes, "ADD", _math(nodes, "MULTIPLY", s, _math(nodes, "MULTIPLY_ADD", shop, links=links, val_b=-1.0, val_c=1.0), links=links),  # noqa: E731
                               _math(nodes, "MULTIPLY", shop, links=links, val_b=v), links=links)
    O = _math(nodes, "MULTIPLY", blend(O, p["shop_occ"]), _math(nodes, "GREATER_THAN", O, links=links, val_b=1e-5), links=links)
    BL, M = blend(gi.outputs["Blank"], 0.0), blend(gi.outputs["Mull"], p["shop_mull"])
    # window rectangle of the style: base + (open share of the cell - base) * open
    OP = blend(gi.outputs["Open"], 1.0)
    lerp = lambda a, b: _math(nodes, "MULTIPLY_ADD", OP, links=links, val_b=b - a, val_c=a)  # noqa: E731
    ww = lerp(p["window_w_m"], p["open_w"] * bay)
    wh = lerp(p["window_h_m"], p["open_h"] * flo)
    sill = lerp(p["sill_m"], p["open_sill"] * flo)
    half_gap = _math(nodes, "MULTIPLY_ADD", ww, links=links, val_b=-0.5, val_c=bay / 2.0)
    in_u = _math(nodes, "MULTIPLY", _math(nodes, "GREATER_THAN", lu, half_gap, links=links),
                 _math(nodes, "LESS_THAN", lu, _math(nodes, "MULTIPLY_ADD", half_gap, links=links, val_b=-1.0, val_c=bay), links=links), links=links)
    in_v = _math(nodes, "MULTIPLY", _math(nodes, "GREATER_THAN", lv, sill, links=links),
                 _math(nodes, "LESS_THAN", lv, _math(nodes, "ADD", sill, wh, links=links), links=links), links=links)
    rect = _math(nodes, "MULTIPLY", in_u, in_v, links=links)
    d = _math(nodes, "ADD", _math(nodes, "ADD",
              _math(nodes, "MULTIPLY", a, _math(nodes, "ADD", b, links=links, val_b=k2), links=links),
              _math(nodes, "MULTIPLY", b, _math(nodes, "ADD", a, links=links, val_b=k2), links=links), links=links),
              _math(nodes, "MULTIPLY", a, _math(nodes, "ADD", a, links=links, val_b=k2), links=links), links=links)
    x = _math(nodes, "MULTIPLY",
              _math(nodes, "ADD", _math(nodes, "ADD", a, b, links=links), _math(nodes, "MULTIPLY", d, links=links, val_b=2.0), links=links),
              _math(nodes, "ADD", a, d, links=links), links=links)
    h = _math(nodes, "FRACT", x, links=links)
    keep = _math(nodes, "GREATER_THAN", _math(nodes, "FRACT", _math(nodes, "MULTIPLY", h, links=links, val_b=17.0), links=links),
                 _math(nodes, "SUBTRACT", BL, links=links, val_b=1e-6), links=links)
    win = _math(nodes, "MULTIPLY", rect, keep, links=links)
    # Window bars and rooms (loop 27): the mirror of lv_frame and lv_level in web/facade.glsl.
    x = _math(nodes, "DIVIDE", _math(nodes, "SUBTRACT", lu, half_gap, links=links), ww, links=links)
    y = _math(nodes, "DIVIDE", _math(nodes, "SUBTRACT", lv, sill, links=links), wh, links=links)
    q = _math(nodes, "MULTIPLY", x, M, links=links)
    dq = _math(nodes, "ABSOLUTE", _math(nodes, "SUBTRACT", q, _math(nodes, "FLOOR", _math(nodes, "ADD", q, links=links, val_b=0.5), links=links), links=links), links=links)
    # |dq| * width / mull > frame, written without the division so that mull = 0 stays defined
    free_v = _math(nodes, "GREATER_THAN", _math(nodes, "MULTIPLY", dq, ww, links=links), _math(nodes, "MULTIPLY", M, links=links, val_b=p["frame_m"]), links=links)
    bars_v = _math(nodes, "MAXIMUM", free_v, _math(nodes, "LESS_THAN", M, links=links, val_b=0.5), links=links)
    dy = _math(nodes, "MULTIPLY", _math(nodes, "ABSOLUTE", _math(nodes, "SUBTRACT", y, links=links, val_b=p["transom"]), links=links), wh, links=links)
    bars_h = _math(nodes, "MAXIMUM", _math(nodes, "GREATER_THAN", dy, links=links, val_b=p["frame_m"]), _math(nodes, "LESS_THAN", M, links=links, val_b=1.5), links=links)
    win = _math(nodes, "MULTIPLY", win, _math(nodes, "MULTIPLY", bars_v, bars_h, links=links), links=links)
    # Awnings over shopfronts (loop 45), the mirror of lv_awning
    part, low, high, stripe = p["awning"]
    has = _math(nodes, "MULTIPLY", shop, _math(nodes, "LESS_THAN", room(2.71, 7.97), links=links, val_b=part), links=links)
    band = lambda y0, y1: _math(nodes, "MULTIPLY", has, _math(nodes, "MULTIPLY", _math(nodes, "GREATER_THAN", lv, links=links, val_b=y0), _math(nodes, "LESS_THAN", lv, links=links, val_b=y1), links=links), links=links)  # noqa: E731
    cloth, under = band(low, high), band(low - (high - low) / 2, high - (high - low) / 2)
    hue = _math(nodes, "FRACT", _math(nodes, "ADD", _math(nodes, "MULTIPLY", _math(nodes, "FLOOR", _math(nodes, "MULTIPLY", cu, links=links, val_b=0.25), links=links), links=links, val_b=0.382),
                                      _math(nodes, "MULTIPLY", S, links=links, val_b=37.13), links=links), links=links)
    light = _math(nodes, "MULTIPLY", _math(nodes, "LESS_THAN", _math(nodes, "FRACT", _math(nodes, "MULTIPLY", hue, links=links, val_b=5.3), links=links), links=links, val_b=0.5),
                  _math(nodes, "LESS_THAN", _math(nodes, "FRACT", _math(nodes, "DIVIDE", U, links=links, val_b=2 * stripe), links=links), links=links, val_b=0.5), links=links)
    for name, value in (("Awning", cloth), ("Hue", hue), ("Stripe", light)):
        links.new(value, go.inputs[name])
    win = _math(nodes, "MULTIPLY", win, _math(nodes, "MULTIPLY_ADD", cloth, links=links, val_b=-1.0, val_c=1.0), links=links)
    side = _math(nodes, "GREATER_THAN", _math(nodes, "ABSOLUTE", _math(nodes, "SUBTRACT", x, links=links, val_b=0.5), links=links), links=links, val_b=0.5 - p["curtain_part"])
    drawn = _math(nodes, "MULTIPLY", side, _math(nodes, "LESS_THAN", room(3.73, 9.13), links=links, val_b=p["curtain_share"]), links=links)
    level = _math(nodes, "MULTIPLY", _math(nodes, "MULTIPLY_ADD", room(7.31, 5.17), links=links, val_b=p["level_span"], val_c=p["level_min"]),
                  _math(nodes, "MULTIPLY_ADD", drawn, links=links, val_b=p["curtain_dim"] - 1.0, val_c=1.0), links=links)
    # goods in the shop windows (loop 41), the mirror of lv_goods
    col, row = (_math(nodes, "FLOOR", _math(nodes, "MULTIPLY", v, links=links, val_b=float(k)), links=links) for v, k in ((x, p["goods_columns"]), (y, p["goods_rows"])))
    r = _math(nodes, "FRACT", _math(nodes, "MULTIPLY_ADD", row, links=links, val_b=0.377, val_c=0.0), links=links)
    r = _math(nodes, "FRACT", _math(nodes, "ADD", r, _math(nodes, "ADD", _math(nodes, "MULTIPLY", col, links=links, val_b=0.618), room(6.17, 4.43), links=links), links=links), links=links)
    fx, fy = (_math(nodes, "FRACT", _math(nodes, "MULTIPLY", v, links=links, val_b=float(k)), links=links) for v, k in ((x, p["goods_columns"]), (y, p["goods_rows"])))
    thick, half, h0, span = p["goods_item"]
    dark = 1.0 - p["goods_low"]  # `shade` runs from 0 (bright back wall) to 1 (darkest)
    wide = _math(nodes, "LESS_THAN", _math(nodes, "ABSOLUTE", _math(nodes, "SUBTRACT", fx, links=links, val_b=0.5), links=links), links=links, val_b=half)
    high = _math(nodes, "LESS_THAN", _math(nodes, "SUBTRACT", fy, _math(nodes, "MULTIPLY", r, links=links, val_b=span), links=links), links=links, val_b=h0)
    tone = _math(nodes, "MULTIPLY_ADD", _math(nodes, "FRACT", _math(nodes, "MULTIPLY", r, links=links, val_b=7.31), links=links), links=links, val_b=-1.0, val_c=1.0)
    item = _math(nodes, "MULTIPLY", _math(nodes, "MULTIPLY", wide, high, links=links), tone, links=links)
    shade = _math(nodes, "MAXIMUM", item, _math(nodes, "LESS_THAN", fy, links=links, val_b=thick), links=links)
    goods = _math(nodes, "MULTIPLY_ADD", _math(nodes, "MULTIPLY", shade, _math(nodes, "LESS_THAN", y, links=links, val_b=p["goods_top"]), links=links), links=links, val_b=-dark, val_c=1.0)
    # their colour (loop 49), the mirror of lv_dye
    stand = _math(nodes, "MULTIPLY", _math(nodes, "GREATER_THAN", fy, links=links, val_b=thick), _math(nodes, "MULTIPLY", _math(nodes, "LESS_THAN", y, links=links, val_b=p["goods_top"]), _math(nodes, "GREATER_THAN", y, links=links, val_b=0.0), links=links), links=links)
    links.new(_math(nodes, "MULTIPLY", _math(nodes, "MULTIPLY", wide, high, links=links), _math(nodes, "MULTIPLY", stand, shop, links=links), links=links), go.inputs["Goods"])
    links.new(_math(nodes, "FRACT", _math(nodes, "MULTIPLY", r, links=links, val_b=11.3), links=links), go.inputs["Dye"])
    gain = _math(nodes, "MULTIPLY_ADD", goods, links=links, val_b=p["shop_level"], val_c=-1.0)
    level = _math(nodes, "MULTIPLY", level, _math(nodes, "MULTIPLY_ADD", shop, gain, links=links, val_c=1.0), links=links)
    lit = _math(nodes, "MULTIPLY", _math(nodes, "MULTIPLY", win, level, links=links), _math(nodes, "LESS_THAN", h, O, links=links), links=links)
    # Painted relief (loop 34), the mirror of lv_relief: reveal shadow along the window tops, a joint at every floor
    top = _math(nodes, "ADD", sill, wh, links=links)
    reveal = _math(nodes, "MULTIPLY", rect, _math(nodes, "GREATER_THAN", lv, _math(nodes, "SUBTRACT", top, links=links, val_b=p["reveal_m"]), links=links), links=links)
    reveal = _math(nodes, "MAXIMUM", reveal, under, links=links)
    joint = _math(nodes, "MULTIPLY", _math(nodes, "LESS_THAN", lv, links=links, val_b=p["ledge_m"]), _math(nodes, "MULTIPLY_ADD", reveal, links=links, val_b=-1.0, val_c=1.0), links=links)
    links.new(_math(nodes, "MULTIPLY", _math(nodes, "MULTIPLY_ADD", reveal, links=links, val_b=p["reveal_shade"] - 1.0, val_c=1.0),
                    _math(nodes, "MULTIPLY_ADD", joint, links=links, val_b=p["ledge_shade"] - 1.0, val_c=1.0), links=links), go.inputs["Relief"])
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
            if mat is None or not mat.use_nodes or mat.name in seen or mat.name.startswith("neon"):
                continue
            seen.add(mat.name)
            out.append((mat, ob.data.uv_layers[0].name, ob.data.color_attributes[0].name))
    return out


def _ramp(nt, fac, colors):
    """Style lookup: constant colour ramp, entry k for fac in [k, k + 1) / n."""
    n = nt.nodes.new("ShaderNodeValToRGB")
    cr = n.color_ramp
    cr.interpolation = "CONSTANT"
    while len(cr.elements) < len(colors):
        cr.elements.new(1.0)
    for k, c in enumerate(colors):
        cr.elements[k].position = k / len(colors)
        cr.elements[k].color = (*c, 1.0)
    nt.links.new(fac, n.inputs[0])
    return n.outputs[0]


def _mix(nt, fac, a, b):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    nt.links.new(fac, n.inputs["Factor"])
    for name, v in (("A", a), ("B", b)):
        nt.links.new(v, next(s for s in n.inputs if s.name == name and s.type == "RGBA"))
    return next(s for s in n.outputs if s.type == "RGBA")


def apply_facade_to_material(mat, uv_name, col_name, occupancy, emission, fp, styled, wash=0.0):
    """Walls, glass and lit windows (loop 18). U, V from the glTF UV (the importer stores V as 1 - v); COLOR_0 = (seed, type / 255,
    style / 255). styled materials (buildings) take wall / glass colours and window shapes from the style table; landmark parts
    keep their own material and the base window."""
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
    byte = _math(nodes, "MULTIPLY_ADD", _math(nodes, "POWER", rgb.outputs[0], links=links, val_b=1.0 / 2.4), links=links, val_b=1.055 * 255.0, val_c=-0.055 * 255.0)
    links.new(_math(nodes, "DIVIDE", _math(nodes, "ROUND", byte, links=links), links=links, val_b=255.0), grp.inputs["Seed"])  # the byte / 255, as web/main.js
    is_wall = _math(nodes, "GREATER_THAN", rgb.outputs[1], links=links, val_b=0.001)
    grp.inputs["Occupancy"].default_value = occupancy
    if styled:
        st = fp["styles"]
        n = len(st)
        # middle of entry k: Cycles samples ramps from a 256-step table, so an exact k / n can land on the neighbour
        idx = _math(nodes, "DIVIDE", _math(nodes, "ADD", _math(nodes, "ROUND", _math(nodes, "MULTIPLY", rgb.outputs[2], links=links, val_b=255.0), links=links),
                                           links=links, val_b=0.5), links=links, val_b=float(n))
        wall, glass = _ramp(nt, idx, [s["wall"] for s in st]), _ramp(nt, idx, [s["glass"] for s in st])
        par = nodes.new("ShaderNodeSeparateColor")  # (open + 1) / 2, blank, occ / 2
        links.new(_ramp(nt, idx, [((s["open"] + 1) / 2, s["blank"], s["occ"] / 2) for s in st]), par.inputs[0])
        links.new(_math(nodes, "MULTIPLY_ADD", par.outputs[0], links=links, val_b=2.0, val_c=-1.0), grp.inputs["Open"])
        links.new(par.outputs[1], grp.inputs["Blank"])
        links.new(_math(nodes, "MULTIPLY", par.outputs[2], links=links, val_b=2.0 * occupancy), grp.inputs["Occupancy"])
        mull = nodes.new("ShaderNodeSeparateColor")  # mull / 8, shop share
        links.new(_ramp(nt, idx, [(s["mull"] / 8.0, s["shop"], 0) for s in st]), mull.inputs[0])
        links.new(mull.outputs[1], grp.inputs["Shop"])
        links.new(_math(nodes, "MULTIPLY", mull.outputs[0], links=links, val_b=8.0), grp.inputs["Mull"])
        pane = _math(nodes, "MULTIPLY", grp.outputs["Window"], is_wall, links=links)
        relief = nodes.new("ShaderNodeVectorMath")
        relief.operation = "SCALE"
        cloth = _math(nodes, "MULTIPLY", grp.outputs["Awning"], is_wall, links=links)
        light = nodes.new("ShaderNodeRGB")
        light.outputs[0].default_value = (*fp["awning_colors"][0], 1.0)
        fabric = _mix(nt, grp.outputs["Stripe"], _ramp(nt, grp.outputs["Hue"], fp["awning_colors"]), light.outputs[0])
        links.new(_mix(nt, cloth, _mix(nt, pane, wall, glass), fabric), relief.inputs[0])
        plain = _math(nodes, "MULTIPLY", is_wall, _math(nodes, "MULTIPLY_ADD", cloth, links=links, val_b=-1.0, val_c=1.0), links=links)
        links.new(_math(nodes, "MULTIPLY_ADD", plain, _math(nodes, "SUBTRACT", grp.outputs["Relief"], links=links, val_b=1.0), links=links, val_c=1.0), relief.inputs["Scale"])
        links.new(relief.outputs[0], bsdf.inputs["Base Color"])
        if wash > 0.0:  # coloured light on the walls, strongest at the base (loop 26)
            nc = load_json("data/neon.json")
            wi = _math(nodes, "DIVIDE", _math(nodes, "ADD", _math(nodes, "ROUND", _math(nodes, "MULTIPLY", att.outputs["Alpha"], links=links, val_b=255.0), links=links),
                                              links=links, val_b=0.5), links=links, val_b=float(len(nc["washes"])))
            fall = _math(nodes, "EXPONENT", _math(nodes, "MULTIPLY", flip.outputs[0], links=links, val_b=-1.0 / nc["wash_height_m"]), links=links)
            keep = _math(nodes, "MULTIPLY", _math(nodes, "SUBTRACT", is_wall, pane, links=links), fall, links=links)
            tint = nodes.new("ShaderNodeVectorMath")
            tint.operation = "MULTIPLY"
            links.new(wall, tint.inputs[0])
            links.new(_ramp(nt, wi, nc["washes"]), tint.inputs[1])
            glow = nodes.new("ShaderNodeVectorMath")
            glow.operation = "SCALE"
            links.new(tint.outputs[0], glow.inputs[0])
            links.new(_math(nodes, "MULTIPLY", keep, links=links, val_b=wash), glow.inputs["Scale"])
            wash_out = glow.outputs[0]
        links.new(_math(nodes, "MULTIPLY_ADD", pane, links=links, val_b=fp["glass_rough"] - fp["wall_rough"], val_c=fp["wall_rough"]), bsdf.inputs["Roughness"])
        links.new(_math(nodes, "MULTIPLY", pane, links=links, val_b=fp["glass_metal"]), bsdf.inputs["Metallic"])
    if occupancy > 0.0 and emission > 0.0:
        extra = wash_out if styled and wash > 0.0 else None
        gate = _math(nodes, "MULTIPLY", is_wall, links=links, val_b=emission)
        warm = _math(nodes, "MULTIPLY", _math(nodes, "SUBTRACT", grp.outputs["Lit"], grp.outputs["Cool"], links=links), gate, links=links)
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
        if styled:  # coloured goods in the shop windows
            white, dyed = nodes.new("ShaderNodeRGB"), nodes.new("ShaderNodeVectorMath")
            white.outputs[0].default_value = (1.0, 1.0, 1.0, 1.0)
            dyed.operation = "MULTIPLY"
            links.new(add.outputs[0], dyed.inputs[0])
            links.new(_mix(nt, grp.outputs["Goods"], white.outputs[0], _ramp(nt, grp.outputs["Dye"], fp["goods_colors"])), dyed.inputs[1])
            add = dyed
        if extra is not None:
            both = nodes.new("ShaderNodeVectorMath")
            both.operation = "ADD"
            links.new(add.outputs[0], both.inputs[0])
            links.new(extra, both.inputs[1])
            add = both
        links.new(add.outputs[0], bsdf.inputs.get("Emission Color") or bsdf.inputs.get("Emission"))
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = 1.0
    mat[WIN_TAG] = True
    return True


def apply_facades(preset):
    """Facades on every COLOR_0 material, day and night: styles always, lit windows from the preset's window_occupancy /
    window_emission (data/lighting.json). Call after the tiles are imported and before the haze mix."""
    occ, em = float(preset.get("window_occupancy", 0.0)), float(preset.get("window_emission", 0.0))
    fp = load_json("data/facade.json")
    return sum(apply_facade_to_material(m, uv, col, occ, em, fp, m.name.split(".")[0] in ("building", "far_building"), float(preset.get("wash_glow", 0.0)))
               for m, uv, col in _facade_mesh_materials())
