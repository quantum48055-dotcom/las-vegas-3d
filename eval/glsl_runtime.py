"""Runtime GLSL parity (loop 14): the viewer's shaders, executed in headless Chrome, against the numpy references that the
Blender node groups are tested against too, so GLSL == numpy == Cycles. Functions only. Run: python3 eval/glsl_runtime.py <chrome>"""
import json
import os
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from carpet_ref import carpet_ref  # noqa: E402
from facade_ref import facade_ref, window_rect  # noqa: E402
from led_ref import led_ref  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
N = 512
SEED, OCC, H = 0.3, 0.45, 150.0
ST = (0.7, 0.35)  # a styled facade: large panes, a third of the cells blank (loop 18)
CASES = [
    {"name": "facade", "shader": "facade", "org": [0.013, 0.017], "step": [0.2503, 0.2503],
     "main": f"lvOut = vec4(lv_facade(q, {SEED}, {OCC}, vec2{ST}), 1.0);"},
    {"name": "facade_aa_far", "shader": "facade", "org": [0.013, 0.017], "step": [6.013, 7.017],
     "main": f"lvOut = vec4(lv_facade_aa(q, {SEED}, {OCC}, vec2{ST}), 1.0);"},
    {"name": "facade_aa_near", "shader": "facade", "org": [0.013, 0.017], "step": [0.0503, 0.0503],
     "main": f"lvOut = vec4(lv_facade_aa(q, {SEED}, {OCC}, vec2{ST}), 1.0);"},
    {"name": "carpet_a", "shader": "carpet", "org": [7300.13, -2099.71], "step": [2.0003, 2.0003],
     "main": f"Carpet c = lv_carpet(q.x, q.y, {H}); lvOut = vec4(c.arterial, c.road, c.built, c.tone);"},
    {"name": "carpet_b", "shader": "carpet", "org": [7300.13, -2099.71], "step": [2.0003, 2.0003],
     "main": f"Carpet c = lv_carpet(q.x, q.y, {H}); lvOut = vec4(c.urban, c.lot, c.lamp, 1.0);"},
    {"name": "led", "shader": "led", "org": [0.0, 0.0], "step": [1.0 / N, 1.0 / N],
     "main": "lvOut = vec4(lv_led(q.x, q.y, 1.7), 1.0);"},
]


def coords(case):
    i = np.arange(N, dtype=np.float32) + np.float32(0.5)
    x = np.float32(case["org"][0]) + i * np.float32(case["step"][0])
    y = np.float32(case["org"][1]) + i * np.float32(case["step"][1])
    return np.meshgrid(x, y)


def compare(px, load):
    out = {}
    X, Y = coords(CASES[0])
    ref = np.stack(facade_ref(X, Y, SEED, OCC, load["facade"], ST), -1)
    out["facade_mismatch"] = float(np.mean(np.abs(px["facade"][..., :3] - ref) > 0.5))
    w, hh, _ = window_rect(load["facade"], ST[0])
    share = w * hh / load["facade"]["bay_w_m"] / load["facade"]["floor_h_m"] * (1 - ST[1])
    far = px["facade_aa_far"][..., :3].reshape(-1, 3).mean(0)
    out["facade_aa_far_err"] = float(np.abs(far - np.array([share, share * OCC, share * OCC * load["facade"]["cool_share"]])).max())
    X, Y = coords(CASES[2])
    ref = np.stack(facade_ref(X, Y, SEED, OCC, load["facade"], ST), -1)
    out["facade_aa_near_mean_err"] = float(np.abs(px["facade_aa_near"][..., :3].mean((0, 1)) - ref.mean((0, 1))).max())
    X, Y = coords(CASES[3])
    c = carpet_ref(X, Y, np.full_like(X, H), load["carpet"], load["facade"])
    for name, img, k in (("arterial", "carpet_a", 0), ("road", "carpet_a", 1), ("built", "carpet_a", 2), ("tone", "carpet_a", 3),
                         ("urban", "carpet_b", 0), ("lot_lit", "carpet_b", 1), ("lamp", "carpet_b", 2)):
        out["carpet_" + name] = float(np.mean(np.abs(px[img][..., k] - c[name]) > (0.02 if name in ("tone", "urban") else 0.5)))
    X, Y = coords(CASES[5])
    out["led_max_err"] = float(np.abs(px["led"][..., :3] - led_ref(X.astype(float), Y.astype(float), 1.7, load["led"])).max())
    return out


def main(chrome):
    with tempfile.TemporaryDirectory() as d:
        json.dump(CASES, open(os.path.join(d, "cases.json"), "w"))
        r = subprocess.run(["node", os.path.join(ROOT, "eval", "glsl_runtime.cjs"), chrome, d], capture_output=True, text=True, timeout=180)
        if r.returncode:
            print("GLSL_RUNTIME_JSON " + json.dumps({"pass": False, "error": r.stderr[-600:]}))
            return 1
        px = {c["name"]: np.fromfile(os.path.join(d, c["name"] + ".f32"), np.float32).reshape(N, N, 4) for c in CASES}
    load = {k: json.load(open(os.path.join(ROOT, "data", k + ".json"))) for k in ("facade", "carpet", "led")}
    out = compare(px, load)
    ok = out["facade_mismatch"] <= 0.005 and out["facade_aa_far_err"] <= 0.01 and out["facade_aa_near_mean_err"] <= 0.01 and \
        all(v <= 0.02 for k, v in out.items() if k.startswith("carpet_")) and out["led_max_err"] <= 1 / 255
    print("GLSL_RUNTIME_JSON " + json.dumps({"pass": bool(ok), **{k: round(v, 6) for k, v in out.items()}}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
