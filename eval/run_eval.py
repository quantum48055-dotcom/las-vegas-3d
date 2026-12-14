"""Las Vegas 3D evaluator harness (functions only).

Usage: python3 eval/run_eval.py [--loop N] [--out state/metrics.json]
Runs: G1 geo build + Blender preview, G2 viewer streaming (Playwright if a Chromium exists, else a
static check), G3 web budget, G4 automated IP/data scan, facade parity, determinism, code health,
geo metrics. Writes metrics.json with gates + measured values + automatic sub-scores.
Day look, night look, web experience and the G4 visual check are scored by the Evaluator from the
previews and viewer screenshots on top of these numbers.
"""
import ast
import math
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
        # Loop 12: tiles stream by view, so the start view's wanted set must be resident (not every tile).
        ok = rc == 0 and probe is not None and not probe.get("errors") and probe.get("wantedMissing", 1) == 0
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
    shell = sum(os.path.getsize(os.path.join(web, f)) for f in ("index.html", "main.js", "tod.js", "hotspots.js", "stream.js",
                                                                  "config.json", "facade.glsl", "carpet.glsl"))
    shell += os.path.getsize(os.path.join(web, "tiles", "manifest.json"))
    three_dir = os.path.join(TOOLS, "node_modules", "three")
    lib = 0
    for rel in ("build/three.module.js", "build/three.core.js", "examples/jsm/loaders/GLTFLoader.js",
                "examples/jsm/utils/BufferGeometryUtils.js", "examples/jsm/controls/OrbitControls.js"):
        p = os.path.join(three_dir, rel)
        lib += os.path.getsize(p) if os.path.exists(p) else 0
    # Loop 12 (#7): the viewer streams tiles by view; the initial load is the start camera's wanted set
    # (eval/stream_check.mjs runs web/stream.js on the built manifest). Falls back to every tile.
    sc = stream_check()
    all_bytes = sum(t["bytes"] for t in manifest["tiles"])
    tiles_bytes = sc["start_tiles_mb"] * 1e6 if sc.get("start_tiles_mb") is not None else all_bytes
    max_tile = max((t["bytes"] for t in manifest["tiles"]), default=0)
    probe = g2.get("probe") or {}
    calls = probe.get("calls", sum(t["primitives"] for t in manifest["tiles"]))
    tris = probe.get("triangles", sum(t["tris"] for t in manifest["tiles"]))
    initial_mb = (shell + lib + tiles_bytes) / 1e6
    ok = initial_mb <= BUDGET["initial_mb"] and max_tile / 1e6 <= BUDGET["tile_mb"] and \
        calls <= BUDGET["draw_calls"] and tris <= BUDGET["tris"]
    return {"pass": ok, "initial_mb": round(initial_mb, 3), "initial_mb_all_tiles": round((shell + lib + all_bytes) / 1e6, 3),
            "three_lib_mb": round(lib / 1e6, 3),
            "max_tile_mb": round(max_tile / 1e6, 4), "draw_calls": calls, "tris": tris,
            "measured": "probe" if probe else "estimated from GLB primitives", "budget": BUDGET}


def stream_check():
    """Tile streaming (loop 12, #7): web/stream.js run in Node against the built manifest (start sets per camera
    and fly-to view vs projected visibility, tour simulation with pop-in, LRU stress, determinism, wiring)."""
    node = shutil.which("node") or "node"
    rc, out, err, secs = run([node, os.path.join(ROOT, "eval", "stream_check.mjs")], timeout=120)
    return tagged_json(out, "STREAM_JSON") or {"pass": False, "error": err[-300:]}


