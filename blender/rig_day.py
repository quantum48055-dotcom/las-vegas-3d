"""Day / golden-hour lighting rig from data/lighting.json (shared sky + sun)."""
import bpy

from common import load_json
from carpet_nodes import apply_carpet
from facade_nodes import apply_facades
from led_nodes import apply_led
from ground import apply_ground_glow
from haze import apply_haze, below_horizon_world
from props import set_lamp_emission
from sky import key_light, sky_socket
from sun import sun_lamp_euler


def apply_day_rig(scene, preset_name="day"):
    p = load_json("data/lighting.json")["presets"][preset_name]
    world = bpy.data.worlds.new("LV_" + preset_name)
    world.use_nodes = True
    nt = world.node_tree
    d, c = key_light(p)
    below_horizon_world(world, sky_socket(world, p, d, c), 1.0, p)
    apply_carpet(p)  # city carpet albedo + night emission (loop 6), before the haze mix
    apply_facades(p)  # facade styles (loop 18) + occupancy window lights (loop 10), before the haze mix
    apply_led(p)  # original generative LED content on LED parts (loop 13), before the haze mix
    apply_ground_glow(p)  # light pools under the real streetlights (loop 16)
    set_lamp_emission(p)  # streetlight heads (loop 20)
    apply_haze(p)
    scene.world = world
    scene.view_settings.exposure = p.get("exposure", 0.0)
    sun = bpy.data.lights.new("LV_sun", "SUN")
    sun.energy = p["sun_strength"]
    sun.color = p["sun_color"]
    sun.angle = 0.0093
    ob = bpy.data.objects.new("LV_sun", sun)
    ob.rotation_euler = sun_lamp_euler(p["sun_elevation"], p["sun_azimuth"])
    scene.collection.objects.link(ob)
    return ob
