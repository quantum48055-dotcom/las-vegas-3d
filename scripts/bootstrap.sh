#!/usr/bin/env bash
# Las Vegas 3D bootstrap: geo stack, Blender, Node tools, headless browser.
# Idempotent; target < 5 min. Writes tool versions to state/versions.json.
# Every step degrades to a fallback instead of failing the run (see state/BLOCKERS.md).
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
TOOLS="${LV_TOOLS:-$HOME/.lv3d_tools}"
mkdir -p "$TOOLS"
log() { echo "[bootstrap] $*"; }

# 1. Python geo stack
log "python geo stack"
python3 -m pip install -q --disable-pip-version-check \
  numpy shapely pyproj rasterio pillow 2>&1 | tail -2

# 2. Blender: official Linux build first, fallback pip bpy
BLENDER_BIN=""
if command -v blender >/dev/null 2>&1; then
  BLENDER_BIN="$(command -v blender)"
elif [ -x "$TOOLS/blender/blender" ]; then
  BLENDER_BIN="$TOOLS/blender/blender"
else
  BL_URL="https://download.blender.org/release/Blender5.0/blender-5.0.0-linux-x64.tar.xz"
  log "trying official Blender build"
  if curl -fsSL --max-time 120 -o "$TOOLS/blender.tar.xz" "$BL_URL" 2>/dev/null; then
    mkdir -p "$TOOLS/blender" && tar -xJf "$TOOLS/blender.tar.xz" -C "$TOOLS/blender" --strip-components=1 \
      && BLENDER_BIN="$TOOLS/blender/blender"
    rm -f "$TOOLS/blender.tar.xz"
  else
    log "official Blender download blocked -> pip bpy fallback"
  fi
fi
if [ -z "$BLENDER_BIN" ]; then
  python3 -c "import bpy" 2>/dev/null || python3 -m pip install -q --disable-pip-version-check bpy 2>&1 | tail -2
fi

# 3. Node + gltf-transform
log "node tools"
if ! [ -x "$TOOLS/node_modules/.bin/gltf-transform" ] || ! [ -d "$TOOLS/node_modules/three" ] || ! [ -d "$TOOLS/node_modules/@webgpu/glslang" ]; then
  (cd "$TOOLS" && npm init -y >/dev/null 2>&1; npm install -s @gltf-transform/cli playwright three@0.187.0 @webgpu/glslang@0.0.15 >/dev/null 2>&1)
fi

# 4. Playwright Chromium (software WebGL via SwiftShader at launch time)
log "playwright chromium"
(cd "$TOOLS" && timeout 180 npx -y playwright install chromium >/dev/null 2>&1) \
  || log "playwright chromium download failed -> static viewer check fallback"

# 5. Record versions
python3 - "$TOOLS" "$BLENDER_BIN" <<'EOF'
import json, subprocess, sys, os, glob
tools, blender_bin = sys.argv[1], sys.argv[2]
def run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout.strip().splitlines()[0]
    except Exception:
        return None
def pyver(mod):
    try:
        m = __import__(mod)
        return getattr(m, "__version__", "ok")
    except Exception:
        return None
v = {"python": sys.version.split()[0]}
for mod in ("numpy", "shapely", "pyproj", "rasterio"):
    v[mod] = pyver(mod)
if blender_bin:
    v["blender"] = run([blender_bin, "--version"]); v["blender_mode"] = "binary"
else:
    try:
        import bpy
        v["blender"] = bpy.app.version_string; v["blender_mode"] = "pip-bpy"
    except Exception:
        v["blender"] = None; v["blender_mode"] = None
v["node"] = run(["node", "--version"])
gt = os.path.join(tools, "node_modules/.bin/gltf-transform")
v["gltf_transform"] = run([gt, "--version"]) if os.path.exists(gt) else None
chrome = glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium*/chrome-linux*/chrome"))
v["playwright_chromium"] = chrome[0] if chrome else None
v["tools_dir"] = tools
os.makedirs("state", exist_ok=True)
json.dump(v, open("state/versions.json", "w"), indent=2)
print(json.dumps(v, indent=2))
EOF
