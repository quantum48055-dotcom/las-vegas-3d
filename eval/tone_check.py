"""Loop 47: the viewer's colour curve (web/tone.js) against Blender's own AgX view: a fresh set of colours goes through Blender and through the
numpy twin of the shader; mean difference at most 0.5 of 255, 99 % of the channels within 2.5."""
import json
import os
import re
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def constants():
    return json.loads(re.search(r"/\*fit\*/(.*)/\*end\*/", open(os.path.join(ROOT, "web", "tone.js")).read()).group(1))


def main():
    sys.path.insert(0, ROOT)
    from blender.tone_fit import blender_view, samples, tone
    os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
    c = samples(64, seed=7)
    d = np.abs(tone(c, constants()) - blender_view(c, os.path.join(ROOT, "build", "tone_check.png"))) * 255
    out = {"mean": round(float(d.mean()), 3), "p99": round(float(np.percentile(d, 99)), 2), "max": round(float(d.max()), 1)}
    print("TONE", json.dumps({"pass": out["mean"] <= 0.5 and out["p99"] <= 2.5, **out}))


if __name__ == "__main__":
    main()
