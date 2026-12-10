"""Write a self-contained glTF 2.0 floor with authored metallic-roughness maps."""

from io import BytesIO
import json
import math
import struct

import numpy as np


def png_bytes(image):
    buffer = BytesIO()
    image.save(buffer, "PNG", compress_level=6)
    return buffer.getvalue()


def glb_bytes(document, binary):
    encoded = json.dumps(document, separators=(",", ":")).encode()
    encoded += b" " * (-len(encoded) % 4)
    payload = bytes(binary) + b"\0" * (-len(binary) % 4)
    return b"".join((
        struct.pack("<4sII", b"glTF", 2, 28 + len(encoded) + len(payload)),
        struct.pack("<I4s", len(encoded), b"JSON"), encoded,
        struct.pack("<I4s", len(payload), b"BIN\0"), payload,
    ))


def write_floor(path, material, diameter, name):
    binary = bytearray()
    views = []
    accessors = []

    def append(data, target=None):
        binary.extend(b"\0" * (-len(binary) % 4))
        view = {"buffer": 0, "byteOffset": len(binary), "byteLength": len(data)}
        if target is not None:
            view["target"] = target
        views.append(view)
        binary.extend(data)
        return len(views) - 1

    def accessor(values, kind, index=False, bounds=False):
        arr = np.asarray(values, dtype="<u2" if index else "<f4")
        entry = {"bufferView": append(arr.tobytes(), 34963 if index else 34962),
                 "componentType": 5123 if index else 5126, "count": len(arr), "type": kind}
        if bounds:
            entry.update(min=arr.min(axis=0).tolist(), max=arr.max(axis=0).tolist())
        accessors.append(entry)
        return len(accessors) - 1

    segments = 128
    unit = [(0.0, 0.0)] + [(math.sin(i * math.tau / segments), -math.cos(i * math.tau / segments))
                          for i in range(segments)]
    positions = [(x * diameter / 2, 0, z * diameter / 2) for x, z in unit]
    uv = [((x + 1) / 2, (z + 1) / 2) for x, z in unit]
    indices = [v for i in range(segments) for v in (0, 1 + (i + 1) % segments, 1 + i)]
    attrs = {"POSITION": accessor(positions, "VEC3", bounds=True),
             "NORMAL": accessor([(0, 1, 0)] * len(unit), "VEC3"),
             "TANGENT": accessor([(1, 0, 0, -1)] * len(unit), "VEC4"),
             "TEXCOORD_0": accessor(uv, "VEC2")}
    primitive = {"attributes": attrs, "indices": accessor(indices, "SCALAR", index=True), "material": 0}
    maps = [("Base color", material.color), ("Tangent normal", material.normal),
            ("Metallic roughness", material.metal_rough), ("Emissive", material.emission)]
    images = [{"name": name, "mimeType": "image/png", "bufferView": append(png_bytes(image))}
              for name, image in maps]
    doc = {"asset": {"version": "2.0", "generator": "Remaster Anything"},
           "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": "Ballroom floor", "mesh": 0}],
           "meshes": [{"primitives": [primitive]}], "accessors": accessors,
           "materials": [{"name": name,
                          "pbrMetallicRoughness": {"baseColorTexture": {"index": 0},
                                                   "metallicRoughnessTexture": {"index": 2}},
                          "normalTexture": {"index": 1}, "emissiveTexture": {"index": 3},
                          "emissiveFactor": [0.45, 0.45, 0.45]}],
           "images": images, "textures": [{"source": i, "sampler": 0} for i in range(len(images))],
           "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}],
           "bufferViews": views, "buffers": [{"byteLength": len(binary)}]}
    path.write_bytes(glb_bytes(doc, binary))
