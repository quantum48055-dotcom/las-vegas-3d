"""Shared Blender helpers (functions only). Works with pip bpy and the Blender binary (5.2/5.3)."""
import json
import math
import os

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_json(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return json.load(f)


def scene_to_blender(p):
    """glTF scene axes (x east, y up, z -north) -> Blender (x east, y north, z up)."""
    return (p[0], -p[2], p[1])


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def look_at(obj, target):
    from mathutils import Vector
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def sun_direction(elev_deg, az_deg):
    return math.radians(90.0 - elev_deg), math.radians(az_deg)
