"""Las Vegas 3D evaluator harness (functions only).

Usage: python3 eval/run_eval.py [--loop N] [--out state/metrics.json]
Runs: G1 geo build + Blender preview, G2 viewer streaming (Playwright if a Chromium exists, else a
static check), G3 web budget, G4 automated IP/data scan, facade parity, determinism, code health,
geo metrics. Writes metrics.json with gates + measured values + automatic sub-scores.
Day look, night look, web experience and the G4 visual check are scored by the Evaluator from the
previews and viewer screenshots on top of these numbers.
"""
import ast
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.environ.get("LV_TOOLS", os.path.expanduser("~/.lv3d_tools"))
BUDGET = {"initial_mb": 12.0, "tile_mb": 2.0, "draw_calls": 250, "tris": 2_500_000, "tris_mobile": 600_000}
TEXT_EXT = {".py", ".js", ".glsl", ".html", ".json", ".md", ".sh", ".ipynb", ".css", ".txt", ".csv"}
MEDIA_EXT = {".png", ".jpg", ".jpeg", ".webp", ".ktx2", ".hdr", ".exr", ".mp4", ".webm", ".wav", ".mp3", ".ogg", ".gif", ".svg"}
# Data rule: never photoreal 3D tiles, scraped photogrammetry or satellite imagery sources.
FORBIDDEN_SOURCES = [r"tile\.googleapis\.com", r"photorealistic\s*3d\s*tiles\s*api", r"ion\.cesium\.com",
                     r"api\.mapbox\.com/v4/mapbox\.satellite", r"World_Imagery", r"virtualearth\.net",
                     r"khms\d?\.google", r"mt\d\.google\.com/vt"]
# Brand terms: allowed only as plain-text place-name labels (data/landmarks.json, hotspot labels, OSM).
BRAND_TERMS = ["Bellagio", "Caesars", "MGM Grand", "Wynn", "Encore", "Venetian", "Palazzo", "Luxor", "Excalibur",
               "Mandalay Bay", "Mirage", "Tropicana", "Cosmopolitan", "Flamingo", "Circus Circus",
               "Treasure Island", "Golden Nugget", "Binion", "Fontainebleau", "Resorts World",
               "Planet Hollywood", "New York-New York", "Park MGM", "Harrah", "Horseshoe", "Fremont Street Experience",
               "Cirque du Soleil", "Coca-Cola", "M&M"]
LABEL_FILES = {"data/landmarks.json", "state/SPEC.md", "eval/run_eval.py"}


def run(cmd, timeout=900, env=None):
    t0 = time.time()
    try:
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout, env=env)
        return r.returncode, r.stdout, r.stderr, round(time.time() - t0, 2)
    except subprocess.TimeoutExpired as e:
        return 124, e.stdout or "", (e.stderr or "") + "\nTIMEOUT", round(time.time() - t0, 2)


def tracebacks(*texts):
    return any("Traceback (most recent call last)" in (t or "") for t in texts)


def blender_cmd(script, *args):
    exe = shutil.which("blender") or (os.path.join(TOOLS, "blender", "blender") if os.path.exists(os.path.join(TOOLS, "blender", "blender")) else None)
    if exe:
        return [exe, "-b", "--factory-startup", "-P", script, "--", *args]
    return [sys.executable, script, *args]


def tagged_json(stdout, tag):
    for line in stdout.splitlines():
        if line.startswith(tag + " "):
            return json.loads(line[len(tag) + 1:])
    return None


def gate_g1():
    rc, out, err, secs = run([sys.executable, "-m", "geo.build_tiles", "--force"])
    build = tagged_json("BUILD " + out.strip().splitlines()[-1], "BUILD") if rc == 0 and out.strip() else None
    prc, pout, perr, psecs = run(blender_cmd("blender/preview.py"))
    preview = tagged_json(pout, "PREVIEW_OK")
    ok = rc == 0 and prc == 0 and preview is not None and not tracebacks(out, err, pout, perr)
    return {"pass": ok, "build": build, "build_s": secs, "preview": preview, "preview_s": psecs,
            "errors": [x for x in (err[-800:] if rc else "", perr[-800:] if prc else "") if x]}