def flat_facade_check():
    """Loop 12 (#40): flat facade parts (segments <= 8, e.g. the pyramid) carry planar u per face. Built through
    geo/landmarks.py: per triangle the in-plane gradient of u must be horizontal (no vertical component, so window
    columns stay vertical in the face), and each face's base edge spans a whole number of bays."""
    sys.path.insert(0, ROOT)
    import numpy as np
    from geo.landmarks import landmark_meshes
    from collections import defaultdict
    bay = json.load(open(os.path.join(ROOT, "data", "facade.json")))["bay_w_m"]
    rows = []
    for lm in json.load(open(os.path.join(ROOT, "data", "landmarks.json")))["landmarks"]:
        if "profile" not in lm or int(lm.get("segments", 48)) > 8:
            continue
        parts = {k for k, v in lm["parts"].items() if v.get("facade_type") is not None}
        if not parts:
            continue
        meshes, _ = landmark_meshes(lm, defaultdict(int), 0.5)
        for name, prims in meshes:
            if name.split("__")[-1] not in parts:
                continue
            p = prims[0]
            tri = p["positions"][p["indices"]].reshape(-1, 3, 3).astype(float)
            u = p["uvs"][p["indices"], 0].reshape(-1, 3).astype(float)
            e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
            du1, du2 = u[:, 1] - u[:, 0], u[:, 2] - u[:, 0]
            # gradient of u in the triangle plane: g = a e1 + b e2 with g.e1 = du1, g.e2 = du2
            g11, g12, g22 = (e1 * e1).sum(1), (e1 * e2).sum(1), (e2 * e2).sum(1)
            det = g11 * g22 - g12 * g12
            a = (du1 * g22 - du2 * g12) / det
            b = (du2 * g11 - du1 * g12) / det
            g = a[:, None] * e1 + b[:, None] * e2
            vert = np.abs(g[:, 1]) / np.maximum(np.linalg.norm(g, axis=1), 1e-9)
            base = tri[:, :, 1].min() + 1e-3
            spans = []
            for k in range(len(tri)):
                at_base = tri[k, :, 1] <= base
                if at_base.sum() == 2:
                    spans.append(abs(u[k][at_base][0] - u[k][at_base][1]))
            whole = [abs(s / bay - round(s / bay)) < 1e-3 for s in spans]
            rows.append({"part": name, "triangles": int(len(tri)), "max_vertical_grad": round(float(vert.max()), 6),
                         "face_spans_m": [round(s, 2) for s in spans], "whole_bays": all(whole),
                         "pass": bool(vert.max() < 1e-3 and all(whole) and spans)})
    return {"pass": bool(rows) and all(r["pass"] for r in rows), "parts": rows}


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
                   "sill_m": "uSill", "hash_ku": "uHashKu", "hash_seed": "uHashSeed", "hash_k2": "uHashK2",
                   "cool_share": "uCoolShare"}
    missing = [u for k, u in uniform_map.items() if k in params and f"uniform float {u};" not in glsl]
    structure = all(s in glsl for s in ("vec2 pc = cell + seed * uHashSeed", "a * (b + uHashK2) + b * (a + uHashK2) + a * (a + uHashK2)",
                                        "fract((a + b + 2.0 * d) * (a + d))", "step(h, occupancy * uCoolShare)",
                                        "step(uSill, local.y)", "floor(uvm / cellSize)"))
    # Loop 10: glslang compile of facade.glsl + the window-light lines main.js injects; a broken copy must fail.
    node = shutil.which("node") or "node"
    _, out2, _, _ = run([node, os.path.join(ROOT, "eval", "glsl_facade_check.mjs")], timeout=120)
    comp = tagged_json(out2, "GLSL_FACADE_JSON")
    _, out3, _, _ = run([node, os.path.join(ROOT, "eval", "glsl_facade_check.mjs"), "--self-test-broken"], timeout=120)
    broken = tagged_json(out3, "GLSL_FACADE_JSON")
    js = open(os.path.join(ROOT, "web", "main.js")).read()
    wired = all(k in js for k in ("if (isFacadeMesh(o)) applyFacade(o)", "p.window_occupancy", "p.window_emission",
                                  "fetch('facade.glsl')"))
    glsl_ok = not missing and structure and bool(comp and comp.get("pass")) and bool(broken) and not broken.get("pass")
    return {"blender_numeric": blender, "glsl_structural": not missing and structure, "glsl_missing_uniforms": missing,
            "glsl_compile": comp, "glsl_broken_self_test_fails": bool(broken) and not broken.get("pass"),
            "main_js_wired": wired, "glsl_runtime": "pending (needs headless Chromium)",
            "pass": bool(blender and blender.get("pass")) and glsl_ok and wired, "secs": secs}


