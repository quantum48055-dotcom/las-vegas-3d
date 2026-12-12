"""Projection helpers: WGS84 lon/lat <-> local metres.

Local frame: UTM 11N (EPSG:32611) metres minus the origin in data/aoi.json.
Scene axes (glTF, Y-up): x = east, y = up, z = -north. 1 unit = 1 m.
"""
import json
import os
from functools import lru_cache

from pyproj import Transformer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_json(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def _transformer(crs):
    return Transformer.from_crs("EPSG:4326", crs, always_xy=True)


@lru_cache(maxsize=1)
def origin_utm():
    aoi = load_json("data/aoi.json")
    lat, lon = aoi["origin"]["lat"], aoi["origin"]["lon"]
    return _transformer(aoi["crs"]).transform(lon, lat)


def lonlat_to_local(lon, lat):
    """Return (east, north) in metres relative to the AOI origin."""
    aoi = load_json("data/aoi.json")
    e, n = _transformer(aoi["crs"]).transform(lon, lat)
    oe, on = origin_utm()
    return e - oe, n - on


def en_to_scene(east, north, up=0.0):
    """Local east/north/up metres -> glTF scene (x, y, z)."""
    return east, up, -north
