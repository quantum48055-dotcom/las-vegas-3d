"""Web packing of the tiles (loop 35, numpy + zlib only: Blender's Python reads it too). Tiles and props ship deflated; the viewer unpacks
them with the browser's own DecompressionStream, so any static host serves them small.

.glb.z = deflated GLB. .props.z = deflated columns of the 12-byte prop records, split into byte planes: x (difference to the record
before), z, y, type, yaw, height, radius. The colour variation is not stored: shade() derives it from the position."""
import zlib

import numpy as np

REC = np.dtype([("x", "<u2"), ("z", "<u2"), ("y", "<i2"), ("t", "u1"), ("yaw", "u1"), ("h", "u1"), ("r", "u1"), ("s", "u1"), ("pad", "u1")])
COLUMNS = ("x", "z", "y", "t", "yaw", "h", "r")


def shade(x, z):
    return ((x.astype(np.int64) * 97 + z.astype(np.int64) * 57) >> 3 & 255).astype(np.uint8)


def pack_props(a):
    planes = []
    for k in COLUMNS:
        c = np.diff(a[k].astype(np.int32), prepend=0).astype("<u2") if k == "x" else a[k]
        planes.append(np.ascontiguousarray(c).view(np.uint8).reshape(len(a), c.dtype.itemsize).T.tobytes())
    return zlib.compress(b"".join(planes), 9)


def unpack_props(blob):
    raw = np.frombuffer(zlib.decompress(blob), np.uint8)
    n = len(raw) // 10
    out, at = np.zeros(n, REC), 0
    for k in COLUMNS:
        w = REC[k].itemsize
        out[k] = np.ascontiguousarray(raw[at:at + n * w].reshape(w, n).T).view(REC[k]).ravel()
        at += n * w
    out["x"] = np.cumsum(out["x"].astype(np.int64)) & 0xFFFF
    out["s"] = shade(out["x"], out["z"])
    return out


def deflate_file(src, dst):
    with open(src, "rb") as f, open(dst, "wb") as g:
        g.write(zlib.compress(f.read(), 9))


def inflate_file(path):
    with open(path, "rb") as f:
        return zlib.decompress(f.read())
