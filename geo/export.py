"""Minimal dependency-free GLB writer (positions, normals, TEXCOORD_0, COLOR_0, indices).

Facade convention (shared with web/facade.glsl and blender/facade_nodes.py):
  TEXCOORD_0 = facade UV in metres (u along the footprint perimeter, v up).
  COLOR_0    = (seed, facade_type / 255, 0, 1) so both renderers draw identical window grids.
  The seed is snapped to a byte-exact value (loop 10): Blender's glTF importer stores COLOR_0 as an sRGB byte
  colour, so only values linear(k / 255) survive the round trip unchanged and both renderers hash the same seed.
"""
import json
import struct
import zlib

import numpy as np


def _pad4(b, fill=b"\x00"):
    return b + fill * ((4 - len(b) % 4) % 4)


def srgb_to_linear(c):
    c = np.asarray(c, np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(v):
    v = np.asarray(v, np.float64)
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(np.maximum(v, 0.0), 1.0 / 2.4) - 0.055)


def byte_exact(v):
    """Nearest value that survives linear -> sRGB byte -> linear unchanged (Blender BYTE_COLOR import)."""
    k = np.clip(np.round(linear_to_srgb(v) * 255.0), 0, 255)
    return float(np.float32(srgb_to_linear(k / 255.0)))


def merge_primitives(prims):
    """One primitive from several with the same material and attributes: one draw call."""
    off = np.cumsum([0] + [len(p["positions"]) for p in prims])
    out = {**prims[0], "indices": np.concatenate([np.asarray(p["indices"]).ravel() + o for p, o in zip(prims, off)]).astype(np.uint32)}
    for k in ("positions", "normals", "uvs"):
        out[k] = np.concatenate([p[k] for p in prims])
    return out


def mesh_primitive(positions, indices, normals=None, uvs=None, colors=None, material=0):
    """Pack one primitive as a dict of numpy arrays (float32 / uint32)."""
    p = {"positions": np.asarray(positions, np.float32).reshape(-1, 3),
         "indices": np.asarray(indices, np.uint32).ravel(), "material": material}
    if normals is not None:
        p["normals"] = np.asarray(normals, np.float32).reshape(-1, 3)
    if uvs is not None:
        p["uvs"] = np.asarray(uvs, np.float32).reshape(-1, 2)
    if colors is not None:
        p["colors"] = np.asarray(colors, np.float32).reshape(-1, 4)
    return p


def write_glb(path, meshes, materials, extras=None, images=None):
    """meshes: list of (name, [primitive dicts]); materials: list of glTF material dicts; images: list of (name, WebP bytes),
    texture k of the materials = image k (EXT_texture_webp, clamped sampler)."""
    blob = bytearray()
    views, accessors, gl_meshes, nodes = [], [], [], []

    def add(arr, target, comp, typ, minmax=False):
        off = len(blob)
        blob.extend(_pad4(arr.tobytes()))
        views.append({"buffer": 0, "byteOffset": off, "byteLength": arr.nbytes, "target": target})
        acc = {"bufferView": len(views) - 1, "componentType": comp,
               "count": int(arr.shape[0]), "type": typ}
        if minmax:
            acc["min"] = [float(x) for x in arr.min(axis=0)]
            acc["max"] = [float(x) for x in arr.max(axis=0)]
        accessors.append(acc)
        return len(accessors) - 1

    for name, prims in meshes:
        gl_prims = []
        for p in prims:
            attrs = {"POSITION": add(p["positions"], 34962, 5126, "VEC3", True)}
            if "normals" in p:
                attrs["NORMAL"] = add(p["normals"], 34962, 5126, "VEC3")
            if "uvs" in p:
                attrs["TEXCOORD_0"] = add(p["uvs"], 34962, 5126, "VEC2")
            if "colors" in p:
                attrs["COLOR_0"] = add(p["colors"], 34962, 5126, "VEC4")
            idx = add(p["indices"].reshape(-1, 1), 34963, 5125, "SCALAR")
            gl_prims.append({"attributes": attrs, "indices": idx, "material": p["material"]})
        gl_meshes.append({"name": name, "primitives": gl_prims})
        nodes.append({"name": name, "mesh": len(gl_meshes) - 1})

    gl_images = []
    for iname, data in images or []:
        off = len(blob)
        blob.extend(_pad4(data))
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(data)})
        gl_images.append({"name": iname, "mimeType": "image/webp", "bufferView": len(views) - 1})

    gltf = {"asset": {"version": "2.0", "generator": "las-vegas-3d geo/export.py",
                      "copyright": "© OpenStreetMap contributors (ODbL); USGS 3DEP (public domain)"},
            "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes,
            "meshes": gl_meshes, "materials": materials, "accessors": accessors,
            "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    if gl_images:
        gltf.update(images=gl_images, samplers=[{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}],
                    textures=[{"sampler": 0, "extensions": {"EXT_texture_webp": {"source": k}}} for k in range(len(gl_images))],
                    extensionsUsed=["EXT_texture_webp"], extensionsRequired=["EXT_texture_webp"])
    if extras:
        gltf["scenes"][0]["extras"] = extras
    js = _pad4(json.dumps(gltf, separators=(",", ":")).encode(), b" ")
    bin_ = _pad4(bytes(blob))
    total = 12 + 8 + len(js) + 8 + len(bin_)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(bin_), 0x004E4942) + bin_)
    return total


def read_glb_json(path):
    """Return the JSON chunk of a GLB (used by eval for triangle/draw-call estimates)."""
    with open(path, "rb") as f:
        b = f.read()
    b = zlib.decompress(b) if path.endswith(".z") else b
    return json.loads(b[20:20 + struct.unpack("<I", b[12:16])[0]])