def carpet_parity():
    """City carpet parity (loop 6): Blender LV_Carpet node group vs eval/carpet_ref.py per pixel, plus a glslang
    compile of web/carpet.glsl with the defines main.js generates; a deliberately broken copy must fail to compile."""
    rc, out, err, secs = run(blender_cmd("eval/parity_carpet.py"), timeout=300)
    blender = tagged_json(out, "CARPET_PARITY_JSON")
    node = shutil.which("node") or "node"
    rc2, out2, err2, _ = run([node, os.path.join(ROOT, "eval", "glsl_carpet_check.mjs")], timeout=120)
    glsl = tagged_json(out2, "GLSL_CARPET_JSON")
    rc3, out3, _, _ = run([node, os.path.join(ROOT, "eval", "glsl_carpet_check.mjs"), "--self-test-broken"], timeout=120)
    broken = tagged_json(out3, "GLSL_CARPET_JSON")
    js = open(os.path.join(ROOT, "web", "main.js")).read()
    wired = all(k in js for k in ("lv_carpet(vLvWorld.x, -vLvWorld.z, vLvWorld.y)", "applyCarpet(o.material)", "carpet_emission"))
    ok = bool(blender and blender.get("pass")) and bool(glsl and glsl.get("pass")) and bool(broken) and not broken.get("pass") and wired
    return {"blender_numeric": blender, "glsl_compile": glsl, "glsl_broken_self_test_fails": bool(broken) and not broken.get("pass"),
            "main_js_wired": wired, "pass": ok, "secs": secs}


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


def sun_parity():
    """Blender sun lamp to-sun vector == web/main.js sunVector() for every lit preset (#10)."""
    sys.path.insert(0, os.path.join(ROOT, "blender"))
    import math
    from sun import lamp_to_sun_blender, sun_lamp_euler, to_sun_scene
    rig = open(os.path.join(ROOT, "blender", "rig_day.py")).read()
    rig_n = open(os.path.join(ROOT, "blender", "rig_night.py")).read()
    js = open(os.path.join(ROOT, "web", "main.js")).read()
    uses = "sun_lamp_euler(" in rig and "Math.sin(az) * Math.cos(el), Math.sin(el), -Math.cos(az) * Math.cos(el)" in js
    uses = uses and "sun_lamp_euler(p[\"moon_elevation\"], p[\"moon_azimuth\"])" in rig_n and \
        "sunVector(p.moon_elevation, p.moon_azimuth)" in js  # night moon (#11), still a string link (#17)
    worst = 0.0
    for name, p in json.load(open(os.path.join(ROOT, "data", "lighting.json")))["presets"].items():
        el, az = (p["sun_elevation"], p["sun_azimuth"]) if p.get("sun_elevation", -1) > 0 else \
            (p.get("moon_elevation"), p.get("moon_azimuth"))
        if el is None:
            continue
        a = to_sun_scene(el, az)
        b = lamp_to_sun_blender(sun_lamp_euler(el, az))
        b = (b[0], b[2], -b[1])  # Blender (x, y north, z up) -> scene (x, y up, z -north)
        dot = max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b))))
        worst = max(worst, math.degrees(math.acos(dot)))
    return {"pass": uses and worst < 1.0, "max_angle_deg": round(worst, 4), "rig_and_js_use_convention": uses}


