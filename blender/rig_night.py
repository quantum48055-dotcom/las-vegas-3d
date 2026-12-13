"""Night rig from data/lighting.json: dark sky + faint moon. Emissive city lights come in P4."""
import bpy

from common import load_json
from haze import apply_haze, below_horizon_world
from sun import sun_lamp_euler


def apply_night_rig(scene, preset_name="night"):
    p = load_json("data/lighting.json")["presets"][preset_name]
    world = bpy.data.worlds.new("LV_" + preset_name)
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*p["sky_color"], 1.0)
    bg.inputs[1].default_value = 1.0
    below_horizon_world(world, None, 1.0, p)
    apply_haze(p)
    scene.world = world
    moon = bpy.data.lights.new("LV_moon", "SUN")
    moon.energy = p["moon_strength"]
    moon.color = p["moon_color"]
    ob = bpy.data.objects.new("LV_moon", moon)
    ob.rotation_euler = sun_lamp_euler(p["moon_elevation"], p["moon_azimuth"])
    scene.collection.objects.link(ob)
    return ob
