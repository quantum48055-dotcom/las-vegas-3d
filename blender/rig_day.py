"""Day / golden-hour lighting rig from data/lighting.json (sky texture + sun)."""
import bpy

from common import load_json, sun_direction


def _sky_node(nt):
    sky = nt.nodes.new("ShaderNodeTexSky")
    for t in ("MULTIPLE_SCATTERING", "SINGLE_SCATTERING", "NISHITA", "HOSEK_WILKIE"):
        try:
            sky.sky_type = t
            break
        except TypeError:
            continue
    return sky


def apply_day_rig(scene, preset_name="day"):
    p = load_json("data/lighting.json")["presets"][preset_name]
    world = bpy.data.worlds.new("LV_" + preset_name)
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    sky = _sky_node(nt)
    el, az = sun_direction(p["sun_elevation"], p["sun_azimuth"])
    if hasattr(sky, "sun_elevation"):
        import math
        sky.sun_elevation = math.radians(p["sun_elevation"])
        sky.sun_rotation = math.radians(p["sun_azimuth"])
    nt.links.new(sky.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = 0.6
    scene.world = world
    sun = bpy.data.lights.new("LV_sun", "SUN")
    sun.energy = p["sun_strength"]
    sun.color = p["sun_color"]
    sun.angle = 0.0093
    ob = bpy.data.objects.new("LV_sun", sun)
    ob.rotation_euler = (el, 0.0, az)
    scene.collection.objects.link(ob)
    return ob
