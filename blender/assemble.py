"""Assemble tiles from web/tiles/manifest.json into the current scene, nearby tiles only."""
import math
import os

import bpy

from common import ROOT, load_json, scene_to_blender


def tiles_near(cam_pos_scene, radius_m):
    man = load_json("web/tiles/manifest.json")
    out = []
    for t in man["tiles"]:
        if t["kind"] == "ring":  # far terrain + mountain skyline: every camera sees it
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
        bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "web", t["url"]))
        names += sorted(set(bpy.data.objects.keys()) - before)
    drop_vertex_color_albedo(names)
    return names


def assemble_for_camera(cam, radius_m=3000.0):
    tiles = tiles_near(cam["pos"], radius_m)
    return import_tiles(tiles)
