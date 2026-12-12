"""Night rig from data/lighting.json: dark sky + faint moon. Emissive city lights come in P4."""
import bpy

from common import load_json, sun_direction


def apply_night_rig(scene, preset_name="night"):
    p = load_json("data/lighting.json")["presets"][preset_name]
    world = bpy.data.worlds.new("LV_" + preset_name)
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*p["sky_color"], 1.0)
    bg.inputs[1].default_value = 1.0
    scene.world = world
    moon = bpy.data.lights.new("LV_moon", "SUN")
    moon.energy = p["moon_strength"]
    moon.color = (0.75, 0.82, 1.0)
    ob = bpy.data.objects.new("LV_moon", moon)
    el, az = sun_direction(35, 120)
    ob.rotation_euler = (el, 0.0, az)
    scene.collection.objects.link(ob)
    return ob