def load_manifest():
    with open(os.path.join(ROOT, "web", "tiles", "manifest.json")) as f:
        return json.load(f)


def find_chromium():
    hits = glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium*/chrome-linux*/chrome")) + \
        glob.glob("/opt/pw-browsers/chromium*/chrome-linux*/chrome")
    for name in ("chromium", "chromium-browser", "google-chrome"):
        if shutil.which(name):
            hits.append(shutil.which(name))
    return hits[0] if hits else None


def three_local_version():
    pj = os.path.join(TOOLS, "node_modules", "three", "package.json")
    return json.load(open(pj))["version"] if os.path.exists(pj) else None


def gate_g2(manifest):
    chrome = find_chromium()
    if chrome:
        rc, out, err, secs = run(["node", "eval/probe.js", chrome], timeout=300,
                                 env={**os.environ, "NODE_PATH": os.path.join(TOOLS, "node_modules")})
        probe = tagged_json(out, "PROBE_JSON")
        ok = rc == 0 and probe is not None and not probe.get("errors") and probe["tilesLoaded"] == probe["tilesTotal"]
        return {"pass": ok, "mode": "playwright", "probe": probe, "stderr": err[-500:]}
    # Static fallback: every tile referenced exists and parses, main.js parses, import map pinned and resolvable.
    issues = []
    for t in manifest["tiles"]:
        path = os.path.join(ROOT, "web", t["url"])
        if not os.path.exists(path):
            issues.append("missing tile " + t["url"])
            continue
        with open(path, "rb") as f:
            if f.read(4) != b"glTF":
                issues.append("bad GLB magic " + t["url"])
    rc, _, err, _ = run(["node", "--check", "web/main.js"])
    if rc:
        issues.append("main.js syntax: " + err[-300:])
    html = open(os.path.join(ROOT, "web", "index.html")).read()
    cfg = json.load(open(os.path.join(ROOT, "web", "config.json")))
    pins = set(re.findall(r"three@([0-9.]+)", html))
    if pins != {cfg["three_version"]}:
        issues.append(f"import map pins {pins} != config {cfg['three_version']}")
    local = three_local_version()
    if local and local != cfg["three_version"]:
        issues.append(f"local three {local} != pinned {cfg['three_version']}")
    if local and not os.path.exists(os.path.join(TOOLS, "node_modules", "three", "examples", "jsm", "loaders", "GLTFLoader.js")):
        issues.append("GLTFLoader missing from pinned three")
    if not manifest.get("tour", {}).get("points"):
        issues.append("no tour in manifest")
    gt = os.path.join(TOOLS, "node_modules", ".bin", "gltf-transform")
    validated = 0
    if os.path.exists(gt):
        for t in manifest["tiles"]:
            rc, out, err, _ = run([gt, "validate", os.path.join("web", t["url"]), "--format", "csv"], timeout=120)
            rows = [r.split(",") for r in out.strip().splitlines()[1:] if r.count(",") >= 3]
            if rc != 0 or any(r[-2] == "0" for r in rows):  # severity 0 = error
                issues.append(f"glTF validator errors in {t['url']}")
            else:
                validated += 1
    return {"pass": not issues, "mode": "static (no Chromium)", "issues": issues, "validated_tiles": validated,
            "three_local": local}


def gate_g3(manifest, g2):
    web = os.path.join(ROOT, "web")
    shell = sum(os.path.getsize(os.path.join(web, f)) for f in ("index.html", "main.js", "config.json", "facade.glsl"))
    shell += os.path.getsize(os.path.join(web, "tiles", "manifest.json"))
    three_dir = os.path.join(TOOLS, "node_modules", "three")
    lib = 0
    for rel in ("build/three.module.js", "build/three.core.js", "examples/jsm/loaders/GLTFLoader.js",
                "examples/jsm/utils/BufferGeometryUtils.js"):
        p = os.path.join(three_dir, rel)
        lib += os.path.getsize(p) if os.path.exists(p) else 0
    tiles_bytes = sum(t["bytes"] for t in manifest["tiles"])  # Loop 1 viewer loads every tile at start
    max_tile = max((t["bytes"] for t in manifest["tiles"]), default=0)
    probe = g2.get("probe") or {}
    calls = probe.get("calls", sum(t["primitives"] for t in manifest["tiles"]))
    tris = probe.get("triangles", sum(t["tris"] for t in manifest["tiles"]))
    initial_mb = (shell + lib + tiles_bytes) / 1e6
    ok = initial_mb <= BUDGET["initial_mb"] and max_tile / 1e6 <= BUDGET["tile_mb"] and \
        calls <= BUDGET["draw_calls"] and tris <= BUDGET["tris"]
    return {"pass": ok, "initial_mb": round(initial_mb, 3), "three_lib_mb": round(lib / 1e6, 3),
            "max_tile_mb": round(max_tile / 1e6, 4), "draw_calls": calls, "tris": tris,
            "measured": "probe" if probe else "estimated from GLB primitives", "budget": BUDGET}


