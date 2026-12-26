"""The WebGPU viewer's own shader functions (webgpu/facade.js), run on a real WebGPU device, against the numpy references that Blender's nodes and the first
viewer are tested against: WGSL == GLSL == numpy == Cycles. Also: the colour curve of both viewers is the same fit. Functions only.
Run: python3 eval/webgpu_parity.py <chrome>"""
import json
import os
import re
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glsl_runtime import CASES, N, OCC, ROOT, SEED, ST, compare  # noqa: E402

S = f"{SEED}, {OCC}, vec4f{ST}"
MAIN = {"facade": f"vec4f(lv_facade(q, {S}), 1.0)", "relief": f"vec4f(vec3f(lv_relief(q, {SEED}, vec4f{ST})), 1.0)", "led": "vec4f(lv_led(q.x, q.y, 1.7), 1.0)",
        "awning": f"vec4f(lv_awning(q, {SEED}, {ST[3]}, 1e-4), 1.0)", "dye": f"vec4f(lv_dye(q, {SEED}, {ST[3]}), 0.0, 1.0)",
        **{f"facade_aa_{k}": f"vec4f(lv_facade_aa(q, vec2f({c['step'][0]}, {c['step'][1]}), {S}), 1.0)" for k in ("far", "near") for c in CASES if c["name"] == "facade_aa_" + k},
        **{f"neon_{k}": f"vec4f(lv_neon(q, vec3f(0.9, 0.4, 0.1), {k / 2:.1f}, 1.7), 1.0)" for k in range(3)}}


def curve(path):
    return json.loads(re.search(r"TONE = /\*fit\*/(.*?)/\*end\*/", open(os.path.join(ROOT, path)).read(), re.S).group(1))


def main(chrome):
    data = {k: json.load(open(os.path.join(ROOT, "data", k + ".json"))) for k in ("facade", "led", "neon")}
    with tempfile.TemporaryDirectory() as d:
        json.dump({"n": N, "data": data, "cases": [{**c, "wgsl": MAIN[c["name"]]} for c in CASES]}, open(os.path.join(d, "cases.json"), "w"))
        r = subprocess.run(["node", os.path.join(ROOT, "eval", "webgpu_runtime.mjs"), chrome, d], capture_output=True, text=True, timeout=120)
        if r.returncode:
            print("WEBGPU_PARITY_JSON " + json.dumps({"pass": False, "error": (r.stderr + r.stdout)[-900:]}))
            return 1
        px = {c["name"]: np.fromfile(os.path.join(d, c["name"] + ".f32"), np.float32).reshape(N, N, 4) for c in CASES}
    out = compare(px, data)
    out["same_curve"] = curve("web/tone.js") == curve("webgpu/tone_data.js")
    ok = out["same_curve"] and all(v <= (0.02 if k == "facade_aa_far_err" else 0.01 if "err" in k and "led" not in k else 0.005) for k, v in out.items() if k != "same_curve")
    print("WEBGPU_PARITY_JSON " + json.dumps({"pass": bool(ok), "adapter": r.stdout.strip(), **{k: v if isinstance(v, bool) else round(v, 6) for k, v in out.items()}}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
