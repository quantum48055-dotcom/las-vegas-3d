"""Side-by-side picture and numbers of the WebGPU version (functions only): Blender, the loop 50 viewer and the WebGPU page, same cameras.
Usage: python3 eval/webgpu_compare.py <loop 50 pictures> <WebGPU pictures> <out.jpg> cam,cam,...    (all pictures <cam>.png, loop 50's viewer ones viewer_<cam>.png)
Prints mean colour differences to Blender, 0 to 255."""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

TITLES = ("Blender (Cycles)", "Loop 50 viewer (WebGL)", "WebGPU with Blender light")


def load(path, size=(640, 360)):
    return Image.open(path).convert("RGB").resize(size, Image.LANCZOS)


def main(old, new, out, cams):
    rows, res = [], {}
    for c in cams:
        p = [load(os.path.join(old, c + ".png")), load(os.path.join(old, f"viewer_{c}.png")), load(os.path.join(new, c + ".png"))]
        a = [np.asarray(x, float) for x in p]
        res[c] = {"loop50": round(float(np.abs(a[1] - a[0]).mean()), 2), "webgpu": round(float(np.abs(a[2] - a[0]).mean()), 2)}
        rows.append(p)
    res["mean"] = {k: round(sum(res[c][k] for c in cams) / len(cams), 2) for k in ("loop50", "webgpu")}
    gap, top = 6, 40
    sheet = Image.new("RGB", (3 * 640 + 2 * gap, top + len(rows) * (360 + gap) - gap), (16, 18, 24))
    d, font = ImageDraw.Draw(sheet), ImageFont.load_default(22)
    for k, t in enumerate(TITLES):
        d.text((k * (640 + gap) + 12, 8), t, fill=(235, 235, 235), font=font)
    for j, p in enumerate(rows):
        for k, im in enumerate(p):
            sheet.paste(im, (k * (640 + gap), top + j * (360 + gap)))
    sheet.save(out, quality=90)
    print("COMPARE_JSON", json.dumps(res))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4].split(","))