def repo_files():
    out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT,
                         capture_output=True, text=True).stdout.split()
    return [f for f in out if os.path.isfile(os.path.join(ROOT, f))]


def gate_g4():
    findings = []
    assets = open(os.path.join(ROOT, "ASSETS.md")).read() if os.path.exists(os.path.join(ROOT, "ASSETS.md")) else ""
    for rel in repo_files():
        ext = os.path.splitext(rel)[1].lower()
        if ext in MEDIA_EXT and not rel.startswith("state/previews/") and os.path.basename(rel) not in assets:
            findings.append(f"unlisted media file {rel} (must be generated or CC0 in ASSETS.md)")
        if ext not in TEXT_EXT or rel in LABEL_FILES or rel.startswith("data/osm/"):
            continue
        text = open(os.path.join(ROOT, rel), encoding="utf-8", errors="ignore").read()
        for pat in FORBIDDEN_SOURCES:
            if re.search(pat, text, re.I):
                findings.append(f"forbidden data source pattern '{pat}' in {rel}")
        if rel.startswith(("web/", "blender/", "geo/")) or rel.startswith("data/signage"):
            for term in BRAND_TERMS:
                if re.search(r"\b" + re.escape(term) + r"\b", text, re.I):
                    findings.append(f"brand term '{term}' in display/content file {rel}")
    for t in glob.glob(os.path.join(ROOT, "web", "tiles", "*.glb")):
        from_json = json.dumps(_glb_json(t))
        if '"images"' in from_json and '"images": []' not in from_json:
            findings.append(f"embedded image in {os.path.basename(t)}: needs provenance check")
    credits_ok = "OpenStreetMap contributors" in open(os.path.join(ROOT, "web", "index.html")).read()
    if not credits_ok:
        findings.append("viewer lacks '© OpenStreetMap contributors' credit")
    return {"pass_automated": not findings, "findings": findings, "visual_check": "pending Evaluator"}


def _glb_json(path):
    sys.path.insert(0, ROOT)
    from geo.export import read_glb_json
    return read_glb_json(path)


def facade_parity():
    rc, out, err, secs = run(blender_cmd("eval/parity_blender.py"), timeout=300)
    blender = tagged_json(out, "PARITY_JSON")
    glsl = open(os.path.join(ROOT, "web", "facade.glsl")).read()
    params = json.load(open(os.path.join(ROOT, "data", "facade.json")))
    uniform_map = {"bay_w_m": "uBayW", "floor_h_m": "uFloorH", "window_w_m": "uWinW", "window_h_m": "uWinH",
                   "sill_m": "uSill", "hash_ku": "uHashKu", "hash_kv": "uHashKv", "hash_k2": "uHashK2"}
    missing = [u for k, u in uniform_map.items() if k in params and f"uniform float {u};" not in glsl]
    structure = all(s in glsl for s in ("fract(cell.x * uHashKu + cell.y * uHashKv + seed)", "fract(q * (q + uHashK2))",
                                        "step(uSill, local.y)", "floor(uvm / cellSize)"))
    glsl_ok = not missing and structure
    return {"blender_numeric": blender, "glsl_structural": glsl_ok, "glsl_missing_uniforms": missing,
            "glsl_runtime": "pending (needs headless Chromium)",
            "pass": bool(blender and blender.get("pass")) and glsl_ok, "secs": secs}


