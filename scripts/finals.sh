#!/usr/bin/env bash
# Final Cycles renders in one go (loop 45): panoramas, both clips, six stills. Finished pictures and frames are kept and skipped next time.
# Usage: scripts/finals.sh <out dir> [finals|previews|tiny] [OPTIX|CUDA|HIP|METAL|CPU] [blender executable]
# Without a Blender executable the pip package bpy runs the scripts. Called by colab/render_l4.ipynb; "tiny" is the dry run (minutes on a CPU).
set -eu
OUT="$1"; QUALITY="${2:-finals}"; DEVICE="${3:-OPTIX}"; BLENDER="${4:-}"
cd "$(dirname "$0")/.."
mkdir -p "$OUT/panos" "$OUT/cinematic"
run() { script="$1"; shift; if [ -n "$BLENDER" ]; then "$BLENDER" -b --python-exit-code 1 -P "$script" -- "$@"; else python3 "$script" "$@"; fi; }
DEV=(); if [ "$DEVICE" != CPU ]; then DEV=(--device "$DEVICE"); fi
case "$QUALITY" in
  finals) PANO=(--size 4096 --samples 256) ;;
  tiny) PANO=(--size 256 --samples 2) ;;
  *) PANO=() ;;
esac
[ -f web/tiles/manifest.json ] && [ -d build/raw ] || python3 -m geo.build_tiles
run blender/panos.py "${PANO[@]}" "${DEV[@]}" --out "$OUT/panos" --work "$OUT/panos/work"
run blender/cinematic.py --stills all --quality "$QUALITY" "${DEV[@]}" --out "$OUT/cinematic"
run blender/cinematic.py --clips all --quality "$QUALITY" "${DEV[@]}" --out "$OUT/cinematic"
echo "FINALS_OK $OUT"
