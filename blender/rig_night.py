"""Night rig from data/lighting.json: dark sky + faint moon. City carpet emission from loop 6; occupancy window lights on facade parts from loop 10."""
import bpy

from common import load_json
from carpet_nodes import apply_carpet
from facade_nodes import apply_facades
from led_nodes import apply_led
from ground import apply_ground_glow
from haze import apply_haze, below_horizon_world
from props import set_lamp_emission
from sun import sun_lamp_euler


def apply_night_rig(scene, preset_name="night"):
    p = load_json("data/lighting.json")["presets"][preset_name]
    world = bpy.data.worlds.new("LV_" + preset_name)
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*p["sky_color"], 1.0)
    bg.inputs[1].default_value = 1.0
    below_horizon_world(world, None, 1.0, p)
    apply_carpet(p)  # city carpet albedo + night emission (loop 6), before the haze mix
    apply_facades(p)  # facade styles (loop 18) + occupancy window lights (loop 10), before the haze mix
    apply_led(p)  # original generative LED content on LED parts (loop 13), before the haze mix
    apply_ground_glow(p)  # light pools under the real streetlights (loop 16)
    set_lamp_emission(p)  # streetlight heads (loop 20)
    apply_haze(p)
    scene.world = world
    scene.view_settings.exposure = p.get("exposure", 0.0)
    moon = bpy.data.lights.new("LV_moon", "SUN")
    moon.energy = p["moon_strength"]
    moon.color = p["moon_color"]
    ob = bpy.data.objects.new("LV_moon", moon)
    ob.rotation_euler = sun_lamp_euler(p["moon_elevation"], p["moon_azimuth"])
    scene.collection.objects.link(ob)
    return ob
