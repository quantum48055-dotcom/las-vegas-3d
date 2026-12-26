"""Blender's AgX view transform measured and fitted for the viewer (loop 47, functions only): three.js' own AgX lifts dark and middle tones by up
to 14 of 255. Model: matrix, log2, one curve of 65 points, power 2.4, matrix, sRGB. Writes web/tone.js; eval/tone_check.py tests it.

Run: python3 blender/tone_fit.py      (pip bpy; a minute)"""
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LO, HI = -12.47393, 4.026069  # log2 range of AgX: 10 stops below, 6.5 above middle grey 0.18
OUT = os.path.join(ROOT, "web", "tone.js")


def samples(n=128, seed=1):
    """n x n scene-linear colours: a grey ramp, then every hue and saturation over 21 stops."""
    r = np.random.default_rng(seed)
    lum, hue, sat = 2.0 ** r.uniform(-14, 7, (n * n, 1)), r.uniform(0, 1, (n * n, 3)), r.uniform(0, 1, (n * n, 1))
    c = lum * (1 - sat + sat * hue / hue.max(1, keepdims=True))
    c[: n * n // 8] = 2.0 ** np.linspace(-14, 7, n * n // 8)[:, None]
    return c


def blender_view(c, tmp):
    """What Blender makes of scene-linear colours: written through the AgX view as a 16 bit PNG and read back (0..1 display values)."""
    import bpy
    n = int(len(c) ** 0.5)
    s = bpy.data.scenes.new("tone")
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "None"
    for k, v in (("file_format", "PNG"), ("color_mode", "RGB"), ("color_depth", "16")):
        setattr(s.render.image_settings, k, v)
    s.render.dither_intensity = 0
    im = bpy.data.images.new("tone", n, n, float_buffer=True)
    im.colorspace_settings.name = "Linear Rec.709"
    im.pixels.foreach_set(np.concatenate([c, np.ones((len(c), 1))], 1).astype(np.float32).ravel())
    im.update()
    im.save_render(tmp, scene=s)
    back = bpy.data.images.load(tmp)
    back.colorspace_settings.name = "Non-Color"
    a = np.empty(len(c) * 4, np.float32)
    back.pixels.foreach_get(a)
    return a.reshape(-1, 4)[:, :3].astype(float)


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - 0.055)


def tone(c, m):
    """The viewer's tone curve (web/tone.js GLSL) in numpy."""
    k = np.asarray(m["curve"])
    x = np.clip((np.log2(np.maximum(c @ np.asarray(m["to"]).T, 1e-10)) - LO) / (HI - LO), 0, 1) * (len(k) - 1)
    return srgb(np.interp(x, np.arange(len(k)), k) ** 2.4 @ np.asarray(m["back"]).T)


def fit(c, want):
    from scipy.interpolate import PchipInterpolator
    from scipy.optimize import least_squares
    knots, fine = np.linspace(0, 1, 17), np.linspace(0, 1, 65)
    pick = np.r_[np.arange(0, len(c) // 8, 16), np.random.default_rng(0).choice(np.arange(len(c) // 8, len(c)), 2500, replace=False)]
    un = lambda p: {"to": p[:9].reshape(3, 3), "back": p[9:18].reshape(3, 3), "curve": PchipInterpolator(knots, np.cumsum(np.abs(p[18:])))(fine)}  # noqa: E731
    grey = np.interp(knots, (np.log2(c[: len(c) // 8, 0]) - LO) / (HI - LO), want[: len(c) // 8, 0])
    mix = lambda k: np.eye(3) * (1 - 3 * k) + k  # noqa: E731
    p0 = np.concatenate([mix(0.12).ravel(), np.linalg.inv(mix(0.12)).ravel(), np.diff(np.r_[0, np.maximum.accumulate(grey)])])
    r = least_squares(lambda p: ((tone(c[pick], un(p)) - want[pick]) * 255).ravel(), p0, loss="soft_l1", f_scale=2, max_nfev=60, x_scale=np.maximum(np.abs(p0), 0.02))
    return {k: np.round(v, 5).tolist() for k, v in un(r.x).items()}


def main():
    c = samples()
    want = blender_view(c, os.path.join(ROOT, "build", "tone.png"))
    m = fit(c, want)
    d = np.abs(tone(c, m) - want) * 255
    print("TONE_FIT", json.dumps({"mean": round(float(d.mean()), 3), "p99": round(float(np.percentile(d, 99)), 2), "max": round(float(d.max()), 1)}))
    text = open(OUT).read() if os.path.exists(OUT) else ""
    a, b = text.index("/*fit*/") + 7, text.index("/*end*/")
    open(OUT, "w").write(text[:a] + json.dumps(m) + text[b:])


if __name__ == "__main__":
    sys.path.insert(0, ROOT)
    main()
