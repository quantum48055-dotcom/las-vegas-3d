"""Day / golden-hour lighting rig from data/lighting.json (sky texture + sun)."""
import bpy

from common import load_json
from carpet_nodes import apply_carpet
from facade_nodes import apply_facades
from led_nodes import apply_led
from ground import apply_ground_glow
from haze import apply_haze, below_horizon_world
from props import set_lamp_emission
from sun import sun_lamp_euler


def _sky_node(nt):
    sky = nt.nodes.new("ShaderNodeTexSky")
    for t in ("MULTIPLE_SCATTERING", "SINGLE_SCATTERING", "NISHITA", "HOSEK_WILKIE"):
        try:
            sky.sky_type = t
            break
        except TypeError:
            continue
    return sky


def _sky_density(sky, p):
    """Sky aerosol/dust density from the preset turbidity (Nishita-style skies; name differs by version)."""
    dens = max(0.0, (p.get("sky_turbidity", 3.0) - 1.0) / 2.0)  # turbidity 3 -> 1.0 (default), 5 -> 2.0
    names = ("aerosol_density", "dust_density") if bpy.app.version >= (5, 0, 0) else ("dust_density",)
    for name in names:
        if hasattr(sky, name):
            setattr(sky, name, dens)
            return name
    return None


def apply_day_rig(scene, preset_name="day"):
    p = load_json("data/lighting.json")["presets"][preset_name]
    world = bpy.data.worlds.new("LV_" + preset_name)
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    sky = _sky_node(nt)
    if hasattr(sky, "sun_elevation"):
        import math
        sky.sun_elevation = math.radians(p["sun_elevation"])
        sky.sun_rotation = math.radians(p["sun_azimuth"])
    if hasattr(sky, "sun_disc"):
        sky.sun_disc = False  # the LV_sun lamp is the only direct sun (no double sunlight)
    _sky_density(sky, p)
    nt.links.new(sky.outputs[0], bg.inputs[0])
    below_horizon_world(world, sky.outputs[0], p.get("sky_strength", 0.12), p)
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
