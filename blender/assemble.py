"""Assemble tiles from web/tiles/manifest.json into the current scene, nearby tiles only."""
import math
import os

import bpy

from common import ROOT, load_json, scene_to_blender
from props import add_props


def tiles_near(cam_pos_scene, radius_m):
    man = load_json("web/tiles/manifest.json")
    out = []
    for t in man["tiles"]:
        if t["kind"] in ("ring", "far"):  # far terrain, far city + mountain skyline: every camera sees it
            out.append(t)
            continue
        c = t["center"]
        d = math.hypot(c[0] - cam_pos_scene[0], c[2] - cam_pos_scene[2])
        if d - t["size_m"] * 0.71 <= radius_m:
            out.append(t)
    return out


def drop_vertex_color_albedo(names):
    """COLOR_0 carries the facade seed/type, not albedo: unlink the importer's Color Attribute multiply."""
    for name in names:
        ob = bpy.data.objects.get(name)
        if ob is None or ob.type != "MESH":
            continue
        for slot in ob.material_slots:
            mat = slot.material
            if mat is None or not mat.use_nodes:
                continue
            nt = mat.node_tree
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf is None:
                continue
            for link in list(bsdf.inputs["Base Color"].links):
                src = link.from_node
                if src.type in ("VERTEX_COLOR", "ATTRIBUTE") or (src.type == "MIX" or src.type == "MIX_RGB") and \
                        any(l.from_node.type in ("VERTEX_COLOR", "ATTRIBUTE") for i in src.inputs for l in i.links):
                    nt.links.remove(link)
                    col = getattr(mat, "diffuse_color", None)
                    factor = _base_factor(src)
                    bsdf.inputs["Base Color"].default_value = factor or (tuple(col) if col else (0.8, 0.8, 0.8, 1.0))


def _base_factor(node):
    """The constant colour fed into a multiply node next to the vertex colour, if any."""
    for inp in node.inputs:
        if inp.type == "RGBA" and not inp.is_linked:
            v = tuple(inp.default_value)
            if v[:3] != (0.5, 0.5, 0.5):
                return v
    return None


def import_tiles(tiles):
    names = []
    for t in tiles:
        before = set(bpy.data.objects.keys())
        raw = os.path.join(ROOT, "build", "raw", t["id"] + ".glb")  # same mesh before web compression (geo/optimize.mjs)
        bpy.ops.import_scene.gltf(filepath=raw if os.path.exists(raw) else os.path.join(ROOT, "web", t["url"]))
        names += sorted(set(bpy.data.objects.keys()) - before)
    names = drop_replaced_far_cells(names, tiles)
    drop_vertex_color_albedo(names)
    dedupe_materials(names)
    return names


def drop_replaced_far_cells(names, tiles):
    """Far-city hulls (far_<i>_<j>, one mesh per 500 m cell) go where a detailed tile is loaded (loop 17)."""
    cells = {q for t in tiles for q in t.get("cells", [])}
    gone = {n for n in names if n.startswith("far_") and n[4:].split(".")[0] in cells}
    for n in gone:
        bpy.data.objects.remove(bpy.data.objects[n], do_unlink=True)
    return [n for n in names if n not in gone]


def dedupe_materials(names):
    """Every tile brings its own copy of the shared materials (building, building.001, ...): point all slots at one copy per
    name, so Cycles compiles each shader once (loop 15)."""
    first = {}
    for name in names:
        ob = bpy.data.objects.get(name)
        if ob is None or ob.type != "MESH":
            continue
        for slot in ob.material_slots:
            if slot.material:
                base = slot.material.name.rsplit(".", 1)
                key = base[0] if len(base) == 2 and base[1].isdigit() else slot.material.name
                slot.material = first.setdefault(key, slot.material)
    for m in [m for m in bpy.data.materials if m.users == 0]:
        bpy.data.materials.remove(m)


def assemble_for_camera(cam, radius_m=3000.0):
    tiles = tiles_near(cam["pos"], radius_m)
    names = import_tiles(tiles)
    return names + add_props(tiles, cam["pos"])  # trees, streetlights, rooftop units (loop 20)