def determinism():
    def digest():
        h = hashlib.sha256()
        for p in sorted(glob.glob(os.path.join(ROOT, "web", "tiles", "*.glb"))):
            h.update(open(p, "rb").read())
        return h.hexdigest()[:16]
    a = digest()
    run([sys.executable, "-m", "geo.build_tiles", "--force"])
    b = digest()
    return {"pass": a == b, "digest": b}


def functions_only():
    offenders = []
    for d in ("geo", "blender", "eval"):
        for p in glob.glob(os.path.join(ROOT, d, "*.py")):
            tree = ast.parse(open(p).read())
            if any(isinstance(n, ast.ClassDef) for n in ast.walk(tree)):
                offenders.append(os.path.relpath(p, ROOT))
    return {"pass": not offenders, "offenders": offenders}


def geo_metrics():
    """Hero coverage vs OSM and landmark height error. Needs cached OSM (Loop 2+)."""
    osm = glob.glob(os.path.join(ROOT, "data", "osm", "*.geojson.gz"))
    man = load_manifest()
    real_tiles = [t for t in man["tiles"] if t["kind"] != "placeholder"]
    return {"osm_files": len(osm), "real_tiles": len(real_tiles), "buildings": man.get("buildings", 0),
            "coverage_pct": man.get("coverage_pct"), "landmark_err_pct": man.get("landmark_err_pct"),
            "dem_files": len(glob.glob(os.path.join(ROOT, "data", "dem", "*.tif")))}


def auto_scores(m):
    g = m["geo"]
    geo = 0.0
    if g["coverage_pct"] is not None:
        geo += 10.0 * min(1.0, g["coverage_pct"] / 95.0)
    if g["landmark_err_pct"] is not None:
        geo += 7.0 * max(0.0, 1.0 - max(0.0, g["landmark_err_pct"] - 3.0) / 10.0)
    geo += 4.0 if g["dem_files"] else 0.0  # skyline credit needs DEM; road alignment scored by Evaluator
    readme = os.path.exists(os.path.join(ROOT, "README.md")) and os.path.exists(os.path.join(ROOT, "ASSETS.md"))
    data_driven = all(os.path.exists(os.path.join(ROOT, "data", f)) for f in
                      ("aoi.json", "landmarks.json", "splines.json", "lighting.json", "cameras.json", "facade.json"))
    parity = 3.0 if m["parity"]["pass"] and m["parity"]["glsl_runtime"].startswith("pass") else (2.0 if m["parity"]["pass"] else 0.0)
    code = (3.0 if m["functions_only"]["pass"] else 0.0) + (3.0 if data_driven else 0.0) + \
        (3.0 if m["determinism"]["pass"] else 0.0) + parity + (3.0 if readme else 0.0)
    return {"geo_fidelity": round(geo, 1), "code_health": round(code, 1)}


def main():
    loop = int(sys.argv[sys.argv.index("--loop") + 1]) if "--loop" in sys.argv else None
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else os.path.join(ROOT, "state", "metrics.json")
    t0 = time.time()
    m = {"loop": loop}
    m["G1"] = gate_g1()
    manifest = load_manifest()
    m["G2"] = gate_g2(manifest)
    m["G3"] = gate_g3(manifest, m["G2"])
    m["G4"] = gate_g4()
    m["parity"] = facade_parity()
    m["determinism"] = determinism()
    m["functions_only"] = functions_only()
    m["geo"] = geo_metrics()
    m["auto_subscores"] = auto_scores(m)
    m["gates_automated_pass"] = all([m["G1"]["pass"], m["G2"]["pass"], m["G3"]["pass"], m["G4"]["pass_automated"]])
    m["tiles"] = len(manifest["tiles"])
    m["eval_s"] = round(time.time() - t0, 1)
    with open(out, "w") as f:
        json.dump(m, f, indent=2)
    print(json.dumps({"gates_automated_pass": m["gates_automated_pass"], "G1": m["G1"]["pass"], "G2": m["G2"]["pass"],
                      "G3": m["G3"]["pass"], "G4_auto": m["G4"]["pass_automated"], "parity": m["parity"]["pass"],
                      "auto_subscores": m["auto_subscores"], "eval_s": m["eval_s"]}))
    return 0 if m["gates_automated_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