def project(cam, p, res):
    """Pinhole projection with a VERTICAL fov (both renderers). Returns pixel (x, y) from top-left or None."""
    import numpy as np
    pos, tgt = np.array(cam["pos"], float), np.array(cam["target"], float)
    f = tgt - pos
    f /= np.linalg.norm(f)
    r = np.cross(f, [0.0, 1.0, 0.0])
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    d = np.array(p, float) - pos
    z = d @ f
    if z <= 0:
        return None
    t = math.tan(math.radians(cam["fov_deg"]) / 2.0)
    w, h = res
    x = (d @ r) / (z * t * w / h)
    y = (d @ u) / (z * t)
    return (w / 2 * (1 + x), h / 2 * (1 - y))


def preview_checks(manifest):
    """Landmarks visible in every preview; day ground pixel warm, not grey (#9)."""
    import numpy as np
    from PIL import Image
    cams = json.load(open(os.path.join(ROOT, "data", "cameras.json")))
    res = cams["resolution"]
    lm = {x["id"]: x for x in manifest.get("landmarks", [])}
    lms = {x["id"]: x for x in json.load(open(os.path.join(ROOT, "data", "landmarks.json")))["landmarks"]}
    sys.path.insert(0, ROOT)
    from geo.landmarks import landmark_local
    out = {"visible": {}, "ground_rgb": None}
    for cam in cams["cameras"]:
        if cam.get("role") == "check" and not cam.get("check_landmarks"):
            continue
        img = np.asarray(Image.open(os.path.join(ROOT, "state", "previews", "latest", cam["id"] + ".png")).convert("RGB"), float)
        vis = {}
        radius = cam.get("radius_m", 3000.0)
        for lid, info in lm.items():
            e, n = landmark_local(lms[lid])
            if math.hypot(e - cam["pos"][0], -n - cam["pos"][2]) > radius:
                continue  # tile not assembled for this camera
            qs = [project(cam, (e, info["base_y"] + frac * info["measured_m"], -n), res) for frac in (0.3, 0.6, 0.75)]
            inside = [q for q in qs if q is not None and 14 <= q[0] < res[0] - 14 and 2 <= q[1] < res[1] - 2]
            if len(inside) < 2:
                continue  # out of this camera's frame: not expected (Loop 9: landmarks spread along the Strip)
            hits = 0
            for q in inside:
                x, y = int(q[0]), int(q[1])
                box = img[y - 1:y + 2, x - 1:x + 2].reshape(-1, 3).mean(0)
                ring = np.concatenate([img[y - 1:y + 2, max(0, x - 14):max(1, x - 10)].reshape(-1, 3),
                                       img[y - 1:y + 2, x + 10:x + 14].reshape(-1, 3)]).mean(0)
                hits += int(np.abs(box - ring).max() >= 6)
            vis[lid] = hits >= 2
        out["visible"][cam["id"]] = vis
        if cam["id"] == "day_aerial" and lm:
            first = next(iter(lm.values()))
            e, n = landmark_local(lms[first["id"]])
            q = project(cam, (e - 150, first["base_y"], -(n - 150)), res)  # ground 150 m SW of the landmark
            if q:
                out["ground_rgb"] = [int(v) for v in img[int(q[1]), int(q[0])]]
    seen = {lid for v in out["visible"].values() for lid, ok in v.items() if ok}
    out["unseen_landmarks"] = sorted(set(lm) - seen)  # built but in no checked frame
    g = out["ground_rgb"]
    out["ground_warm"] = bool(g and g[0] - g[2] >= 10)
    out["skyline"] = skyline_check(manifest)
    out["haze"] = haze_check()
    out["pass"] = all(all(v.values()) for v in out["visible"].values()) and not out["unseen_landmarks"] and (out["ground_warm"] or not lm) and \
        out["skyline"]["pass"] and out["haze"]["pass"]
    return out


def _mask(cam_id, root=None):
    import numpy as np
    from PIL import Image
    path = os.path.join(root or os.path.join(ROOT, "state", "previews", "latest"), cam_id + "_mask.png")
    if not os.path.exists(path):
        return None
    return np.asarray(Image.open(path).convert("RGBA"))[..., 3] > 127


