"""Viewer hotspots (loop 11, P5): data/hotspots.json + data/landmarks.json -> manifest.hotspots (functions only).

Each hotspot gets: label (landmarks.json), facts (height), blurb, anchor (marker position above the measured
top, scene metres), view (fly-to camera: pos, target, fov_deg) and pano key. Framing is data-driven: the camera
distance is chosen so the landmark height fills `fill` of the vertical frame.
"""
import math

from geo.landmarks import anchor
from geo.project import load_json
from geo.terrain import ground_y


def fly_to_view(e, n, base, height, spec):
    """Camera (scene axes x=east, y=up, z=-north) looking at a landmark of `height` standing on `base`."""
    fov = math.radians(spec["fov_deg"])
    dist = height / (spec["fill"] * 2.0 * math.tan(fov / 2.0))
    az = math.radians(spec["azimuth_deg"])
    ce, cn = e + dist * math.sin(az), n + dist * math.cos(az)
    cy = max(base + spec["cam_frac"] * height, float(ground_y(ce, cn)) + 2.0)
    return {"pos": [round(ce, 2), round(cy, 2), round(-cn, 2)],
            "target": [round(e, 2), round(base + spec["target_frac"] * height, 2), round(-n, 2)],
            "fov_deg": spec["fov_deg"], "ground_y": round(float(ground_y(ce, cn)), 2), "distance_m": round(dist, 1)}


def occluders(e, n, radius):
    """Lidar buildings around a landmark that the build keeps: (STRtree, [top y])."""
    import shapely
    from geo.buildings import CELL, load_cells, tile_buildings
    keys = [k for k in load_cells() if math.hypot((int(k.split("_")[0]) + .5) * CELL - e, (int(k.split("_")[1]) + .5) * CELL - n) < radius + 360]
    b = [x for k in keys for x in tile_buildings([k]) if x["h"] > 5]
    return shapely.STRtree([x["poly"] for x in b]), [x["z0"] + x["h"] for x in b], [x["poly"] for x in b]


def sight(view, targets, occ):
    """How many of the target points the camera sees past the buildings; -1 when it stands in or right beside one."""
    from shapely.geometry import LineString, Point
    tree, tops, polys = occ
    x, y, z = view["pos"]
    if any(tops[k] > y - 3 for k in tree.query(Point(x, -z), predicate="dwithin", distance=14)):
        return -1
    seen, d0 = 0, max(math.hypot(targets[0][0] - x, targets[0][2] - z), 1.0)
    rx, rz = -(targets[0][2] - z) / d0, (targets[0][0] - x) / d0
    half = 0.18 * (targets[-1][1] - targets[0][1])
    for tx, ty, tz in [(a + rx * o, b, c + rz * o) for a, b, c in targets for o in (-half, half)]:
        line = LineString([(x, -z), (tx, -tz)])
        clear = True
        for k in tree.query(line, predicate="intersects"):
            d = line.project(polys[k].intersection(line).centroid) / max(line.length, 1e-6)
            if d < 0.985 and tops[k] > y + (ty - y) * d:
                clear = False
                break
        seen += clear
    return seen


def clear_view(e, n, base, height, spec):
    """fly_to_view from the preferred azimuth, or the nearest azimuth / camera height that sees the landmark past real buildings."""
    if "under" in spec:  # stand under a street canopy, looking along it
        return fly_to_view(e, n, base, height, spec)
    dist = height / (spec["fill"] * 2.0 * math.tan(math.radians(spec["fov_deg"]) / 2.0))
    occ = occluders(e, n, dist)
    pts = [(e, base + height * f, -n) for f in (0.3, 0.55, 0.8, 0.97)]
    best = None
    for lift in (1.0, 1.4, 1.9, 2.6):
        for off in [0] + [s * k for k in range(12, 181, 12) for s in (1, -1)]:
            v = fly_to_view(e, n, base, height, {**spec, "azimuth_deg": spec["azimuth_deg"] + off, "cam_frac": spec["cam_frac"] * lift})
            score = (sight(v, pts, occ), -abs(off) / 90.0 - lift)
            if best is None or score > best[0]:
                best = (score, v)
        if best[0][0] == 2 * len(pts):
            break
    return {**best[1], "sees": best[0][0]}


def build_hotspots(landmark_report):
    """landmark_report: manifest['landmarks'] (measured tops). Only built landmarks get a hotspot."""
    cfg = load_json("data/hotspots.json")
    lms = {lm["id"]: lm for lm in load_json("data/landmarks.json")["landmarks"]}
    built = {r["id"]: r for r in landmark_report}
    for h in cfg["hotspots"]:  # places that are no landmark mesh: position, size and facts stand in data/hotspots.json
        if "place" in h:
            p = h["place"]
            y = p["base_y"] if p["base_y"] is not None else round(float(ground_y(*p["en"])), 2)
            built[h["id"]] = {"id": h["id"], "base_y": y, "measured_m": p["height_m"]}
            lms[h["id"]] = p
    out = []
    for h in cfg["hotspots"]:
        if h["id"] not in built:
            continue
        spec = {**cfg["defaults"], **h}
        lm, rep = lms[h["id"]], built[h["id"]]
        e, n = lm["en"] if "place" in h else anchor(lm)
        base, top = rep["base_y"], rep["base_y"] + rep["measured_m"]
        facts = list(lm["facts"]) if "place" in h else [f"{lm['height_m']:g} m ({lm['height_ft']} ft) tall"]
        for k, unit in (("width_m", "wide"), ("diameter_m", "diameter")):
            if k in lm:
                facts.append(f"{lm[k]:g} m {unit}")
        if "cabins" in lm:
            facts.append(f"{lm['cabins']} cabins")
        out.append({"id": h["id"], "label": lm["label"], "facts": facts, "blurb": h["blurb"],
                    "anchor": [round(e, 2), round(top + spec["anchor_m"], 2), round(-n, 2)],
                    "base": [round(e, 2), round(base, 2), round(-n, 2)], "height_m": rep["measured_m"],
                    "view": clear_view(e, n, base, rep["measured_m"], spec), "preset": spec["preset"],
                    "pano": h.get("pano")})
    return out


def pano_places():
    """data/panos.json with every camera height filled in: eye_m above the shipped terrain where pos has no y (loop 39)."""
    out = []
    for p in load_json("data/panos.json")["panos"]:
        x, y, z = p["pos"]
        out.append({**p, "pos": [x, round(float(ground_y(x, -z)) + p["eye_m"], 2) if y is None else y, z]})
    return out
