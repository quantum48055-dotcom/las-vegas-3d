"""Viewer hotspots (loop 11, P5): data/hotspots.json + data/landmarks.json -> manifest.hotspots (functions only).

Each hotspot gets: label (landmarks.json), facts (height), blurb, anchor (marker position above the measured
top, scene metres), view (fly-to camera: pos, target, fov_deg) and pano key. Framing is data-driven: the camera
distance is chosen so the landmark height fills `fill` of the vertical frame.
"""
import math

from geo.landmarks import landmark_local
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


def build_hotspots(landmark_report):
    """landmark_report: manifest['landmarks'] (measured tops). Only built landmarks get a hotspot."""
    cfg = load_json("data/hotspots.json")
    lms = {lm["id"]: lm for lm in load_json("data/landmarks.json")["landmarks"]}
    built = {r["id"]: r for r in landmark_report}
    out = []
    for h in cfg["hotspots"]:
        if h["id"] not in built:
            continue
        spec = {**cfg["defaults"], **h}
        lm, rep = lms[h["id"]], built[h["id"]]
        e, n = landmark_local(lm)
        base, top = rep["base_y"], rep["base_y"] + rep["measured_m"]
        facts = [f"{lm['height_m']:g} m ({lm['height_ft']} ft) tall"]
        for k, unit in (("width_m", "wide"), ("diameter_m", "diameter")):
            if k in lm:
                facts.append(f"{lm[k]:g} m {unit}")
        if "cabins" in lm:
            facts.append(f"{lm['cabins']} cabins")
        out.append({"id": h["id"], "label": lm["label"], "facts": facts, "blurb": h["blurb"],
                    "anchor": [round(e, 2), round(top + spec["anchor_m"], 2), round(-n, 2)],
                    "base": [round(e, 2), round(base, 2), round(-n, 2)], "height_m": rep["measured_m"],
                    "view": fly_to_view(e, n, base, rep["measured_m"], spec), "preset": spec["preset"],
                    "pano": h.get("pano")})
    return out