def skyline_metrics(geo):
    """From a geometry mask (True = terrain/buildings): skyline row per column, its range, and the count of
    sky pixels below the skyline (below-horizon strip / void)."""
    import numpy as np
    has = geo.any(axis=0)
    first = np.where(has, np.argmax(geo, axis=0), geo.shape[0])
    below = sum(int((~geo[first[c]:, c]).sum()) for c in range(geo.shape[1]) if has[c])
    cols = first[has]
    return {"skyline": first, "range_px": int(cols.max() - cols.min()) if cols.size else 0,
            "sky_below_px": below, "empty_cols": int((~has).sum())}


def skyline_ok(sm, min_range):
    return sm["range_px"] >= min_range and sm["sky_below_px"] == 0 and sm["empty_cols"] == 0


def skyline_check(manifest):
    """Mountain skyline (#7, #15), from the 1-spp geometry masks preview.py writes (haze-independent):
    day_aerial has a varying skyline (>= 5 px) with no sky below it; a synthetic flat-horizon mask built at
    the same mean row must FAIL the same test (self-test); west_skyline shows the Spring Mountains with the
    mask skyline at the projected Mount Charleston summit (within 4 px) and >= 10 px of relief."""
    import numpy as np
    out = {"has_ring_tile": any(t["kind"] == "ring" for t in manifest["tiles"])}
    day = _mask("day_aerial")
    if day is None:
        return dict(out, error="day_aerial_mask.png missing", **{"pass": False})
    sm = skyline_metrics(day)
    flat = np.zeros_like(day)
    flat[int(np.mean(sm["skyline"])):, :] = True
    self_test_fails = not skyline_ok(skyline_metrics(flat), 5)
    out.update(day_range_px=sm["range_px"], day_sky_below_px=sm["sky_below_px"], flat_selftest_fails=self_test_fails)
    cams = {c["id"]: c for c in json.load(open(os.path.join(ROOT, "data", "cameras.json")))["cameras"]}
    west, west_ok = _mask("west_skyline"), False
    if west is not None and "west_skyline" in cams:
        sys.path.insert(0, ROOT)
        from geo.terrain import dem_summits
        e, n, z = dem_summits()[0]
        datum = json.load(open(os.path.join(ROOT, "data", "aoi.json")))["datum_m"]
        res = json.load(open(os.path.join(ROOT, "data", "cameras.json")))["resolution"]
        q = project(cams["west_skyline"], (e, z - datum, -n), res)
        wm = skyline_metrics(west)
        if q and 0 <= q[0] < res[0]:
            c = int(q[0])
            row = int(wm["skyline"][max(0, c - 2):c + 3].min())
            out.update(west_summit_px=[round(q[0], 1), round(q[1], 1)], west_skyline_row=row,
                       west_range_px=wm["range_px"], west_sky_below_px=wm["sky_below_px"])
            west_ok = abs(row - q[1]) <= 4 and skyline_ok(wm, 10)
    out["west_pass"] = west_ok
    out["pass"] = out["has_ring_tile"] and skyline_ok(sm, 5) and self_test_fails and west_ok
    return out


def haze_check():
    """Aerial perspective (#8): in day_aerial the ridge rows (<= 6 px under the mask skyline) sit >= 15 % of
    the way from the foreground colour (bottom rows) toward the sky colour (3-8 px above the skyline)."""
    import numpy as np
    from PIL import Image
    geo = _mask("day_aerial")
    if geo is None:
        return {"pass": False, "error": "mask missing"}
    img = np.asarray(Image.open(os.path.join(ROOT, "state", "previews", "latest", "day_aerial.png")).convert("RGB"), float)
    sk = skyline_metrics(geo)["skyline"]
    ridge, sky = [], []
    for c in range(img.shape[1]):
        r = sk[c]
        ridge += [img[y, c] for y in range(r + 1, min(r + 7, img.shape[0])) if geo[y, c]]
        sky += [img[y, c] for y in range(max(0, r - 8), max(0, r - 3)) if not geo[y, c]]
    fg = img[-40:].reshape(-1, 3)[geo[-40:].ravel()].mean(0)
    ridge, sky = np.mean(ridge, 0), np.mean(sky, 0)
    d = sky - fg
    t = float((ridge - fg) @ d / max(d @ d, 1e-6))
    return {"pass": t >= 0.15, "toward_sky_frac": round(t, 3), "fg": [round(v) for v in fg],
            "ridge": [round(v) for v in ridge], "sky": [round(v) for v in sky]}


