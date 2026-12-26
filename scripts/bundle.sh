#!/usr/bin/env bash
# The two archives of a release (loop 50): the built page with the films, and the source as committed.
# Usage: scripts/bundle.sh <out dir>       (build the tiles first: python3 -m geo.build_tiles)
set -eu
OUT="$(mkdir -p "$1" && cd "$1" && pwd)"
cd "$(dirname "$0")/.."
[ -f web/tiles/manifest.json ] || { echo "no built city: run python3 -m geo.build_tiles first" >&2; exit 1; }
python3 - "$OUT/las-vegas-3d-web.zip" <<'P'
import os
import sys
import zipfile
with zipfile.ZipFile(sys.argv[1], "w", zipfile.ZIP_DEFLATED) as z:
    for top in ("web", "state/films"):
        for folder, _, names in sorted(os.walk(top)):
            for n in sorted(names):
                p = os.path.join(folder, n)
                z.write(p, p.replace("state/films", "films"))
    for n in ("README.md", "ASSETS.md"):
        z.write(n)
P
git archive --format=zip --prefix=las-vegas-3d/ -o "$OUT/las-vegas-3d-source.zip" HEAD
ls -l "$OUT"/las-vegas-3d-*.zip
