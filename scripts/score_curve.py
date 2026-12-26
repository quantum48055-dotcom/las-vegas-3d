"""Score per loop (loop 50): state/loops.csv -> state/score_curve.png and the loop table of CHANGELOG.md. Run: python3 scripts/score_curve.py"""
import csv
import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INK, MUTED, GRID, SURFACE, LINE = "#0b0b0b", "#898781", "#e1e0d9", "#fcfcfb", "#2a78d6"
W, H, LEFT, RIGHT, TOP, BOTTOM, SS = 1280, 640, 70, 90, 110, 70, 2


def rows():
    return list(csv.DictReader(open(os.path.join(ROOT, "state", "loops.csv"))))


def curve(data, path):
    im = Image.new("RGB", (W * SS, H * SS), SURFACE)
    d = ImageDraw.Draw(im)
    font = lambda px: ImageFont.load_default(px * SS)  # noqa: E731
    last = max(int(r["loop"]) for r in data)
    x = lambda n: (LEFT + (W - LEFT - RIGHT) * (n - 1) / (last - 1)) * SS  # noqa: E731
    y = lambda s: (H - BOTTOM - (H - TOP - BOTTOM) * s / 100) * SS  # noqa: E731
    text = lambda px, py, t, size, fill, anchor: d.text((px, py), t, font=font(size), fill=fill, anchor=anchor)  # noqa: E731
    for s in range(0, 101, 25):
        d.line([(LEFT * SS, y(s)), ((W - RIGHT) * SS, y(s))], fill=GRID, width=SS)
        text((LEFT - 12) * SS, y(s), str(s), 15, MUTED, "rm")
    for n in [1, *range(10, last + 1, 10)]:
        text(x(n), (H - BOTTOM + 14) * SS, str(n), 15, MUTED, "mt")
    kept = [(int(r["loop"]), int(float(r["score"]))) for r in data if r["decision"] == "KEEP"]
    undone = [int(r["loop"]) for r in data if r["decision"] != "KEEP"]
    d.line([(x(n), y(s)) for n, s in kept], fill=LINE, width=2 * SS, joint="curve")
    for n, s in kept:
        d.ellipse([x(n) - 4 * SS, y(s) - 4 * SS, x(n) + 4 * SS, y(s) + 4 * SS], fill=LINE, outline=SURFACE, width=SS)
    for n in undone:  # an undone loop sits on the line at the score the build went back to
        s = [q for m, q in kept if m < n][-1]
        d.ellipse([x(n) - 5 * SS, y(s) - 5 * SS, x(n) + 5 * SS, y(s) + 5 * SS], fill=SURFACE, outline=MUTED, width=2 * SS)
    text(x(kept[0][0]), y(kept[0][1]) - 14 * SS, str(kept[0][1]), 18, INK, "mb")
    text(x(kept[-1][0]) + 14 * SS, y(kept[-1][1]), str(kept[-1][1]), 22, INK, "lm")
    text(LEFT * SS, 28 * SS, f"Score per loop, 1 to {last}", 26, INK, "lt")
    text(LEFT * SS, 66 * SS, f"Out of 100. {len(kept)} loops kept" + (f", {len(undone)} undone (open circles)" if undone else ""), 16, MUTED, "lt")
    im.resize((W, H), Image.LANCZOS).save(path, optimize=True)


def changelog(data, path):
    head = ["# Changelog", "", "One line per loop of the 50-loop run: what it brought and the score out of 100. The score rounds down; an undone loop shows the score that stayed.", "",
            "![Score per loop](state/score_curve.png)", "", "| Loop | Score | | What |", "|---|---|---|---|"]
    out, keep = [], 0
    for r in data:
        keep = int(float(r["score"])) if r["decision"] == "KEEP" else keep
        out.append(f"| {r['loop']} | {keep} | {'kept' if r['decision'] == 'KEEP' else 'undone'} | {r['objective'].replace('|', '/')} |")
    open(path, "w").write("\n".join(head + out) + "\n")


def main():
    data = rows()
    curve(data, os.path.join(ROOT, "state", "score_curve.png"))
    changelog(data, os.path.join(ROOT, "CHANGELOG.md"))
    print("CURVE_OK", len(data))


if __name__ == "__main__":
    main()
