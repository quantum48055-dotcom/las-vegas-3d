"""Films and stills (loops 42 and 43): every frame of a clip is there, whole, neither black nor equal to its neighbour, the picture changes
smoothly, and the MP4 lasts as long as data/cinematic.json says. Usage: python3 eval/film_check.py <dir with clips> [quality] [--ship]; prints FILM_JSON."""
import json
import os
import re
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def seconds_of(path):
    out = subprocess.run(["ffmpeg", "-i", path], capture_output=True, text=True).stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out)
    return round(int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]), 2) if m else None


def clip_report(folder, clip, fps, step):
    count = int(clip["seconds"] * fps)
    want = [os.path.join(folder, clip["id"], f"{k:04d}.png") for k in range(0, count, step)]
    have = [p for p in want if os.path.exists(p)]
    small = [np.asarray(Image.open(p).convert("RGB").resize((160, 90)), float) for p in have]
    jumps = [float(np.abs(a - b).mean()) for a, b in zip(small, small[1:])]
    mp4 = os.path.join(folder, clip["id"] + ".mp4")
    secs = seconds_of(mp4) if os.path.exists(mp4) else None
    r = {"frames": len(have), "wanted": len(want), "darkest_mean": round(min((float(s.mean()) for s in small), default=0), 1),
         "smallest_change": round(min(jumps, default=0), 3), "largest_change": round(max(jumps, default=0), 2), "median_change": round(float(np.median(jumps)), 3) if jumps else 0,
         "mp4_seconds": secs, "mb": round(os.path.getsize(mp4) / 1e6, 2) if secs else None}
    r["pass"] = len(have) == len(want) and r["darkest_mean"] > 3 and r["smallest_change"] > 0.01 and (step > 4 or r["largest_change"] < 6 * max(r["median_change"], 0.5)) and secs is not None and abs(secs - clip["seconds"]) < 0.3 + 0.7 * step / fps
    return r


def main():
    folder, quality = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "previews"
    cfg = json.load(open(os.path.join(ROOT, "data", "cinematic.json")))
    clips = {c["id"]: clip_report(folder, c, cfg["fps"], cfg[quality]["step"]) for c in cfg["clips"] if os.path.isdir(os.path.join(folder, c["id"]))}
    stills = {}
    for s in cfg["stills"]:
        p = os.path.join(folder, "stills", s["id"] + ".png")
        if os.path.exists(p):
            a = np.asarray(Image.open(p).convert("RGB"), float)
            stills[s["id"]] = {"size": [a.shape[1], a.shape[0]], "mean": round(float(a.mean()), 1), "white_pct": round(100 * float((a.min(2) > 252).mean()), 2)}
    ok = all(c["pass"] for c in clips.values()) and all(s["mean"] > 8 and s["white_pct"] < 3 for s in stills.values()) and bool(clips or stills)
    if "--ship" in sys.argv:  # the previews that go with the repository: both MP4s and the stills as JPEG
        out = os.path.join(ROOT, "state", "films")
        os.makedirs(out, exist_ok=True)
        for c in clips:
            shutil.copy(os.path.join(folder, c + ".mp4"), out)
        for s in stills:
            Image.open(os.path.join(folder, "stills", s + ".png")).convert("RGB").save(os.path.join(out, s + ".jpg"), quality=88)
    print("FILM_JSON " + json.dumps({"pass": ok, "clips": clips, "stills": stills}))


if __name__ == "__main__":
    main()
