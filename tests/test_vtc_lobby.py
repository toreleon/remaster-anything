"""Exercise native transforms, secondary UVs and incomplete exports without game art."""

import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from remaster_anything.vtc_lobby import LOBBY, export_lobby


def triangle_record():
    header = b"Delight3D 3D DynamicObjectFile" + bytes(11)
    hierarchy = b"root\0\x01panel\0\x00" + bytes(8)
    matrix = [1, 0, 0, 0, 1, 0, 0, 0, 1, 10, 20, 30]
    vertices = [(*position, 0, 0, 1, *uv) for position, uv in (
        ((0, 0, 0), (0, 0)), ((1, 0, 0), (1, 0)), ((0, 1, 0), (0, 1)))]
    return b"".join((
        header, hierarchy, struct.pack("<BHh12fIB", 42, 1, 0, *matrix, 3, 0),
        *(struct.pack("<8f", *vertex) for vertex in vertices),
        struct.pack("<I6fI3H", 0, .25, .25, .5, .25, .25, .5, 1, 0, 1, 2),
        struct.pack("<III40sB", 1, 1, 1, b"panel", 3),
    ))


class NativeLobbyTest(unittest.TestCase):
    def test_static_attributes_and_failed_reexport(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            directory = root / LOBBY
            directory.mkdir(parents=True)
            model = directory / "panel.rgm"
            model.write_bytes(triangle_record())
            Image.new("RGB", (4, 4), "teal").save(directory / "panel.dds")
            output = root / "scene.glb"
            report = export_lobby(root, "main-lobby", output)
            self.assertEqual((report["meshes"], report["triangles"], report["embedded_diffuse_textures"]), (1, 1, 1))
            data = output.read_bytes()
            json_size = struct.unpack_from("<I", data, 12)[0]
            doc = json.loads(data[20:20 + json_size])
            binary = memoryview(data)[28 + json_size:]
            primitive = doc["meshes"][0]["primitives"][0]

            def values(accessor, layout):
                view = doc["bufferViews"][doc["accessors"][accessor]["bufferView"]]
                return struct.unpack_from(layout, binary, view["byteOffset"])

            self.assertEqual(values(primitive["attributes"]["POSITION"], "<3f"), (10, 20, -30))
            self.assertEqual(values(primitive["attributes"]["NORMAL"], "<3f"), (0, 0, -1))
            self.assertEqual(values(primitive["attributes"]["TEXCOORD_1"], "<2f"), (.25, .25))
            self.assertEqual(values(primitive["indices"], "<3H"), (0, 2, 1))

            model.write_bytes(model.read_bytes()[:-1])
            with self.assertRaisesRegex(ValueError, "Truncated"):
                export_lobby(root, "main-lobby", output)
            self.assertEqual(output.read_bytes(), data)

    def test_missing_mesh_in_manifest(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = {"members": [{"path": (LOBBY / "missing.rgm").as_posix()}]}
            (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaises(FileNotFoundError):
                export_lobby(root, "main-lobby", root / "scene.glb")
            self.assertFalse((root / "scene.glb").exists())