def haze_parity():
    """Haze parity (#8): the Blender node chain (blender/haze.py on a real material, interpreted node by
    node) and three.js FogExp2 (1 - exp(-(density * depth)^2), used by main.js with the preset values)
    agree at 1, 10 and 40 km for every preset."""
    code = (
        "import sys, json, math; sys.path.insert(0, 'blender'); import bpy\n"
        "from haze import apply_haze_to_material, haze_factor\n"
        "from common import load_json\n"
        "out = {}\n"
        "for name, p in load_json('data/lighting.json')['presets'].items():\n"
        "    m = bpy.data.materials.new(name); m.use_nodes = True; apply_haze_to_material(m, p)\n"
        "    mix = next(n for n in m.node_tree.nodes if n.type == 'MIX_SHADER')\n"
        "    def ev(sock, d):\n"
        "        n = sock.node\n"
        "        if n.type == 'CAMERA': return d if sock.name == 'View Z Depth' else float('nan')\n"
        "        a = [ev(i.links[0].from_socket, d) if i.is_linked else i.default_value for i in n.inputs[:2]]\n"
        "        return {'MULTIPLY': lambda: a[0] * a[1], 'POWER': lambda: a[0] ** a[1], 'EXPONENT': lambda: math.exp(a[0]),\n"
        "                'SUBTRACT': lambda: a[0] - a[1], 'ADD': lambda: a[0] + a[1]}[n.operation]()\n"
        "    out[name] = [ev(mix.inputs[0].links[0].from_socket, d) for d in (1000.0, 10000.0, 40000.0)]\n"
        "print('HAZE_JSON ' + json.dumps(out))\n")
    rc, so, se, _ = run([sys.executable, "-c", code])
    got = tagged_json(so, "HAZE_JSON")
    js = open(os.path.join(ROOT, "web", "main.js")).read()
    js_ok = "FogExp2" in js and "p.haze_density" in js and "p.haze_color" in js
    presets = json.load(open(os.path.join(ROOT, "data", "lighting.json")))["presets"]
    worst = None
    if got:
        worst = 0.0
        for name, p in presets.items():
            ref = [1 - math.exp(-(p["haze_density"] * d) ** 2) for d in (1000.0, 10000.0, 40000.0)]
            worst = max(worst, max(abs(a - b) for a, b in zip(got[name], ref)))
    return {"pass": bool(got) and js_ok and worst < 1e-3, "max_abs_diff": worst, "js_uses_fogexp2": js_ok,
            "error": se[-400:] if not got else None}


def viewer_controls():
    """Viewer controls (loop 8, #1): web/tod.js run in Node (preset blend exact at stops + continuous, tour spline
    through its points and closed) and the slider / tour / camera buttons / OrbitControls wiring."""
    node = shutil.which("node") or "node"
    rc, out, err, secs = run([node, os.path.join(ROOT, "eval", "viewer_controls_check.mjs")], timeout=60)
    rc2, _, err2, _ = run([node, "--check", os.path.join(ROOT, "web", "tod.js")])
    res = tagged_json(out, "VIEWER_CONTROLS_JSON") or {"pass": False, "error": err[-300:]}
    res["tod_js_syntax"] = rc2 == 0
    res["pass"] = bool(res.get("pass")) and rc2 == 0
    return res


