"""What stands at the camera's feet in a 360 degree picture (loop 47): paving stones on the real ground, and the round deck with its railing
on the tower. For the pictures only; sizes and tones come from data/panos.json."""
import math

import bpy
import numpy as np


def stones(nt, cfg):
    """Brick pattern over the world position: socket with a tone per stone around 1, dark joints."""
    pos, turn, brick = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeVectorRotate"), nt.nodes.new("ShaderNodeTexBrick")
    turn.rotation_type = "Z_AXIS"
    turn.inputs["Angle"].default_value = math.radians(cfg.get("turn_deg", 0))
    nt.links.new(pos.outputs["Position"], turn.inputs["Vector"])
    nt.links.new(turn.outputs["Vector"], brick.inputs["Vector"])
    for name, v in (("Color1", 1 + cfg["tone"]), ("Color2", 1 - cfg["tone"]), ("Mortar", cfg["joint"])):
        brick.inputs[name].default_value = (v, v, v, 1)
    for name, v in (("Scale", 1.0), ("Mortar Size", cfg["joint_m"]), ("Mortar Smooth", 0.2), ("Brick Width", cfg["stone_m"][0]), ("Row Height", cfg["stone_m"][1])):
        brick.inputs[name].default_value = v
    return pos.outputs["Position"], brick.outputs["Color"]


def pave(centre, cfg):
    """Stones on every lidar ground material within radius_m of the camera, fading out over the last third; polished enough to mirror light."""
    for m in [m for m in bpy.data.materials if m.name.startswith("lidar_ground") and m.use_nodes]:
        nt = m.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None or not bsdf.inputs["Base Color"].links:
            continue
        src = bsdf.inputs["Base Color"].links[0].from_socket
        where, pattern = stones(nt, cfg)
        dist, near, mul, mix, rough = (nt.nodes.new(t) for t in ("ShaderNodeVectorMath", "ShaderNodeMapRange", "ShaderNodeVectorMath", "ShaderNodeMix", "ShaderNodeMapRange"))
        dist.operation, mul.operation, mix.data_type = "DISTANCE", "MULTIPLY", "VECTOR"
        dist.inputs[1].default_value = (centre[0], -centre[2], centre[1])
        nt.links.new(where, dist.inputs[0])
        nt.links.new(dist.outputs["Value"], near.inputs["Value"])
        for name, v in (("From Min", cfg["radius_m"] * 0.67), ("From Max", cfg["radius_m"]), ("To Min", 1.0), ("To Max", 0.0)):
            near.inputs[name].default_value = v
        nt.links.new(src, mul.inputs[0])
        nt.links.new(pattern, mul.inputs[1])
        nt.links.new(near.outputs["Result"], mix.inputs["Factor"])
        a, b = [s for s in mix.inputs if s.type == "VECTOR" and s.name in ("A", "B")]
        nt.links.new(src, a)
        nt.links.new(mul.outputs["Vector"], b)
        nt.links.new(next(s for s in mix.outputs if s.type == "VECTOR"), bsdf.inputs["Base Color"])
        rough.inputs["To Min"].default_value, rough.inputs["To Max"].default_value = 0.9, cfg["polish"]
        nt.links.new(near.outputs["Result"], rough.inputs["Value"])
        nt.links.new(rough.outputs["Result"], bsdf.inputs["Roughness"])


def solid(name, verts, faces, color, metallic, rough, tiles=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    m = bpy.data.materials.new("LV_" + name)
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value, bsdf.inputs["Metallic"].default_value, bsdf.inputs["Roughness"].default_value = (*color, 1), metallic, rough
    if tiles:
        mul = m.node_tree.nodes.new("ShaderNodeVectorMath")
        mul.operation, mul.inputs[1].default_value = "MULTIPLY", color
        m.node_tree.links.new(stones(m.node_tree, tiles)[1], mul.inputs[0])
        m.node_tree.links.new(mul.outputs["Vector"], bsdf.inputs["Base Color"])
    me.materials.append(m)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, me))


def tube(points, radius, closed):
    """Square tube along points: (vertices, faces)."""
    p, n = np.asarray(points, float), len(points)
    ahead = np.roll(p, -1, 0) - np.roll(p, 1, 0) if closed else np.gradient(p, axis=0)
    ahead /= np.linalg.norm(ahead, axis=1)[:, None]
    ref = np.where(np.abs(ahead[:, 2:]) > 0.9, [[1.0, 0, 0]], [[0, 0, 1.0]])
    side = np.cross(ahead, ref)
    side /= np.linalg.norm(side, axis=1)[:, None]
    up = np.cross(side, ahead)
    v = np.concatenate([p + radius * (a * side + b * up) for a, b in ((1, 1), (-1, 1), (-1, -1), (1, -1))])
    f = [(i + n * k, (i + 1) % n + n * k, (i + 1) % n + n * ((k + 1) % 4), i + n * ((k + 1) % 4)) for i in range(n if closed else n - 1) for k in range(4)]
    return v.tolist(), f


def add_deck(floor_y, cfg):
    """Round walkway of tiles around a tower's axis with a kerb, posts and three rails at its rim."""
    x, y, r0, r1 = cfg["centre"][0], -cfg["centre"][1], cfg["inner_m"], cfg["outer_m"]
    a = np.linspace(0, 2 * np.pi, 144, endpoint=False)
    ring = lambda r, z: np.column_stack([x + r * np.cos(a), y + r * np.sin(a), np.full(len(a), z)])  # noqa: E731
    rows = [ring(r0, floor_y), ring(r1, floor_y), ring(r1, floor_y + 0.12), ring(r1 + 0.25, floor_y + 0.12), ring(r1 + 0.25, floor_y - 1.2)]
    n = len(a)
    faces = [(k * n + i, (k + 1) * n + i, (k + 1) * n + (i + 1) % n, k * n + (i + 1) % n) for k in range(len(rows) - 1) for i in range(n)]
    solid("deck", np.concatenate(rows).tolist(), faces, cfg["color"], 0.0, 0.55, cfg["stones"])
    v, f = [], []
    posts = [np.stack([q, q + (0, 0, cfg["rail_m"])]) for q in ring(r1 + 0.12, floor_y + 0.12)[::3]]
    for pts, rad, closed in [(ring(r1 + 0.12, floor_y + 0.12 + cfg["rail_m"] * k), 0.03 if k == 1 else 0.012, True) for k in (0.34, 0.67, 1)] + [(p, 0.022, False) for p in posts]:
        w, g = tube(pts, rad, closed)
        f += [tuple(i + len(v) for i in q) for q in g]
        v += w
    solid("railing", v, f, (0.55, 0.56, 0.58), 1.0, 0.35)
