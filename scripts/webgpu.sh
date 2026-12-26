#!/usr/bin/env bash
# Everything of the WebGPU version in one go: Blender's light, the page, the Windows package.
# Usage: scripts/webgpu.sh <out dir> [light|page] [OPTIX|CUDA|HIP|ONEAPI|METAL|CPU] [blender executable]
#   light  bakes the light and the reflections again first (hours on a processor, minutes on an L4); finished parts are kept and skipped
#   page   only puts the page and the package together from the light in webgpu/light/
# Without a Blender executable the pip package bpy runs the scripts.
set -eu
OUT="$(mkdir -p "$1" && cd "$1" && pwd)"; WHAT="${2:-page}"; DEVICE="${3:-CPU}"; BLENDER="${4:-}"
cd "$(dirname "$0")/.."
TOOLS="${LV_TOOLS:-$HOME/.lv3d_tools}"
run() { script="$1"; shift; if [ -n "$BLENDER" ]; then "$BLENDER" -b --python-exit-code 1 -P "$script" -- "$@"; else python3 "$script" "$@"; fi; }
[ -f web/tiles/manifest.json ] && [ -d build/raw ] || python3 -m geo.build_tiles
if [ "$WHAT" = light ]; then
  DEV=(); [ "$DEVICE" = CPU ] || DEV=(--device "$DEVICE")
  run blender/bake_light.py --state night,day,golden "${DEV[@]}"
  run blender/bake_mirrors.py --state night,day,golden "${DEV[@]}"
  python3 -m geo.pack_light
  python3 -m geo.pack_mirrors
fi
NAME=las-vegas-3d-webgpu
rm -rf "$OUT/$NAME"
node webgpu/build.mjs "$OUT/$NAME" --packed
cp "webgpu/package/START HERE.txt" ASSETS.md "$OUT/$NAME/"
mkdir -p "$OUT/$NAME/licences"
cp "$TOOLS/node_modules/three/LICENSE" "$OUT/$NAME/licences/three.js.txt"
cp "$TOOLS/node_modules/meshoptimizer/LICENSE.md" "$OUT/$NAME/licences/meshoptimizer.txt"
(cd "$OUT" && python3 - "$NAME" <<'P'
import os
import sys
import zipfile
name = sys.argv[1]
with zipfile.ZipFile(name + ".zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for folder, _, files in sorted(os.walk(name)):
        for f in sorted(files):
            z.write(os.path.join(folder, f))
print("PACKAGE_OK", name + ".zip", round(os.path.getsize(name + ".zip") / 1e6, 1), "MB")
P
)
