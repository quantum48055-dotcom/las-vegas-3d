"""Road centrelines from the USGS National Map transportation data (public domain, from Census TIGER) -> data/roads.json.gz (functions only).

Reads the state shapefile with numpy, keeps the segments inside the detailed area and stores [class, x0, y0, dx, dy, ...] in local
decimetres. Classes: 0 freeway (S1100), 1 arterial (S1200), 2 street (S1400), 3 ramp (S1630), 4 service / parking (S1640 S1730 S1780).
Run: python3 -m geo.roads_fetch   (147 MB download, needed once; the result is committed)"""
import gzip
import json
import os
import struct
import sys
import urllib.request
import zipfile

import numpy as np

from geo.project import ROOT, load_json, origin_utm

URL = "https://prd-tnm.s3.amazonaws.com/StagedProducts/Tran/Shape/TRAN_Nevada_State_Shape.zip"
OUT = os.path.join(ROOT, "data", "roads.json.gz")
CLASSES = {b"S1100": 0, b"S1200": 1, b"S1400": 2, b"S1630": 3, b"S1640": 4, b"S1730": 4, b"S1780": 4}


def dbf_column(buf, field):
    n, head, rec = struct.unpack("<IHH", buf[4:12])
    off = 1
    for k in range((head - 33) // 32):
        d = buf[32 + 32 * k:64 + 32 * k]
        if d[:11].split(b"\0")[0].decode() == field:
            a = np.frombuffer(buf, np.uint8, n * rec, head).reshape(n, rec)[:, off:off + d[16]]
            return [bytes(r).strip() for r in a]
        off += d[16]
    raise KeyError(field)


def polylines(shp, shx):
    """Yield (record, [(n, 2) lon/lat arrays]) of a polyline shapefile (types 3, 13, 23)."""
    idx = np.frombuffer(shx, ">i4", offset=100).reshape(-1, 2)
    for k, (o, _) in enumerate(idx):
        p = int(o) * 2 + 8
        t, *_bbox, parts, pts = struct.unpack("<i4d2i", shp[p:p + 44])
        if t % 10 != 3:
            continue
        first = list(np.frombuffer(shp, "<i4", parts, p + 44)) + [pts]
        xy = np.frombuffer(shp, "<f8", pts * 2, p + 44 + 4 * parts).reshape(-1, 2)
        yield k, [xy[a:b] for a, b in zip(first[:-1], first[1:])]


def main():
    from pyproj import Transformer
    z = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "build", "roads.zip")
    if not os.path.exists(z):
        os.makedirs(os.path.dirname(z), exist_ok=True)
        urllib.request.urlretrieve(URL, z)
    with zipfile.ZipFile(z) as f:
        shp, shx, dbf = (f.read("Shape/Trans_RoadSegment." + e) for e in ("shp", "shx", "dbf"))
    code = dbf_column(dbf, "mtfcc_code")
    tr, (oe, on) = Transformer.from_crs("EPSG:4269", "EPSG:32611", always_xy=True), origin_utm()
    tiles = [t for t in load_json("data/aoi.json")["grid_tiles"] if t["kind"] in ("hero", "context")]
    x0, x1 = min(t["center_en"][0] - t["size_m"] / 2 for t in tiles), max(t["center_en"][0] + t["size_m"] / 2 for t in tiles)
    y0, y1 = min(t["center_en"][1] - t["size_m"] / 2 for t in tiles), max(t["center_en"][1] + t["size_m"] / 2 for t in tiles)
    out = []
    for k, parts in polylines(shp, shx):
        c = CLASSES.get(code[k])
        if c is None or not (-115.45 < parts[0][0][0] < -114.95 and 35.9 < parts[0][0][1] < 36.35):
            continue
        for q in parts:
            e, n = tr.transform(q[:, 0], q[:, 1])
            p = np.stack([np.asarray(e) - oe, np.asarray(n) - on], 1)
            if ((p[:, 0] > x0) & (p[:, 0] < x1) & (p[:, 1] > y0) & (p[:, 1] < y1)).any():
                d = np.round(p * 10).astype(int)
                out.append([c] + np.concatenate([d[:1], np.diff(d, axis=0)]).ravel().tolist())
    out.sort()
    blob = json.dumps({"_note": "USGS National Map transportation (Census TIGER, public domain); geo/roads_fetch.py. [class, x, y, dx, dy, ...] local decimetres.", "segments": out}, separators=(",", ":")).encode()
    with open(OUT, "wb") as f:
        f.write(gzip.compress(blob, 9, mtime=0))
    print(json.dumps({"segments": len(out), "mb": round(os.path.getsize(OUT) / 1e6, 2), "per_class": np.bincount([s[0] for s in out]).tolist()}))


if __name__ == "__main__":
    main()
