"""Cache USGS 3DEP DEM windows into data/dem/ (UTM 11N GeoTIFFs). Functions only.

Reads the public-domain USGS 3DEP cloud-optimised GeoTIFFs over HTTP range requests (only the
needed window is downloaded), reprojects to EPSG:32611 and writes compressed float32 GeoTIFFs.
Run once: python3 -m geo.dem_fetch   (skips files that already exist: never re-download)

Specs come from data/aoi.json "dem": {name: {bbox_lonlat, res_m, product}}.
"""
import json
import os
import sys

import numpy as np
import rasterio
from rasterio.merge import merge
from rasterio.warp import Resampling, calculate_default_transform, reproject

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/{p}/TIFF/current/{t}/USGS_{p}_{t}.tif"


def gdal_env():
    ca = os.path.expanduser("~/.ccr/ca-bundle.crt")
    env = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
           "GDAL_HTTP_MAX_RETRY": "4", "GDAL_HTTP_RETRY_DELAY": "2"}
    if os.path.exists(ca):
        env["CURL_CA_BUNDLE"] = ca
    return env


def source_tiles(bbox, product):
    """USGS 1x1 degree tile names (NW corner naming) covering a lon/lat bbox."""
    w, s, e, n = bbox
    names = []
    for lat in range(int(np.floor(s)) + 1, int(np.floor(n)) + 2):
        for lon in range(int(np.floor(w)), int(np.floor(e)) + 1):
            names.append(BASE.format(p=product, t=f"n{lat:02d}w{abs(lon):03d}"))
    return names


def fetch_one(name, spec, dst_crs="EPSG:32611"):
    out = os.path.join(ROOT, "data", "dem", name + ".tif")
    if os.path.exists(out):
        return {"name": name, "skipped": True}
    bbox, res = spec["bbox_lonlat"], spec["res_m"]
    urls = source_tiles(bbox, spec["product"])
    with rasterio.Env(**gdal_env()):
        srcs = [rasterio.open("/vsicurl/" + u) for u in urls]
        mosaic, mtrans = merge(srcs, bounds=tuple(bbox), nodata=-9999.0)
        src_crs = srcs[0].crs
        for s in srcs:
            s.close()
    h, w = mosaic.shape[1:]
    left, top = mtrans.c, mtrans.f
    right, bottom = left + w * mtrans.a, top + h * mtrans.e
    dtrans, dw, dh = calculate_default_transform(src_crs, dst_crs, w, h, left, bottom, right, top, resolution=res)
    dst = np.full((dh, dw), -9999.0, dtype=np.float32)
    reproject(mosaic[0].astype(np.float32), dst, src_transform=mtrans, src_crs=src_crs, src_nodata=-9999.0,
              dst_transform=dtrans, dst_crs=dst_crs, dst_nodata=-9999.0, resampling=Resampling.bilinear)
    dst = np.round(dst * 4.0) / 4.0  # 0.25 m quantisation: smaller files, below DEM accuracy
    prof = {"driver": "GTiff", "dtype": "float32", "count": 1, "width": dw, "height": dh, "crs": dst_crs,
            "transform": dtrans, "nodata": -9999.0, "compress": "deflate", "predictor": 3, "zlevel": 9,
            "tiled": True, "blockxsize": 256, "blockysize": 256}
    with rasterio.open(out, "w", **prof) as f:
        f.write(dst, 1)
        f.update_tags(source="USGS 3DEP (public domain)", product=spec["product"], urls=" ".join(urls))
    valid = dst[dst > -9000]
    return {"name": name, "size": [dw, dh], "res_m": res, "min_m": float(valid.min()), "max_m": float(valid.max()),
            "mb": round(os.path.getsize(out) / 1e6, 2), "sources": urls}


def main():
    aoi = json.load(open(os.path.join(ROOT, "data", "aoi.json")))
    os.makedirs(os.path.join(ROOT, "data", "dem"), exist_ok=True)
    report = [fetch_one(n, s) for n, s in aoi["dem"].items()]
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
