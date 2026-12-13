"""Sun direction convention shared by rig_day.py and eval (no bpy import).

Azimuth is compass degrees clockwise from north; elevation above the horizon. The to-sun unit vector
in glTF/three.js scene axes (x east, y up, z -north) is the one web/main.js sunVector() returns.
Blender sun lamps shine along local -Z; Euler XYZ (90 - elev, 0, 180 - az) points them away from that
vector. The Sky Texture's sun_rotation takes the compass azimuth directly (verified in Loop 3 by
rendering an equirect sky: rotation 0 -> north, 90 -> east).
"""
import math


def to_sun_scene(elev_deg, az_deg):
    el, az = math.radians(elev_deg), math.radians(az_deg)
    return (math.sin(az) * math.cos(el), math.sin(el), -math.cos(az) * math.cos(el))


def sun_lamp_euler(elev_deg, az_deg):
    return (math.radians(90.0 - elev_deg), 0.0, math.radians(180.0 - az_deg))


def lamp_to_sun_blender(euler):
    """To-sun vector (Blender axes x east, y north, z up) of a sun lamp with Euler XYZ rotation."""
    rx, ry, rz = euler
    v = (0.0, 0.0, 1.0)  # opposite of the lamp's -Z beam
    cx, sx = math.cos(rx), math.sin(rx)
    v = (v[0], cx * v[1] - sx * v[2], sx * v[1] + cx * v[2])
    cy, sy = math.cos(ry), math.sin(ry)
    v = (cy * v[0] + sy * v[2], v[1], -sy * v[0] + cy * v[2])
    cz, sz = math.cos(rz), math.sin(rz)
    return (cz * v[0] - sz * v[1], sz * v[0] + cz * v[1], v[2])
