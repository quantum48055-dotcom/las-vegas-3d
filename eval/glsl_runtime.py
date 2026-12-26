"""Runtime GLSL parity (loop 14): the viewer's shaders, executed in headless Chrome, against the numpy references that the
Blender node groups are tested against too, so GLSL == numpy == Cycles. Functions only. Run: python3 eval/glsl_runtime.py <chrome>"""
import json
import os
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from facade_ref import awning_ref, dye_ref, facade_ref, relief_ref  # noqa: E402
from led_ref import led_ref  # noqa: E402
from neon_ref import neon_ref  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
N = 512
SEED, OCC, H = 0.3, 0.45, 150.0
ST = (0.7, 0.35, 3.0, 0.6)  # a styled facade: large panes in three parts, a third of the cells blank (loops 18, 27)
CASES = [
    {"name": "facade", "shader": "facade", "org": [0.013, 0.017], "step": [0.2503, 0.2503],
     "main": f"lvOut = vec4(lv_facade(q, {SEED}, {OCC}, vec4{ST}), 1.0);"},
    {"name": "facade_aa_far", "shader": "facade", "org": [0.013, 0.017], "step": [6.013, 7.017],
     "main": f"lvOut = vec4(lv_facade_aa(q, {SEED}, {OCC}, vec4{ST}), 1.0);"},
    {"name": "facade_aa_near", "shader": "facade", "org": [0.013, 0.017], "step": [0.0503, 0.0503],
     "main": f"lvOut = vec4(lv_facade_aa(q, {SEED}, {OCC}, vec4{ST}), 1.0);"},
    {"name": "relief", "shader": "facade", "org": [0.013, 0.017], "step": [0.0503, 0.0503], "main": f"lvOut = vec4(vec3(lv_relief(q, {SEED}, vec4{ST})), 1.0);"},
    {"name": "led", "shader": "led", "org": [0.0, 0.0], "step": [1.0 / N, 1.0 / N],
     "main": "lvOut = vec4(lv_led(q.x, q.y, 1.7), 1.0);"},
] + [{"name": f"neon_{k}", "shader": "neon", "org": [0.0131, 0.0], "step": [0.0503, 1.0 / N], "main": f"lvOut = vec4(lv_neon(q, vec3(0.9, 0.4, 0.1), {k / 2:.1f}, 1.7), 1.0);"} for k in range(3)] + [
    {"name": "awning", "shader": "facade", "org": [0.013, 0.017], "step": [0.1003, 0.0137], "main": f"lvOut = vec4(lv_awning(q, {SEED}, vec4{ST}.w, 1e-4), 1.0);"},
    {"name": "dye", "shader": "facade", "org": [0.013, 0.017], "step": [0.0203, 0.0077], "main": f"lvOut = vec4(lv_dye(q, {SEED}, vec4{ST}.w), 0.0, 1.0);"}]


def coords(case):
    i = np.arange(N, dtype=np.float32) + np.float32(0.5)
    x = np.float32(case["org"][0]) + i * np.float32(case["step"][0])
    y = np.float32(case["org"][1]) + i * np.float32(case["step"][1])
    return np.meshgrid(x, y)


def compare(px, load):
    out = {}
    X, Y = coords(CASES[0])
    ref = np.stack(facade_ref(X, Y, SEED, OCC, load["facade"], ST), -1)
    out["facade_mismatch"] = float(np.mean(np.abs(px["facade"][..., :3] - ref) > 0.02))
    big = np.stack(facade_ref(*np.meshgrid(np.arange(6000) * 0.1003, np.arange(4000) * 0.1507), SEED, OCC, load["facade"], ST), -1).mean((0, 1))
    far = px["facade_aa_far"][..., :3].reshape(-1, 3).mean(0)
    out["facade_aa_far_err"] = float(np.abs(far - big).max())
    X, Y = coords(CASES[2])
    ref = np.stack(facade_ref(X, Y, SEED, OCC, load["facade"], ST), -1)
    out["facade_aa_near_mean_err"] = float(np.abs(px["facade_aa_near"][..., :3].mean((0, 1)) - ref.mean((0, 1))).max())
    out["relief_mismatch"] = float(np.mean(np.abs(px["relief"][..., 0] - relief_ref(X, Y, SEED, load["facade"], ST)) > 0.02))
    X, Y = coords(CASES[4])
    out["led_max_err"] = float(np.abs(px["led"][..., :3] - led_ref(X.astype(float), Y.astype(float), 1.7, load["led"])).max())
    for k in range(3):
        X, Y = coords(CASES[5 + k])
        out[f"neon_{k}_mismatch"] = float(np.mean(np.abs(px[f"neon_{k}"][..., :3] - neon_ref(X.astype(float), Y.astype(float), (0.9, 0.4, 0.1), k / 2, 1.7, load["neon"])).max(-1) > 2 / 255))
    X, Y = coords(CASES[-1])
    on, number = dye_ref(X, Y, SEED, load["facade"], ST[3])
    out["dye_mismatch"] = float(np.mean((np.abs(px["dye"][..., 0] - on) > 0.02) | (on * np.abs(px["dye"][..., 1] - number) > 0.02)))
    X, Y = coords(CASES[-2])
    out["awning_mismatch"] = float(np.mean(np.abs(px["awning"][..., :3] - np.stack(awning_ref(X, Y, SEED, load["facade"], ST[3]), -1)).max(-1) > 0.02))
    return out


def main(chrome):
    with tempfile.TemporaryDirectory() as d:
        json.dump(CASES, open(os.path.join(d, "cases.json"), "w"))
        r = subprocess.run(["node", os.path.join(ROOT, "eval", "glsl_runtime.cjs"), chrome, d], capture_output=True, text=True, timeout=180)
        if r.returncode:
            print("GLSL_RUNTIME_JSON " + json.dumps({"pass": False, "error": r.stderr[-600:]}))
            return 1
        px = {c["name"]: np.fromfile(os.path.join(d, c["name"] + ".f32"), np.float32).reshape(N, N, 4) for c in CASES}
    load = {k: json.load(open(os.path.join(ROOT, "data", k + ".json"))) for k in ("facade", "led", "neon")}
    out = compare(px, load)
    ok = out["facade_mismatch"] <= 0.005 and out["relief_mismatch"] <= 0.005 and out["awning_mismatch"] <= 0.005 and out["dye_mismatch"] <= 0.005 and out["facade_aa_far_err"] <= 0.02 and out["facade_aa_near_mean_err"] <= 0.01 and \
        out["led_max_err"] <= 1 / 255 and all(v <= 0.005 for k, v in out.items() if k.startswith("neon_"))
    print("GLSL_RUNTIME_JSON " + json.dumps({"pass": bool(ok), **{k: round(v, 6) for k, v in out.items()}}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
