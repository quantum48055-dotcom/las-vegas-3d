"""Assemble tiles from web/tiles/manifest.json into the current scene, nearby tiles only."""
import math
import os

import bpy

from common import ROOT, load_json, scene_to_blender


def tiles_near(cam_pos_scene, radius_m):
    man = load_json("web/tiles/manifest.json")
    out = []
    for t in man["tiles"]:
        c = t["center"]
        d = math.hypot(c[0] - cam_pos_scene[0], c[2] - cam_pos_scene[2])
        if d - t["size_m"] * 0.71 <= radius_m:
            out.append(t)
    return out


def import_tiles(tiles):
    names = []
    for t in tiles:
        before = set(bpy.data.objects.keys())
        bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "web", t["url"]))
        names += sorted(set(bpy.data.objects.keys()) - before)
    return names


def assemble_for_camera(cam, radius_m=3000.0):
    tiles = tiles_near(cam["pos"], radius_m)
    return import_tiles(tiles)
