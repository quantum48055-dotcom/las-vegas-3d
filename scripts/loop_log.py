"""Close a loop: append state/loops.csv from state/metrics.json, update state/STATE.json (functions only).
Usage: python3 scripts/loop_log.py --loop N --phase P --objective "..." --score S --decision KEEP|REVERT --notes "..." --hint "..." [--commit SHA]"""
import argparse
import csv
import json
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    a = argparse.ArgumentParser()
    for k in ("loop", "phase", "objective", "score", "decision", "notes", "hint", "commit"):
        a.add_argument("--" + k, default="")
    a = a.parse_args()
    m = json.load(open(os.path.join(ROOT, "state", "metrics.json")))
    sp = os.path.join(ROOT, "state", "STATE.json")
    st = json.load(open(sp))
    keep, score, n = a.decision == "KEEP", int(a.score), int(a.loop)
    gates = " ".join(g if (m[g].get("pass", m[g].get("pass_automated"))) else g + "-FAIL" for g in ("G1", "G2", "G3", "G4"))
    gates = gates.replace("G2", "G2(live)" if "live" in m["G2"]["mode"] else "G2(static)")
    row = [n, a.phase, a.objective, score, gates + " pass", a.decision, m["G3"]["initial_mb"], m["G3"]["draw_calls"], m["G3"]["tris"],
           m["tiles"], m["geo"]["buildings"], m["geo"]["coverage_pct"], m["geo"]["landmark_err_pct"], m["G1"]["build_s"], a.notes]
    with open(os.path.join(ROOT, "state", "loops.csv"), "a", newline="") as f:
        csv.writer(f, lineterminator="\n").writerow(["" if v is None else v for v in row])
    st.update(loop=n + 1, lock=None, next_hint=a.hint)
    if keep:
        st["last_kept"] = score
        st["kept_commits"]["loop-%02d" % n] = a.commit
        if score > st["best"]:
            st["best"], st["best_loop"] = score, n
            best, latest = (os.path.join(ROOT, "state", "previews", d) for d in ("best", "latest"))
            for x in os.listdir(latest):
                shutil.copyfile(os.path.join(latest, x), os.path.join(best, x))
    json.dump(st, open(sp, "w"), indent=2, ensure_ascii=False)
    print(json.dumps({"loop": st["loop"], "last_kept": st["last_kept"], "best": st["best"]}))


if __name__ == "__main__":
    main()