def hotspot_check():
    """Hotspot cards (loop 11, #6): web/hotspots.js run in Node against the built manifest (labels, anchors,
    fly-to framing at 640x360, behind-camera culling) + viewer wiring; node --check on every web/*.js."""
    node = shutil.which("node") or "node"
    rc, out, err, secs = run([node, os.path.join(ROOT, "eval", "hotspot_check.mjs")], timeout=60)
    res = tagged_json(out, "HOTSPOT_JSON") or {"pass": False, "error": err[-300:]}
    syntax = {os.path.basename(f): run([node, "--check", f])[0] == 0 for f in glob.glob(os.path.join(ROOT, "web", "*.js"))}
    res["js_syntax"] = syntax
    res["pass"] = bool(res.get("pass")) and all(syntax.values())
    return res


def led_bloom_check(manifest):
    """Loop 13 (#2): LED parity (LV_LED node group vs eval/led_ref.py; glslang compile of web/led.glsl + the injected
    line; a broken copy must fail) and preview checks: the Sphere shell in strip_night is >= 3x brighter than the night
    ground with a hue spread >= 60 deg; night previews (bloom on) clip <= 0.5 % of pixels; day previews have no bloom."""
    import colorsys
    import numpy as np
    from PIL import Image
    rc, out, err, secs = run(blender_cmd("eval/parity_led.py"), timeout=300)
    blender = tagged_json(out, "LED_PARITY_JSON")
    node = shutil.which("node") or "node"
    _, o2, _, _ = run([node, os.path.join(ROOT, "eval", "glsl_led_check.mjs")], timeout=120)
    comp = tagged_json(o2, "GLSL_LED_JSON")
    _, o3, _, _ = run([node, os.path.join(ROOT, "eval", "glsl_led_check.mjs"), "--self-test-broken"], timeout=120)
    broken = tagged_json(o3, "GLSL_LED_JSON")
    cams = {c["id"]: c for c in json.load(open(os.path.join(ROOT, "data", "cameras.json")))["cameras"]}
    res = json.load(open(os.path.join(ROOT, "data", "cameras.json")))["resolution"]
    presets = json.load(open(os.path.join(ROOT, "data", "lighting.json")))["presets"]
    latest = os.path.join(ROOT, "state", "previews", "latest")
    shell = {}
    sph = next(x for x in manifest["landmarks"] if x["id"] == "sphere")
    hs = next(x for x in manifest["hotspots"] if x["id"] == "sphere")
    cam = cams.get("strip_night")
    if cam and os.path.exists(os.path.join(latest, "strip_night.png")):
        img = np.asarray(Image.open(os.path.join(latest, "strip_night.png")).convert("RGB"), float) / 255.0
        c = [hs["anchor"][0], sph["base_y"] + 50.0, hs["anchor"][2]]
        pc = project(cam, c, res)
        pr = project(cam, [c[0], c[1] + 35.0, c[2]], res)
        rad = abs(pc[1] - pr[1])
        yy, xx = np.mgrid[0:res[1], 0:res[0]]
        inside = (xx - pc[0]) ** 2 + (yy - pc[1]) ** 2 <= rad ** 2
        lum = img @ np.array([0.2126, 0.7152, 0.0722])
        ground = float(np.median(lum[res[1] // 2:, :]))
        shell_lum = float(lum[inside].mean()) if inside.any() else 0.0
        px = img[inside]
        hues = [colorsys.rgb_to_hsv(*q)[0] * 360 for q in px if max(q) - min(q) > 0.08]
        spread = 0.0
        if hues:
            h = np.sort(np.asarray(hues))
            gaps = np.diff(np.concatenate([h, [h[0] + 360]]))
            spread = float(360 - gaps.max())  # smallest arc holding every hue
        shell = {"centre_px": [round(pc[0], 1), round(pc[1], 1)], "radius_px": round(rad, 1), "shell_lum": round(shell_lum, 3),
                 "ground_lum_median": round(ground, 3), "ratio": round(shell_lum / max(ground, 1e-3), 2),
                 "hue_spread_deg": round(spread, 1), "pass": shell_lum >= 3 * max(ground, 1e-3) and spread >= 60}
    clip = {}
    for cid, cm in cams.items():
        f = os.path.join(latest, cid + ".png")
        if os.path.exists(f) and presets[cm["preset"]].get("bloom_strength", 0) > 0:
            img = np.asarray(Image.open(f).convert("RGB"))
            clip[cid] = round(float(np.mean(np.all(img >= 254, axis=2))) * 100, 3)
    day_bloom_off = all(presets[k].get("bloom_strength", 0) == 0 and presets[k].get("led_emission", 0) == 0 for k in ("day",))
    ok = bool(blender and blender.get("pass")) and bool(comp and comp.get("pass")) and bool(broken) and not broken.get("pass") \
        and bool(shell.get("pass")) and all(v <= 0.5 for v in clip.values()) and day_bloom_off
    return {"blender_numeric": blender, "glsl_compile": comp, "glsl_broken_self_test_fails": bool(broken) and not broken.get("pass"),
            "strip_night_shell": shell, "night_clipped_pct": clip, "day_bloom_led_off": day_bloom_off, "pass": ok, "secs": secs}


def auto_scores(m):
    g = m["geo"]
    geo = 0.0
    if g["coverage_pct"] is not None:
        geo += 10.0 * min(1.0, g["coverage_pct"] / 95.0)
    if g["landmark_err_pct"] is not None:
        geo += 7.0 * max(0.0, 1.0 - max(0.0, g["landmark_err_pct"] - 3.0) / 10.0)
    sk = m["preview_checks"]["skyline"]
    geo += 1.0 if g["dem_files"] else 0.0  # hero DEM terrain
    geo += 3.0 if sk["pass"] else 0.0  # skyline: ring tile + ground under the horizon (#18); roads by Evaluator
    readme = os.path.exists(os.path.join(ROOT, "README.md")) and os.path.exists(os.path.join(ROOT, "ASSETS.md"))
    data_driven = all(os.path.exists(os.path.join(ROOT, "data", f)) for f in
                      ("aoi.json", "landmarks.json", "splines.json", "lighting.json", "cameras.json", "facade.json", "carpet.json"))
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
    m["carpet_parity"] = carpet_parity()
    m["determinism"] = determinism()
    m["functions_only"] = functions_only()
    m["geo"] = geo_metrics()
    m["sun_parity"] = sun_parity()
    m["haze_parity"] = haze_parity()
    m["preview_checks"] = preview_checks(manifest)
    m["viewer_controls"] = viewer_controls()
    m["hotspots"] = hotspot_check()
    m["streaming"] = stream_check()
    m["flat_facade_u"] = flat_facade_check()
    m["led_bloom"] = led_bloom_check(manifest)
    m["auto_subscores"] = auto_scores(m)
    m["gates_automated_pass"] = all([m["G1"]["pass"], m["G2"]["pass"], m["G3"]["pass"], m["G4"]["pass_automated"]])
    m["tiles"] = len(manifest["tiles"])
    m["eval_s"] = round(time.time() - t0, 1)
    with open(out, "w") as f:
        json.dump(m, f, indent=2)
    print(json.dumps({"gates_automated_pass": m["gates_automated_pass"], "G1": m["G1"]["pass"], "G2": m["G2"]["pass"],
                      "G3": m["G3"]["pass"], "G4_auto": m["G4"]["pass_automated"], "parity": m["parity"]["pass"],
                      "sun_parity": m["sun_parity"]["pass"], "haze_parity": m["haze_parity"]["pass"], "carpet_parity": m["carpet_parity"]["pass"], "preview_checks": m["preview_checks"]["pass"],
                      "viewer_controls": m["viewer_controls"]["pass"], "hotspots": m["hotspots"]["pass"],
                      "streaming": m["streaming"]["pass"], "flat_facade_u": m["flat_facade_u"]["pass"], "led_bloom": m["led_bloom"]["pass"],
                      "auto_subscores": m["auto_subscores"], "eval_s": m["eval_s"]}))
    return 0 if m["gates_automated_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
